from datetime import timedelta
from io import StringIO

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction
from django.test import TestCase
from django.utils import timezone

from common.models import AuditEvent, File, IdempotencyRecord, Notification
from common.services import PayloadConflict
from contracts.models import Contract, DeliverableSubmission
from contracts.queries import commercial_summary
from contracts.services import CommercialError, CommercialProject
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project, User
from qa.models import Bug, Question, Response, TestParticipant, TestSession
from qa.reports import compare_ratings, playtest_analysis
from qa.services import PlaytestProject
from releases.models import Build, Release, ReleaseCheck
from releases.reports import readiness
from releases.services import WorkflowError


class PlaytestTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"]=="test_studio_management"
        call_command("seed_demo", playtest=True, stdout=StringIO())
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.org = cls.project.organization_id
        cls.admin = Membership.objects.get(pk=demo_id("member/admin")).user
        cls.s = TestSession.objects.get()
        cls.b = cls.s.build
        cls.first = Build.objects.exclude(pk=cls.b.pk).get()
        cls.r = Release.objects.get()
        cls.p = TestParticipant.objects.get(status="started")
        cls.done = TestParticipant.objects.get(status="completed")
        cls.q = Question.objects.get(kind="rating")
        cls.textq = Question.objects.get(kind="text")

    def setUp(self):
        self.api = PlaytestProject(self.admin,self.org,self.project.pk)
        self.tester = PlaytestProject(self.p.tester_member.user,self.org,self.project.pk)
        self.other = PlaytestProject(self.done.tester_member.user,self.org,self.project.pk)

    def reject_sql(self, operation):
        with self.assertRaises(DatabaseError), transaction.atomic():
            operation()

    def test_demo_reports_and_replay(self):
        before = AuditEvent.objects.count()
        call_command("seed_demo",playtest=True,stdout=StringIO())
        self.assertEqual(AuditEvent.objects.count(),before)
        result = readiness(self.admin,self.org,self.project.pk)[0]
        self.assertEqual((result["state"],result["required_count"],result["critical"],result["done_count"]),("preparing",1,1,1))
        self.assertIn("critical",result["blockers"][0])
        data = playtest_analysis(self.admin,self.org,self.project.pk)
        self.assertEqual(sum(row["major"] for row in data["bugs"]),1)
        self.assertEqual(sum(row["critical"] for row in data["bugs"]),1)
        sess = data["sessions"][0]
        self.assertEqual((sess["participants"],sess["completed"],sess["incomplete"],sess["missing_required"]),(2,1,1,1))
        q,t = data["questions"]
        self.assertEqual((q["answers"],q["rating_sample"],q["average_rating"]),(2,2,4))
        self.assertEqual((t["answers"],t["rating_sample"],t["average_rating"]),(1,0,None))
        self.assertTrue(t["comments"])
        self.assertTrue(AuditEvent.objects.filter(action="release.preparing",entity_id=self.r.pk).exists())

    def test_gate_reasons_and_stale_history(self):
        self.api.candidate("clear",self.r.pk,None)
        with self.assertRaises(WorkflowError) as error:
            self.api.release_state("not-ready",self.r.pk,"ready")
        self.assertIn("candidate",str(error.exception))
        self.assertIn("Açılış testi",str(error.exception))
        check = ReleaseCheck.objects.get(category="technical")
        self.assertTrue(check.stale)
        self.assertEqual(check.evidence_build_id,self.b.pk)
        self.assertTrue(AuditEvent.objects.filter(action="release.evidence_stale",entity_id=check.pk).exists())
        self.api.candidate("first",self.r.pk,self.first.pk)
        with self.assertRaises(WorkflowError):
            self.api.check_state("wrong",check.pk,"done",self.b.pk)
        self.api.check_state("new",check.pk,"done",self.first.pk)
        self.api.release_state("pass",self.r.pk,"ready")
        self.api.add_check("added",self.r.pk,"Son kontrol","functional")
        self.assertEqual(Release.objects.get(pk=self.r.pk).state,"preparing")

    def test_waiver_and_released_correction(self):
        check = ReleaseCheck.objects.get(category="technical")
        self.api.candidate("first",self.r.pk,self.first.pk)
        member = Membership.objects.get(pk=demo_id("member/member")).user
        with self.assertRaises(PermissionDenied):
            PlaytestProject(member,self.org,self.project.pk).check_state("waive",check.pk,"waived",reason="Geçersiz rol")
        with self.assertRaises(WorkflowError):
            self.api.check_state("empty",check.pk,"waived",reason=" ")
        self.api.check_state("yes",check.pk,"waived",reason="Web sürümünde uygulanmıyor")
        self.api.release_state("test-ready",self.r.pk,"ready")
        self.api.release_state("released",self.r.pk,"released")
        self.reject_sql(lambda: Release.objects.filter(pk=self.r.pk).update(name="Değişiklik"))
        with self.assertRaises(WorkflowError):
            self.api.new_release("bad","web","Düzeltme",self.first.pk,correction_of=self.r.pk)
        replacement = self.api.new_release("correct","web","Düzeltme",self.first.pk,correction_of=self.r.pk,reason="Yayın sonrası hata")
        self.assertEqual(Release.objects.get(pk=replacement["id"]).correction_of_id,self.r.pk)
        self.assertIsNotNone(Release.objects.get(pk=self.r.pk).released_at)

    def test_ready_invalidated_on_escalation_and_reopen(self):
        self.api.candidate("first",self.r.pk,self.first.pk)
        check = ReleaseCheck.objects.get(category="technical")
        self.api.check_state("tech",check.pk,"done",self.first.pk)
        defect = self.api.new_bug("minor",self.first.pk,"X","X","X","X","X","minor")["id"]
        self.api.release_state("test-ready",self.r.pk,"ready")
        with self.captureOnCommitCallbacks(execute=True):
            self.api.change_bug("upgrade",defect,severity="blocker")
        self.assertEqual(Release.objects.get(pk=self.r.pk).state,"preparing")
        demotion = AuditEvent.objects.get(action="release.preparing",request_id="upgrade",entity_id=self.r.pk)
        self.assertTrue(Notification.objects.filter(event_key=str(demotion.pk),recipient_member=self.project.manager_member).exists())
        for state in ("triaged","in_progress","resolved","verified"):
            self.api.change_bug("test-"+state,defect,status=state,fixed_build_id=self.b.pk if state=="resolved" else None,
                                verified_build_id=self.b.pk if state=="verified" else None)
        self.api.release_state("ready-again",self.r.pk,"ready")
        self.api.change_bug("again",defect,status="reopened")
        bug = Bug.objects.get(pk=defect)
        self.assertEqual((bug.build_id,bug.fixed_build_id,bug.verified_build_id),(self.first.pk,self.b.pk,self.b.pk))
        self.assertEqual(Release.objects.get(pk=self.r.pk).state,"preparing")

    def test_retire_archive_and_history(self):
        self.api.candidate("first",self.r.pk,self.first.pk)
        self.api.check_state("tech",ReleaseCheck.objects.get(category="technical").pk,"done",self.first.pk)
        self.api.release_state("test-ready",self.r.pk,"ready")
        File.objects.filter(pk=self.first.file_id).update(archived_at=timezone.now())
        self.assertEqual(Release.objects.get(pk=self.r.pk).state,"preparing")
        self.api.retire("retire",self.b.pk)
        self.assertTrue(TestSession.objects.filter(pk=self.s.pk,build=self.b).exists())
        self.assertTrue(DeliverableSubmission.objects.filter(evidence_build=self.b).exists())
        with self.assertRaises(WorkflowError):
            self.api.new_session("retired",self.b.pk,"X","X","X",self.s.opens_at,self.s.closes_at)

    def test_build_platform_and_scope(self):
        self.reject_sql(lambda: Build.objects.create(organization_id=self.org,project=self.project,platform="steam",
            version_label="1",build_number=55,file=self.b.file))
        self.reject_sql(lambda: Build.objects.create(organization_id=self.org,project=self.project,platform="web",
            version_label="1",build_number=self.b.build_number,file=self.b.file))
        other = Organization.objects.create(name="Başka",base_currency="TRY",timezone="UTC")
        self.reject_sql(lambda: Release.objects.create(organization=other,project=self.project,platform="web",
                                                      name="Kapsam",candidate_build=self.b))
        self.reject_sql(lambda: Release.objects.create(organization_id=self.org,project=self.project,platform="steam",
                                                      name="Platform",candidate_build=self.b))
        with self.assertRaises(PermissionDenied):
            self.api.new_build("unscoped","web","1",99,demo_id("file"))

    def test_session_dates_and_frozen_questions(self):
        with self.assertRaises(WorkflowError):
            self.api.new_session("dates",self.b.pk,"X","X","X",self.s.closes_at,self.s.opens_at)
        self.reject_sql(lambda: Question.objects.filter(pk=self.q.pk).update(prompt="Farklı soru"))
        self.reject_sql(lambda: Question.objects.filter(pk=self.q.pk).delete())
        with self.assertRaises(WorkflowError):
            self.api.question("late",self.s.pk,10,"Geç","text")
        with self.assertRaises(WorkflowError):
            self.api.session_status("back",self.s.pk,"draft")

    def test_response_type_limits_and_closed_window(self):
        for value in (0,6,True,3.5):
            with self.assertRaises(WorkflowError):
                self.tester.answer("bad",self.p.pk,self.q.pk,rating=value)
        self.tester.answer("edit",self.p.pk,self.q.pk,rating=4)
        self.assertEqual(Response.objects.get(participant=self.p,question=self.q).rating_value,4)
        self.assertEqual(self.tester.my_playtest(self.p.pk)["missing"],[self.textq.pk])
        with self.assertRaises(WorkflowError):
            self.tester.participation("incomplete",self.p.pk,"completed")
        self.api.session_status("close",self.s.pk,"closed")
        with self.assertRaises(WorkflowError):
            self.tester.answer("late",self.p.pk,self.q.pk,rating=1)

    def test_qa_db_response_and_session_keys(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('studio.actor',%s,true)",[str(self.p.tester_member_id)])
        self.reject_sql(lambda: Response.objects.create(organization_id=self.org,participant=self.p,session=self.s,
                                                       question=self.q,rating_value=4))
        self.reject_sql(lambda: Response.objects.filter(participant=self.p).update(rating_value=9))
        self.reject_sql(lambda: Response.objects.filter(participant=self.p).update(rating_value=None,text_value="metin"))
        other = self.api.new_session("other",self.b.pk,"Yeni","Amaç","Yönerge",self.s.opens_at,self.s.closes_at)["id"]
        q = self.api.question("other-q",other,1,"Yeni","rating")["id"]
        self.reject_sql(lambda: Response.objects.create(organization_id=self.org,participant=self.p,session=self.s,question_id=q,rating_value=4))
        with self.assertRaises(WorkflowError):
            self.api.question("dup",other,1,"Başka","text")

    def test_tester_privacy_consent_and_invites(self):
        self.assertEqual(self.tester.my_playtest(self.p.pk)["build_url"], self.b.file.external_url)
        self.assertIsNone(self.other.my_playtest(self.done.pk)["build_url"])
        with self.assertRaises(PermissionDenied):
            self.other.my_playtest(self.p.pk)
        with self.assertRaises(PermissionDenied):
            self.other.answer("other",self.p.pk,self.q.pk,rating=5)
        with self.assertRaises(PermissionDenied):
            playtest_analysis(self.p.tester_member.user,self.org,self.project.pk)
        with self.assertRaises(PermissionDenied):
            self.tester.release_state("no",self.r.pk,"ready")
        with self.assertRaises(WorkflowError):
            self.api.invite("duplicate",self.s.pk,self.p.contact_id,self.p.tester_member_id)
        s = self.api.new_session("new",self.b.pk,"Yeni","Amaç","Yönerge",self.s.opens_at,self.s.closes_at)["id"]
        p = self.api.invite("new-invite",s,self.p.contact_id,self.p.tester_member_id)["id"]
        self.assertIsNone(TestParticipant.objects.get(pk=p).consent_at)
        self.reject_sql(lambda: TestParticipant.objects.filter(pk=p).update(consent_at=timezone.now(),status="started"))
        self.api.session_status("open-new",s,"open")
        with self.assertRaises(WorkflowError):
            self.tester.start("no-consent",p,consent=False)
        self.tester.start("consent",p,consent=True)
        with self.assertRaises(WorkflowError):
            self.tester.participation("minutes",p,"started",played_minutes=-1)
        self.tester.participation("withdraw",p,"withdrawn")
        with self.assertRaises(WorkflowError):
            self.tester.participation("resume",p,"started")

    def test_duplicate_and_terminal_bug(self):
        a = self.api.new_bug("a",self.b.pk,"A","D","S","E","A","major")["id"]
        b = self.api.new_bug("b",self.b.pk,"B","D","S","E","A","minor")["id"]
        for pk in (a,b):
            self.api.change_bug(pk,pk,status="triaged")
        with self.assertRaises(WorkflowError):
            self.api.change_bug("self",a,status="duplicate",duplicate_of=a)
        self.api.change_bug("to-b",a,status="duplicate",duplicate_of=b)
        with self.assertRaises(WorkflowError):
            self.api.change_bug("cycle",b,status="duplicate",duplicate_of=a)
        with self.assertRaises(WorkflowError):
            self.api.change_bug("missing",b,status="not_applicable")
        self.api.change_bug("reason",b,status="not_applicable",reason="Beklenen davranış")
        with self.assertRaises(WorkflowError):
            self.api.change_bug("terminal",b,status="triaged")

    def test_build_only_dual_evidence_and_visibility(self):
        client = User.objects.get(email="approver@studio.example.invalid")
        portal = CommercialProject(client,self.org,self.project.pk)
        office = CommercialProject(self.admin,self.org,self.project.pk)
        submission = DeliverableSubmission.objects.get(evidence_build=self.b)
        portal.decide("accept-build","deliverable",submission.deliverable_id,"accept",1)
        self.assertIsNone(submission.evidence_file_id)
        d = office.new_delivery("dual",Contract.objects.get().pk,"İkinci","Ölçüt",client_visible=True)["id"]
        office.delivery_status("start-dual",d,"in_progress")
        with self.assertRaises(PermissionDenied):
            office.submit("empty",d)
        office.submit("both",d,self.b.file_id,build_id=self.b.pk)
        data = commercial_summary(client,self.org,self.project.pk)
        self.assertEqual(sum(row["evidence_build_id"]==self.b.pk for row in data["submissions"]),2)
        self.api.edit_build("hide",self.b.pk,"",False)
        data = commercial_summary(client,self.org,self.project.pk)
        self.assertFalse(any(row["evidence_build_id"]==self.b.pk for row in data["submissions"]))
        with self.assertRaises(CommercialError):
            portal.decide("hidden","deliverable",d,"accept",1)

    def test_rollback_idempotency_and_notification(self):
        before = AuditEvent.objects.count()
        with self.captureOnCommitCallbacks(execute=True):
            pk = self.api.new_bug("once",self.b.pk,"Tek","D","S","E","A","major")
            self.assertEqual(pk,self.api.new_bug("once",self.b.pk,"Tek","D","S","E","A","major"))
        event = AuditEvent.objects.get(request_id="once",action="qa.new_bug")
        self.assertTrue(Notification.objects.filter(event_key=str(event.pk)).exists())
        self.assertEqual(AuditEvent.objects.count(),before+1)
        with self.assertRaises(PayloadConflict):
            self.api.new_bug("once",self.b.pk,"Başka","D","S","E","A","major")
        with self.assertRaises(WorkflowError):
            self.api.release_state("failed",self.r.pk,"ready")
        self.assertFalse(IdempotencyRecord.objects.filter(request_id="failed").exists())
        self.assertFalse(AuditEvent.objects.filter(request_id="failed").exists())

    def test_comparison_requires_matching_conditions(self):
        s = self.api.new_session("another",self.first.pk,"Başka",self.s.objective,self.s.instructions,self.s.opens_at,self.s.closes_at)["id"]
        q = self.api.question("same",s,1,self.q.prompt,"rating")["id"]
        result = compare_ratings(self.admin,self.org,self.project.pk,self.q.pk,q,"Web / klavye")
        self.assertCountEqual([(r["sample"],r["average"]) for r in result],[(2,4),(0,None)])
        Question.objects.filter(pk=q).update(prompt="Başka anlam")
        with self.assertRaises(WorkflowError):
            compare_ratings(self.admin,self.org,self.project.pk,self.q.pk,q,"Web / klavye")

    def test_personal_data_masking_preserves_history(self):
        from qa.privacy import anonymize_external_tester
        user = self.p.tester_member.user
        video = self.tester.register_file("video","Özel video","video","https://example.invalid/private")["id"]
        self.tester.answer("private-answer",self.p.pk,self.textq.pk,text="Sentetik kişisel yorum")
        self.tester.participation("attach",self.p.pk,"completed",device_text="Cihaz",played_minutes=12,
                                  video_file_id=video,overall_comment="Sentetik profil")
        self.api.session_status("privacy-close",self.s.pk,"closed")
        with self.assertRaises(WorkflowError):
            anonymize_external_tester(user,self.org,confirmed=False,request_id="mask")
        anonymize_external_tester(user,self.org,confirmed=True,request_id="mask")
        self.p.refresh_from_db()
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(self.p.contact.name,"Anonim testçi")
        self.assertEqual((self.p.status,self.p.video_file_id,self.p.device_text),("completed",None,""))
        self.assertIsNotNone(self.p.consent_at)
        self.assertEqual(File.objects.get(pk=video).external_url,"https://redacted.invalid/")
        self.assertEqual(Response.objects.get(participant=self.p,question=self.textq).text_value,"[anonimleştirildi]")
        self.assertEqual(Response.objects.get(participant=self.p,question=self.q).rating_value,3)
        self.assertTrue(AuditEvent.objects.filter(action="qa.anonymize",entity_id=self.p.tester_member_id).exists())

    def test_elapsed_session_and_cross_project_build_evidence(self):
        now = timezone.now()
        session = self.api.new_session("past",self.b.pk,"Önceki","A","Y",now-timedelta(days=2),now-timedelta(days=1))["id"]
        p = self.api.invite("past-invite",session,self.p.contact_id,self.p.tester_member_id)["id"]
        self.api.session_status("past-open",session,"open")
        with self.assertRaises(WorkflowError):
            self.tester.start("past-consent",p,consent=True)
        from core.models import ProjectPlatform
        other = Project.objects.create(organization_id=self.org,code="Y",name="Başka proje",kind="client_codev",
            manager_member=self.project.manager_member,client_party=self.project.client_party,state="active")
        ProjectPlatform.objects.create(organization_id=self.org,project=other,platform="web")
        api = PlaytestProject(self.admin,self.org,other.pk)
        f = api.register_file("project-file","Y","build","https://example.invalid/y",True)["id"]
        b = api.new_build("project-build","web","y",1,f,client_visible=True)["id"]
        self.reject_sql(lambda: Release.objects.filter(pk=self.r.pk).update(candidate_build_id=b))
        self.reject_sql(lambda: Bug.objects.filter(pk=Bug.objects.get(status="open",severity="major").pk).update(fixed_build_id=b))
        office = CommercialProject(self.admin,self.org,self.project.pk)
        d = office.new_delivery("new-build-proof",Contract.objects.get().pk,"Paket","Açılıyor",client_visible=True)["id"]
        office.delivery_status("start-proof",d,"in_progress")
        with self.assertRaises(CommercialError):
            office.submit("wrong-project",d,build_id=b)
        self.api.edit_build("not-shared",self.b.pk,"",False)
        with self.assertRaises(CommercialError):
            office.submit("not-shared",d,build_id=self.b.pk)
