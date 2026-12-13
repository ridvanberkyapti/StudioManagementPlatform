from django.conf import settings
from django.db import models


class GoogleIdentity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    subject = models.CharField(max_length=255, unique=True)
    linked_at = models.DateTimeField(auto_now_add=True)


class MailAttempt(models.Model):
    notification = models.OneToOneField("common.Notification", on_delete=models.CASCADE)
    status = models.CharField(max_length=16, default="claimed")
    created_at = models.DateTimeField(auto_now_add=True)
