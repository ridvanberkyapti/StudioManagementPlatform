from django import forms
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from core.models import Contact, Membership
from core.work_queries import projects, project_filter
from core.workspace import link, show, screen
from qa.models import TestSession, TestParticipant, Response, Question, Bug
from qa.services import PlaytestProject
from releases.models import Build
from releases.services import MANAGERS, TEAM
from releases.workspace import builds, files, owners, field, enum, label, select, record, worklist, command_page, destination

SEVERITIES=("minor","major","critical","blocker")
TRANSITIONS={"open":["triaged"],"triaged":["in_progress","duplicate","not_applicable"],"in_progress":["resolved"],
    "resolved":["verified","reopened"],"verified":["closed","reopened"],"reopened":["in_progress"]}
BUG_STATES=(*TRANSITIONS,"closed","duplicate","not_applicable")

def service(request,p):
    return PlaytestProject(request.user,request.studio.organization_id,p.pk)

def invitations(request):
    return TestParticipant.objects.filter(organization_id=request.studio.organization_id,tester_member=request.studio,
        contact__linked_user=request.user).select_related("session__build__project")

def is_open(s):
    return s.status=="open" and s.opens_at<=timezone.now()<s.closes_at

@screen("sessions",TEAM)
def session_list(request):
    scope=projects(request)
    return worklist(request,"Test oturumları",TestSession.objects.filter(build__project__in=scope).select_related("build__project"),
        ["Oturum","Proje","Build","Başlangıç","Bitiş","Durum"],lambda s:[link(s.name,"session",s.pk),s.build.project.name,s.build.version_label,
        s.opens_at,s.closes_at,label(s.status)],"name","name",{"project":project_filter(scope)},{"project":"build__project_id"},
        actions=[link("Oturum için build seç","builds")] if request.studio.role in MANAGERS else [])

@screen("sessions",TEAM)
def session_detail(request,pk):
    s=record(request,TestSession,pk,"build__project")
    actions=[]
    if request.studio.role in MANAGERS:
        actions=[link("Katılımcılar ve cevaplar","participants",pk),link("QA raporları","qa_report",s.build.project_id)]
        if s.status in ("draft","open") and s.build.project.state!="archived":
            actions.extend([link("Davet et","invite",pk),link("Oturum durumu","session_state",pk)])
            if s.status=="draft": actions.append(link("Soru ekle","question_new",pk))
    editable = s.status == "draft" and s.build.project.state != "archived" and request.studio.role in MANAGERS
    return worklist(request,s.name,Question.objects.filter(session=s),["Sıra","Soru","Tür","Zorunluluk"],
        lambda q:[q.position,link(q.prompt,"question_edit",q.pk) if editable else q.prompt,label(q.kind),"Zorunlu" if q.required else "Opsiyonel"],"prompt","position",
        facts=[("Amaç",s.objective),("Yönergeler",s.instructions),("Başlangıç",s.opens_at),("Bitiş",s.closes_at),
               ("Build",s.build.version_label),("Durum",label(s.status))],actions=actions)

@screen("sessions",MANAGERS)
def participants(request,pk):
    s=record(request,TestSession,pk,"build__project")
    return worklist(request,"Katılımcılar",TestParticipant.objects.filter(session=s).select_related("contact"),
        ["Katılımcı","Durum","Cihaz","Süre (dk)"],lambda p:[link(p.contact.name,"participant_answers",p.pk),label(p.status),p.device_text,p.played_minutes],
        "contact__name","contact__name",trail=[link(s.name,"session",pk)])

