import os
from types import SimpleNamespace
from unittest.mock import Mock

from django.conf import settings
if not settings.configured:
    settings.configure(SECRET_KEY="isolated-security-tests", USE_TZ=True, DEBUG=True)

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings
from cryptography.fernet import Fernet

from utils.security_utils import (
    EncryptedTextField,
    HashedTokenField,
    can_manage_secrets,
    decrypt_secret,
    digest_token,
    encrypt_secret,
    is_sensitive_field,
    redact_sensitive_data,
    redact_sensitive_text,
    resolve_secret_value,
)


class SecretUtilityTests(SimpleTestCase):
    def test_encrypted_secret_round_trip_and_legacy_plaintext(self):
        encrypted = encrypt_secret("a-sensitive-value")
        self.assertNotEqual(encrypted, "a-sensitive-value")
        self.assertTrue(encrypted.startswith("enc:v1:"))
        self.assertEqual(decrypt_secret(encrypted), "a-sensitive-value")
        self.assertEqual(decrypt_secret(encrypt_secret(encrypted)), encrypted)
        self.assertEqual(decrypt_secret("legacy-value"), "legacy-value")

    def test_token_digest_is_stable_and_non_reversible(self):
        digest = digest_token("high-entropy-api-token")
        self.assertEqual(digest, digest_token("high-entropy-api-token"))
        self.assertNotEqual(digest, "high-entropy-api-token")

    def test_hashed_token_field_accepts_raw_tokens_and_preserves_loaded_digests(self):
        field = HashedTokenField(primary_key=True)
        stored = field.get_prep_value("raw-api-token")
        self.assertEqual(stored, digest_token("raw-api-token"))
        loaded = field.from_db_value(stored, None, None)
        self.assertEqual(field.get_prep_value(loaded), stored)

    @override_settings(DEBUG=False, PLAYBOOKS_ENCRYPTION_KEY="")
    def test_production_requires_explicit_encryption_key(self):
        with self.assertRaises(ImproperlyConfigured):
            encrypt_secret("production-secret")

    def test_configured_encryption_key_round_trip(self):
        with override_settings(PLAYBOOKS_ENCRYPTION_KEY=Fernet.generate_key().decode("ascii")):
            self.assertEqual(decrypt_secret(encrypt_secret("configured-key-secret")), "configured-key-secret")

    def test_encrypted_text_field_encrypts_database_values(self):
        field = EncryptedTextField()
        persisted = field.get_prep_value("db-secret")
        self.assertNotIn("db-secret", persisted)
        self.assertEqual(field.from_db_value(persisted, None, None), "db-secret")

    @override_settings(PLAYBOOKS_SENSITIVE_FIELDS=["customer_reference"])
    def test_sensitive_data_redacts_defaults_and_custom_fields_recursively(self):
        value = {
            "Authorization": "Bearer do-not-show",
            "headers": [{"name": "X-Api-Key", "value": "header-secret"}],
            "nested": [{"customer_reference": "private-id", "region": "west"}],
        }
        redacted = redact_sensitive_data(value)
        self.assertEqual(redacted["Authorization"], "********")
        self.assertEqual(redacted["headers"][0]["value"], "********")
        self.assertEqual(redacted["nested"][0]["customer_reference"], "********")
        self.assertEqual(redacted["nested"][0]["region"], "west")
        self.assertTrue(is_sensitive_field("client_secret"))

    def test_sensitive_text_scrubs_header_and_key_value_patterns(self):
        text = "Authorization: Bearer abc123 api_key=other-secret"
        redacted = redact_sensitive_text(text)
        self.assertNotIn("abc123", redacted)
        self.assertNotIn("other-secret", redacted)
        jsonish = redact_sensitive_text('{"password": "hidden-value", "Authorization": "Bearer hidden-token"}')
        self.assertNotIn("hidden-value", jsonish)
        self.assertNotIn("hidden-token", jsonish)

    @override_settings(PLAYBOOKS_SECRET_RESOLVER="")
    def test_secret_references_resolve_from_environment(self):
        os.environ["PLAYBOOKS_TEST_SECRET"] = "resolved-secret"
        try:
            self.assertEqual(resolve_secret_value("secret://PLAYBOOKS_TEST_SECRET"), "resolved-secret")
            self.assertEqual(resolve_secret_value("env://PLAYBOOKS_TEST_SECRET"), "resolved-secret")
        finally:
            os.environ.pop("PLAYBOOKS_TEST_SECRET", None)

    @override_settings(PLAYBOOKS_SECRET_RESOLVER="")
    def test_missing_secret_reference_fails_closed(self):
        with self.assertRaises(ImproperlyConfigured):
            resolve_secret_value("secret://NO_SUCH_PLAYBOOKS_SECRET")

    @override_settings(PLAYBOOKS_SECRET_RESOLVER="os.getenv")
    def test_external_secret_resolver_can_be_plugged_in(self):
        os.environ["PLAYBOOKS_RESOLVER_TEST"] = "external-value"
        try:
            self.assertEqual(resolve_secret_value("secret://PLAYBOOKS_RESOLVER_TEST"), "external-value")
        finally:
            os.environ.pop("PLAYBOOKS_RESOLVER_TEST", None)

    @override_settings(PLAYBOOKS_SECRET_MANAGE_PERMISSIONS=["connectors.change_connectorkey"])
    def test_secret_manager_rbac_supports_owner_and_group_permissions(self):
        owner = SimpleNamespace(pk=7, is_authenticated=True, is_staff=False)
        account = SimpleNamespace(owner_id=7)
        self.assertTrue(can_manage_secrets(owner, account))

        delegated = Mock(is_authenticated=True, is_staff=False, pk=8)
        delegated.has_perm.return_value = True
        self.assertTrue(can_manage_secrets(delegated, SimpleNamespace(owner_id=7)))

        denied = Mock(is_authenticated=True, is_staff=False, pk=9)
        denied.has_perm.return_value = False
        self.assertFalse(can_manage_secrets(denied, SimpleNamespace(owner_id=7)))
