from django.db import models
from django.utils import timezone

from common.models import OrganizationScopedModel


class Build(OrganizationScopedModel):
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT, related_name="+")
    platform = models.CharField(max_length=32)
    version_label = models.CharField(max_length=255)
    build_number = models.PositiveIntegerField()
    built_at = models.DateTimeField(default=timezone.now)
    commit_ref = models.TextField(blank=True, default="")
    file = models.ForeignKey("common.File", on_delete=models.PROTECT, related_name="+")
    notes = models.TextField(blank=True, default="")
    client_visible = models.BooleanField(default=False)
    status = models.CharField(max_length=24, default="available")

    class Meta:
        db_table = "builds"
        constraints = [models.UniqueConstraint(fields=["project","platform","build_number"], name="rd_builds_key")]


class Release(OrganizationScopedModel):
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT, related_name="+")
    platform = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    candidate_build = models.ForeignKey("Build", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    target_date = models.DateField(blank=True, null=True)
    state = models.CharField(max_length=24, default="preparing")
    released_at = models.DateTimeField(blank=True, null=True)
    store_url = models.URLField(max_length=2048, blank=True)
    correction_of = models.ForeignKey("self", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    correction_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "releases"


class ReleaseCheck(OrganizationScopedModel):
    release = models.ForeignKey("Release", on_delete=models.PROTECT, related_name="+")
    title = models.CharField(max_length=255)
    category = models.CharField(max_length=32)
    required = models.BooleanField(default=True)
    owner_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    due_date = models.DateField(blank=True, null=True)
    state = models.CharField(max_length=24, default="todo")
    evidence_file = models.ForeignKey("common.File", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    evidence_build = models.ForeignKey("Build", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    waiver_reason = models.TextField(blank=True, default="")
    waived_by = models.ForeignKey("core.Membership", on_delete=models.PROTECT, related_name="+", blank=True, null=True)
    stale = models.BooleanField(default=False)

    class Meta:
        db_table = "release_checks"
