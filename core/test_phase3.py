from datetime import date, timedelta
from io import StringIO
from uuid import uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.core import mail
from secrets import token_urlsafe
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from assets.services import AssetLibrary
from common.models import AuditEvent, File, IdempotencyRecord, Notification
from contracts.demo import seed_contracts
from contracts.reports import receivables
from contracts.services import CommercialProject, CommercialError
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Party, Project, ProjectPlatform, ProjectMember, Task
from core.services import ProjectWorkflow, StudioDirectory
from costing.reports import project_costs, weekly_capacity
from costing.services import decide, save_time, set_rate, submit_time, set_capacity, set_allocation
from crm.services import PublisherCRM
from crm.reports import pipeline
from qa.demo import seed_playtest
from qa.privacy import anonymize_external_tester
from qa.services import PlaytestProject
from releases.services import WorkflowError
from qa.models import Bug, TestParticipant
from releases.models import Release


class Phase3Scenarios(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.org = Organization.objects.get(pk=demo_id("org"))
        cls.actors = {m.role:m for m in Membership.objects.filter(organization=cls.org).select_related("user")}
        cls.user = cls.actors["admin"].user
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.crm = PublisherCRM(cls.user,cls.org.pk)
        cls.core = ProjectWorkflow(cls.user,cls.org.pk)

    def asset(self,project):
        lib = AssetLibrary(self.user,self.org.pk)
        src = File.objects.create(organization=self.org,project=project,owner_member=self.actors["admin"],
            name="Paket",kind="model",visibility="internal",version_ref="v1",external_url="https://example.invalid/v1")
        asset = lib.create_asset("asset",name="Paket",category="model")
        v = lib.add_version(asset,"version",version_label="1",file_id=src.pk)
        lib.review_license(v,"review",reuse_status="allowed")
        lib.link(project.pk,v,"use",purpose="Prototip")

    def test_all_domain_models_match_postgres(self):
        from django.apps import apps
        models = [m for label in "core costing contracts releases qa assets crm common".split()
                  for m in apps.get_app_config(label).get_models()]
        self.assertEqual(len(models),46)
        with connection.cursor() as c:
            for model in models:
                table=model._meta.db_table
                with self.subTest(table=table):
                    c.execute("""SELECT a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull
                        FROM pg_attribute a WHERE a.attrelid=%s::regclass AND a.attnum>0 AND NOT a.attisdropped""",[table])
                    columns={name:(kind,required) for name,kind,required in c}
                    constraints=connection.introspection.get_constraints(c,table)
                    self.assertTrue(any(k["primary_key"] and k["columns"]==["id"] for k in constraints.values()))
                    self.assertEqual(columns["id"],("uuid",True))
                    for field in model._meta.local_fields:
                        typ,required=columns[field.column]
                        self.assertEqual(required,not field.null)
                        expected=field.db_type(connection).replace("varchar","character varying").replace(", ",",")
                        self.assertEqual(typ,expected)
                        if field.is_relation:
                            target=(field.related_model._meta.db_table,field.target_field.column)
                            self.assertTrue(any(k["columns"]==[field.column] and k.get("foreign_key")==target
                                                for k in constraints.values()))

    def test_client_delivery_from_won_opportunity(self):
        opp = self.crm.create("sale",party_id=self.project.client_party_id,type="codev_sale",title="Yeni oyun",
                              contact_id=demo_id("contact"), owner_member_id=self.actors["sales"].pk)
        for stage in ("contacted","materials_sent","meeting","proposal","won"):
            self.crm.transition(opp,stage,stage)
        pid = self.crm.convert(opp,"convert",code="INT-A",name="Oyun",manager_id=self.actors["project_manager"].pk)
        p = Project.objects.get(pk=pid)
        ProjectPlatform.objects.create(organization=self.org,project=p,platform="web")
        member = self.actors["member"]
        ProjectMember.objects.create(organization=self.org,project=p,member=member,project_role="member")
        task = self.core.save_task(p.pk,"work",title="Sahne",owner_member_id=member.pk)
        day = date(2026,12,7)
        set_rate(self.user,self.org.pk,member.pk,day,None,120)
        entry = save_time(member.user,self.org.pk,p.pk,day,90,task_id=task)
        submit_time(member.user,self.org.pk,p.pk,entry)
        with self.captureOnCommitCallbacks(execute=True):
            decide(self.user,self.org.pk,entry,"time.approve","approve")
            self.asset(p)
            result = seed_playtest(self.org,self.actors,p)
            # The final shared build submission is accepted by the assigned client.
            approver = Membership.objects.get(user__email="approver@studio.example.invalid").user
            CommercialProject(approver,self.org.pk,p.pk).decide("accept-build","deliverable",result["delivery"],"accept",1)
        self.assertEqual(project_costs(self.user,self.org.pk,p.pk)[0]["actual"],180)
        row, = receivables(self.user,self.org.pk,p.pk)
        self.assertEqual(row["unvalued_deliveries"],1)
        self.assertEqual((row["currency"],row["approved_contract_net"],row["approved_quote_value"],
                          row["valued_delivery_net"],row["collected"],row["open_receivable"]),("EUR",1000,200,200,100,140))
        notice=Notification.objects.get(recipient_member=member,event_key__startswith="costing:")
        self.client.force_login(member.user)
        self.assertEqual(self.client.get(notice.target_path).json()["minutes"],90)
        ProjectMember.objects.filter(project=p,member=member).delete()
        self.assertEqual(self.client.get(notice.target_path).status_code,403)
        demotion=AuditEvent.objects.filter(action="release.preparing").get()
        manager_notice=Notification.objects.get(recipient_member=p.manager_member,event_key=str(demotion.pk))
        self.client.force_login(p.manager_member.user)
        self.assertEqual(self.client.get(manager_notice.target_path).json()["state"],"preparing")
        invite=AuditEvent.objects.get(action="qa.invite",request_id="invite-1")
        tester=self.actors["tester"]
        self.client.force_login(tester.user)
        self.assertEqual(self.client.get(Notification.objects.get(recipient_member=tester,event_key=str(invite.pk)).target_path
                         ).json()["participant"],str(invite.entity_id))
        self.client.force_login(approver)
        submitted=AuditEvent.objects.get(action="contracts.submit",request_id="submit-build")
        notice=Notification.objects.get(recipient_member__user=approver,event_key=str(submitted.pk))
        self.assertEqual(self.client.get(notice.target_path).json()["submission"],1)
        from contracts.models import DeliverableSubmission
        from releases.models import Build
        submission = DeliverableSubmission.objects.get(pk=submitted.entity_id)
        Build.objects.filter(pk=submission.evidence_build_id).update(client_visible=False)
        self.assertEqual(self.client.get(notice.target_path).status_code,404)
        self.client.force_login(p.manager_member.user)
        decision=AuditEvent.objects.get(action="contracts.decide",request_id="accept-build")
        notice=Notification.objects.get(recipient_member=p.manager_member,event_key=str(decision.pk))
        self.assertEqual(self.client.get(notice.target_path).json()["choice"],"accept")
        self.assertTrue(AuditEvent.objects.filter(action="release.preparing").exists())

    def test_owned_capacity_release_and_publisher(self):
        m = self.actors["member"]
        p = Project.objects.create(organization=self.org,kind="owned_steam",code="INT-B",state="active",
                                   name="Stüdyo oyunu",manager_member=self.actors["project_manager"])
        ProjectPlatform.objects.create(organization=self.org,project=p,platform="steam")
        ProjectMember.objects.create(organization=self.org,project=p,member=m,project_role="member")
        day = date(2026,12,7)
        set_capacity(self.user,self.org.pk,m.pk,day,20)
        set_allocation(self.user,self.org.pk,m.pk,p.pk,day,12)
        self.core.save_task(p.pk,"active-task",title="Test",owner_member_id=m.pk,estimate_minutes=90,due_date=day)
        self.core.save_task(p.pk,"cancelled-task",title="İptal",owner_member_id=m.pk,status="cancelled",estimate_minutes=60,due_date=day)
        capacity = weekly_capacity(m.user,self.org.pk,day)[0]
        self.assertEqual((capacity["planned_hours"],capacity["free_hours"],capacity["task_minutes"]),(12,8,90))
        self.asset(p)
        api = PlaytestProject(self.user,self.org.pk,p.pk)
        file = File.objects.create(organization=self.org,project=p,owner_member=self.actors["admin"],name="Build",
            kind="build",visibility="client",external_url="https://example.invalid/build/v1",version_ref="1")
        build = api.new_build("build","steam","1",1,file.pk,client_visible=True)["id"]
        release = api.new_release("release","steam","Aday",build)["id"]
        check = api.add_check("check",release,"Açılış","technical")["id"]
        api.check_state("done",check,"done",build)
        now = timezone.now()
        session = api.new_session("session",build,"Playtest","Başlangıç","Başlat",now-timedelta(hours=1),now+timedelta(days=1))["id"]
        api.session_status("open",session,"open")
        api.release_state("ready1",release,"ready")
        bug = api.new_bug("critical",build,"Kritik","S","S","E","A","critical",session_id=session)["id"]
        self.assertEqual(Release.objects.get(pk=release).state,"preparing")
        for state in ("triaged","in_progress","resolved","verified"):
            api.change_bug(state,bug,status=state,fixed_build_id=build if state=="resolved" else None,
                           verified_build_id=build if state=="verified" else None)
        api.release_state("ready2",release,"ready")
        party = self.crm.create_party("publisher",name="Yayıncı",kind="publisher")
        opp = self.crm.create("opp",party_id=party,project_id=p.pk,type="publisher_deal",title="Oyun",currency="USD",estimated_value_original=250)
        self.crm.material(opp,"material",build_id=build)
        row, = pipeline(self.user,self.org.pk,today=day)
        self.assertEqual(row["estimated_value"],250)
        self.assertIsNotNone(row["last_material"])

    def test_scope_archive_and_reopen(self):
        other = Organization.objects.create(name="Diğer",base_currency="TRY",timezone="UTC")
        project2 = Project.objects.create(organization=other,manager_member=Membership.objects.create(
            organization=other,user=self.actors["sales"].user,role="admin"),name="Diğer",code="B",kind="owned_steam",state="idea")
        with self.assertRaises(PermissionDenied):
            self.core.transition(project2.pk,"planned","foreign")
        with self.assertRaises(IntegrityError):
            self.core.transition(self.project.pk,"archived","skip")
        self.assertFalse(IdempotencyRecord.objects.filter(request_id__in=["foreign","skip"]).exists())
        for state in ("active","paused","active","completed"):
            self.core.transition(self.project.pk,state,str(uuid4()))
        with self.assertRaises(ValidationError):
            self.core.transition(self.project.pk,"active","missing")
        self.core.transition(self.project.pk,"active","reopen",reason="Yeni teslimat")
        self.assertEqual(AuditEvent.objects.get(request_id="reopen").after_json["reason"],"Yeni teslimat")
        self.core.transition(self.project.pk,"completed","finish")
        self.core.transition(self.project.pk,"archived","archive")
        self.core.transition(self.project.pk,"archived","archive")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Task.objects.create(organization=self.org,project=self.project,title="Geç",priority="normal",status="todo")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Project.objects.filter(pk=self.project.pk).update(state="active")
        self.assertTrue(Task.objects.filter(project=self.project).exists())
        self.assertEqual(AuditEvent.objects.filter(request_id="archive").count(),1)

    def test_archived_history_rejects_delete(self):
        task = Task.objects.filter(project=self.project).first()
        for state in ("active", "completed", "archived"):
            self.core.transition(self.project.pk, state, str(uuid4()))
        for statement, key in (
            ("DELETE FROM tasks WHERE id=%s", task.pk),
            ("DELETE FROM projects WHERE id=%s", self.project.pk),
        ):
            with self.assertRaises(IntegrityError) as error, transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(statement, [key])
            self.assertEqual(error.exception.__cause__.sqlstate, "23514")
        self.assertTrue(Task.objects.filter(pk=task.pk).exists())

    def test_financial_edges_and_export(self):
        call_command("seed_demo",costing=True,contracts=True,stdout=StringIO())
        from contracts.models import BillingItem
        from costing.models import TimeEntry, Expense, CostRate
        p = Project.objects.get(code="DEMO-COST")
        office = CommercialProject(self.user,self.org.pk,self.project.pk)
        bill = BillingItem.objects.get()
        fx = dict(currency="EUR",fx_rate="40.2",fx_date="2026-11-02",fx_source="Test")
        payment = office.post_payment("p2","2026-11-02",amount_original="150",**fx)["id"]
        with self.assertRaises(CommercialError):
            office.allocate("too-much",payment,bill.pk,"141")
        office.allocate("partial",payment,bill.pk,"40")
        row, = receivables(self.user,self.org.pk,self.project.pk)
        self.assertEqual((row["recorded_gross"],row["collected"],row["open_receivable"]),(240,140,100))
        old = TimeEntry.objects.get(project=p,minutes=90)
        CostRate.objects.filter(member=old.member).update(hourly_base=180)
        decide(self.user,self.org.pk,old.pk,"time.correct","adjust",reason="Denetim",corrected_minutes=60)
        expense = Expense.objects.get(project=p,amount_original=5)
        decide(self.user,self.org.pk,expense.pk,"expense.void","void",reason="Mükerrer")
        cost, = project_costs(self.user,self.org.pk,p.pk)
        self.assertEqual((cost["actual"],cost["remaining_budget"],cost["missing_rate_entries"]),(220,780,1))
        for fmt in ("csv","pdf"):
            url = reverse("export_report",args=[self.org.pk,"receivables",fmt])
            self.client.force_login(self.actors["member"].user)
            self.assertEqual(self.client.get(url,{"project":self.project.pk}).status_code,403)
            self.client.force_login(self.user)
            response = self.client.get(url,{"project":self.project.pk})
            self.assertEqual(response.status_code,200)
            self.assertIn(b"100.00" if fmt=="csv" else b"%PDF-",response.content)

    def test_due_notice_after_commit_and_revocation(self):
        actor=self.actors["sales"]
        self.crm.create("follow",party_id=self.project.client_party_id,owner_member_id=actor.pk,type="codev_sale",
                        title="Takip",next_followup_on=date(2020,1,1))
        with self.captureOnCommitCallbacks(execute=True):
            call_command("notify_followups")
            call_command("notify_followups")
            self.assertFalse(Notification.objects.filter(event_key__startswith="crm.followup:").exists())
        notice=Notification.objects.get(event_key__startswith="crm.followup:")
        self.assertEqual(notice.recipient_member,actor)
        self.client.force_login(actor.user)
        self.assertEqual(self.client.get(notice.target_path).json()["title"],"Takip")
        self.client.post(reverse("notification_read",args=[self.org.pk,notice.pk]))
        notice.refresh_from_db()
        self.assertIsNotNone(notice.read_at)
        Membership.objects.filter(pk=actor.pk).update(active=False)
        self.assertEqual(self.client.get(notice.target_path).status_code,403)

    def test_directory_project_and_assignee(self):
        office = StudioDirectory(self.user,self.org.pk)
        with self.captureOnCommitCallbacks(execute=True):
            key = office.enroll("enroll",email="team@example.invalid",full_name="Sentetik",role="member")
        member = Membership.objects.get(pk=key)
        self.assertFalse(member.user.has_usable_password())
        self.assertEqual(office.enroll("enroll",email="team@example.invalid",full_name="Sentetik",role="member"),key)
        password = token_urlsafe(32)
        self.client.logout()
        response = self.client.post(reverse("activate_account"), {"token":mail.outbox[-1].body.split("#")[-1],
            "new_password1":password,"new_password2":password})
        self.assertContains(response,"Parolanız kaydedildi")
        member.user.refresh_from_db()
        pid = self.core.create_project("create",name="Prototip",code="NEW",kind="owned_mobile",
            manager_id=self.actors["project_manager"].pk,platforms=["android","ios"])
        ProjectMember.objects.create(organization=self.org,project_id=pid,member=member,project_role="member")
        task = self.core.save_task(pid,"task",title="Test",owner_member_id=member.pk)
        worker = ProjectWorkflow(member.user,self.org.pk)
        worker.save_task(pid,"blocked",task_id=task,status="blocked",blocked_reason="Kanıt bekleniyor")
        with self.assertRaises(PermissionDenied):
            worker.save_task(pid,"edit",task_id=task,priority="urgent")
        office.change_membership(key,"off",role="member",active=False)
        with self.assertRaises(PermissionDenied):
            worker.save_task(pid,"blocked",task_id=task,status="blocked",blocked_reason="Kanıt bekleniyor")

    def test_shared_evidence_requires_privacy_review(self):
        tester=self.actors["tester"]
        f=File.objects.create(organization=self.org,project=self.project,owner_member=tester,
            name="Kanıt",kind="video",visibility="internal",version_ref="rev1",external_url="https://example.invalid/proof")
        lib=AssetLibrary(self.user,self.org.pk)
        asset=lib.create_asset("asset",name="Geçmiş",category="other")
        lib.add_version(asset,"version",file_id=f.pk,version_label="1")
        with self.assertRaises(WorkflowError):
            anonymize_external_tester(tester.user,self.org.pk,confirmed=True,request_id="privacy")
        self.assertTrue(Membership.objects.get(pk=tester.pk).active)
        self.assertFalse(AuditEvent.objects.filter(request_id="privacy").exists())

    def test_export_registry_and_sensitive_audit_fields(self):
        call_command("seed_demo",playtest=True,stdout=StringIO())
        self.client.force_login(self.user)
        for report,params in (("costs",{"project":self.project.pk}),("capacity",{"week":"2026-12-07"}),
                              ("readiness",{"project":self.project.pk}),("licenses",{}),("pipeline",{}),
                              *(("qa",{"project":self.project.pk,"section":s}) for s in ("sessions","questions","bugs"))):
            with self.subTest(report=report,params=params):
                for fmt in ("pdf","csv"):
                    response=self.client.get(reverse("export_report",args=[self.org.pk,report,fmt]),params)
                    self.assertEqual(response.status_code,200)
        event=AuditEvent.objects.get(action="contracts.submit",request_id="submit-build")
        self.assertNotIn("note",event.after_json["record"])
        self.assertNotIn("input",event.after_json)
