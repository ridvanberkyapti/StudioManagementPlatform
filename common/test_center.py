import csv
from datetime import date
from io import StringIO
from uuid import uuid4

from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase
from django.urls import reverse

from common.models import AuditEvent, File, Notification
from contracts.models import DeliverableSubmission
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project, User
from crm.services import PublisherCRM
from qa.models import TestParticipant


class CommonScreens(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"]=="test_studio_management"
        with cls.captureOnCommitCallbacks(execute=True):
            call_command("seed_demo",costing=True,playtest=True,stdout=StringIO())
        cls.org = demo_id("org")
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.foreign = Organization.objects.create(name="İkinci stüdyo",timezone="UTC",base_currency="TRY")

    def login(self,role):
        user = User.objects.get(pk=demo_id("user/"+role))
        self.client.force_login(user)
        session = self.client.session
        session["studio_org"] = str(self.org)
        session.save()
        return Membership.objects.get(user=user,organization_id=self.org)

    def get(self,route,*args,**params):
        return self.client.get(reverse(route,args=args),params,HTTP_ACCEPT="text/html")

    def test_report_families_and_scoped_exports(self):
        admin = self.login("admin")
        center = self.get("report_center")
        self.assertEqual(len(center.context["families"]),9)
        for family in center.context["families"]:
            self.assertEqual(self.client.get(family["url"]).status_code,200)
        for report,params in [("costs",{"project":self.project.pk}),("capacity",{"week":"2026-12-07"}),
                ("receivables",{"project":self.project.pk,"currency":"EUR"}),("qa",{"project":self.project.pk,"section":"bugs"}),
                ("qa",{"project":self.project.pk,"section":"questions"}),("readiness",{"project":self.project.pk}),
                ("licenses",{"status":"restricted"}),("pipeline",{"stage":"won"})]:
            for fmt in ("csv","pdf"):
                result = self.get("export_report",self.org,report,fmt,**params)
                self.assertEqual(result.status_code,200)
                self.assertTrue(result.content.startswith(b"%PDF" if fmt=="pdf" else b"\xef\xbb\xbf"))
        Membership.objects.create(user=admin.user,organization=self.foreign,role="admin")
        self.assertEqual(self.get("export_report",self.foreign.pk,"pipeline","csv").status_code,403)
        self.login("member")
        self.assertEqual(len(self.get("report_center").context["families"]),1)
        self.assertEqual(self.get("export_report",self.org,"costs","csv",project=self.project.pk).status_code,403)
        self.login("sales")
        self.assertNotContains(self.get("report_center"),"Bütçe görünümü")
        self.assertEqual(self.get("report_pick","butce").status_code,403)

    def test_six_notice_groups_and_current_access(self):
        sales = self.login("sales")
        crm = PublisherCRM(sales.user,self.org)
        opp = crm.create("follow",party_id=self.project.client_party_id,owner_member_id=sales.pk,
                         type="codev_sale",title="İç takip",next_followup_on=date(2020,1,1))
        with self.captureOnCommitCallbacks(execute=True):
            call_command("notify_followups")
            call_command("notify_followups")
        follow = Notification.objects.get(recipient_member=sales,event_key__startswith="crm.followup:"+opp)
        self.assertContains(self.get("notification_detail",self.org,follow.pk),reverse("opp",args=[opp]))
        crm.edit(opp,"unassign",owner_member_id=None)
        self.assertEqual(self.get("notification_detail",self.org,follow.pk).status_code,404)
        for action,role in [("time.approve","member"),("contracts.submit","client"),
                            ("contracts.decide","project_manager"),("release.preparing","project_manager"),
                            ("qa.invite","tester")]:
            events = AuditEvent.objects.filter(organization_id=self.org,action=action).values_list("pk",flat=True)
            keys = [("costing:" if action=="time.approve" else "")+str(pk) for pk in events]
            n = Notification.objects.filter(event_key__in=keys,recipient_member__role=role).select_related("recipient_member__user").first()
            self.assertIsNotNone(n,action)
            self.client.force_login(n.recipient_member.user)
            response = self.get("notification_detail",self.org,n.pk)
            self.assertContains(response,"İlgili kaydı aç")
            self.assertEqual(self.client.get(response.context["target"]).status_code,200,action)

    def test_unread_and_csrf_for_legacy_notices(self):
        member = self.login("member")
        seeded = Notification.objects.get(organization_id=self.org,event_key="demo.task")
        self.assertContains(self.get("notification_detail",self.org,seeded.pk),"İlgili kaydı aç")
        n = Notification.objects.create(organization_id=self.org,recipient_member=member,event_key="legacy",message="Genel bilgi",target_path="/panel/")
        before = self.get("inbox").context["unread_count"]
        checked = Client(enforce_csrf_checks=True)
        checked.force_login(member.user)
        url = reverse("notification_read",args=[self.org,n.pk])
        self.assertEqual(checked.get(url).status_code,405)
        self.assertEqual(checked.post(url,{"workspace_id":self.org}).status_code,403)
        detail = checked.get(reverse("notification_detail",args=[self.org,n.pk]),HTTP_ACCEPT="text/html")
        self.assertContains(detail,"Okundu olarak işaretle")
        token = checked.cookies["csrftoken"].value
        for _ in range(2):
            self.assertEqual(checked.post(url,{"csrfmiddlewaretoken":token,"workspace_id":self.org},HTTP_ACCEPT="text/html").status_code,302)
        self.assertEqual(self.get("inbox").context["unread_count"],before-1)
        self.login("tester")
        self.assertEqual(self.get("notification_detail",self.org,n.pk).status_code,404)

    def test_file_metadata_archive_and_portal_scope(self):
        admin = self.login("admin")
        key = uuid4()
        data = dict(workspace_id=self.org,request_id=key,name="Sahne",kind="archive",version_ref="rev-a",
                    external_url="https://studio.example.invalid/scene",visibility="internal",project_id=self.project.pk)
        for url in ("https://example.invalid/demo?token=sentetik","https://demo@example.invalid/path"):
            self.assertContains(self.client.post(reverse("file_new"),dict(data,external_url=url)),"kaydedilemedi")
        for _ in range(2):
            self.assertEqual(self.client.post(reverse("file_new"),data).status_code,302)
        file = File.objects.get(name="Sahne")
        self.assertEqual(file.owner_member,admin)
        self.assertEqual(AuditEvent.objects.filter(action="files.create",entity_id=file.pk).count(),1)
        self.login("client")
        self.assertEqual(self.get("file_detail",file.pk).status_code,404)
        shared = demo_id("commercial-evidence")
        self.assertContains(self.get("file_detail",shared),"İlgili işlemler")
        self.login("tester")
        self.assertEqual(self.get("file_detail",shared).status_code,404)
        p = TestParticipant.objects.get(tester_member_id=demo_id("member/tester"))
        self.assertEqual(p.status,"completed")
        self.assertEqual(self.get("file_detail",p.session.build.file_id).status_code,404)
        active = TestParticipant.objects.get(session=p.session,status="started")
        self.client.force_login(active.tester_member.user)
        self.assertContains(self.get("file_detail",active.session.build.file_id),active.session.build.file.external_url)
        self.login("admin")
        count = DeliverableSubmission.objects.filter(evidence_file_id=shared).count()
        self.assertGreater(count,0)
        archived = self.client.post(reverse("file_archive",args=[shared]),{"workspace_id":self.org,"request_id":uuid4()})
        self.assertEqual(archived.status_code,302)
        self.assertEqual(DeliverableSubmission.objects.filter(evidence_file_id=shared).count(),count)
        self.login("client")
        self.assertEqual(self.get("file_detail",shared).status_code,404)

    def test_audit_redaction_filters_and_settings(self):
        admin = self.login("admin")
        event = AuditEvent.objects.create(organization_id=self.org,actor_member=admin,action="files.archive",entity_type="files",
            entity_id=uuid4(),request_id="synthetic-private-id",before_json={"password":"synthetic-private","status":"draft"},
            after_json={"record":{"archived":True,"url":"https://example.invalid/private"}},reason="synthetic-private-reason")
        for role in ("admin","finance"):
            self.login(role)
            self.assertContains(self.get("audit",actor=admin.pk,entity="files",action="files.archive"),reverse("audit_detail",args=[event.pk]))
            page = self.get("audit_detail",event.pk)
            self.assertContains(page,"status = draft")
            self.assertContains(page,"archived = Evet")
            self.assertNotContains(page,"synthetic-private")
            self.assertNotContains(page,"example.invalid/private")
            self.assertEqual(self.client.post(reverse("audit_detail",args=[event.pk])).status_code,405)
        other = AuditEvent.objects.create(organization=self.foreign,action="files.archive",entity_type="files",entity_id=uuid4(),request_id=str(uuid4()))
        self.assertEqual(self.get("audit_detail",other.pk).status_code,404)
        for role in ("client","member","tester","sales","project_manager"):
            self.login(role)
            self.assertEqual(self.get("audit").status_code,403)
            self.assertContains(self.get("settings"),"Tema tercihini değiştir")
            self.assertNotContains(self.get("settings"),reverse("members"))

    def test_navigation_for_each_role(self):
        for role in ("admin","project_manager","finance","member","sales","client","tester"):
            self.login(role)
            page = self.get("settings")
            self.assertFalse(page.context["planned_modules"])
            for item in page.context["nav_links"]:
                with self.subTest(role=role,link=item["label"]):
                    self.assertEqual(self.client.get(item["url"]).status_code,200)

    def test_server_permissions_after_switch_and_revocation(self):
        from common.models import IdempotencyRecord
        from core.models import Party
        for role in ("admin","finance","project_manager","member","sales","client","tester"):
            with self.subTest(role=role):
                member = self.login(role)
                can_sell = role in ("admin","sales")
                self.assertEqual(self.get("crm_pipeline").status_code,200 if can_sell else 403)
                self.assertEqual(self.get("export_report",self.org,"pipeline","json").status_code,
                                 200 if can_sell else 403)
                before = (Party.objects.count(),AuditEvent.objects.count(),IdempotencyRecord.objects.count())
                result = self.client.post(reverse("import_parties"),{"workspace_id":self.foreign.pk,"step":"confirm"})
                self.assertEqual(result.status_code,403)
                if not can_sell:
                    self.assertEqual(self.client.post(reverse("import_parties"),{"workspace_id":self.org}).status_code,403)
                Membership.objects.filter(pk=member.pk).update(active=False)
                self.assertEqual(self.get("settings").status_code,403)
                self.assertEqual(self.get("export_report",self.org,"pipeline","json").status_code,403)
                self.assertEqual(before,(Party.objects.count(),AuditEvent.objects.count(),IdempotencyRecord.objects.count()))
                Membership.objects.filter(pk=member.pk).update(active=True)

    def test_license_and_pipeline_export_filters_match_screens(self):
        call_command("demo_phase2e",stdout=StringIO())
        self.login("admin")
        for route,report,param,value in [
            ("asset_risks","licenses","status","unknown"),
            ("crm_pipeline","pipeline","stage","won")]:
            query = {param:value}
            page = self.get(route,**query)
            url = reverse("export_report",args=[self.org,report,"csv"],query=query)
            self.assertContains(page,url)
            data = list(csv.DictReader(StringIO(self.client.get(url).content.decode("utf-8-sig"))))
            key = "reuse_status" if report=="licenses" else "stage"
            self.assertTrue(data)
            self.assertEqual({r[key] for r in data},{value})
            self.assertEqual(self.get("export_report",self.org,report,"csv",**{param:"invalid"}).status_code,400)
