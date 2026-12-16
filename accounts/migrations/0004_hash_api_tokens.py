from django.db import migrations
from django.db.migrations.exceptions import IrreversibleError

from utils.security_utils import HashedTokenField


def hash_existing_tokens(apps, schema_editor):
    from utils.security_utils import digest_token

    quote = schema_editor.quote_name
    with schema_editor.connection.cursor() as cursor:
        for model_name in ("ApiToken", "AccountApiToken"):
            table = apps.get_model("accounts", model_name)._meta.db_table
            cursor.execute(f"SELECT key FROM {quote(table)}")
            values = [row[0] for row in cursor.fetchall()]
            for value in values:
                cursor.execute(
                    f"UPDATE {quote(table)} SET key = %s WHERE key = %s",
                    [digest_token(value), value],
                )


def refuse_unhash_tokens(apps, schema_editor):
    raise IrreversibleError("API-token digests cannot be reversed; issue new tokens after rollback.")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_accountuseroauth2sessioncodestore"),
    ]

    operations = [
        migrations.AlterField(
            model_name="apitoken",
            name="key",
            field=HashedTokenField(max_length=64, primary_key=True, serialize=False, verbose_name="Key"),
        ),
        migrations.AlterField(
            model_name="accountapitoken",
            name="key",
            field=HashedTokenField(max_length=64, primary_key=True, serialize=False, verbose_name="Key"),
        ),
        migrations.RunPython(hash_existing_tokens, refuse_unhash_tokens),
    ]
