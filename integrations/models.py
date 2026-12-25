from uuid import uuid4

from django.conf import settings
from django.db import models


class GoogleIdentity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    subject = models.CharField(max_length=255, unique=True)
    linked_at = models.DateTimeField(auto_now_add=True)


class SocialAccount(models.Model):
    PROVIDERS = [
        ("google", "Google"),
        ("github", "GitHub"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_accounts")
    provider = models.CharField(max_length=24, choices=PROVIDERS)
    provider_uid = models.CharField(max_length=255)
    provider_email = models.EmailField(blank=True, default="")
    extra_data_json = models.JSONField(default=dict, blank=True)
    linked_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "social_accounts"
        constraints = [
            models.UniqueConstraint(fields=["provider", "provider_uid"], name="social_accounts_provider_uid_uq"),
            models.UniqueConstraint(fields=["user", "provider"], name="social_accounts_user_provider_uq"),
        ]


class MailAttempt(models.Model):
    notification = models.OneToOneField("common.Notification", on_delete=models.CASCADE)
    status = models.CharField(max_length=16, default="claimed")
    created_at = models.DateTimeField(auto_now_add=True)


class AccountConfirmation(models.Model):
    # The two flows are disjoint: pending first password, or authenticated change.
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    member = models.ForeignKey("core.Membership", on_delete=models.CASCADE)
    purpose = models.CharField(max_length=12, choices=[("activate", "Etkinleştirme"), ("email", "Adres değişimi")])
    destination = models.EmailField()
    digest = models.CharField(max_length=64, unique=True)
    identity_stamp = models.CharField(max_length=64)
    expires_at = models.DateTimeField()


class StudioDriveConnection(models.Model):
    """Per-studio Google Drive OAuth 2.0 (drive.file) connection for auto-foldered assets."""
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.OneToOneField("core.Organization", on_delete=models.CASCADE, related_name="drive_connection")
    connected_by = models.ForeignKey("core.Membership", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    account_email = models.EmailField(blank=True, default="")
    root_folder_id = models.CharField(max_length=128, blank=True, default="")
    root_folder_url = models.URLField(max_length=512, blank=True, default="")
    encrypted_refresh_token = models.TextField(blank=True, default="")
    encrypted_access_token = models.TextField(blank=True, default="")
    token_expires_at = models.DateTimeField(null=True, blank=True)
    folder_map_json = models.JSONField(default=dict, blank=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "studio_drive_connections"


class AssetMedia(models.Model):
    """Persistent 2D preview, optional 3D .glb viewer binary, and Google Drive folder/file reference."""
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey("core.Organization", on_delete=models.CASCADE, related_name="+")
    asset = models.ForeignKey("assets.Asset", on_delete=models.CASCADE, related_name="media_items")
    asset_version = models.OneToOneField(
        "assets.AssetVersion", on_delete=models.CASCADE, null=True, blank=True, related_name="media"
    )
    preview_bytes = models.BinaryField(null=True, blank=True)
    preview_mime = models.CharField(max_length=32, blank=True, default="")
    model_bytes = models.BinaryField(null=True, blank=True)
    model_filename = models.CharField(max_length=255, blank=True, default="")
    model_size = models.PositiveIntegerField(default=0)
    drive_file_id = models.CharField(max_length=128, blank=True, default="")
    drive_file_url = models.URLField(max_length=512, blank=True, default="")
    drive_folder_path = models.CharField(max_length=512, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "asset_media"
        indexes = [
            models.Index(fields=["organization", "asset"], name="asset_media_org_asset_idx"),
        ]


class BuildFeedback(models.Model):
    """Lightweight build-scoped rapid feedback stream alongside formal QA bug tracking."""
    CATEGORIES = [
        ("gameplay", "Oynanış"),
        ("visual", "Görsel & 3D"),
        ("ui", "Arayüz / UX"),
        ("performance", "Performans"),
        ("audio", "Ses"),
        ("general", "Genel"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey("core.Organization", on_delete=models.CASCADE, related_name="+")
    build = models.ForeignKey("releases.Build", on_delete=models.CASCADE, related_name="quick_feedbacks")
    author_member = models.ForeignKey("core.Membership", on_delete=models.PROTECT, related_name="+")
    category = models.CharField(max_length=20, choices=CATEGORIES, default="general")
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    note = models.TextField(max_length=2000)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "build_feedbacks"
        indexes = [
            models.Index(fields=["organization", "build", "-created_at"], name="build_fb_org_build_idx"),
        ]


class ProjectCover(models.Model):
    """Persistent uploaded project cover art (PNG/JPEG/WebP <= 512 KiB) stored in PostgreSQL."""
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey("core.Organization", on_delete=models.CASCADE, related_name="+")
    project = models.OneToOneField("core.Project", on_delete=models.CASCADE, related_name="cover")
    image_bytes = models.BinaryField()
    image_mime = models.CharField(max_length=32)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "project_covers"
