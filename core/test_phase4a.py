from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.models import Notification
from contracts.models import Deliverable, DeliverableSubmission
from contracts.reports import receivables
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project
from costing.demo import DEMO_WEEK
from costing.reports import cost_overview, project_costs
from qa.models import TestParticipant


class WorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", costing=True, playtest=True, stdout=StringIO())
        cls.org = Organization.objects.get(pk=demo_id("org"))

    def actor(self, role):
        member = Membership.objects.select_related("user").get(pk=demo_id("member/" + role))
        self.client.force_login(member.user)
        return member

    def test_role_sections_and_navigation(self):
        cases = {
            "admin": ("Açık alacaklar", "Test davetlerim"),
            "finance": ("Onay bekleyen çalışma kaydı", "Satış takipleri"),
            "project_manager": ("Yayın hazırlığı", "Açık alacaklar"),
            "member": ("Çalışma kayıtlarım", "Proje maliyetleri"),
            "sales": ("Satış hattı", "Haftalık kapasite"),
            "client": ("Paylaşılan teslimatlar", "Proje maliyetleri"),
            "tester": ("Test davetlerim", "Açık görevler"),
        }
        for role, (visible, hidden) in cases.items():
            with self.subTest(role=role):
                self.actor(role)
                response = self.client.get(reverse("dashboard"))
                self.assertTemplateUsed(response, "shell.html")
                self.assertContains(response, visible)
                self.assertNotContains(response, hidden)
                self.assertContains(response, reverse("inbox"))

    def test_switch_role_and_revoke_in_same_session(self):
        admin = self.actor("admin")
        other = Organization.objects.create(name="İkinci çalışma alanı", base_currency="EUR", timezone="UTC")
        membership = Membership.objects.create(organization=other, user=admin.user, role="tester")
        switch = reverse("switch_org", args=[other.pk])
        response = self.client.post(switch, follow=True)
        self.assertContains(response, "Test davetlerim")
        self.assertNotContains(response, "DEMO-COST")
        self.assertNotContains(response, "Maliyet yönetimi")
        self.assertNotContains(response, "Açık alacaklar")
        self.assertEqual(self.client.get(reverse("components")).status_code, 403)
        membership.active = False
        membership.save()
        self.assertEqual(self.client.post(switch).status_code, 403)
        response = self.client.get(reverse("dashboard"))
        self.assertNotContains(response, other.name)
        self.assertContains(response, "DEMO-COST")

    def test_customer_and_invitation_visibility(self):
        client = self.actor("client")
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Web paketi")
        self.assertContains(response, "https://studio.example.invalid/build/2")
        delivery = Deliverable.objects.get(title="Web paketi", organization=self.org)
        submission = DeliverableSubmission.objects.get(deliverable=delivery)
        build = submission.evidence_build
        build.client_visible = False
        build.save(update_fields=["client_visible"])
        self.assertNotContains(self.client.get(reverse("dashboard")), "https://studio.example.invalid/build/2")
        client.active = False
        client.save()
        self.assertNotContains(self.client.get(reverse("dashboard")), delivery.title)

        tester = self.actor("tester")
        result = self.client.get(reverse("dashboard"))
        rows = list(result.context["invitations"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].tester_member_id, tester.pk)
        self.assertEqual(rows[0].answer_count, 2)
        other = TestParticipant.objects.filter(organization=self.org).exclude(tester_member=tester).get()
        self.assertNotIn(other.pk, [row.pk for row in rows])
        self.assertNotContains(result, "Menü düğmesi küçük.")

    def test_report_values_and_bounded_queries(self):
        with self.assertRaises(PermissionDenied):
            cost_overview(self.actor("member").user, self.org.pk)
        member = self.actor("finance")
        with CaptureQueriesContext(connection) as first:
            response = self.client.get(reverse("dashboard"))
        full = project_costs(member.user, self.org.pk)
        self.assertEqual([(r["id"], r["actual"]) for r in response.context["costs"]],
                         [(r["id"], r["actual"]) for r in full])
        report = receivables(member.user, self.org.pk, demo_id("project"))
        self.assertEqual(report[0]["open_receivable"], list(response.context["balances"])[0]["balance"])
        for i in range(15):
            Project.objects.create(organization=self.org, manager_member_id=demo_id("member/admin"),
                                   code=f"Z{i:02d}", name="Ek proje", kind="owned_steam", state="idea")
        with CaptureQueriesContext(connection) as more:
            expanded = self.client.get(reverse("dashboard"))
        self.assertEqual(len(first), len(more))
        self.assertEqual(len(expanded.context["costs"]), 12)
        self.assertEqual(len(expanded.context["projects"]), 12)

    def test_dashboard_summary_precedes_preview_limits(self):
        admin = self.actor("admin")
        for i in range(14):
            Project.objects.create(organization=self.org, manager_member=admin,
                                   code=f"A{i:02d}", name=f"Yeni oyun {i}", kind="owned_steam", state="active")
        response = self.client.get(reverse("dashboard"))
        visible = Project.objects.filter(organization=self.org)
        self.assertEqual(response.context["active_count"], visible.filter(state="active").count())
        self.assertEqual(sum(row["count"] for row in response.context["distribution"]), visible.count())
        self.assertContains(response, 'class="project-line"', count=5)
        self.assertNotIn("DEMO-COST", [r["code"] for r in response.context["costs"]])
        self.assertEqual(response.context["actual_cost"], 300)

    def test_capacity_history_keeps_current_alerts_and_scope(self):
        self.actor("member")
        with patch("core.dashboard.timezone.localdate", return_value=DEMO_WEEK + timedelta(weeks=1)):
            response = self.client.get(reverse("dashboard"))
            self.assertEqual(response.context["capacity_week"], DEMO_WEEK)
            self.assertEqual(response.context["excess"], 0)
            self.assertEqual([r["planned_hours"] for r in response.context["bars"]], [35])
            self.assertContains(response, "Son kayıtlı hafta gösteriliyor")
            self.assertNotContains(response, "Gerçekleşen maliyet")
            current = self.client.get(reverse("dashboard"), {"capacity": "current"})
            self.assertEqual(current.context["bars"], [])
            self.assertContains(current, "Bu hafta için kapasite veya atama kaydı yok.")

    def test_navigation_groups_match_allowed_links_and_active_project(self):
        for role in ("admin", "finance", "project_manager", "member", "sales", "client", "tester"):
            with self.subTest(role=role):
                self.actor(role)
                response = self.client.get(reverse("dashboard"))
                groups = response.context["nav_groups"]
                self.assertCountEqual([item for group in groups for item in group["items"]],
                                      response.context["nav_links"][1:-1])
                if role not in ("admin", "finance"):
                    self.assertNotContains(response, reverse("audit"))
        self.actor("admin")
        detail = self.client.get(reverse("project", args=[demo_id("project")]))
        self.assertContains(detail, '<details open class="current">', count=1)
        self.assertContains(detail, reverse("project_team", args=[demo_id("project")]))
        self.assertContains(detail, reverse("cost_report", args=[demo_id("project")]))

    def test_inbox_scope_sort_pagination_and_empty(self):
        member = self.actor("member")
        Notification.objects.create(organization=self.org, recipient_member=member, event_key="plain",
                                    message="<b>Düz metin</b>", target_path="/panel/")
        for i in range(14):
            Notification.objects.create(organization=self.org, recipient_member=member,
                                        event_key=f"list-{i}", message=f"Liste {i}", target_path="/panel/")
        Notification.objects.create(organization=self.org, recipient_member_id=demo_id("member/admin"),
                                    event_key="other", message="Yöneticiye özel", target_path="/panel/")
        url = reverse("inbox")
        result = self.client.get(url, {"q":"Liste", "sort":"oldest", "page":2})
        self.assertEqual(len(result.context["page"]), 2)
        self.assertNotContains(result, "Yöneticiye özel")
        self.assertContains(result, "Liste 13")
        self.assertContains(self.client.get(url, {"q":"eşleşme yok"}), "Bu seçimle eşleşen bildirim yok.")
        self.assertContains(self.client.get(url, {"q":"Düz metin"}), "&lt;b&gt;Düz metin&lt;/b&gt;")

    def test_csrf_login_logout_and_component_feedback(self):
        http = Client(enforce_csrf_checks=True)
        self.assertEqual(http.get(reverse("dashboard")).status_code, 302)
        self.assertEqual(http.post(reverse("home"), {}).status_code, 403)
        self.actor("admin")
        http.force_login(Membership.objects.get(pk=demo_id("member/admin")).user)
        page = http.get(reverse("components") + "?sekme=form")
        self.assertContains(page, "Başlık")
        self.assertEqual(http.post(reverse("logout")).status_code, 403)
        self.assertEqual(http.post(reverse("switch_org", args=[self.org.pk])).status_code, 403)
        token = http.cookies["csrftoken"].value
        invalid = http.post(reverse("components"), {"csrfmiddlewaretoken": token})
        self.assertContains(invalid, "İşaretli alanları kontrol edin")
        self.assertContains(invalid, 'aria-invalid="true"')
        valid = http.post(reverse("components"), {"csrfmiddlewaretoken": token, "title":"Deneme",
                                                 "layout":"compact", "format":"pdf"})
        self.assertContains(valid, "Örnek form doğrulandı")
        self.assertEqual(http.post(reverse("logout"), {"csrfmiddlewaretoken": token}).status_code, 302)
        self.assertEqual(http.get(reverse("dashboard")).status_code, 302)
