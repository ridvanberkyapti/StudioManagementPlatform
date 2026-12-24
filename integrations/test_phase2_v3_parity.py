import json
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO
from secrets import token_urlsafe
from time import time
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from defusedxml.ElementTree import fromstring as safe_xml_fromstring
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from joserfc import jwt
from joserfc.jwk import RSAKey
from openpyxl import Workbook, load_workbook

from assets.models import Asset
from common.exports import safe_spreadsheet_text
from common.models import AuditEvent, File, Notification
from contracts.models import BillingItem, Payment, PaymentAllocation
from contracts.services import CommercialError, CommercialProject, CustomerPayments
from core.management.commands.seed_demo import demo_id
from core.models import Contact, Membership, Organization, Party, Project, ProjectPlatform, User
from integrations.accounts import consume, issue
from integrations.email_delivery import deliver, eligible
from integrations.exchange import xlsx_export
from integrations.google import ISSUER, google_client
from integrations.models import AccountConfirmation, GoogleIdentity, SocialAccount
from integrations.social import oauth_client
from releases.models import Build, Release, ReleaseCheck
from releases.services import ReleaseProject, WorkflowError


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    ACCOUNT_EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    NOTICE_EMAIL_ENABLED=False,
)
class Phase2ParityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"] == "test_studio_management"
        with cls.captureOnCommitCallbacks(execute=True):
            call_command("seed_demo", costing=True, playtest=True, stdout=StringIO())
        cls.org = Organization.objects.get(pk=demo_id("org"))
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.admin = Membership.objects.select_related("user").get(pk=demo_id("member/admin"))
        cls.finance = Membership.objects.select_related("user").get(pk=demo_id("member/finance"))
        cls.pm = Membership.objects.select_related("user").get(pk=demo_id("member/project_manager"))
        cls.sales = Membership.objects.select_related("user").get(pk=demo_id("member/sales"))
        cls.member = Membership.objects.select_related("user").get(pk=demo_id("member/member"))
        cls.other_org = Organization.objects.create(name="Başka Stüdyo", timezone="UTC", base_currency="TRY")

    def login_member(self, member):
        self.client.force_login(member.user)
        session = self.client.session
        session["studio_org"] = str(member.organization_id)
        session.save()

    def test_financial_summary_view_and_sp_allocate_payment(self):
        with connection.cursor() as cur:
            cur.execute(
                """
                SELECT approved_labor_base, approved_expense_base, actual_cost_base,
                       recorded_gross_base, collected_base, open_receivable_base
                FROM vw_project_financial_summary
                WHERE project_id = %s AND organization_id = %s
                """,
                [self.project.pk, self.org.pk],
            )
            row = cur.fetchone()
        self.assertIsNotNone(row)
        labor, expense, actual, gross, collected, open_recv = row
        self.assertEqual(actual, labor + expense)
        self.assertEqual(open_recv, gross - collected)

        bill = BillingItem.objects.filter(
            organization=self.org, project=self.project, status="recorded"
        ).first()
        self.assertIsNotNone(bill)
        cust_api = CustomerPayments(self.finance.user, self.org.pk, self.project.client_party_id)
        pay_res = cust_api.post_payment(
            str(uuid4()),
            paid_on=date(2026, 12, 18),
            currency=bill.currency,
            amount_original=Decimal("100.00"),
            fx_rate=bill.fx_rate,
            fx_date=date(2026, 12, 18),
            fx_source="TCMB",
            external_ref="PHASE2-PAY",
        )
        pay_id = pay_res["id"]

        # Positive allocation via service (executes CALL sp_allocate_payment)
        comm_api = CommercialProject(self.finance.user, self.org.pk, self.project.pk)
        alloc_res = comm_api.allocate(str(uuid4()), pay_id, bill.pk, Decimal("10.00"))
        self.assertTrue(PaymentAllocation.objects.filter(pk=alloc_res["id"], status="active").exists())

        # Negative direct SQL CALL tests
        for bad_amount in (Decimal("0.00"), Decimal("-5.00"), Decimal("999.00")):
            with self.assertRaises(DatabaseError) as ctx, transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute(
                        "CALL sp_allocate_payment(%s, %s, %s, %s)",
                        [self.org.pk, pay_id, bill.pk, bad_amount],
                    )
            self.assertEqual(ctx.exception.__cause__.sqlstate, "23514")

        # Wrong organization rejected
        with self.assertRaises(DatabaseError) as ctx, transaction.atomic():
            with connection.cursor() as cur:
                cur.execute(
                    "CALL sp_allocate_payment(%s, %s, %s, %s)",
                    [self.other_org.pk, pay_id, bill.pk, Decimal("1.00")],
                )
        self.assertEqual(ctx.exception.__cause__.sqlstate, "23514")

        # Service translates DB 23514 to CommercialError
        with self.assertRaises(CommercialError):
            comm_api.allocate(str(uuid4()), pay_id, bill.pk, Decimal("500.00"))

    def test_release_readiness_view_and_sp_mark_release_ready(self):
        rp = ReleaseProject(self.admin.user, self.org.pk, self.project.pk)
        platform = (
            ProjectPlatform.objects.filter(project=self.project)
            .values_list("platform", flat=True)
            .first()
        )
        self.assertIsNotNone(platform)
        file_id = rp.register_file(str(uuid4()), "BuildP2", "build", "https://example.invalid/p2.zip")["id"]
        build_id = rp.new_build(str(uuid4()), platform, "v9.9.0", 990, file_id)["id"]
        rel_id = rp.new_release(str(uuid4()), platform, "Faz 2 Yayın", candidate_id=None)["id"]

        # Without candidate build -> blocked
        with connection.cursor() as cur:
            cur.execute(
                "SELECT is_gate_passed, blockers FROM vw_release_readiness_status WHERE release_id = %s",
                [rel_id],
            )
            passed, blockers = cur.fetchone()
        self.assertFalse(passed)
        self.assertTrue(blockers)

        with self.assertRaises(DatabaseError) as ctx, transaction.atomic():
            with connection.cursor() as cur:
                cur.execute("CALL sp_mark_release_ready(%s, %s)", [self.org.pk, rel_id])
        self.assertEqual(ctx.exception.__cause__.sqlstate, "23514")

        # Attach candidate and add required technical check -> still blocked
        rp.candidate(str(uuid4()), rel_id, build_id)
        chk_id = rp.add_check(str(uuid4()), rel_id, "Duman testi", "technical", required=True)["id"]
        with connection.cursor() as cur:
            cur.execute(
                "SELECT is_gate_passed, missing_count FROM vw_release_readiness_status WHERE release_id = %s",
                [rel_id],
            )
            passed, missing = cur.fetchone()
        self.assertFalse(passed)
        self.assertEqual(missing, 1)

        with self.assertRaises(WorkflowError):
            rp.release_state(str(uuid4()), rel_id, "ready")

        # Complete check -> passes gate -> sp_mark_release_ready transitions to ready
        rp.check_state(str(uuid4()), chk_id, "done", build_id=build_id, file_id=file_id)
        with connection.cursor() as cur:
            cur.execute(
                "SELECT is_gate_passed, blockers FROM vw_release_readiness_status WHERE release_id = %s",
                [rel_id],
            )
            passed, blockers = cur.fetchone()
        self.assertTrue(passed)
        self.assertEqual(blockers, [])

        rp.release_state(str(uuid4()), rel_id, "ready")
        self.assertEqual(Release.objects.get(pk=rel_id).state, "ready")

        # Second call on already-ready release rejected
        with self.assertRaises(DatabaseError) as ctx, transaction.atomic():
            with connection.cursor() as cur:
                cur.execute("CALL sp_mark_release_ready(%s, %s)", [self.org.pk, rel_id])
        self.assertEqual(ctx.exception.__cause__.sqlstate, "23514")

    def test_xml_export_and_formula_escaping(self):
        self.login_member(self.admin)
        url = reverse("export_report", args=[self.org.pk, "costs", "xml"])
        res = self.client.get(url, {"project": self.project.pk})
        self.assertEqual(res.status_code, 200)
        self.assertIn("application/xml", res["Content-Type"])
        root = safe_xml_fromstring(res.content)
        self.assertEqual(root.tag, "report")
        self.assertEqual(root.attrib["name"], "costs")
        self.assertGreaterEqual(len(root.findall("row")), 1)

        # Cost report screen links to XML export
        page = self.client.get(reverse("cost_report", args=[self.project.pk]))
        self.assertContains(page, "XML indir")

        # Unauthorized role blocked
        self.login_member(self.sales)
        self.assertEqual(self.client.get(url, {"project": self.project.pk}).status_code, 403)

        # Formula escaping in CSV helper and XLSX export
        for sample in ("=1+1", "+CMD|' /C calc'!A0", "-1+2", "@SUM(1,2)", "\t=1"):
            self.assertTrue(safe_spreadsheet_text(sample, sample).startswith("'"))
        wb = load_workbook(BytesIO(xlsx_export([{"label": "=1+1"}], str)))
        self.assertEqual(wb.active["A2"].data_type, "s")
        self.assertEqual(wb.active["A2"].value, "'=1+1")
        wb.close()

    def test_multi_entity_import_xml_csv_xxe_rollback_and_templates(self):
        self.login_member(self.admin)
        self.assertEqual(self.client.get(reverse("import_hub")).status_code, 200)
        for fmt in ("xlsx", "xml", "csv", "json"):
            tpl = self.client.get(reverse("import_template", args=["parties", fmt]))
            self.assertEqual(tpl.status_code, 200)

        # Parties via XML (preview + confirm + batch_hash audit + duplicate warning)
        xml_payload = (
            b'<?xml version="1.0" encoding="utf-8"?>'
            b"<import><party><name>XML Yayinci</name><kind>publisher</kind></party></import>"
        )
        preview = self.client.post(
            reverse("import_entity", args=["parties"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("p.xml", xml_payload)},
        )
        self.assertContains(preview, "XML Yayinci")
        key = preview.context["key"]
        res = self.client.post(
            reverse("import_entity", args=["parties"]),
            {"workspace_id": self.org.pk, "step": "confirm", "key": key},
        )
        self.assertRedirects(res, reverse("parties"))
        self.assertTrue(Party.objects.filter(organization=self.org, name="XML Yayinci").exists())
        self.assertTrue(AuditEvent.objects.filter(organization=self.org, action="import.parties").exists())

        # Re-upload same XML -> duplicate batch warning
        dup = self.client.post(
            reverse("import_entity", args=["parties"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("p.xml", xml_payload)},
        )
        self.assertTrue(dup.context.get("duplicate_batch"))

        # XXE payload blocked cleanly
        xxe_payload = (
            b'<?xml version="1.0"?>'
            b'<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
            b"<import><party><name>&xxe;</name><kind>publisher</kind></party></import>"
        )
        xxe = self.client.post(
            reverse("import_entity", args=["parties"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("xxe.xml", xxe_payload)},
        )
        self.assertContains(xxe, "Dosya okunamadı")

        # Extra field rejected
        bad_json = json.dumps([{"name": "Sneaky", "kind": "studio", "organization_id": str(self.other_org.pk)}]).encode()
        bad = self.client.post(
            reverse("import_entity", args=["parties"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("bad.json", bad_json)},
        )
        self.assertFalse(bad.context.get("key"))

        # Contacts via CSV
        csv_bytes = "party_name,name,email,phone\nXML Yayinci,Deniz Kaya,deniz@example.invalid,+905551112233\n".encode("utf-8")
        c_prev = self.client.post(
            reverse("import_entity", args=["contacts"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("c.csv", csv_bytes)},
        )
        self.client.post(
            reverse("import_entity", args=["contacts"]),
            {"workspace_id": self.org.pk, "step": "confirm", "key": c_prev.context["key"]},
        )
        self.assertTrue(Contact.objects.filter(organization=self.org, name="Deniz Kaya").exists())

        # Projects via JSON
        proj_json = json.dumps([{
            "code": "IMP-P2",
            "name": "Iceri Aktarilan Proje",
            "kind": "owned_steam",
            "manager_email": self.pm.user.email,
            "budget_base": "120000.00",
        }]).encode("utf-8")
        p_prev = self.client.post(
            reverse("import_entity", args=["projects"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("pr.json", proj_json)},
        )
        self.client.post(
            reverse("import_entity", args=["projects"]),
            {"workspace_id": self.org.pk, "step": "confirm", "key": p_prev.context["key"]},
        )
        self.assertTrue(Project.objects.filter(organization=self.org, code="IMP-P2").exists())

        # Assets via XLSX
        book = Workbook()
        sh = book.active
        sh.append(["name", "category", "description", "visibility"])
        sh.append(["Agac Paketi", "model", "Test varlik", "internal"])
        buf = BytesIO()
        book.save(buf)
        a_prev = self.client.post(
            reverse("import_entity", args=["assets"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("a.xlsx", buf.getvalue())},
        )
        self.client.post(
            reverse("import_entity", args=["assets"]),
            {"workspace_id": self.org.pk, "step": "confirm", "key": a_prev.context["key"]},
        )
        self.assertTrue(Asset.objects.filter(organization=self.org, name="Agac Paketi").exists())

        # Atomic rollback when second row fails mid-commit
        two_assets = json.dumps([
            {"name": "Rollback A", "category": "model"},
            {"name": "Rollback B", "category": "model"},
        ]).encode("utf-8")
        r_prev = self.client.post(
            reverse("import_entity", args=["assets"]),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("rb.json", two_assets)},
        )
        from assets.services import AssetLibrary
        orig_create = AssetLibrary.create_asset
        def boom(svc, req_id, **kw):
            if kw["name"] == "Rollback B":
                raise DatabaseError("simulated failure")
            return orig_create(svc, req_id, **kw)
        with patch.object(AssetLibrary, "create_asset", boom):
            rb_res = self.client.post(
                reverse("import_entity", args=["assets"]),
                {"workspace_id": self.org.pk, "step": "confirm", "key": r_prev.context["key"]},
            )
            self.assertContains(rb_res, "hiçbir kayıt eklenmedi")
        self.assertFalse(Asset.objects.filter(name="Rollback A").exists())

        # Legacy /firmalar/aktar/ accepts CSV and XML
        leg_csv = "name,kind\nLegacy CSV Co,supplier\n".encode("utf-8")
        leg = self.client.post(
            reverse("import_parties"),
            {"workspace_id": self.org.pk, "file": SimpleUploadedFile("leg.csv", leg_csv)},
        )
        self.assertTrue(leg.context.get("key"))

        # Role enforcement: sales cannot access projects/assets import; member cannot access hub
        self.login_member(self.sales)
        self.assertEqual(self.client.get(reverse("import_entity", args=["projects"])).status_code, 403)
        self.assertEqual(self.client.get(reverse("import_template", args=["assets", "json"])).status_code, 403)
        self.login_member(self.member)
        self.assertEqual(self.client.get(reverse("import_hub")).status_code, 403)

    @override_settings(
        GITHUB_CLIENT_ID="gh-id", GITHUB_CLIENT_SECRET="gh-secret",
        GITHUB_CALLBACK_URL="http://localhost/giris/github/donus/",
        DISCORD_CLIENT_ID="dc-id", DISCORD_CLIENT_SECRET="dc-secret",
        DISCORD_CALLBACK_URL="http://localhost/giris/discord/donus/",
    )
    def test_social_oauth_github_discord_and_unlink(self):
        pw = token_urlsafe(20)
        user = User.objects.create_user("gamer@example.invalid", "Gamer", pw)
        Membership.objects.create(user=user, organization=self.org, role="member", active=True)

        # Disabled buttons hidden when unset
        with override_settings(GITHUB_CLIENT_SECRET="", DISCORD_CLIENT_SECRET=""):
            home = self.client.get("/")
            self.assertNotContains(home, "GitHub ile giriş yap")
            self.assertNotContains(home, "Discord ile giriş yap")
            self.assertEqual(self.client.post(reverse("github_start")).status_code, 404)
            self.assertEqual(self.client.post(reverse("discord_start")).status_code, 404)

        def make_mock_client(provider, user_json, emails_json=None):
            client = oauth_client(provider)
            client.fetch_access_token = MagicMock(return_value={"access_token": "tok"})
            def fake_get(path, **kw):
                resp = MagicMock()
                resp.raise_for_status = MagicMock()
                resp.json = MagicMock(return_value=emails_json if path == "user/emails" else user_json)
                return resp
            client.get = MagicMock(side_effect=fake_get)
            return client

        # GitHub: unknown user rejected (403)
        gh_client = make_mock_client(
            "github",
            {"id": 12345, "login": "gamergh"},
            [{"email": "gamer@example.invalid", "verified": True, "primary": True}],
        )
        with patch("integrations.social.oauth_client", return_value=gh_client):
            st = parse_qs(urlsplit(self.client.post(reverse("github_start")).url).query)["state"][0]
            self.assertEqual(self.client.get(reverse("github_callback"), {"state": st, "code": "c"}).status_code, 403)

            # Link with authenticated password
            self.client.force_login(user)
            st = parse_qs(urlsplit(self.client.post(reverse("github_start"), {"mode": "link", "password": pw}).url).query)["state"][0]
            self.assertRedirects(self.client.get(reverse("github_callback"), {"state": st, "code": "c"}), reverse("settings"))
            self.assertTrue(SocialAccount.objects.filter(user=user, provider="github", provider_uid="12345").exists())

            # Login works
            self.client.logout()
            st = parse_qs(urlsplit(self.client.post(reverse("github_start")).url).query)["state"][0]
            self.assertRedirects(self.client.get(reverse("github_callback"), {"state": st, "code": "c"}), reverse("dashboard"))

        # Discord: unverified email rejected
        dc_bad = make_mock_client("discord", {"id": "999", "username": "g", "email": "gamer@example.invalid", "verified": False})
        with patch("integrations.social.oauth_client", return_value=dc_bad):
            self.client.force_login(user)
            st = parse_qs(urlsplit(self.client.post(reverse("discord_start"), {"mode": "link", "password": pw}).url).query)["state"][0]
            self.assertEqual(self.client.get(reverse("discord_callback"), {"state": st, "code": "c"}).status_code, 403)
            self.assertFalse(SocialAccount.objects.filter(user=user, provider="discord").exists())

        # Unlink refused if no usable password and last social account
        user.set_unusable_password()
        user.save(update_fields=["password"])
        self.client.force_login(user)
        self.client.post(reverse("social_unlink"), {"provider": "github"})
        self.assertTrue(SocialAccount.objects.filter(user=user, provider="github").exists())

        # Link Discord and then unlink GitHub succeeds (since Discord remains)
        dc_ok = make_mock_client("discord", {"id": "999", "username": "g", "email": "gamer@example.invalid", "verified": True})
        user.set_password(pw)
        user.save(update_fields=["password"])
        self.client.force_login(user)
        with patch("integrations.social.oauth_client", return_value=dc_ok):
            st = parse_qs(urlsplit(self.client.post(reverse("discord_start"), {"mode": "link", "password": pw}).url).query)["state"][0]
            self.assertRedirects(self.client.get(reverse("discord_callback"), {"state": st, "code": "c"}), reverse("settings"))
        user.set_unusable_password()
        user.save(update_fields=["password"])
        self.client.force_login(user)
        self.client.post(reverse("social_unlink"), {"provider": "github"})
        self.assertFalse(SocialAccount.objects.filter(user=user, provider="github").exists())
        self.assertTrue(SocialAccount.objects.filter(user=user, provider="discord").exists())

    @override_settings(
        GOOGLE_CLIENT_ID="g-id", GOOGLE_CLIENT_SECRET="g-secret",
        GOOGLE_CALLBACK_URL="http://localhost/giris/google/donus/",
    )
    def test_google_syncs_social_account_and_email_change_clears_all(self):
        pw = token_urlsafe(20)
        user = User.objects.create_user("sync@example.invalid", "Sync", pw)
        member = Membership.objects.create(user=user, organization=self.org, role="member", active=True)
        key = RSAKey.generate_key(2048)
        provider = google_client()
        provider.server_metadata.update(
            _loaded_at=time(), issuer=ISSUER,
            authorization_endpoint=ISSUER + "/test/authorize",
            id_token_signing_alg_values_supported=["RS256"],
            jwks={"keys": [key.as_dict(private=False)]},
        )
        with patch("integrations.google.google_client", return_value=provider):
            self.client.force_login(user)
            q = {k: v[0] for k, v in parse_qs(urlsplit(self.client.post(reverse("google_start"), {"mode": "link", "password": pw}).url).query).items()}
            tok = jwt.encode(
                {"alg": "RS256"},
                {"iss": ISSUER, "aud": "g-id", "sub": "g-sub-sync", "email": user.email,
                 "iat": int(time()), "exp": int(time()) + 300, "email_verified": True, "nonce": q["nonce"]},
                key,
            )
            with patch.object(provider, "fetch_access_token", return_value={"id_token": tok, "access_token": "a"}):
                self.assertRedirects(self.client.get(reverse("google_callback"), {"state": q["state"], "code": "c"}), reverse("settings"))
        self.assertTrue(GoogleIdentity.objects.filter(user=user, subject="g-sub-sync").exists())
        self.assertTrue(SocialAccount.objects.filter(user=user, provider="google", provider_uid="g-sub-sync").exists())
        SocialAccount.objects.create(user=user, provider="github", provider_uid="gh-sync", provider_email=user.email)

        with patch("integrations.accounts.token_urlsafe", return_value="fixed-email-token"):
            with self.captureOnCommitCallbacks(execute=True):
                issue(user, member, "email", "new-sync@example.invalid")
        consume("fixed-email-token", "email", user, {})
        self.assertFalse(GoogleIdentity.objects.filter(user=user).exists())
        self.assertFalse(SocialAccount.objects.filter(user=user).exists())

    @override_settings(NOTICE_EMAIL_ENABLED=True)
    def test_expanded_email_events(self):
        # time.approve uses "costing:<uuid>" event_key
        ev = AuditEvent.objects.filter(organization=self.org, action="time.approve").first()
        self.assertIsNotNone(ev)
        notice = Notification.objects.filter(event_key=f"costing:{ev.pk}", recipient_member__role="member").first()
        self.assertIsNotNone(notice)
        self.assertTrue(eligible(notice))
        before = len(mail.outbox)
        deliver(notice.pk)
        self.assertEqual(len(mail.outbox), before + 1)

        # release.preparing
        rel_ev = AuditEvent.objects.filter(organization=self.org, action="release.preparing").first()
        if rel_ev:
            rel_notice = Notification.objects.filter(
                event_key=str(rel_ev.pk), recipient_member__role__in=("admin", "project_manager")
            ).first()
            if rel_notice:
                self.assertTrue(eligible(rel_notice))

    @override_settings(
        GOOGLE_CLIENT_SECRET="", GITHUB_CLIENT_SECRET="", DISCORD_CLIENT_SECRET=""
    )
    def test_studio_theme_preset_and_settings_oauth_card(self):
        from django.core.exceptions import ValidationError
        from core.management_services import OrganizationSettings

        self.assertEqual(self.org.theme_preset, "piksel")
        svc = OrganizationSettings(self.admin.user, self.org.pk)
        with self.assertRaises(ValidationError):
            svc.save(
                str(uuid4()),
                name=self.org.name,
                base_currency=self.org.base_currency,
                timezone=self.org.timezone,
                theme_preset="invalid_theme",
            )
        svc.save(
            str(uuid4()),
            name=self.org.name,
            base_currency=self.org.base_currency,
            timezone=self.org.timezone,
            theme_preset="magenta",
        )
        self.org.refresh_from_db()
        self.assertEqual(self.org.theme_preset, "magenta")

        # Omitting theme_preset preserves current preset
        svc.save(
            str(uuid4()),
            name=self.org.name,
            base_currency=self.org.base_currency,
            timezone=self.org.timezone,
        )
        self.org.refresh_from_db()
        self.assertEqual(self.org.theme_preset, "magenta")

        self.login_member(self.admin)
        dash_accent = self.client.get(reverse("dashboard"))
        self.assertContains(dash_accent, 'data-accent="magenta"')
        self.assertNotContains(dash_accent, "Magna Mater · Editorial")
        self.assertNotContains(dash_accent, "GDA · Tech Hub")
        self.assertContains(dash_accent, "Açık tema")
        self.assertContains(dash_accent, "Koyu tema")
        self.assertContains(dash_accent, "Sistem tercihi")
        self.assertContains(self.client.get(reverse("studio")), "Stüdyo vurgu rengi")
        self.assertContains(self.client.get(reverse("studio")), "Magenta")

        # Switching to another studio uses its own white-label accent preset
        other_member = Membership.objects.create(
            user=self.admin.user, organization=self.other_org, role="admin", active=True
        )
        self.login_member(other_member)
        dash_other = self.client.get(reverse("dashboard"))
        self.assertContains(dash_other, 'data-accent="piksel"')
        self.assertContains(dash_other, "Açık tema")
        self.assertContains(dash_other, "Koyu tema")
        self.login_member(self.admin)

        # OAuth card is always visible on /ayarlar/ even without credentials
        settings_page = self.client.get(reverse("settings"))
        self.assertContains(settings_page, "Sosyal Hesap Bağlantıları (OAuth 2.0)")
        self.assertContains(settings_page, "Google")
        self.assertContains(settings_page, "GitHub")
        self.assertContains(settings_page, "Discord")
        self.assertContains(settings_page, "Yapılandırma bekleniyor")
        self.assertContains(settings_page, "/giris/github/donus/")
        # Login page still hides unconfigured buttons
        self.client.logout()
        self.assertNotContains(self.client.get("/"), "GitHub ile giriş yap")

    def test_healthz_endpoint_uses_zero_db_queries(self):
        with self.assertNumQueries(0):
            res = self.client.get(reverse("healthz"))
            head_res = self.client.head(reverse("healthz"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.content, b"ok")
        self.assertEqual(head_res.status_code, 200)
