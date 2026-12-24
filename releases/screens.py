from uuid import uuid4

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from common.models import AuditEvent
from core.models import ProjectPlatform
from core.work_queries import projects, project_for, project_filter
from core.workspace import link, show, screen, day, choice
from core.task_views import project_picker
from integrations.models import BuildFeedback
from releases.models import Build, Release, ReleaseCheck
from releases.services import ReleaseProject, TEAM, MANAGERS
from releases.reports import readiness
from releases.workspace import (builds, files, owners, select, enum, field, label, record, worklist, command_page, destination)

def commands(request,p):
    return ReleaseProject(request.user,request.studio.organization_id,p.pk)

def platforms(p):
    return choice("Platform",[(v,v) for v in ProjectPlatform.objects.filter(project=p).values_list("platform",flat=True)])

@screen("builds",TEAM)
def build_list(request):
    scope=projects(request)
    return worklist(request,"Build arşivi",Build.objects.filter(project__in=scope).select_related("project"),
        ["Sürüm","Proje","Platform","Build no","Durum"],lambda b:[link(b.version_label,"build",b.pk),b.project.name,b.platform,b.build_number,label(b.status)],
        "version_label","version_label",{"project":project_filter(scope)},{"project":"project_id"},actions=[link("Build oluştur","build_pick")])

@screen("builds",TEAM)
def build_pick(request):
    return project_picker(request,"Build için proje seç","build_new",projects(request).exclude(state="archived"))

@screen("builds",TEAM)
def build(request,pk):
    b=record(request,Build,pk)
    actions=[]
    if b.project.state!="archived" and b.status=="available":
        actions.append(link("Hata bildir","bug_new",pk))
    if b.project.state!="archived" and b.status=="available" and request.studio.role in MANAGERS:
        actions.extend([link("Bilgileri düzenle","build_edit",pk),link("Emekliye ayır","build_retire",pk),
                 link("Yayın hazırla","release_new",pk),link("Test oturumu aç","session_new",pk)])
    if request.studio.role in MANAGERS:
        actions.append(link("QA raporları","qa_report",b.project_id))
    feedbacks = list(
        BuildFeedback.objects.filter(organization_id=request.studio.organization_id, build=b)
        .select_related("author_member__user")
        .order_by("resolved", "-created_at")
    )
    ratings = [fb.rating for fb in feedbacks if fb.rating]
    avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else None
    can_post_feedback = b.project.state != "archived" and b.status == "available"
    return render(
        request,
        "releases/build_detail.html",
        {
            **request.workspace,
            "page_title": b.version_label,
            "build_obj": b,
            "facts": [
                ("Proje", b.project.name),
                ("Platform", b.platform),
                ("Build no", b.build_number),
                ("Durum", label(b.status)),
                ("Oluşturulma", b.built_at),
                ("Commit", b.commit_ref),
                ("Notlar", b.notes),
                ("Müşteri paylaşımı", "Açık" if b.client_visible else "Kapalı"),
            ],
            "actions": actions,
            "related": [{"label": b.file.name, "url": b.file.external_url}] if not b.file.archived_at else [],
            "trail": [link("Build arşivi", "builds")],
            "feedbacks": feedbacks,
            "feedback_categories": BuildFeedback.CATEGORIES,
            "open_feedback_count": sum(1 for fb in feedbacks if not fb.resolved),
            "avg_rating": avg_rating,
            "can_post_feedback": can_post_feedback,
            "is_manager": request.studio.role in MANAGERS,
        },
    )


@screen("builds", TEAM, write=True)
def build_feedback_create(request, pk):
    if request.method != "POST":
        return redirect("build", pk=pk)
    b = record(request, Build, pk)
    if b.project.state == "archived" or b.status == "retired":
        raise PermissionDenied("Arşivlenmiş proje veya emekliye ayrılmış build'e geri bildirim eklenemez.")
    category = request.POST.get("category", "general")
    if category not in dict(BuildFeedback.CATEGORIES):
        category = "general"
    raw_rating = (request.POST.get("rating") or "").strip()
    rating = None
    if raw_rating:
        try:
            rating = int(raw_rating)
            if not 1 <= rating <= 5:
                raise ValueError
        except ValueError:
            messages.error(request, "Puan 1 ile 5 arasında olmalıdır.")
            return redirect("build", pk=pk)
    note = (request.POST.get("note") or "").strip()
    if not note:
        messages.error(request, "Lütfen kısa bir geri bildirim notu girin.")
        return redirect("build", pk=pk)
    if len(note) > 2000:
        note = note[:2000]
    with transaction.atomic():
        fb = BuildFeedback.objects.create(
            organization_id=request.studio.organization_id,
            build=b,
            author_member=request.studio,
            category=category,
            rating=rating,
            note=note,
        )
        AuditEvent.objects.create(
            organization_id=request.studio.organization_id,
            actor_member=request.studio,
            action="build.feedback",
            entity_type="build_feedbacks",
            entity_id=fb.pk,
            after_json={"build_id": str(b.pk), "category": category, "rating": rating},
            request_id=f"build-fb:{uuid4().hex}",
        )
    messages.success(request, "Build geri bildirimi kaydedildi.")
    return redirect("build", pk=pk)


