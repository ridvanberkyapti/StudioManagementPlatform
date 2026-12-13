import json
from datetime import date, datetime, timezone
from io import BytesIO, StringIO
from unittest.mock import patch

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import Workbook, load_workbook

from common.models import AuditEvent, Notification
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Party, Project
from crm.services import PublisherCRM
from .email_delivery import deliver
from .exchange import xlsx_export
from .models import MailAttempt


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", NOTICE_EMAIL_ENABLED=False)
class IntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"] == "test_studio_management"
        with cls.captureOnCommitCallbacks(execute=True):
            call_command("seed_demo", costing=True, playtest=True, stdout=StringIO())
        cls.org = Organization.objects.get(pk=demo_id("org"))
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.sales = Membership.objects.select_related("user").get(pk=demo_id("member/sales"))
        cls.other = Organization.objects.create(name="Diğer", timezone="UTC", base_currency="EUR")

    def upload(self, data, name="firmalar.json"):
        return self.client.post(reverse("import_parties"), {
            "workspace_id": self.org.pk, "file": SimpleUploadedFile(name, data)})

    def confirm(self, key):
        return self.client.post(reverse("import_parties"), {"workspace_id": self.org.pk, "step":"confirm", "key":key})

    def test_json_confirm_scope_and_revalidation(self):
        self.client.force_login(self.sales.user)
        rows = [{"name":"Atlas", "kind":"studio"}]
        payload = json.dumps(rows).encode()
        preview = self.upload(payload)
        self.assertContains(preview, "Atlas")
        self.assertFalse(Party.objects.filter(name="Atlas").exists())
        key = preview.context["key"]
        self.assertRedirects(self.confirm(key), reverse("parties"))
        self.assertEqual(self.confirm(key).status_code, 403)
        row = Party.objects.get(name="Atlas", organization=self.org)
        self.assertTrue(AuditEvent.objects.filter(entity_id=row.pk, actor_member=self.sales, action="crm.party").exists())
        self.assertContains(self.upload(payload), "zaten var")
        Membership.objects.create(user=self.sales.user, organization=self.other, role="sales")
        self.assertEqual(self.client.post(reverse("import_parties"), {"workspace_id":self.other.pk, "step":"confirm",
            "key":key}).status_code, 403)
        self.client.force_login(Membership.objects.get(pk=demo_id("member/member")).user)
        self.assertEqual(self.client.get(reverse("import_parties")).status_code, 403)

    def test_excel_preview_atomic_rollback_and_formula(self):
        self.client.force_login(self.sales.user)
        book = Workbook()
        sheet = book.active
        sheet.append(["name","kind"])
        sheet.append(["Test firma A","supplier"])
        sheet.append(["Test firma B","other"])
        def upload_book():
            stream = BytesIO()
            book.save(stream)
            return self.upload(stream.getvalue(), "firmalar.xlsx")
        key = upload_book().context["key"]
        original = PublisherCRM.create_party
        def limited(service, request_id, **data):
            if data["name"] == "Test firma B":
                raise IntegrityError
            return original(service, request_id, **data)
        with patch.object(PublisherCRM, "create_party", limited):
            self.assertContains(self.confirm(key), "firma kaydedilmedi")
        self.assertFalse(Party.objects.filter(name="Test firma A").exists())
        key = upload_book().context["key"]
        Party.objects.create(organization=self.org, name="Test firma B", kind="other")
        self.assertContains(self.confirm(key), "zaten var")
        self.assertFalse(Party.objects.filter(name="Test firma A").exists())
        sheet["A3"] = "Test firma C"
        self.assertRedirects(self.confirm(upload_book().context["key"]), reverse("parties"))
        sheet["A2"] = "=1+1"
        self.assertContains(upload_book(), "Dosya okunamadı")

    def test_import_bounds_and_schema(self):
        self.client.force_login(self.sales.user)
        for data in ([{"name":"A","kind":"studio","organization_id":str(self.other.pk)}],
                     [{"name":"=1+1","kind":"other"}], [{"name":"A","kind":"other"}]*2,
                     [{"name":"A","kind":"other"}]*201):
            response = self.upload(json.dumps(data).encode())
            self.assertFalse(response.context.get("key"))
            self.assertFalse(Party.objects.filter(organization=self.other).exists())
        self.assertContains(self.upload(b"x" * (512*1024 + 1)), "512 KiB")
        self.assertEqual(self.upload(b"x" * (600*1024)).status_code, 413)

    def test_report_formats_and_formula_text(self):
        self.client.force_login(Membership.objects.get(pk=demo_id("member/admin")).user)
        params = {"project":self.project.pk}
        def export(fmt, org=None):
            return self.client.get(reverse("export_report",args=[org or self.org.pk,"costs",fmt]), params)
        data = export("json").json()
        self.assertTrue(data)
        book = load_workbook(BytesIO(export("xlsx").content), read_only=True)
        self.assertEqual(list(next(book.active.values)), list(data[0]))
        book.close()
        literal = load_workbook(BytesIO(xlsx_export([{"label":"=1+1"}],str)))
        self.assertEqual(literal.active["A2"].data_type, "s")
        self.client.force_login(self.sales.user)
        for fmt in ("xlsx","json"):
            self.assertEqual(export(fmt).status_code, 403)
            self.assertEqual(export(fmt, self.other.pk).status_code, 403)

    @override_settings(NOTICE_EMAIL_ENABLED=True)
    def test_invite_evidence_decision_recipient_and_dedup(self):
        for action,role in [("qa.invite","tester"),("contracts.submit","client"),("contracts.decide","project_manager")]:
            ids = AuditEvent.objects.filter(action=action).values_list("pk",flat=True)
            notice = Notification.objects.filter(event_key__in=[str(pk) for pk in ids], recipient_member__role=role).first()
            self.assertIsNotNone(notice)
            before = len(mail.outbox)
            deliver(notice.pk)
            deliver(notice.pk)
            self.assertEqual(len(mail.outbox), before+1)
            self.assertEqual(mail.outbox[-1].to, [notice.recipient_member.user.email])
            self.assertEqual(mail.outbox[-1].body, "Piksel hesabınıza giriş yaparak Bildirimler ekranını açabilirsiniz.")

    @override_settings(NOTICE_EMAIL_ENABLED=True)
    def test_scheduler_local_day_commit_repeat_and_revocation(self):
        Organization.objects.filter(pk=self.org.pk).update(timezone="Europe/Istanbul")
        when = date(2031,1,2)
        api = PublisherCRM(self.sales.user, self.org.pk)
        opp = api.create("scheduled",title="Özel başlık",type="codev_sale",party_id=self.project.client_party_id,
                         owner_member_id=self.sales.pk,next_followup_on=when)
        with self.assertRaises(CommandError):
            call_command("notify_followups", expected_database="studio_management")
        with patch("django.utils.timezone.now", return_value=datetime(2031,1,1,22,tzinfo=timezone.utc)):
            for _ in range(2):
                with self.captureOnCommitCallbacks(execute=True):
                    call_command("notify_followups", expected_database="test_studio_management")
        notice = Notification.objects.get(event_key__startswith=f"crm.followup:{opp}:")
        self.assertEqual(MailAttempt.objects.get(notification=notice).status, "sent")
        self.assertEqual(sum(msg.to==[self.sales.user.email] for msg in mail.outbox), 1)
        api.edit(opp,"removed",owner_member_id=None)
        with self.captureOnCommitCallbacks(execute=True):
            rejected = Notification.objects.create(organization=self.org, recipient_member=self.sales,
                event_key=f"crm.followup:{opp}:2031-01-03", target_path="/panel/", message="Takip")
        self.assertFalse(MailAttempt.objects.filter(notification=rejected).exists())

    @override_settings(NOTICE_EMAIL_ENABLED=True)
    def test_inactive_recipient_is_skipped(self):
        ids = AuditEvent.objects.filter(action="qa.invite").values_list("pk",flat=True)
        notice = Notification.objects.filter(event_key__in=[str(pk) for pk in ids], recipient_member__role="tester").first()
        member = notice.recipient_member
        member.active = False
        member.save(update_fields=["active"])
        deliver(notice.pk)
        self.assertFalse(MailAttempt.objects.filter(notification=notice).exists())
        self.assertFalse(mail.outbox)

    @override_settings(NOTICE_EMAIL_ENABLED=True)
    def test_mail_failure_and_business_rollback(self):
        invitations = AuditEvent.objects.filter(organization=self.org, action="qa.invite").values_list("pk", flat=True)
        source = Notification.objects.filter(event_key__in=[str(pk) for pk in invitations],
                                             recipient_member__role="tester").first()
        with patch("integrations.email_delivery.send_mail", side_effect=OSError), self.assertLogs("integrations.email_delivery"):
            deliver(source.pk)
        self.assertEqual(MailAttempt.objects.get(notification=source).status, "failed")
        self.assertTrue(Notification.objects.filter(pk=source.pk).exists())
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with self.assertRaises(ValueError), transaction.atomic():
                Notification.objects.create(organization=self.org, recipient_member=self.sales,
                    event_key="rolled-back", message="Takip", target_path="/panel/")
                raise ValueError
        self.assertFalse(callbacks)
        self.assertFalse(Notification.objects.filter(event_key="rolled-back").exists())
