from uuid import uuid4

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("assets", "0001_initial"),
        ("core", "0009_whitelabel_accent_presets"),
        ("integrations", "0003_social_accounts"),
        ("releases", "0002_reporting_and_procedures"),
    ]

    operations = [
        migrations.CreateModel(
            name="StudioDriveConnection",
            fields=[
                ("id", models.UUIDField(default=uuid4, editable=False, primary_key=True, serialize=False)),
                ("account_email", models.EmailField(blank=True, default="", max_length=254)),
                ("root_folder_id", models.CharField(blank=True, default="", max_length=128)),
                ("root_folder_url", models.URLField(blank=True, default="", max_length=512)),
                ("encrypted_refresh_token", models.TextField(blank=True, default="")),
                ("encrypted_access_token", models.TextField(blank=True, default="")),
                ("token_expires_at", models.DateTimeField(blank=True, null=True)),
                ("folder_map_json", models.JSONField(blank=True, default=dict)),
                ("connected_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "connected_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="core.membership",
                    ),
                ),
                (
                    "organization",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="drive_connection",
                        to="core.organization",
                    ),
                ),
            ],
            options={"db_table": "studio_drive_connections"},
        ),
        migrations.CreateModel(
            name="AssetMedia",
            fields=[
                ("id", models.UUIDField(default=uuid4, editable=False, primary_key=True, serialize=False)),
                ("preview_bytes", models.BinaryField(blank=True, null=True)),
                ("preview_mime", models.CharField(blank=True, default="", max_length=32)),
                ("model_bytes", models.BinaryField(blank=True, null=True)),
                ("model_filename", models.CharField(blank=True, default="", max_length=255)),
                ("model_size", models.PositiveIntegerField(default=0)),
                ("drive_file_id", models.CharField(blank=True, default="", max_length=128)),
                ("drive_file_url", models.URLField(blank=True, default="", max_length=512)),
                ("drive_folder_path", models.CharField(blank=True, default="", max_length=512)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "asset",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="media_items",
                        to="assets.asset",
                    ),
                ),
                (
                    "asset_version",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="media",
                        to="assets.assetversion",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="core.organization",
                    ),
                ),
            ],
            options={
                "db_table": "asset_media",
                "indexes": [models.Index(fields=["organization", "asset"], name="asset_media_org_asset_idx")],
            },
        ),
        migrations.CreateModel(
            name="BuildFeedback",
            fields=[
                ("id", models.UUIDField(default=uuid4, editable=False, primary_key=True, serialize=False)),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("gameplay", "Oynanış"),
                            ("visual", "Görsel & 3D"),
                            ("ui", "Arayüz / UX"),
                            ("performance", "Performans"),
                            ("audio", "Ses"),
                            ("general", "Genel"),
                        ],
                        default="general",
                        max_length=20,
                    ),
                ),
                ("rating", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("note", models.TextField(max_length=2000)),
                ("resolved", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "author_member",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="core.membership",
                    ),
                ),
                (
                    "build",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="quick_feedbacks",
                        to="releases.build",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="core.organization",
                    ),
                ),
            ],
            options={
                "db_table": "build_feedbacks",
                "indexes": [
                    models.Index(fields=["organization", "build", "-created_at"], name="build_fb_org_build_idx")
                ],
            },
        ),
    ]
