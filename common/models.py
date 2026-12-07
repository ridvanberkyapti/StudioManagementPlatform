import uuid

from django.db import models
from django.utils import timezone


class TimestampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OrganizationScopedModel(TimestampedModel):
    organization = models.ForeignKey("core.Organization", on_delete=models.PROTECT)

    class Meta:
        abstract = True


class File(OrganizationScopedModel):
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT, null=True, blank=True)
    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=64)
    external_url = models.URLField(max_length=2048)
    version_ref = models.CharField(max_length=255, blank=True, null=True)
    visibility = models.CharField(max_length=16, choices=[("internal", "Internal"), ("client", "Client")])
    owner_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT)
    archived_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "files"
        constraints = [
            models.CheckConstraint(condition=models.Q(visibility__in=["internal", "client"]), name="file_visibility_ck"),
            models.CheckConstraint(
                condition=models.Q(external_url__iregex=r"^https?://[^/@?#[:space:]]+([/?#]|$)")
                & ~models.Q(external_url__iregex=r"[?&#](access_token|token|password|api_key|signature|x-amz-signature|sig)="),
                name="file_public_url_ck",
            ),
        ]


class AuditEvent(OrganizationScopedModel):
    actor_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT, blank=True, null=True)
    action = models.CharField(max_length=128)
    entity_type = models.CharField(max_length=128)
    entity_id = models.UUIDField()
    before_json = models.JSONField(blank=True, null=True)
    after_json = models.JSONField(blank=True, null=True)
    reason = models.TextField(blank=True, null=True)
    request_id = models.CharField(max_length=255)
    happened_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "audit_events"
        indexes = [
            models.Index(fields=["organization", "entity_type", "entity_id", "happened_at"], name="audit_entity_history_idx")
        ]


class Notification(OrganizationScopedModel):
    recipient_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT)
    event_key = models.CharField(max_length=255)
    message = models.TextField()
    target_path = models.CharField(max_length=2048)
    read_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "notifications"
        constraints = [
            models.UniqueConstraint(fields=["recipient_member", "event_key"], name="notification_recipient_event_uq")
        ]


class IdempotencyRecord(OrganizationScopedModel):
    actor_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT)
    action = models.CharField(max_length=128)
    request_id = models.CharField(max_length=255)
    payload_hash = models.CharField(max_length=64)
    response_json = models.JSONField()

    class Meta:
        db_table = "idempotency_records"
        constraints = [
            models.UniqueConstraint(fields=["actor_member", "action", "request_id"], name="idempotency_request_uq")
        ]
