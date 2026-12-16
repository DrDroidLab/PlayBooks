from django.db import migrations
from utils.security_utils import EncryptedTextField


def encrypt_existing_keys(apps, schema_editor):
    from utils.security_utils import encrypt_secret

    table = apps.get_model("connectors", "ConnectorKey")._meta.db_table
    quote = schema_editor.quote_name
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"SELECT id, key FROM {quote(table)}")
        rows = cursor.fetchall()
        for row_id, value in rows:
            if value is not None and not value.startswith("enc:v1:"):
                cursor.execute(
                    f"UPDATE {quote(table)} SET key = %s WHERE id = %s",
                    [encrypt_secret(value), row_id],
                )


def decrypt_keys_for_rollback(apps, schema_editor):
    from utils.security_utils import decrypt_secret

    table = apps.get_model("connectors", "ConnectorKey")._meta.db_table
    quote = schema_editor.quote_name
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"SELECT id, key FROM {quote(table)}")
        rows = cursor.fetchall()
        for row_id, value in rows:
            if value is not None and value.startswith("enc:v1:"):
                cursor.execute(
                    f"UPDATE {quote(table)} SET key = %s WHERE id = %s",
                    [decrypt_secret(value), row_id],
                )


class Migration(migrations.Migration):
    dependencies = [
        ("connectors", "0033_alter_connectorkey_key_type_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="connectorkey",
            name="key",
            field=EncryptedTextField(),
        ),
        migrations.RunPython(encrypt_existing_keys, decrypt_keys_for_rollback),
    ]
