from datetime import timedelta
from io import StringIO
from secrets import token_urlsafe
from unittest.mock import patch
from uuid import uuid4

from django.core import mail
from django.core.management import call_command, CommandError
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from common.models import AuditEvent
from core.models import Membership, Organization, User
from core.services import StudioDirectory
from .models import AccountConfirmation, GoogleIdentity


class BootstrapTests(TestCase):
    def test_bootstrap_is_atomic_and_one_time(self):
        password = token_urlsafe(32)
        with patch("builtins.input", side_effect=["first@example.invalid", "İlk Yönetici","Stüdyo","TRY","UTC"]), \
             patch("core.management.commands.bootstrap_platform.getpass", return_value=password):
            call_command("bootstrap_platform", stdout=StringIO())
        admin = User.objects.get(is_superuser=True)
        self.assertTrue(admin.check_password(password))
        self.assertTrue(Membership.objects.filter(user=admin, active=True, role="admin").exists())
        self.assertTrue(AuditEvent.objects.filter(action="platform.bootstrap").exists())
        with self.assertRaises(CommandError):
            call_command("bootstrap_platform", stdout=StringIO())
        self.assertEqual(User.objects.count(), 1)

    def test_bootstrap_wrong_existing_studio_leaves_no_account(self):
        with patch("builtins.input", side_effect=["first@example.invalid", "İlk Yönetici"]), \
             patch("core.management.commands.bootstrap_platform.getpass", return_value=token_urlsafe(32)), \
             self.assertRaises(CommandError):
            call_command("bootstrap_platform", organization=str(uuid4()))
        self.assertFalse(User.objects.exists())


@override_settings(ACCOUNT_EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   ACCOUNT_PUBLIC_ORIGIN="http://localhost:8000")
class AccountDecisions(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Stüdyo", timezone="UTC", base_currency="TRY")
        self.admin = User.objects.create_user("admin@example.invalid","Yönetici")
        Membership.objects.create(organization=self.org, user=self.admin, role="admin")
        self.directory = StudioDirectory(self.admin, self.org.pk)
        self.password = token_urlsafe(32)
        self.client.force_login(self.admin)

    def invite(self):
        with self.captureOnCommitCallbacks(execute=True):
            pk = self.directory.enroll("first", email="new@example.invalid", full_name="Yeni üye", role="member")
        return Membership.objects.get(pk=pk)

    def token(self):
        return mail.outbox[-1].body.split("#")[-1].strip()

    def activate(self, token):
        return self.client.post(reverse("activate_account"), {"token":token, "new_password1":self.password,
                                                             "new_password2":self.password})

    def edit(self, **changes):
        data = {"name":"Hesap sahibi","email":"confirmed@example.invalid","password":self.password,
                "request_id":uuid4(),"workspace_id":self.org.pk, **changes}
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("edit_profile"), data)

    def test_invitation_expiry_rotation_and_single_use(self):
        member = self.invite()
        original = self.token()
        pending = AccountConfirmation.objects.get()
        self.assertFalse(member.user.has_usable_password())
        self.assertFalse(member.user.is_active)
        self.assertNotEqual(pending.digest, original)
        self.assertEqual(self.client.get(reverse("activate_account")).status_code,200)
        self.assertEqual(self.activate(original).status_code,403)
        self.client.logout()
        AccountConfirmation.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.activate(original).status_code,403)
        self.client.force_login(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(reverse("reinvite",args=[member.pk]),
                {"workspace_id":self.org.pk,"request_id":uuid4()}).status_code,302)
        current = self.token()
        self.assertNotEqual(original,current)
        self.client.logout()
        self.assertEqual(self.activate(original).status_code,403)
        self.assertContains(self.activate(current),"Parolanız kaydedildi")
        self.assertEqual(self.activate(current).status_code,403)
        self.assertTrue(self.client.login(username=member.user.email,password=self.password))
        self.assertFalse(AccountConfirmation.objects.exists())
        self.assertEqual(AuditEvent.objects.filter(action="account.activate").count(),1)

    def test_inactive_invitation_and_rollback(self):
        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                self.directory.enroll("discard",email="rollback@example.invalid",full_name="Örnek",role="member")
                transaction.set_rollback(True)
        self.assertFalse(mail.outbox)
        member = self.invite()
        self.client.logout()
        Membership.objects.filter(pk=member.pk).update(active=False)
        self.assertEqual(self.activate(self.token()).status_code,403)
        self.assertFalse(User.objects.get(pk=member.user_id).has_usable_password())

    def test_owner_confirms_email_and_google_link_is_revoked(self):
        member = self.invite()
        self.client.logout()
        self.activate(self.token())
        user = member.user
        GoogleIdentity.objects.create(user=user,subject="subject-local")
        self.client.force_login(user)
        self.assertEqual(self.edit(password="incorrect").status_code,200)
        self.assertEqual(len(mail.outbox),1)
        self.assertEqual(self.edit().status_code,302)
        token = self.token()
        user.refresh_from_db()
        self.assertEqual((user.full_name,user.email),("Hesap sahibi","new@example.invalid"))
        self.assertTrue(GoogleIdentity.objects.filter(user=user).exists())
        url = reverse("confirm_address")
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(url,{"token":token}).status_code,403)
        self.client.force_login(user)
        self.assertEqual(self.client.post(url,{"token":token}).status_code,302)
        self.assertEqual(self.client.post(url,{"token":token}).status_code,403)
        user.refresh_from_db()
        self.assertEqual(user.email,"confirmed@example.invalid")
        self.assertFalse(GoogleIdentity.objects.filter(user=user).exists())

    def test_second_studio_cannot_reset_or_modify_global_account(self):
        member = self.invite()
        other = Organization.objects.create(name="İkinci", timezone="UTC", base_currency="EUR")
        manager = User.objects.create_user("other@example.invalid","Yönetici")
        Membership.objects.create(organization=other,user=manager,role="admin")
        with self.captureOnCommitCallbacks(execute=True):
            pk = StudioDirectory(manager,other.pk).enroll("join",email=member.user.email,full_name="Başka ad",role="sales")
        self.assertEqual(len(mail.outbox),1)
        self.client.force_login(manager)
        for target in (pk, member.pk):
            self.assertEqual(self.client.post(reverse("reinvite",args=[target]),
                {"workspace_id":other.pk,"request_id":uuid4()}).status_code,404)
        self.client.post(reverse("member_edit",args=[pk]), {"workspace_id":other.pk,"request_id":uuid4(),
            "role":"member","active":"on","email":"wrong@example.invalid","full_name":"Başka ad"})
        member.user.refresh_from_db()
        self.assertEqual((member.user.full_name,member.user.email),("Yeni üye","new@example.invalid"))