@screen("sessions",MANAGERS)
def participant_answers(request,pk):
    p=record(request,TestParticipant,pk,"session__build__project")
    answers={r.question_id:r for r in Response.objects.filter(participant=p)}
    def row(q):
        a=answers.get(q.pk)
        return [q.position,q.prompt,label(q.kind),a.rating_value if a and q.kind=="rating" else a.text_value if a else
            ("Zorunlu cevap eksik" if q.required else "Yanıtlanmadı")]
    return worklist(request,p.contact.name,Question.objects.filter(session=p.session),["Sıra","Soru","Tür","Yanıt"],row,"prompt","position",
        facts=[("Durum",label(p.status)),("Cihaz",p.device_text),("Oynama süresi (dk)",p.played_minutes),("Yorum",p.overall_comment)],
        trail=[link(p.session.name,"session",p.session_id)])

@screen("sessions",MANAGERS,write=True)
def session_form(request,pk,mode):
    b=record(request,Build,pk) if mode=="new" else None
    question = record(request, Question, pk, "session__build__project") if mode=="edit_question" else None
    s = question.session if question else (None if b else record(request,TestSession,pk,"build__project"))
    p=b.project if b else s.build.project
    cmd=service(request,p)
    if s and (s.status not in ("draft","open") or (mode in ("question","edit_question") and s.status!="draft")):raise PermissionDenied
    if b:
        def date_time(title):
            return forms.DateTimeField(label=title,widget=forms.DateTimeInput(attrs={"type":"datetime-local"}))
        fields={"name":forms.CharField(label="Oturum adı"),"objective":field("Amaç"),"instructions":field("Test yönergeleri"),
            "opens_at":date_time("Başlangıç (UTC)"),"closes_at":date_time("Bitiş (UTC)")}
    elif mode=="state":
        fields={"status":enum("Yeni durum",["open","cancelled"] if s.status=="draft" else ["closed","cancelled"])}
    elif mode in ("question","edit_question"):
        fields={"position":forms.IntegerField(label="Sıra",min_value=1),"prompt":field("Soru"),"kind":enum("Tür",["text","rating"]),
            "required":forms.BooleanField(label="Zorunlu",required=False)}
    else:
        eligible=Membership.objects.filter(organization_id=s.organization_id,active=True,user__is_active=True,role="tester")
        contacts=Contact.objects.filter(organization_id=s.organization_id,linked_user_id__in=eligible.values("user_id"))
        fields={"contact_id":select("Testçi kişisi",contacts,"name")}
    def save(key,v):
        if b:return destination("session",cmd.new_session(key,b.pk,**v))
        if mode=="invite":
            contact=get_object_or_404(contacts,pk=v["contact_id"])
            cmd.invite(key,pk,contact.pk,eligible.get(user_id=contact.linked_user_id).pk)
        elif mode=="state":cmd.session_status(key,pk,**v)
        elif question:cmd.edit_question(key,question.pk,**v)
        else:cmd.question(key,pk,**v)
        return reverse("session",args=[s.pk])
    initial = {key:getattr(question,key) for key in fields} if question else {"required":True}
    return command_page(request,p,{"new":"Test oturumu oluştur","question":"Anket sorusu","edit_question":"Soruyu düzenle","invite":"Testçi daveti","state":"Oturum durumu"}[mode],
        fields,save,link(b.version_label,"build",pk) if b else link(s.name,"session",s.pk),initial=initial,
        confirm="Oturum durumu değiştirilsin mi?" if mode=="state" else None)

@screen("tester_portal",("tester",))
def portal(request):
    return worklist(request,"Test davetlerim",invitations(request),["Oturum","Katılım","Bitiş"],
        lambda p:[link(p.session.name,"playtest",p.pk),label(p.status),p.session.closes_at],"session__name","-created_at")

