from django.db import models
from django.utils import timezone

from common.models import OrganizationScopedModel


class Asset(OrganizationScopedModel):
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=16)
    description = models.TextField(blank=True, default="")
    visibility = models.CharField(max_length=16, default="internal", blank=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "assets"
        constraints = [
            models.UniqueConstraint(fields=["organization","id"], name="asset_scope_uq"),
        ]
        indexes = [models.Index(fields=["organization","category","updated_at"])]


class AssetVersion(OrganizationScopedModel):
    asset = models.ForeignKey("Asset", on_delete=models.PROTECT, related_name="+")
    version_label = models.CharField(max_length=255)
    file = models.ForeignKey("common.File", on_delete=models.PROTECT, related_name="+")
    engine = models.CharField(max_length=100, default="", blank=True)
    compatibility_note = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")
    author_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    file_snapshot = models.JSONField(default=dict, editable=False)

    class Meta:
        db_table = "asset_versions"
        constraints = [
            models.UniqueConstraint(fields=["organization","id"], name="asset_version_scope_uq"),
            models.UniqueConstraint(fields=["asset","version_label"], name="asset_version_label_uq"),
        ]


class AssetLicense(OrganizationScopedModel):
    asset_version = models.OneToOneField("AssetVersion", on_delete=models.PROTECT, related_name="license")
    owner_party = models.ForeignKey("core.Party", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    source_url = models.URLField(max_length=2048, blank=True)
    license_file = models.ForeignKey("common.File", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    reuse_status = models.CharField(max_length=12, default="unknown", blank=False)
    restrictions_text = models.TextField(blank=True, default="")
    client_permission_note = models.TextField(blank=True, default="")
    client_permission_file = models.ForeignKey("common.File", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    reviewed_by = models.ForeignKey("core.Membership", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "asset_licenses"


class ProjectAsset(OrganizationScopedModel):
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT, related_name="+")
    asset_version = models.ForeignKey("AssetVersion", on_delete=models.PROTECT, related_name="+")
    purpose = models.TextField(blank=True, default="")
    checked_by = models.ForeignKey("core.Membership", on_delete=models.PROTECT, related_name="+")
    checked_at = models.DateTimeField(default=timezone.now)
    exception_reason = models.TextField(blank=True, default="")
    status_at_check = models.CharField(max_length=12, default="unknown", blank=False)

    class Meta:
        db_table = "project_assets"
        constraints = [
            models.UniqueConstraint(fields=["project","asset_version"], name="project_asset_version_uq"),
        ]


class Tag(OrganizationScopedModel):
    name = models.CharField(max_length=100)
    normalized_name = models.TextField(editable=False)

    class Meta:
        db_table = "tags"
        constraints = [
            models.UniqueConstraint(fields=["organization","id"], name="tag_scope_uq"),
            models.UniqueConstraint(fields=["organization","normalized_name"], name="tag_normalized_uq"),
        ]


class AssetTag(OrganizationScopedModel):
    asset = models.ForeignKey("Asset", on_delete=models.PROTECT, related_name="+")
    tag = models.ForeignKey("Tag", on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "asset_tags"
        constraints = [
            models.UniqueConstraint(fields=["asset","tag"], name="asset_tag_uq"),
        ]
