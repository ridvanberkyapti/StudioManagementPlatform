from datetime import timedelta
from io import StringIO
from uuid import uuid4

from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from common.models import File
from core.management.commands.seed_demo import demo_id
from core.models import Contact, Membership, Organization, Project, User
from qa.models import Bug, Question, Response, TestParticipant, TestSession
from releases.models import Build, Release, ReleaseCheck


class QAScreenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"]=="test_studio_management"
        call_command("seed_demo",playtest=True,stdout=StringIO())
        cls.org=demo_id("org")
        cls.project=demo_id("project")
        cls.build=Build.objects.get(build_number=1)
        cls.other_build=Build.objects.get(build_number=2)
        cls.contact=Contact.objects.get(linked_user_id=demo_id("user/tester"))
        cls.foreign=Organization.objects.create(name="Kıyı",base_currency="TRY",timezone="UTC")
        manager=Membership.objects.create(organization=cls.foreign,user_id=demo_id("user/admin"),role="admin")
        cls.foreign_project=Project.objects.create(organization=cls.foreign,name="Kıyı oyunu",code="KIYI",manager_member=manager,kind="owned_mobile",state="planned")

    def login(self,role):
        self.client.force_login(User.objects.get(pk=demo_id("user/"+role)))
        session=self.client.session
        session["studio_org"]=str(self.org)
        session.save()

    def get(self,name,*ids,**params):
        return self.client.get(reverse(name,args=ids),params)

    def post(self,route,*ids,key=None,**v):
        return self.client.post(reverse(route,args=ids),dict(workspace_id=self.org,request_id=key or uuid4(),**v))

    def saved(self,r):
        self.assertEqual(r.status_code,302,r.context["form"].errors if r.status_code==200 else r.status_code)
        return r.url.rstrip("/").split("/")[-1]

    def test_release_candidate_gate_and_history(self):
        self.login("admin")
        fields=dict(platform="web",version_label="2.0",build_number=50,url="https://studio.example.invalid/qa-build")
        key=uuid4()
        for _ in range(2):b=self.saved(self.post("build_new",self.project,key=key,**fields))
        self.assertEqual(File.objects.filter(external_url=fields["url"]).count(),1)
        self.saved(self.post("build_edit",b,notes="Kapalı beta"))
        r=self.saved(self.post("release_new",b,name="Web yayını"))
        self.saved(self.post("check_new",r,title="Açılış",category="technical",required="on"))
        check=ReleaseCheck.objects.get(release_id=r)
        self.assertContains(self.get("release",r),"Eksik kontrol: Açılış")
        self.assertContains(self.post("release_state",r,state="ready"),"kaydedilemedi")
        self.saved(self.post("check_edit",check.pk,state="done",build_id=b))
        self.saved(self.post("release_candidate",r,build_id=self.build.pk))
        self.assertContains(self.get("release",r),"Eski build’e ait")
        self.assertContains(self.post("check_edit",check.pk,state="waived"),"kaydedilemedi")
        self.saved(self.post("check_edit",check.pk,state="waived",reason="Platform dışı"))
        self.saved(self.post("release_state",r,state="ready"))
        bug=self.saved(self.post("bug_new",self.build.pk,title="Çökme",description="Başlangıç",steps="Başlat",expected="Açılır",actual="Durur",severity="blocker"))
        self.assertTrue(Bug.objects.filter(pk=bug).exists())
        self.assertEqual(Release.objects.get(pk=r).state,"preparing")
        self.assertContains(self.post("release_state",r,state="ready"),"kaydedilemedi")
        self.saved(self.post("build_retire",b))
        self.assertEqual(Build.objects.get(pk=b).status,"retired")

    def test_session_consent_answers_video_and_close(self):
        self.login("admin")
        now=timezone.now()
        s=self.saved(self.post("session_new",self.build.pk,name="Giriş bölümü",objective="Kamera",instructions="Sahneyi açın",
            opens_at=(now-timedelta(days=1)).isoformat(),closes_at=(now+timedelta(days=1)).isoformat()))
        self.saved(self.post("question_new",s,position=1,prompt="Kamera akıcı mı?",kind="rating",required="on"))
        self.saved(self.post("invite",s,contact_id=self.contact.pk))
        p=TestParticipant.objects.get(session_id=s)
        q=Question.objects.get(session_id=s)
        edit = dict(position=2, prompt=q.prompt, kind="rating", required="on")
        self.saved(self.post("question_edit",q.pk,**edit))
        q.refresh_from_db()
        self.assertEqual(q.position,2)
        self.saved(self.post("session_state",s,status="open"))
        self.assertEqual(self.post("question_edit",q.pk,**edit).status_code,403)
        self.assertEqual(self.post("question_new",s,position=2,prompt="Yeni",kind="text").status_code,403)
        self.login("tester")
        self.assertNotContains(self.get("playtest",p.pk),self.build.file.external_url)
        self.assertContains(self.post("play_start",p.pk),"kaydedilemedi")
        self.saved(self.post("play_start",p.pk,consent="on"))
        self.assertContains(self.get("playtest",p.pk),self.build.file.external_url)
        self.assertContains(self.post("play_complete",p.pk),"kaydedilemedi")
        self.assertContains(self.post("play_answer",p.pk,q.pk,rating=6),"kaydedilemedi")
        for value in (3,4):self.saved(self.post("play_answer",p.pk,q.pk,rating=value))
        self.assertEqual(Response.objects.get(participant=p).rating_value,4)
        self.saved(self.post("play_edit",p.pk,device_text="Web",played_minutes=12,video="https://studio.example.invalid/video",overall_comment="Bitirdim"))
        self.saved(self.post("play_bug",p.pk,title="Ses",description="Kesiliyor",steps="Başlat",expected="Müzik",actual="Sessiz",severity="minor"))
        self.saved(self.post("play_complete",p.pk))
        p.refresh_from_db()
        self.assertTrue(p.video_file_id and p.consent_at and p.status=="completed")
        self.login("admin")
        self.assertContains(self.get("participant_answers",p.pk),"Kamera akıcı mı?")
        self.saved(self.post("session_state",s,status="closed"))
        self.login("tester")
        self.assertEqual(self.post("play_answer",p.pk,q.pk,rating=1).status_code,403)
        self.assertEqual(Response.objects.get(participant=p).rating_value,4)

    def test_roles_isolation_and_reports(self):
        self.login("tester")
        foreign=TestParticipant.objects.exclude(tester_member_id=demo_id("member/tester")).get()
        self.assertEqual(self.get("playtest",foreign.pk).status_code,404)
        self.assertEqual(self.get("participant_answers",foreign.pk).status_code,403)
        self.assertEqual(self.post("play_edit",foreign.pk,overall_comment="Değişiklik").status_code,404)
        for route in ("builds","releases","sessions","bugs","costs"):
            self.assertEqual(self.get(route).status_code,403)
        self.assertEqual(self.get("qa_report",self.project).status_code,403)
        self.login("admin")
        self.assertEqual(self.get("release_report",self.foreign_project.pk).status_code,404)
        self.assertEqual(self.get("build_new",self.foreign_project.pk).status_code,404)
        self.assertContains(self.get("release_report",self.project),"Kapanış hatası")
        for section,mark in (("bugs","Engelleyici"),("sessions","Zorunlu yanıtı eksik"),("questions","Kontroller anlaşılır mı?")):
            self.assertContains(self.get("qa_report",self.project,section=section),mark)
        for name in ("readiness","qa"):
            for fmt in ("pdf","csv"):
                self.assertEqual(self.get("export_report",self.org,name,fmt,project=self.project,section="questions").status_code,200)
        self.login("member")
        self.assertEqual(self.get("release_report",self.project).status_code,403)
        self.assertEqual(self.get("participants",foreign.session_id).status_code,403)

    def test_compare_builds_shows_sample_and_rejects_mismatched_questions(self):
        self.login("admin")
        first = Question.objects.select_related("session").get(kind="rating")
        build = Build.objects.exclude(pk=first.session.build_id).get()
        session = self.saved(self.post("session_new",build.pk,name="İkinci sürüm",objective=first.session.objective,
            instructions=first.session.instructions,opens_at=first.session.opens_at.isoformat(),closes_at=first.session.closes_at.isoformat()))
        self.saved(self.post("question_new",session,position=1,prompt=first.prompt,kind="rating",required="on"))
        second = Question.objects.get(session_id=session)
        params = dict(left=first.pk,right=second.pk,device="Web / klavye")
        result = self.get("compare_builds",self.project,**params)
        self.assertCountEqual([row[1:] for row in result.context["rows"]],[[2,4],[0,None]])
        self.saved(self.post("question_edit",second.pk,position=1,prompt="Farklı anlam",kind="rating",required="on"))
        self.assertContains(self.get("compare_builds",self.project,**params),"platform eşleşmelidir")

    def test_bug_transitions_and_report_filters(self):
        self.login("admin")
        b=self.saved(self.post("bug_new",self.build.pk,title="Klavye",steps="Tuşa bas",expected="Tepki",actual="Bekliyor",description="Giriş",severity="major"))
        self.assertContains(self.post("bug_edit",b,status="closed"),"kaydedilemedi")
        self.saved(self.post("bug_edit",b,status="triaged"))
        self.assertContains(self.post("bug_edit",b,status="duplicate"),"kaydedilemedi")
        self.assertContains(self.post("bug_edit",b,status="not_applicable"),"kaydedilemedi")
        for state in ("in_progress","resolved","verified","reopened","in_progress","resolved","verified","closed"):
            fields={"fixed_build_id":self.other_build.pk} if state=="resolved" else {"verified_build_id":self.other_build.pk} if state=="verified" else {}
            self.saved(self.post("bug_edit",b,status=state,**fields))
        row=Bug.objects.get(pk=b)
        self.assertEqual((row.build_id,row.fixed_build_id,row.verified_build_id),(self.build.pk,self.other_build.pk,self.other_build.pk))
        self.assertNotContains(self.get("bugs",status="open",severity="blocker"),"Klavye")
        self.assertContains(self.get("bugs",status="closed",severity="major"),"Klavye")