@screen("tester_portal",("tester",))
def playtest(request,pk):
    p=get_object_or_404(invitations(request),pk=pk)
    s=p.session
    data=service(request,s.build.project).my_playtest(pk)
    answers={a["question_id"]:a for a in data["answers"]}
    live=is_open(s) and s.build.project.state!="archived"
    active=live and p.status=="started"
    actions=[]
    if live and p.status=="invited": actions.append(link("Rıza ve katılım","play_start",pk))
    if s.status in ("draft","open") and p.status in ("invited","started") and s.build.project.state!="archived":
        actions.append(link("Katılımdan çekil","play_withdraw",pk))
    if active: actions.extend([link("Deneyimi kaydet","play_edit",pk),link("Hata bildir","play_bug",pk),link("Testi tamamla","play_complete",pk)])
    def row(q):
        a=answers.get(q.pk)
        return [link(q.prompt,"play_answer",pk,q.pk) if active else q.prompt,label(q.kind),"Zorunlu" if q.required else "Opsiyonel",
            (a["rating_value"] if q.kind=="rating" else a["text_value"]) if a else "Yanıtlanmadı"]
    return worklist(request,s.name,Question.objects.filter(session=s),["Soru","Tür","Zorunluluk","Cevabım"],row,"prompt","position",
        facts=[("Amaç",s.objective),("Yönergeler",data["instructions"]),("Katılım",label(p.status)),("Bitiş",s.closes_at),
            ("Eksik zorunlu yanıt",len(data["missing"])),("Cihaz",data["device"]),("Oynama süresi (dk)",data["played_minutes"]),("Yorum",data["comment"])],
        related=[{"label":"Test build’ini aç","url":data["build_url"]}] if data["build_url"] else [],actions=actions)

@screen("tester_portal",("tester",),write=True)
def play_form(request,pk,mode,question_id=None):
    p=get_object_or_404(invitations(request),pk=pk)
    s=p.session
    if s.status in ("closed","cancelled") or (mode!="withdraw" and not is_open(s)):raise PermissionDenied
    if mode=="withdraw" and p.status not in ("invited","started"):raise PermissionDenied
    if mode=="start" and p.status!="invited" or mode not in ("withdraw","start") and p.status!="started":raise PermissionDenied
    cmd=service(request,s.build.project)
    initial={}
    if mode=="start":
        fields={"consent":forms.BooleanField(label="Test amacıyla yanıtlarımın ve girdiğim deneyim bilgilerinin kaydedilmesine rıza veriyorum.")}
    elif mode=="answer":
        q=get_object_or_404(Question,session=s,pk=question_id)
        fields={"rating":forms.IntegerField(label=q.prompt,min_value=1,max_value=5)} if q.kind=="rating" else {"text":field(q.prompt)}
        a=Response.objects.filter(question=q,participant=p).first()
        if a:initial={"rating":a.rating_value,"text":a.text_value}
    elif mode=="edit":
        fields={"device_text":field("Cihaz / platform",False),"played_minutes":forms.IntegerField(label="Oynama süresi (dk)",min_value=0,required=False),
            "overall_comment":field("Genel yorum",False),"video":forms.URLField(label="Yeni video bağlantısı",required=False)}
        initial={"device_text":p.device_text,"played_minutes":p.played_minutes,"overall_comment":p.overall_comment}
    elif mode=="bug":fields=bug_fields(request,s.build.project,tester=True)
    else:fields={}
    def save(key,v):
        if mode=="start":cmd.start(key,pk,**v)
        elif mode=="answer":cmd.answer(key,pk,question_id,**v)
        elif mode=="bug":cmd.new_bug(key,s.build_id,participant_id=pk,**v)
        else:
            url=v.pop("video",None)
            if url:v["video_file_id"]=cmd.register_file(key,"Test videosu","video",url)["id"]
            cmd.participation(key,pk,{"complete":"completed","withdraw":"withdrawn","edit":"started"}[mode],**v)
        return reverse("playtest",args=[pk])
    title={"start":"Teste katıl","answer":"Yanıtım","edit":"Test deneyimi","complete":"Testi tamamla","withdraw":"Katılımdan çekil","bug":"Hata bildir"}[mode]
    return command_page(request,s.build.project,title,fields,save,link(s.name,"playtest",pk),initial=initial,
        confirm="Katılım durumunuz değiştirilsin mi?" if mode in ("start","complete","withdraw") else None)

