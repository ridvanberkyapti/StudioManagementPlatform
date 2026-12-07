import hashlib
import json

from django.db import transaction

from common.models import AuditEvent, IdempotencyRecord
from core.access import require_membership
from core.choices import Role


def audit_history(user, organization_id, entity_type, entity_id):
    require_membership(user, organization_id, roles=[Role.ADMIN, Role.FINANCE])
    return AuditEvent.objects.filter(
        organization_id=organization_id, entity_type=entity_type, entity_id=entity_id,
    ).order_by("happened_at", "id")


class PayloadConflict(ValueError):
    """A committed request already used this key with another payload."""


@transaction.atomic
def execute_once(*, actor, action, request_id, payload, operation):
    """Caller authorizes even replays. The callback performs only transactional DB work."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    record, created = IdempotencyRecord.objects.get_or_create(
        actor_member=actor, organization_id=actor.organization_id, action=action, request_id=request_id,
        defaults={"payload_hash": digest, "response_json": {}},
    )
    if record.payload_hash != digest:
        raise PayloadConflict("Bu istek kimliği farklı içerikle kullanıldı.")
    if created:
        record.response_json = operation()
        record.save(update_fields=["response_json", "updated_at"])
    return record.response_json
