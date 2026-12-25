from uuid import uuid4

import django.db.models.deletion
from django.db import migrations, models


def remove_discord_social_accounts(apps, schema_editor):
    SocialAccount = apps.get_model("integrations", "SocialAccount")
    SocialAccount.objects.filter(provider="discord").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0010_rename_secondary_demo_studio"),
        ("integrations", "0004_studio_assets_drive_feedback"),
    ]

    operations = [
        migrations.RunPython(remove_discord_social_accounts, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="socialaccount",
            name="provider",
            field=models.CharField(
                choices=[("google", "Google"), ("github", "GitHub")],
                max_length=24,
            ),
        ),
        migrations.CreateModel(
            name="ProjectCover",
            fields=[
                ("id", models.UUIDField(default=uuid4, editable=False, primary_key=True, serialize=False)),
                ("image_bytes", models.BinaryField()),
                ("image_mime", models.CharField(max_length=32)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="core.organization",
                    ),
                ),
                (
                    "project",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="cover",
                        to="core.project",
                    ),
                ),
            ],
            options={
                "db_table": "project_covers",
            },
        ),
    ]