def bug_fields(request,p,tester=False):
    fields={"title":forms.CharField(label="Başlık"),"description":field("Açıklama"),"steps":field("Yeniden üretme adımları"),
        "expected":field("Beklenen sonuç"),"actual":field("Gerçek sonuç"),"severity":enum("Önem derecesi",SEVERITIES),
        "evidence_file_id":select("Kanıt dosyası",files(request,p),"name",False)}
    if not tester:fields["owner_id"]=select("Sorumlu",owners(p),"user__full_name",False)
    return fields

@screen("bugs",TEAM)
def bugs(request):
    scope=projects(request)
    return worklist(request,"Hata kayıtları",Bug.objects.filter(project__in=scope).select_related("build"),["Hata","Önem","Durum","Build"],
        lambda b:[link(b.title,"bug",b.pk),label(b.severity),label(b.status),b.build.version_label],"title","title",
        {"project":project_filter(scope),"severity":enum("Önem",SEVERITIES,False),"status":enum("Durum",BUG_STATES,False)},
        {"project":"project_id","severity":"severity","status":"status"},actions=[link("Hata bildirilecek build’i seç","builds")])

@screen("bugs",TEAM)
def bug(request,pk):
    b=record(request,Bug,pk)
    edit=b.status in TRANSITIONS and b.project.state!="archived" and (request.studio.role in MANAGERS or b.owner_member_id==request.studio.pk)
    return show(request,b.title,facts=[("Önem",label(b.severity)),("Durum",label(b.status)),("Açıklama",b.description),("Adımlar",b.steps),
        ("Beklenen",b.expected),("Gerçek",b.actual),("Bildirilen build",b.build.version_label),("Düzeltilen build",b.fixed_build.version_label if b.fixed_build else None),
        ("Doğrulanan build",b.verified_build.version_label if b.verified_build else None),("Sorumlu",b.owner_member.user.full_name if b.owner_member else None),
        ("Tekrar kaydı",b.duplicate_of.title if b.duplicate_of else None),("Gerekçe",b.not_applicable_reason)],
        related=[{"label":"Kanıtı aç","url":b.evidence_file.external_url}] if b.evidence_file and not b.evidence_file.archived_at else [],
        actions=[link("Hatayı güncelle","bug_edit",pk)] if edit else [])

@screen("bugs",TEAM,write=True)
def bug_form(request,pk,edit=False):
    row=record(request,Bug,pk) if edit else None
    b=row.build if row else record(request,Build,pk)
    p=b.project
    cmd=service(request,p)
    if row:
        states=TRANSITIONS.get(row.status,[])
        manager=request.studio.role in MANAGERS
        if not manager:states=[s for s in states if s in ("in_progress","resolved") and row.owner_member_id==request.studio.pk]
        if not states:raise PermissionDenied
        fields={"status":enum("Durum",states,not manager),"fixed_build_id":select("Düzeltme build’i",builds(p),"version_label",False)}
        if manager:
            fields.update(severity=enum("Önem",SEVERITIES,False),owner_id=select("Sorumlu",owners(p),"user__full_name",False),
                verified_build_id=select("Doğrulama build’i",builds(p),"version_label",False),
                duplicate_of=select("Asıl hata",Bug.objects.filter(project=p).exclude(pk=pk),"title",False),reason=field("Geçersizlik gerekçesi",False))
    else:fields=bug_fields(request,p)
    def save(key,v):
        values={k:x for k,x in v.items() if x!=""}
        result=cmd.change_bug(key,pk,**values) if row else cmd.new_bug(key,b.pk,**values)
        return destination("bug",result)
    return command_page(request,p,"Hatayı güncelle" if row else "Hata bildir",fields,save,link(row.title,"bug",pk) if row else link(b.version_label,"build",pk),
        confirm="Hata kaydı güncellensin mi?" if row else None)
