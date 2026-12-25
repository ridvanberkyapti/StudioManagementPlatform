from django import forms
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.db.models import Case, Count, F, Q, When
from django.shortcuts import get_object_or_404
from django.urls import reverse

from core.access import accessible_tasks, financial_projects
from core.choices import Platform, ProjectKind, ProjectState
from core.management_services import ProjectSetup
from core.models import Membership, Party, ProjectMember
from core.templatetags.studio import state_label as label
from core.work_forms import AssignmentForm, PlatformForm, ProjectForm
from core.work_queries import PROJECT_READ, TASK_ROLES, filtered, project_for, project_team_links, projects, search
from core.workspace import CommandForm, ListFilter, allow_open, choice, choices, day, form_data, link, listing, options, posted, screen, show, today
from costing.reports import project_costs


TRANSITIONS={"idea":["planned"],"planned":["active"],"active":["paused","completed"],
             "paused":["active"],"completed":["active","archived"],"archived":[]}


@screen("projects",PROJECT_READ)
def project_list(request):
    rows=projects(request)
    managers=Membership.objects.filter(pk__in=rows.values("manager_member_id"))
    clients=Party.objects.filter(pk__in=rows.values("client_party_id"))
    fields={"q":search("Proje adı veya kodu"),"kind":choice("Tür",choices(ProjectKind),required=False),
        "state":choice("Durum",choices(ProjectState),required=False),"manager":choice("Yönetici",options(managers,"user__full_name"),required=False),
        "customer":choice("Müşteri",options(clients,"name"),required=False),"platform":choice("Platform",choices(Platform),required=False),
        "start":day("Başlangıç (en erken)",False),"end":day("Hedef (en geç)",False)}
    filters=ListFilter(request,fields,[("name","Ad"),("code","Kod"),("target_date","Hedef tarihi")])
    v=filters.values
    if v.get("q"):
        rows=rows.filter(Q(name__icontains=v["q"])|Q(code__icontains=v["q"]))
    rows=filtered(rows,v,{"kind":"kind","state":"state","manager":"manager_member_id","customer":"client_party_id",
                           "platform":"projectplatform__platform","start":"start_date__gte","end":"target_date__lte"})
    rows=rows.select_related("client_party","manager_member__user","cover").defer("cover__image_bytes").prefetch_related("projectplatform_set")
    columns=["Proje","Kod","Tür","Durum","Yönetici","Müşteri","Platformlar","Başlangıç","Hedef"]
    finance=request.workspace["show_costs"]
    if finance:
        rows=rows.annotate(visible_budget=Case(When(pk__in=financial_projects(request.user,request.studio.organization_id),then=F("budget_base"))))
        columns.append("Bütçe · "+request.studio.organization.base_currency)
    from integrations.covers import resolve_project_cover
    def row(p):
        try:
            cov = p.cover
        except ObjectDoesNotExist:
            cov = None
        cover_url, cover_tone = resolve_project_cover(p.pk, p.code, cover_obj=cov)
        proj_cell = link(p.name, "project", p.pk)
        if cover_url:
            proj_cell["cover_url"] = cover_url
            proj_cell["cover_tone"] = cover_tone
        cells=[proj_cell,p.code,label(p.kind),label(p.state),p.manager_member.user.full_name,
               p.client_party.name if p.client_party else None,", ".join(label(x.platform) for x in p.projectplatform_set.all()) or None,p.start_date,p.target_date]
        return cells+[p.visible_budget] if finance else cells
    return listing(request,"Projeler",rows,filters,v.get("sort") or "name",columns,row,
                   actions=[link("Proje oluştur","project_create")] if request.studio.role=="admin" else [])


