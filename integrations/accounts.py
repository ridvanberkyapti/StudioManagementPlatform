"""Single-use account confirmations. Callers never receive the email token."""
from datetime import timedelta
from hashlib import sha256
import logging
from secrets import compare_digest, token_urlsafe
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.forms import SetPasswordForm
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import get_connection, send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac

from common.models import AuditEvent
from core.models import Membership, User
from .models import AccountConfirmation, GoogleIdentity, SocialAccount


def stamp(user):
    return salted_hmac("account-confirmation", user.email + ":" + user.password, algorithm="sha256").hexdigest()


def issue(user, member, purpose, destination):
    origin = settings.ACCOUNT_PUBLIC_ORIGIN
    parsed = urlsplit(origin)
    if (not parsed.hostname or parsed.path not in ("", "/") or parsed.query or parsed.fragment or
        parsed.username or parsed.password or not (parsed.scheme == "https" or
        parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1"))):
        raise ValidationError("Hesap doğrulama adresi yapılandırılmalıdır.")
    token = token_urlsafe(32)
    AccountConfirmation.objects.update_or_create(user=user, defaults={
        "member": member, "purpose": purpose, "destination": destination,
        "identity_stamp": stamp(user), "digest": sha256(token.encode()).hexdigest(),
        "expires_at": timezone.now() + timedelta(seconds=settings.ACCOUNT_CONFIRM_SECONDS)})
    route = "activate_account" if purpose == "activate" else "confirm_address"
    url = origin.rstrip("/") + reverse(route) + "#" + token
    subject = "Piksel · Hesabınızı etkinleştirin" if purpose == "activate" else "Piksel · Yeni adresinizi doğrulayın"

    def deliver():
        try:
            backend = get_connection(settings.ACCOUNT_EMAIL_BACKEND)
            send_mail(subject, "İşleme devam etmek için kişisel bağlantınızı açın.\n" + url,
                      settings.DEFAULT_FROM_EMAIL, [destination], connection=backend)
        except Exception as exc:
            logging.getLogger(__name__).warning("Hesap doğrulama iletisi teslim edilemedi (%s).", type(exc).__name__)
    transaction.on_commit(deliver)


def resend(actor, org, member_id, key):
    from common.commands import OrganizationCommands

    def operation(admin):
        member = Membership.objects.get(pk=member_id, organization_id=org, active=True)
        user = User.objects.select_for_update().get(pk=member.user_id, is_active=False)
        if user.has_usable_password() or not AccountConfirmation.objects.filter(
                user=user, member=member, purpose="activate").exists():
            raise ValidationError("Bu üyelik için bekleyen davet yok.")
        issue(user, member, "activate", user.email)
        return member, None, {"invitation": True}
    return OrganizationCommands(actor, org).command(("admin",), "account.reinvite", key, str(member_id), operation)


def request_profile(user, member, name, email, password, key):
    from common.commands import OrganizationCommands

    account = None
    def authorize(actor):
        nonlocal account
        account = User.objects.select_for_update().get(pk=actor.user_id, is_active=True)
        if not account.check_password(password):
            raise ValidationError("Mevcut parolanızı kontrol edin.")

    def operation(actor):
        changed = account.full_name != name
        if changed:
            account.full_name = name
            account.save(update_fields=["full_name", "updated_at"])
        if account.email.casefold() != email.casefold():
            if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
                raise ValidationError("Bu adres kullanılamıyor.")
            issue(account, actor, "email", email)
        else:
            AccountConfirmation.objects.filter(user=account, purpose="email").delete()
        return account, None, {"name_changed": changed, "email_requested": account.email.casefold()!=email.casefold()}
    # The idempotency payload contains no password, mail token or plaintext profile data in storage.
    from core.choices import Role
    return OrganizationCommands(user, member.organization_id).command(Role.values, "account.profile", key,
        [name, email], operation, authorize)


@transaction.atomic
def consume(token, purpose, actor, data):
    if not token or len(token) > 128 or not token.isascii():
        raise PermissionDenied
    lookup = {"purpose": purpose, "digest": sha256(token.encode()).hexdigest()}
    uid = AccountConfirmation.objects.filter(**lookup).values_list("user_id", flat=True).first()
    if uid is None or (actor.is_authenticated and actor.pk != uid) or (purpose == "email" and not actor.is_authenticated):
        raise PermissionDenied
    user = User.objects.select_for_update().get(pk=uid)
    confirmation = AccountConfirmation.objects.select_for_update().filter(user=user, **lookup).first()
    if (not confirmation or confirmation.expires_at <= timezone.now() or user.is_active != (purpose == "email")
            or not compare_digest(confirmation.identity_stamp, stamp(user))):
        raise PermissionDenied
    member = Membership.objects.select_for_update().get(pk=confirmation.member_id)
    if member.user_id != uid or not member.active:
        raise PermissionDenied
    if purpose == "activate":
        if user.has_usable_password() or confirmation.destination != user.email:
            raise PermissionDenied
        form = SetPasswordForm(user, data)
        if not form.is_valid():
            raise ValidationError([error for errors in form.errors.values() for error in errors])
        user.is_active = True
        form.save()
    else:
        if User.objects.filter(email__iexact=confirmation.destination).exclude(pk=uid).exists():
            raise ValidationError("Bu adres kullanılamıyor.")
        user.email = confirmation.destination
        user.save(update_fields=["email", "updated_at"])
        GoogleIdentity.objects.filter(user=user).delete()
        SocialAccount.objects.filter(user=user).delete()
    AuditEvent.objects.create(organization_id=member.organization_id, actor_member=member, action="account."+purpose,
        entity_type="users", entity_id=uid, request_id=str(confirmation.pk))
    confirmation.delete()
