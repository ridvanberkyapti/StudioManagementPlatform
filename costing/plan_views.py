from datetime import date, timedelta

from django.core.exceptions import PermissionDenied
from django.urls import reverse

from core.task_views import project_picker
from core.templatetags.studio import format_tr_date
from core.work_queries import filtered, project_filter, project_for, projects
from core.workspace import ListFilter, allow_open, day, form_data, link, listing, page_links, posted, screen, show, today
from costing.finance_views import exports
from costing.models import Allocation
from costing.reports import capacity_page
from costing.services import set_allocation, set_capacity
from costing.work_forms import PlanForm
from costing.work_queries import save_once


READ=("admin","finance","project_manager","member")


def monday(request):
    local=today(request)
    return local-timedelta(days=local.weekday())


@screen("team",READ)
def capacity(request):
    f=ListFilter(request,{"week":day("Hafta başlangıcı",False)},[("name","Çalışan"),("planned","Atanan saat"),("excess","Kapasite aşımı")])
    week=f.values.get("week") or monday(request)
    f.fields["week"].widget.attrs["placeholder"]=week.isoformat()
    if week.weekday()!=0:
        f.add_error("week","Hafta pazartesi başlamalıdır.")
    cols=["Çalışan","Kapasite (sa)","Planlanan (sa)","Boş (sa)","Aşım (sa)","Doluluk (%)","Görev tahmini (dk)","Plan durumu"]
    rows=[]
    page=None
    if not f.errors:
        page,report=capacity_page(request.user,request.studio.organization_id,week,request.GET.get("page"),f.values.get("page_size") or 25,f.values.get("sort") or "name")
        for r in report:
            status="Kısmi proje kapsamı" if r["partial_scope"] else (
                "Kapasite tanımsız" if r["available_hours"] is None else ("Kapasite aşıldı" if r["excess_hours"] else "Kapasite içinde"))
            rows.append([r[k] for k in ("full_name","available_hours","planned_hours","free_hours","excess_hours","utilization_pct","task_minutes")]+[status])
    actions=[link("Kapasite tanımla","capacity_edit",week=week)] if request.studio.role=="admin" else []
    if request.studio.role in ("admin","project_manager"):
        actions.append(link("Atama yap","allocation_pick",week=week))
    related=[]
    if week >= date.min + timedelta(weeks=1):
        related.append(link("Önceki hafta","team",week=week-timedelta(weeks=1)))
    if week <= date.max - timedelta(weeks=1):
        related.append(link("Sonraki hafta","team",week=week+timedelta(weeks=1)))
    related.append(link("Proje atamaları","allocations",week=week))
    if request.studio.role!="member" and not f.errors:
        related+=exports(request.studio.organization_id,"capacity",week=week)
    return show(request,"Haftalık kapasite",filters=f,columns=cols,rows=rows,page=page_links(page) if page else None,
                actions=actions,related=related,summary=f"{format_tr_date(week)} haftası · Görev tahminleri atama toplamına dahil edilmez.")


@screen("team",READ)
def allocations(request):
    actor=request.studio
    scope=projects(request)
    rows=Allocation.objects.filter(project__in=scope,organization_id=actor.organization_id).select_related("project","member__user")
    if actor.role=="member":
        rows=rows.filter(member=actor)
    f=ListFilter(request,{"project":project_filter(scope),"week":day("Hafta başlangıcı",False)},
                 [("-week_start","En yeni"),("member__user__full_name","Çalışan"),("planned_hours","Atama saati")])
    if f.values.get("week") and f.values["week"].weekday()!=0:
        f.add_error("week","Hafta pazartesi başlamalıdır.")
    rows=filtered(rows,f.values,{"project":"project_id","week":"week_start"})
    def row(a):
        name=a.member.user.full_name
        if actor.role in ("admin","project_manager") and a.project.state!="archived":
            name=link(name,"allocation_edit",a.project_id,week=a.week_start,member=a.member_id)
        return [name,link(a.project.code,"project",a.project_id),a.week_start,a.planned_hours,a.override_reason or None]
    return listing(request,"Proje atamaları",rows,f,f.values.get("sort") or "-week_start",["Çalışan","Proje","Hafta","Atama (sa)","Aşım gerekçesi"],row,
        actions=[link("Atama yap","allocation_pick")] if actor.role in ("admin","project_manager") else [],trail=[link("Haftalık kapasite","team")])


@screen("team",("admin","project_manager"))
def allocation_pick(request):
    return project_picker(request,"Atama için proje","allocation_edit",projects(request).exclude(state="archived"),select_week=True)


@screen("team",("admin","project_manager"),write=True)
def plan_form(request,pk=None):
    actor=request.studio
    p=project_for(request,pk) if pk else None
    if p:
        allow_open(p)
    elif actor.role!="admin":
        raise PermissionDenied
    initial={"week_start":request.GET.get("week") or monday(request),"member_id":request.GET.get("member")}
    if p and request.GET.get("member") and request.GET.get("week"):
        # Validate the URL values before using them in any lookup.
        from django import forms
        from django.core.exceptions import ValidationError
        try:
            member_id=forms.UUIDField().clean(initial["member_id"])
            week=forms.DateField().clean(initial["week_start"])
        except ValidationError:
            raise PermissionDenied from None
        current=Allocation.objects.filter(project=p,member_id=member_id,week_start=week).first()
        if current:
            initial.update(hours=current.planned_hours,reason=current.override_reason)
    form=PlanForm(form_data(request),actor.organization_id,p,initial=initial)
    def save(key,v):
        args=(request.user,actor.organization_id,v["member_id"])
        if p:
            save_once(request,"ui.allocation",key,[pk,v],lambda:set_allocation(*args,p.pk,v["week_start"],v["hours"],reason=v["reason"] or None))
        else:
            save_once(request,"ui.capacity",key,v,lambda:set_capacity(*args,v["week_start"],v["hours"]))
        return reverse("team",query={"week":v["week_start"]})
    return posted(request,"Haftalık proje ataması" if p else "Haftalık kapasite tanımla",form,save,reverse("team"),
        trail=[link(p.name,"project",p.pk)] if p else [link("Haftalık kapasite","team")],
        description="Aynı kişi ve hafta için mevcut plan güncellenir.")
