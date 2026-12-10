from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import reverse

from core.access import accessible_tasks
from core.choices import Priority, TaskStatus
from core.models import Membership
from core.services import ProjectWorkflow
from core.templatetags.studio import state_label as label
from core.work_forms import TaskForm
from core.work_queries import TASK_ROLES, filtered, project_filter, project_for, projects, search
from core.workspace import ListFilter, allow_open, choice, choices, day, form_data, link, listing, options, posted, screen, show, today


@screen("tasks",TASK_ROLES)
def tasks(request):
    rows=accessible_tasks(request.user,request.studio.organization_id)
    owners=Membership.objects.filter(pk__in=rows.values("owner_member_id"))
    f=ListFilter(request,{"q":search("Görev ara"),"project":project_filter(projects(request)),
        "owner":choice("Sorumlu",options(owners,"user__full_name"),required=False),
        "status":choice("Durum",choices(TaskStatus),required=False),"priority":choice("Öncelik",choices(Priority),required=False),
        "due":day("Hedef tarih",False),"queue":choice("Görünüm",[("open","Açık görevler"),("late","Gecikenler")],required=False)},
        [("due_date","Hedef tarih"),("title","Başlık"),("status","Durum")])
    v=f.values
    rows=filtered(rows,v,{"q":"title__icontains","project":"project_id","owner":"owner_member_id","priority":"priority","status":"status","due":"due_date"})
    if v.get("queue"):
        rows=rows.exclude(status__in=("done","cancelled"))
        if v["queue"]=="late":
            rows=rows.filter(due_date__lt=today(request))
    rows=rows.select_related("project","owner_member__user")
    return listing(request,"Görevler",rows,f,v.get("sort") or "due_date",["Görev","Proje","Sorumlu","Durum","Öncelik","Hedef","Tahmin (dk)"],
        lambda t:[link(t.title,"task",t.pk),link(t.project.code,"project",t.project_id),
        t.owner_member.user.full_name if t.owner_member else None,label(t.status),label(t.priority),t.due_date,t.estimate_minutes],
        actions=[link("Görev oluştur","task_pick")] if request.studio.role!="member" else [])


@screen("tasks",TASK_ROLES)
def task(request,pk):
    t=get_object_or_404(accessible_tasks(request.user,request.studio.organization_id).select_related("project","owner_member__user"),pk=pk)
    facts=[("Proje",t.project.name),("Durum",label(t.status)),("Öncelik",label(t.priority)),("Hedef",t.due_date),
           ("Sorumlu",t.owner_member.user.full_name if t.owner_member else None),("Tahmin (dk)",t.estimate_minutes),("Engel",t.blocked_reason or None)]
    if request.studio.role in ("admin","project_manager"):
        facts.extend([("Teslimat",t.deliverable.title if t.deliverable_id else None),("Ek iş",t.change_request.title if t.change_request_id else None)])
    return show(request,t.title,facts=facts,trail=[link("Görevler","tasks"),link(t.project.name,"project",t.project_id)],
                actions=[link("Görevi düzenle","task_edit",t.pk)] if t.project.state!="archived" else [])


@screen("tasks",TASK_ROLES,write=True)
def task_form(request,project_id=None,pk=None):
    org=request.studio.organization_id
    t=get_object_or_404(accessible_tasks(request.user,org),pk=pk) if pk else None
    p=project_for(request,t.project_id if t else project_id)
    allow_open(p)
    if not t and request.studio.role=="member":
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    initial={k:getattr(t,k) for k in ("title","status","priority","due_date","estimate_minutes","owner_member_id","deliverable_id","change_request_id","blocked_reason")} if t else {"status":"todo","priority":"normal"}
    form=TaskForm(form_data(request),p,request.studio.role,initial=initial)
    def save(key,values):
        result=ProjectWorkflow(request.user,org).save_task(p.pk,key,task_id=pk,**values)
        return reverse("task",args=[result])
    return posted(request,"Görevi düzenle" if t else "Görev oluştur",form,save,
                  reverse("task",args=[pk]) if t else reverse("project",args=[p.pk]),
                  trail=[link(p.name,"project",p.pk)],confirm="Görev değişiklikleri kaydedilsin mi?")


def project_picker(request, title, target, rows, *, select_week=False):
    fields = {"q": search("Proje adı veya kodu")}
    if select_week:
        fields["week"] = day("Plan haftası", False)
    f=ListFilter(request,fields,[("code","Kod"),("name","Ad")])
    query = {"week": f.values["week"]} if f.values.get("week") else {}
    if f.values.get("q"):
        rows=rows.filter(Q(name__icontains=f.values["q"])|Q(code__icontains=f.values["q"]))
    return listing(request,title,rows,f,f.values.get("sort") or "code",["Proje seç","Kod","Durum"],
                   lambda p:[link(p.name,target,p.pk,**query),p.code,label(p.state)])


@screen("tasks",("admin","project_manager"))
def task_pick(request):
    return project_picker(request,"Görev oluşturulacak proje","task_create",projects(request).exclude(state="archived"))
