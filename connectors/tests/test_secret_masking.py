from django.test import SimpleTestCase
from django.utils import timezone

from connectors.models import ConnectorKey
from protos.base_pb2 import SourceKeyType


class ConnectorSecretMaskingTests(SimpleTestCase):
    def test_public_proto_masks_secret_enum_values(self):
        now = timezone.now()
        connector_key = ConnectorKey(
            key_type=SourceKeyType.AWS_SECRET_KEY,
            key="aws-super-secret",
            connector_id=12,
            is_active=True,
            created_at=now,
            updated_at=now,
        )

        self.assertEqual(connector_key.proto.key.value, "********")
        self.assertEqual(connector_key.unmasked_proto.key.value, "aws-super-secret")
