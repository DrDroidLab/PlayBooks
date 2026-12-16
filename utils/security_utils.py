import base64
import hashlib
import importlib
import json
import re

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


MASKED_SECRET = "********"
_SENSITIVE_NAME_PARTS = (
    "password", "passwd", "secret", "token", "api_key", "apikey", "authorization",
    "cookie", "credential", "private_key", "privatekey", "access_key", "pem", "auth",
    "jwt", "connection_string", "database_uri", "webhook", "service_account",
)
_TEXT_SECRET_PATTERNS = (
    re.compile(r"(?i)([\"']?\b(?:proxy-)?authorization[\"']?\s*[:=]\s*[\"']?(?:bearer|basic)\s+[\"']?)([^\s,;\"']+)"),
    re.compile(r"(?i)([\"']?\b(?:set-cookie|cookie)[\"']?\s*[:=]\s*[\"']?)([^\s,;\"']+)"),
    re.compile(r"(?i)([\"']?\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|passwd|secret)\b[\"']?\s*[:=]\s*[\"']?)([^\s,;\"'}]+)"),
)
_TOKEN_DIGEST_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def _configured_sensitive_fields():
    configured = getattr(settings, "PLAYBOOKS_SENSITIVE_FIELDS", ())
    return {str(name).strip().lower().replace("-", "_") for name in configured if str(name).strip()}


def is_sensitive_field(name):
    normalized = str(name).strip().lower().replace("-", "_").replace(" ", "_")
    if normalized in _configured_sensitive_fields():
        return True
    return any(part in normalized for part in _SENSITIVE_NAME_PARTS)


def redact_sensitive_text(value):
    if not isinstance(value, str):
        return value
    redacted = value
    for pattern in _TEXT_SECRET_PATTERNS:
        redacted = pattern.sub(lambda match: match.group(1) + MASKED_SECRET, redacted)
    return redacted


def redact_sensitive_data(value):
    """Recursively redact common and configured secret fields from JSON-like data."""
    if isinstance(value, dict):
        value_field_names = {"value", "content", "data"}
        secret_descriptor = any(
            str(key).strip().lower() in {"name", "key", "header", "field"} and is_sensitive_field(item)
            for key, item in value.items()
            if isinstance(item, str)
        )
        return {
            key: MASKED_SECRET if is_sensitive_field(key) or (
                secret_descriptor and str(key).strip().lower() in value_field_names
            ) else redact_sensitive_data(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_sensitive_data(item) for item in value]
    if isinstance(value, str):
        # Redact JSON embedded in text when possible, then scrub common header/key-value forms.
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError):
            return redact_sensitive_text(value)
        return json.dumps(redact_sensitive_data(parsed), separators=(",", ":"))
    return value


def mask_secret(value):
    if value in (None, ""):
        return ""
    return MASKED_SECRET


def can_manage_secrets(user, account):
    """Account owners, staff, or users granted configured Django permissions may manage secrets."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_staff", False) or getattr(account, "owner_id", None) == user.pk:
        return True
    permissions = getattr(settings, "PLAYBOOKS_SECRET_MANAGE_PERMISSIONS", (
        "connectors.add_connectorkey",
        "connectors.change_connectorkey",
    ))
    return any(user.has_perm(permission) for permission in permissions)


def _fernet():
    configured_key = getattr(settings, "PLAYBOOKS_ENCRYPTION_KEY", "")
    if configured_key:
        try:
            return Fernet(configured_key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise ImproperlyConfigured("PLAYBOOKS_ENCRYPTION_KEY must be a URL-safe base64 Fernet key") from exc

    if not getattr(settings, "DEBUG", False):
        raise ImproperlyConfigured("Set PLAYBOOKS_ENCRYPTION_KEY for non-debug deployments")

    # Development-compatible fallback. Production deployments should set a stable,
    # separately managed PLAYBOOKS_ENCRYPTION_KEY and retain backups of that key.
    derived_key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
    return Fernet(derived_key)


def encrypt_secret(value):
    if value is None:
        return None
    value = str(value)
    token = _fernet().encrypt(value.encode("utf-8")).decode("ascii")
    return f"enc:v1:{token}"


def decrypt_secret(value):
    if value is None or not value.startswith("enc:v1:"):
        # Legacy plaintext rows remain readable until the data migration encrypts them.
        return value
    try:
        return _fernet().decrypt(value[len("enc:v1:"):].encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
        raise ImproperlyConfigured(
            "Unable to decrypt stored secret; verify PLAYBOOKS_ENCRYPTION_KEY has not changed"
        ) from exc


def digest_token(value):
    """Return a non-reversible lookup digest for high-entropy API tokens."""
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


class EncryptedTextField(models.TextField):
    """TextField that encrypts values in the database and decrypts on ORM reads."""

    def from_db_value(self, value, expression, connection):
        return decrypt_secret(value)

    def to_python(self, value):
        if value is None:
            return value
        return str(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return encrypt_secret(value)


class _StoredTokenDigest(str):
    """Marks a database-loaded digest so saving a token model does not hash it again."""


class HashedTokenField(models.CharField):
    """Store API tokens as SHA-256 digests while preserving plaintext on first creation only."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_length", 64)
        super().__init__(*args, **kwargs)

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        return _StoredTokenDigest(value)

    def get_prep_value(self, value):
        if isinstance(value, _StoredTokenDigest):
            return str(value)
        value = super().get_prep_value(value)
        if value is None:
            return value
        # Admin and ORM primary-key routes receive the stored digest. Only 40-character
        # random hex strings are valid issued tokens and are hashed as credentials.
        if _TOKEN_DIGEST_PATTERN.fullmatch(value):
            return value
        return digest_token(value)


def resolve_secret_value(value):
    """Resolve env://NAME or secret://NAME references at the point of use.

    Secret-manager integrations can be supplied with PLAYBOOKS_SECRET_RESOLVER,
    a dotted path to a callable accepting the secret name.
    """
    if not isinstance(value, str):
        return value
    if value.startswith("env://"):
        name = value[len("env://"):]
        resolved = __import__("os").environ.get(name)
    elif value.startswith("secret://"):
        name = value[len("secret://"):]
        resolver_path = getattr(settings, "PLAYBOOKS_SECRET_RESOLVER", "")
        if resolver_path:
            module_name, callable_name = resolver_path.rsplit(".", 1)
            resolver = getattr(importlib.import_module(module_name), callable_name)
            resolved = resolver(name)
        else:
            # Useful for platform secret stores that inject values as environment vars.
            resolved = __import__("os").environ.get(name)
    else:
        return value
    if resolved is None:
        raise ImproperlyConfigured(f"Secret reference '{name}' could not be resolved")
    return resolved
