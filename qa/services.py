from django.core.exceptions import PermissionDenied
from django.utils import timezone

from core.models import Contact
from qa.models import Bug, Question, Response, TestParticipant, TestSession
from releases.models import Build
from releases.services import MANAGERS, TEAM, ReleaseProject, WorkflowError, command


class PlaytestProject(ReleaseProject):
    def sessions(self):
        self.authorize((*TEAM,"tester"))
        rows = TestSession.objects.filter(build__project=self.project)
        if self.actor.role=="tester":
            rows = rows.filter(pk__in=TestParticipant.objects.filter(tester_member=self.actor,
                contact__linked_user=self.user).values("session_id"))
        return list(rows.values("id","build_id","name","objective","instructions","opens_at","closes_at","status"))

    def survey(self,session_id):
        self.authorize(TEAM)
        session = self._get(TestSession,session_id,"build__project")
        return list(Question.objects.filter(session=session).order_by("position").values("id","position","prompt","kind","required"))

    def _participant(self,pk):
        participant = self._get(TestParticipant,pk,"session__build__project")
        if self.actor.role=="tester" and (participant.tester_member_id!=self.actor.pk or
                                          participant.contact.linked_user_id!=self.user.pk):
            raise PermissionDenied("Bu katılımcı kaydına erişim yetkiniz yok.")
        return participant

    @command(MANAGERS,"Playtest oturumu oluşturuldu.")
    def new_session(self,build_id,name,objective,instructions,opens_at,closes_at):
        return TestSession.objects.create(organization_id=self.org,build=self._get(Build,build_id),name=name,
            objective=objective,instructions=instructions,opens_at=opens_at,closes_at=closes_at)

    @command(MANAGERS,"Playtest oturumunun durumu değişti.")
    def session_status(self,session_id,status):
        return self._update(self._get(TestSession,session_id,"build__project"),status=status)

    @command(MANAGERS,"Anket sorusu oluşturuldu.")
    def question(self,session_id,position,prompt,kind,required=True):
        return Question.objects.create(organization_id=self.org,session=self._get(TestSession,session_id,"build__project"),
            position=position,prompt=prompt,kind=kind,required=required)

    @command(MANAGERS,"Taslak anket sorusu güncellendi.")
    def edit_question(self, question_id, position, prompt, kind, required=True):
        question = self._get(Question, question_id, "session__build__project")
        return self._update(question, position=position, prompt=prompt, kind=kind, required=required)

    @command(MANAGERS,"Bir playtest oturumuna davet edildiniz.")
    def invite(self,session_id,contact_id,tester_member_id=None):
        contact = Contact.objects.filter(organization_id=self.org,pk=contact_id).first()
        if not contact:
            raise PermissionDenied("Bu kişi organizasyona ait değil.")
        return TestParticipant.objects.create(organization_id=self.org,session=self._get(TestSession,session_id,"build__project"),
            contact=contact,tester_member_id=tester_member_id)

    @command(("tester",),"Test katılımı başladı.")
    def start(self,participant_id,*,consent):
        if consent is not True:
            raise WorkflowError("Testi başlatmak için açık rıza gerekir.")
        return self._update(self._participant(participant_id),status="started",consent_at=timezone.now())

    @command(("tester",),"Katılımcı durumu güncellendi.")
    def participation(self,participant_id,status,device_text=None,played_minutes=None,video_file_id=None,overall_comment=None):
        p = self._participant(participant_id)
        if status not in ("started","withdrawn","completed") or (p.status=="invited" and status=="started"):
            raise WorkflowError("Başlangıç için açık rıza işlemini kullanın.")
        fields = {"status":status}
        for key,value in (("device_text",device_text),("played_minutes",played_minutes),("overall_comment",overall_comment)):
            if value is not None:
                fields[key] = value
        if video_file_id is not None:
            fields["video_file"] = self._file(video_file_id)
        return self._update(p,**fields)

    @command(("tester",),"Playtest yanıtı kaydedildi.")
    def answer(self,participant_id,question_id,*,rating=None,text=""):
        p = self._participant(participant_id)
        q = Question.objects.filter(pk=question_id,session=p.session,organization_id=self.org).first()
        if not q:
            raise WorkflowError("Soru bu oturuma ait değil.")
        if q.kind=="rating" and (type(rating) is not int or not 1<=rating<=5 or text!=""):
            raise WorkflowError("Puan 1–5 arasında bir tam sayı olmalıdır.")
        if q.kind=="text" and (rating is not None or not text.strip()):
            raise WorkflowError("Metin yanıtı gerekir.")
        row = Response.objects.filter(participant=p,question=q).first()
        if row:
            return self._update(row,rating_value=rating,text_value=text)
        return Response.objects.create(organization_id=self.org,session=p.session,participant=p,question=q,
                                       rating_value=rating,text_value=text)

    def my_playtest(self,participant_id):
        self.authorize(("tester",))
        p = self._participant(participant_id)
        questions = list(Question.objects.filter(session=p.session).order_by("position").values("id","prompt","kind","required"))
        answers = list(Response.objects.filter(participant=p).values("question_id","rating_value","text_value"))
        answered = {a["question_id"] for a in answers}
        build = p.session.build
        can_play = (p.status=="started" and p.consent_at and p.session.status=="open" and
                    p.session.opens_at<=timezone.now()<p.session.closes_at and build.status=="available" and not build.file.archived_at)
        return {"name":p.session.name,"instructions":p.session.instructions,"status":p.status,
                "build_url":build.file.external_url if can_play else None,
                "device":p.device_text,"played_minutes":p.played_minutes,"comment":p.overall_comment,"consent_at":p.consent_at,
                "questions":questions,"answers":answers,"missing":[q["id"] for q in questions if q["required"] and q["id"] not in answered]}

    @command((*TEAM,"tester"),"Yeni hata bildirildi.")
    def new_bug(self,build_id,title,description,steps,expected,actual,severity,session_id=None,participant_id=None,
                evidence_file_id=None,owner_id=None):
        participant = self._participant(participant_id) if participant_id else None
        if self.actor.role=="tester":
            if not participant or owner_id or participant.status!="started" or not participant.consent_at:
                raise PermissionDenied("Hata bildirmek için kendi etkin katılımınız gerekir.")
            session = participant.session
            if session.status!="open" or not session.opens_at<=timezone.now()<session.closes_at:
                raise WorkflowError("Oturum hata bildirimine kapalı.")
        return Bug.objects.create(organization_id=self.org,project=self.project,build=self._get(Build,build_id),
            session_id=session_id or (participant.session_id if participant else None),participant=participant,
            title=title,description=description,steps=steps,expected=expected,actual=actual,severity=severity,
            evidence_file=self._file(evidence_file_id) if evidence_file_id else None,owner_member_id=owner_id)

    @command(TEAM,"Hata kaydı güncellendi.")
    def change_bug(self,bug_id,status=None,severity=None,owner_id=None,fixed_build_id=None,verified_build_id=None,
                   duplicate_of=None,reason=""):
        bug = self._get(Bug,bug_id)
        if self.actor.role=="member" and (bug.owner_member_id!=self.actor.pk or status not in ("in_progress","resolved")
                                          or severity or owner_id or duplicate_of or verified_build_id):
            raise PermissionDenied("Bu hata geçişi için yönetici yetkisi gerekir.")
        fields = {}
        for key,value in (("status",status),("severity",severity),("owner_member_id",owner_id),
                          ("not_applicable_reason",reason)):
            if value:
                fields[key] = value
        for key,model,pk in (("fixed_build",Build,fixed_build_id),("verified_build",Build,verified_build_id),
                             ("duplicate_of",Bug,duplicate_of)):
            if pk:
                fields[key] = self._get(model,pk)
        return self._update(bug,**fields)