@screen("builds", TEAM, write=True)
def build_feedback_toggle(request, pk, feedback_id):
    if request.method != "POST":
        return redirect("build", pk=pk)
    b = record(request, Build, pk)
    if b.project.state == "archived" or b.status == "retired":
        raise PermissionDenied("Arşivlenmiş proje veya emekliye ayrılmış build geri bildirimleri salt okunurdur.")
    fb = get_object_or_404(
        BuildFeedback,
        pk=feedback_id,
        build=b,
        organization_id=request.studio.organization_id,
    )
    if request.studio.role not in MANAGERS and fb.author_member_id != request.studio.pk:
        raise PermissionDenied("Yalnızca yöneticiler veya geri bildirimi yazan kişi durumu değiştirebilir.")
    with transaction.atomic():
        before = fb.resolved
        fb.resolved = not fb.resolved
        fb.save(update_fields=["resolved", "updated_at"])
        AuditEvent.objects.create(
            organization_id=request.studio.organization_id,
            actor_member=request.studio,
            action="build.feedback_toggle",
            entity_type="build_feedbacks",
            entity_id=fb.pk,
            before_json={"resolved": before},
            after_json={"resolved": fb.resolved},
            request_id=f"build-fb-toggle:{uuid4().hex}",
        )
    messages.success(request, "Geri bildirim çözüldü olarak işaretlendi." if fb.resolved else "Geri bildirim yeniden açıldı.")
    return redirect("build", pk=pk)

@screen("builds",TEAM,write=True)
def build_form(request,pk,mode):
    b=None if mode=="new" else record(request,Build,pk)
    p=b.project if b else project_for(request,pk)
    if b and (request.studio.role not in MANAGERS or (b.status=="retired" and request.method=="GET")):
        raise PermissionDenied
    fields={} if mode=="retire" else {"notes":field("Notlar",False),"client_visible":forms.BooleanField(label="Müşteriyle paylaş",required=False)}
    if not b:
        fields={"platform":platforms(p),"version_label":forms.CharField(label="Sürüm",max_length=255),
            "build_number":forms.IntegerField(label="Build numarası",min_value=1),"commit_ref":field("Commit referansı",False),
            "file_id":select("Mevcut build dosyası",files(request,p).filter(kind="build"),"name",False),
            "url":forms.URLField(label="Yeni build dosyası bağlantısı",required=False),**fields}
    def save(key,v):
        cmd=commands(request,p)
        if mode=="new":
            url=v.pop("url")
            if bool(url)==bool(v["file_id"]):
                raise forms.ValidationError("Mevcut dosyayı seçin veya yeni bir dosya bağlantısı girin.")
            if url:
                v["file_id"]=cmd.register_file(key,v["version_label"],"build",url,v["client_visible"])["id"]
            result=cmd.new_build(key,**v)
        elif mode=="edit": result=cmd.edit_build(key,pk,**v)
        else: result=cmd.retire(key,pk)
        return destination("build",result)
    return command_page(request,p,{"new":"Build oluştur","edit":"Build bilgileri","retire":"Build’i emekliye ayır"}[mode],
        fields,save,link(b.version_label,"build",pk) if b else link("Build arşivi","builds"),
        initial={k:getattr(b,k) for k in fields} if b else None,confirm="Yeni kullanımı kapatılsın mı?" if mode=="retire" else None)

@screen("releases",TEAM)
def release_list(request):
    scope=projects(request)
    return worklist(request,"Yayınlar",Release.objects.filter(project__in=scope).select_related("project","candidate_build"),
        ["Yayın","Proje","Aday","Durum","Hedef"],lambda r:[link(r.name,"release",r.pk),r.project.name,
        r.candidate_build.version_label if r.candidate_build else None,label(r.state),r.target_date],"name","name",
        {"project":project_filter(scope)},{"project":"project_id"},actions=[link("Aday build seç","builds")] if request.studio.role in MANAGERS else [])

