"""Transactional, tenant-scoped command entry point for Assets and CRM."""
import json

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction

from common.models import AuditEvent
from common.services import execute_once
from core.access import require_membership


def json_value(value):
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder))


class OrganizationCommands:
    def __init__(self, user, organization_id):
        self.user = user
        self.organization_id = organization_id

    def member(self, roles):
        return require_membership(self.user, self.organization_id, roles=roles)

    @transaction.atomic
    def command(self, roles, action, request_id, payload, operation, authorize=None):
        if not request_id or not str(request_id).strip():
            raise ValueError("İstek kimliği gerekli.")
        actor = self.member(roles)
        if authorize:
            authorize(actor)

        def apply():
            obj, before, after = operation(actor)
            AuditEvent.objects.create(
                organization_id=self.organization_id, actor_member=actor, action=action,
                entity_type=obj._meta.db_table, entity_id=obj.pk, request_id=request_id,
                before_json=json_value(before), after_json=json_value(after),
            )
            return {"id": str(obj.pk)}

        return execute_once(actor=actor, action=action, request_id=str(request_id),
                            payload=json_value(payload), operation=apply)["id"]
