from django.db import models
from django.utils import timezone

from common.models import OrganizationScopedModel


class Opportunity(OrganizationScopedModel):
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    party = models.ForeignKey("core.Party", on_delete=models.PROTECT, related_name="+")
    contact = models.ForeignKey("core.Contact", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    type = models.CharField(max_length=20)
    title = models.CharField(max_length=255)
    stage = models.CharField(max_length=20, default="identified", blank=False)
    previous_stage = models.CharField(max_length=20, default="", blank=True)
    owner_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    next_followup_on = models.DateField(null=True, blank=True)
    estimated_value_original = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="", blank=True)
    converted_project = models.ForeignKey("core.Project", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    lost_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "opportunities"
        constraints = [
            models.UniqueConstraint(fields=["organization","id"], name="opportunity_scope_uq"),
        ]
        indexes = [models.Index(fields=["organization","stage","next_followup_on"])]


class Activity(OrganizationScopedModel):
    opportunity = models.ForeignKey("Opportunity", on_delete=models.PROTECT, related_name="+")
    contact = models.ForeignKey("core.Contact", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    occurred_at = models.DateTimeField(default=timezone.now)
    channel = models.CharField(max_length=12)
    summary = models.TextField(blank=True, default="")
    next_action = models.TextField(blank=True, default="")
    followup_on = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "activities"
        indexes = [models.Index(fields=["opportunity","occurred_at","id"])]


class OpportunityMaterial(OrganizationScopedModel):
    opportunity = models.ForeignKey("Opportunity", on_delete=models.PROTECT, related_name="+")
    file = models.ForeignKey("common.File", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    build = models.ForeignKey("releases.Build", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    sent_at = models.DateTimeField(default=timezone.now)
    note = models.TextField(blank=True, default="")
    evidence_snapshot = models.JSONField(default=dict, editable=False)

    class Meta:
        db_table = "opportunity_materials"
        indexes = [models.Index(fields=["opportunity","sent_at","id"])]