@screen("releases",TEAM)
def release_detail(request,pk):
    r=record(request,Release,pk)
    actions=[]
    if r.state in ("preparing","ready") and r.project.state!="archived" and request.studio.role in MANAGERS:
        actions=[link("Adayı değiştir","release_candidate",pk),link("Kontrol ekle","check_new",pk),link("Durumu değiştir","release_state",pk)]
    facts=[("Platform",r.platform),("Aday",r.candidate_build.version_label if r.candidate_build else None),("Durum",label(r.state)),("Hedef",r.target_date)]
    if request.studio.role in MANAGERS:
        report=next(row for row in readiness(request.user,r.organization_id,r.project_id) if row["id"]==pk)
        facts+= [("Hazırlık engelleri"," · ".join(report["blockers"]) or "Engel yok"),("Kritik",report["critical"]),("Engelleyici",report["blocker"])]
        actions.append(link("Hazırlık raporu","release_report",r.project_id))
    def row(c):
        editable=r.state in ("preparing","ready") and r.project.state!="archived" and (request.studio.role in MANAGERS or c.owner_member_id in (None,request.studio.pk))
        return [link(c.title,"check_edit",c.pk) if editable else c.title,label(c.category),"Zorunlu" if c.required else "Opsiyonel",
            label(c.state),"Eski build’e ait" if c.stale else None,c.owner_member.user.full_name if c.owner_member else None,c.due_date,
            c.evidence_build.version_label if c.evidence_build else None,{"label":c.evidence_file.name,"url":c.evidence_file.external_url} if c.evidence_file and not c.evidence_file.archived_at else None,c.waiver_reason]
    return worklist(request,r.name,ReleaseCheck.objects.filter(release=r).select_related("owner_member__user","evidence_file","evidence_build"),
        ["Kontrol","Kategori","Tür","Durum","Kanıt geçerliliği","Sorumlu","Hedef","Build","Dosya","Muafiyet gerekçesi"],row,"title","title",facts=facts,actions=actions)

@screen("releases",TEAM,write=True)
def release_form(request,pk,mode):
    if mode!="check" and request.studio.role not in MANAGERS: raise PermissionDenied
    b=record(request,Build,pk) if mode=="new" else None
    c=record(request,ReleaseCheck,pk,"release__project") if mode=="check" else None
    r=None if b else c.release if c else record(request,Release,pk)
    p=b.project if b else r.project
    cmd=commands(request,p)
    if r and r.state in ("released","cancelled"): raise PermissionDenied
    if c and request.studio.role=="member" and c.owner_member_id not in (None,request.studio.pk): raise PermissionDenied
    available=builds(p).filter(platform=b.platform if b else r.platform)
    initial={}
    if b:
        fields={"name":forms.CharField(label="Yayın adı",max_length=255),"target_date":day("Hedef tarih",False),
          "correction_of":select("Düzeltilen yayın",Release.objects.filter(project=p,platform=b.platform,state="released"),"name",False),"reason":field("Düzeltme gerekçesi",False)}
    elif mode=="candidate": fields={"build_id":select("Yeni aday",available,"version_label")}
    elif mode=="state":
        fields={"state":enum("Yeni durum",["ready","cancelled"] if r.state=="preparing" else ["preparing","released","cancelled"]),
            "store_url":forms.URLField(label="Mağaza bağlantısı",required=False)}
    elif mode=="add":
        fields={"title":forms.CharField(label="Kontrol maddesi"),"category":enum("Kategori","technical functional visual_audio language monetization operations platform".split()),
            "required":forms.BooleanField(label="Zorunlu",required=False),"owner_id":select("Sorumlu",owners(p),"user__full_name",False),"due_date":day("Hedef tarih",False)}
        initial={"required":True}
    else:
        fields={"state":enum("Durum",["todo","done","waived"] if request.studio.role in MANAGERS else ["todo","done"]),
            "build_id":select("Kanıt build’i",available,"version_label",False),"file_id":select("Kanıt dosyası",files(request,p),"name",False),"reason":field("Muafiyet gerekçesi",False)}
    def save(key,v):
        for k in ("correction_of","owner_id","build_id","file_id"):
            if k in v and not v[k]: v[k]=None
        if b:return destination("release",cmd.new_release(key,b.platform,candidate_id=b.pk,**v))
        action={"candidate":cmd.candidate,"state":cmd.release_state,"add":cmd.add_check,"check":cmd.check_state}[mode]
        action(key,pk,**v)
        return reverse("release",args=[r.pk])
    title={"new":"Yayın hazırla","candidate":"Aday build’i değiştir","state":"Yayın durumu","add":"Kontrol ekle","check":"Kontrol sonucu"}[mode]
    return command_page(request,p,title,fields,save,link(b.version_label,"build",pk) if b else link(r.name,"release",r.pk),initial=initial,
        confirm={"candidate":"Aday değiştiğinde eski teknik kanıtlar yeniden incelenir. Devam edilsin mi?","state":"Yayın durumu değiştirilsin mi?","check":"Kontrol sonucu kaydedilsin mi?"}.get(mode))
