import logging
from types import SimpleNamespace
from uuid import UUID

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.http import Http404

from common.inbox import resolve_notice
from common.models import AuditEvent, Notification
from .models import MailAttempt

log = logging.getLogger(__name__)
EVENTS = {
    "qa.invite": {"tester"},
    "contracts.submit": {"client"},
    "contracts.decide": {"admin", "project_manager"},
    "time.approve": {"member"},
    "time.return": {"member"},
    "release.preparing": {"admin", "project_manager"},
}


def eligible(notice):
    member = notice.recipient_member
    if not member.active or not member.user.is_active or not member.user.email:
        return False
    if not notice.event_key.startswith("crm.followup:"):
        raw_key = notice.event_key.removeprefix("costing:")
        try:
            event_id = UUID(raw_key)
        except ValueError:
            return False
        action = AuditEvent.objects.filter(organization_id=notice.organization_id, pk=event_id).values_list("action", flat=True).first()
        if member.role not in EVENTS.get(action, set()):
            return False
    try:
        _, target = resolve_notice(SimpleNamespace(user=member.user), member, notice)
    except (PermissionDenied, Http404):
        return False
    return bool(target)


def deliver(pk):
    if not settings.NOTICE_EMAIL_ENABLED:
        return
    notice = Notification.objects.select_related("recipient_member__user").filter(pk=pk).first()
    if not notice or not eligible(notice):
        return
    attempt, created = MailAttempt.objects.get_or_create(notification=notice)
    if not created:
        return
    try:
        sent = send_mail("Piksel · Yeni bildiriminiz var",
                         "Piksel hesabınıza giriş yaparak Bildirimler ekranını açabilirsiniz.",
                         settings.DEFAULT_FROM_EMAIL, [notice.recipient_member.user.email])
        status = "sent" if sent == 1 else "failed"
    except Exception:
        status = "failed"
    MailAttempt.objects.filter(pk=attempt.pk).update(status=status)
    if status == "failed":
        log.warning("Bildirim e-postası teslim edilemedi.")


@receiver(post_save, sender=Notification, dispatch_uid="integration.notice_mail")
def schedule_delivery(sender, instance, created, raw, **kwargs):
    if created and not raw and settings.NOTICE_EMAIL_ENABLED:
        transaction.on_commit(lambda: deliver(instance.pk), robust=True)
