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
        ("discord", "Discord"),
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
