from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project


class StudioUITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", costing=True, stdout=StringIO())
        cls.org = demo_id("org")

    def login_role(self, role):
        self.client.force_login(Membership.objects.get(pk=demo_id("member/" + role)).user)

    def test_anonymous_and_bad_login(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)
        self.assertContains(self.client.post("/", {"username":"test@example.invalid","password":"test"}), "Giriş yapılamadı")

    def test_member_dashboard_hides_finance(self):
        self.login_role("member")
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Haftalık kapasite")
        self.assertNotContains(response, "Proje maliyetleri")

    def test_inactive_manager_warning_on_active_project(self):
        self.login_role("admin")
        manager = Membership.objects.get(pk=demo_id("member/project_manager"))
        project = Project.objects.get(pk=demo_id("project"))
        Project.objects.filter(pk=project.pk).update(state="active")
        self.assertFalse(self.client.get(reverse("dashboard")).context["unmanaged_projects"])
        Membership.objects.filter(pk=manager.pk).update(active=False)
        self.assertContains(self.client.get(reverse("dashboard")), "aktif projenin etkin bir yöneticisi yok")
        self.assertEqual(Project.objects.get(pk=project.pk).manager_member_id,manager.pk)

    def test_finance_and_switch_scope(self):
        self.login_role("finance")
        self.assertContains(self.client.get(reverse("dashboard")), "Proje maliyetleri")
        other = Organization.objects.create(name="B", base_currency="TRY", timezone="UTC")
        self.assertEqual(self.client.post(reverse("switch_org", args=[other.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("switch_org", args=[self.org])).status_code, 302)

    def test_client_no_internal_sections(self):
        self.login_role("client")
        r = self.client.get(reverse("dashboard"))
        for label in ("Proje maliyetleri", "Haftalık kapasite", "DEMO-COST", "Açık görevler"):
            self.assertNotContains(r, label)