@screen("projects",PROJECT_READ)
def project(request,pk):
    p=project_for(request,pk)
    role=request.studio.role
    facts=[("Kod",p.code),("Tür",label(p.kind)),("Durum",label(p.state)),("Yönetici",p.manager_member.user.full_name),
           ("Müşteri",p.client_party.name if p.client_party else None),("Başlangıç",p.start_date),("Hedef",p.target_date),
           ("Platformlar",", ".join(label(v) for v in p.projectplatform_set.order_by("platform").values_list("platform",flat=True)) or None)]
    if role in TASK_ROLES:
        count=accessible_tasks(request.user,p.organization_id).filter(project=p).aggregate(total=Count("pk"),
            late=Count("pk",filter=Q(due_date__lt=today(request))&~Q(status__in=("done","cancelled"))))
        facts.extend([("Yetkili görevler",count["total"]),("Geciken görevler",count["late"])])
    financial = financial_projects(request.user,p.organization_id).filter(pk=pk).exists()
    if financial:
        report=project_costs(request.user,p.organization_id,pk)[0]
        facts.extend([("Bütçe · "+p.organization.base_currency,report["budget_base"]),
                      ("Gerçekleşen · "+p.organization.base_currency,report["actual"])])
    actions=[]
    if p.state!="archived":
        if role in ("admin","project_manager"):
            actions.append(link("Projeyi düzenle","project_edit",pk))
        if role in ("admin","project_manager"):
            actions.extend([link("Durumu değiştir","project_state",pk),link("Platformları yönet","platforms",pk),
                            link("Görev oluştur","task_create",pk)])
        if role in TASK_ROLES:
            actions.append(link("Süre gir","time_create",pk))
    tabs, groups = project_team_links(request, p, financial=financial)
    from integrations.covers import resolve_project_cover
    from integrations.models import ProjectCover
    cov = ProjectCover.objects.filter(project=p, organization_id=p.organization_id).defer("image_bytes").first()
    cover_url, cover_tone = resolve_project_cover(p.pk, p.code, cover_obj=cov)
    can_edit_cover = p.state != "archived" and role in ("admin", "project_manager")
    return show(request,p.name,facts=facts,actions=actions,project_key=p.pk,tabs=tabs,
                project_cover_url=cover_url,project_cover_tone=cover_tone,
                can_edit_cover=can_edit_cover,has_custom_cover=bool(cov),
                cover_upload_url=reverse("project_cover_upload",args=[p.pk]),
                cover_delete_url=reverse("project_cover_delete",args=[p.pk]),
                project_tools=[group for group in groups if group["items"]],
                trail=[link("Projeler","projects")],description="Arşivlenmiş proje · salt okunur" if p.state=="archived" else None)


@screen("projects",("admin","project_manager"),write=True)
def project_form(request,pk=None):
    p=project_for(request,pk) if pk else None
    org=request.studio.organization_id
    if request.studio.role=="project_manager":
        if not p:
            raise PermissionDenied
        allow_open(p)
        schedule=CommandForm(form_data(request),initial={k:getattr(p,k) for k in ("name","start_date","target_date")})
        schedule.fields.update(name=forms.CharField(label="Proje adı",max_length=255),
                               start_date=day("Başlangıç tarihi",False),target_date=day("Hedef tarih",False))
        def update(key,values):
            from django.core.exceptions import ValidationError
            if values["start_date"] and values["target_date"] and values["target_date"]<values["start_date"]:
                raise ValidationError("Hedef tarih başlangıçtan önce olamaz.")
            ProjectSetup(request.user,org).edit_schedule(pk,key,**values)
            return reverse("project",args=[pk])
        return posted(request,"Projeyi düzenle",schedule,update,reverse("project",args=[pk]),trail=[link(p.name,"project",pk)])
    initial={}
    if p:
        allow_open(p)
        initial={k:getattr(p,k) for k in ("code","name","kind","start_date","target_date","client_party_id","budget_base","remaining_estimate_base")}
        initial["manager_id"]=p.manager_member_id
    form=ProjectForm(form_data(request),org,edit=bool(pk),initial=initial)
    for field in ("budget_base", "remaining_estimate_base"):
        form.fields[field].label += " · " + request.studio.organization.base_currency
    def save(key,values):
        service=ProjectSetup(request.user,org)
        target=service.edit(pk,key,**values) if pk else service.create_project(key,**values)
        return reverse("project",args=[target])
    return posted(request,"Projeyi düzenle" if pk else "Proje oluştur",form,save,
        reverse("project",args=[pk]) if pk else reverse("projects"),trail=[link("Projeler","projects")],
        description=None if pk else "Yeni proje fikir durumunda açılır.")


