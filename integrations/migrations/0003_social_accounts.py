import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("integrations", "0002_account_confirmation"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SocialAccount",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("provider", models.CharField(choices=[("google", "Google"), ("github", "GitHub"), ("discord", "Discord")], max_length=24)),
                ("provider_uid", models.CharField(max_length=255)),
                ("provider_email", models.EmailField(blank=True, default="", max_length=254)),
                ("extra_data_json", models.JSONField(blank=True, default=dict)),
                ("linked_at", models.DateTimeField(auto_now_add=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="social_accounts", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "db_table": "social_accounts",
                "constraints": [
                    models.UniqueConstraint(fields=("provider", "provider_uid"), name="social_accounts_provider_uid_uq"),
                    models.UniqueConstraint(fields=("user", "provider"), name="social_accounts_user_provider_uq"),
                ],
            },
        ),
    ]