@screen("projects",("admin","project_manager"),write=True)
def project_state(request,pk):
    p=project_for(request,pk)
    allow_open(p)
    form=CommandForm(form_data(request))
    form.fields["state"]=choice("Yeni durum",[(s,label(s)) for s in TRANSITIONS[p.state]])
    form.fields["reason"]=forms.CharField(label="Yeniden açma gerekçesi",required=False,max_length=1000)
    def save(key,values):
        ProjectSetup(request.user,p.organization_id).transition(pk,values["state"],key,reason=values["reason"])
        return reverse("project",args=[pk])
    return posted(request,"Proje durumu",form,save,reverse("project",args=[pk]),confirm="Proje durumu değiştirilsin mi?",
                  facts=[("Mevcut durum",label(p.state))],trail=[link(p.name,"project",pk)])


@screen("projects",("admin","project_manager"),write=True)
def platforms(request,pk):
    p=project_for(request,pk)
    allow_open(p)
    form=PlatformForm(form_data(request),initial={"platforms":list(p.projectplatform_set.values_list("platform",flat=True))})
    def save(key,values):
        ProjectSetup(request.user,p.organization_id).platforms(pk,key,values["platforms"])
        return reverse("project",args=[pk])
    return posted(request,"Proje platformları",form,save,reverse("project",args=[pk]),trail=[link(p.name,"project",pk)])


@screen("projects",("admin","project_manager"))
def project_team(request,pk):
    p=project_for(request,pk)
    rows=ProjectMember.objects.filter(project=p).select_related("member__user")
    f=ListFilter(request,{"q":search("Üye ara")},[("member__user__full_name","Ad soyad"),("project_role","Proje rolü")])
    rows=filtered(rows,f.values,{"q":"member__user__full_name__icontains"})
    admin=request.studio.role=="admin" and p.state!="archived"
    show_rates=financial_projects(request.user,p.organization_id).filter(pk=pk).exists()
    def rate_cell(x):
        if show_rates and x.member.active and x.project_role in ("member","manager") and x.member.role not in ("client","tester"):
            return link("Tarife geçmişi","project_rates",pk,x.member_id)
        return None
    return listing(request,"Proje ekibi",rows,f,f.values.get("sort") or "member__user__full_name",
        ["Üye","Organizasyon rolü","Proje rolü","Finans erişimi"]+(["Tarifeler"] if show_rates else []),lambda x:[
            link(x.member.user.full_name,"team_edit",pk,x.pk) if admin else x.member.user.full_name,
            label(x.member.role),label(x.project_role),"Var" if x.finance_access else "Yok"]+([rate_cell(x)] if show_rates else []),
        actions=[link("Üye ata","team_add",pk)] if admin else [],trail=[link(p.name,"project",pk)])


@screen("projects",("admin",),write=True)
def team_form(request,pk,assignment=None):
    p=project_for(request,pk)
    allow_open(p)
    row=get_object_or_404(ProjectMember,pk=assignment,project=p) if assignment else None
    initial={k:getattr(row,k) for k in ("member_id","project_role","finance_access")} if row else {}
    form=AssignmentForm(form_data(request),p,row,initial=initial)
    def save(key,values):
        ProjectSetup(request.user,p.organization_id).assign(pk,key,assignment=assignment,**values)
        return reverse("project_team",args=[pk])
    return posted(request,"Proje üyeliği",form,save,reverse("project_team",args=[pk]),
                  confirm="Proje yetkileri kaydedilsin mi?",trail=[link(p.name,"project",pk)])
