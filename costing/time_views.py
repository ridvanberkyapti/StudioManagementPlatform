from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.urls import reverse

from common.services import audit_history
from core.models import Membership, Task
from core.task_views import project_picker
from django.utils.formats import number_format
from core.templatetags.studio import format_tr_date, state_label as label
from core.work_queries import TASK_ROLES, filtered, project_filter, project_for, projects, search
from core.workspace import CommandForm, ListFilter, allow_open, choice, choices, day, form_data, link, listing, options, posted, screen, show, today
from costing.models import TimeStatus
from costing.services import decide, save_time, submit_time
from costing.work_forms import TimeForm
from costing.work_queries import save_once, time_rows, with_rate


READ=("admin","finance","project_manager","member")
REVIEW=("admin","project_manager")


@screen("times",READ)
def times(request,review=False):
    if review and request.studio.role not in (*REVIEW,"finance"):
        raise PermissionDenied
    rows=time_rows(request)
    fields={"project":project_filter(projects(request)),"start":day("Başlangıç",False),"end":day("Bitiş",False),
            "task":choice("Görev",options(Task.objects.filter(pk__in=rows.values("task_id")),"title"),required=False)}
    if request.studio.role!="member":
        fields["employee"]=choice("Çalışan",options(Membership.objects.filter(pk__in=rows.values("member_id")),"user__full_name"),required=False)
    if not review:
        fields["status"]=choice("Durum",choices(TimeStatus),required=False)
    if request.studio.role!="member":
        rows=with_rate(rows)
        fields["rate"]=choice("Tarife",[("missing","Eksik tarife")],required=False)
    filters=ListFilter(request,fields,[("-work_date","En yeni"),("work_date","En eski"),("minutes","Süre")])
    v=filters.values
    rows=filtered(rows,v,{"project":"project_id","employee":"member_id","task":"task_id","start":"work_date__gte","end":"work_date__lte","status":"status"})
    if review:
        rows=rows.filter(status="submitted")
    if v.get("rate"):
        rows=rows.exclude(status="approved").filter(has_rate=False)
    total=rows.aggregate(total=Sum("minutes"))["total"] or 0 if not filters.errors else 0
    cols=["Tarih","Proje","Görev","Çalışan","Süre (dk)","Açıklama","Durum"]
    if review:
        cols.append("Tarife")
    def row(t):
        cells=[link(format_tr_date(t["work_date"]),"time",t["pk"]),link(t["project__name"],"project",t["project_id"]),
               t["task__title"],t["member__user__full_name"],t["minutes"],t["note"],label(t["status"])]
        return cells+(["Mevcut" if t["has_rate"] else "Tarife eksik"] if review else [])
    actions=[]
    if request.studio.role in TASK_ROLES:
        actions.append(link("Süre gir","time_pick"))
    if not review and request.studio.role!="member":
        actions.append(link("Onay merkezi","reviews"))
    total_mins = number_format(total, decimal_pos=0, use_l10n=True, force_grouping=True)
    total_hours = number_format(total / 60, decimal_pos=1, use_l10n=True, force_grouping=True)
    return listing(request,"Zaman onay merkezi" if review else "Çalışma kayıtları",rows,filters,
                   v.get("sort") or "-work_date",cols,row,actions=actions,summary=f"Filtrelenen kayıtların toplamı · {total_mins} dk ({total_hours} sa)")


@screen("times",TASK_ROLES)
def time_pick(request):
    return project_picker(request,"Çalışma kaydı için proje","time_create",projects(request).exclude(state="archived"))


@screen("times",READ)
def time_detail(request,pk):
    t=get_object_or_404(time_rows(request),pk=pk)
    actor=request.studio
    actions=[]
    if t["project__state"]!="archived":
        if t["member_id"]==actor.pk and t["status"] in ("draft","returned"):
            actions.extend([link("Düzenle","time_edit",pk),link("Onaya gönder","time_action",pk,"submit")])
        if actor.role in REVIEW and t["status"]=="submitted":
            actions.extend([link("Onayla","time_action",pk,"approve"),link("İade et","time_action",pk,"return")])
        if actor.role in REVIEW and t["status"]=="approved":
            actions.append(link("Gerekçeli düzelt","time_action",pk,"correct"))
    facts=[("Çalışan",t["member__user__full_name"]),("Tarih",t["work_date"]),("Görev",t["task__title"]),
           ("Süre (dk)",t["minutes"]),("Durum",label(t["status"])),("Açıklama",t["note"] or None),("İade gerekçesi",t["return_reason"])]
    history=[]
    if actor.role in ("admin","finance"):
        history=[[e.happened_at,e.before_json.get("minutes"),e.after_json.get("minutes"),e.reason] for e in
                 audit_history(request.user,actor.organization_id,"time_entry",pk).filter(action="time.correct").order_by("-happened_at")[:25]]
    return show(request,"Çalışma kaydı",facts=facts,actions=actions,trail=[link("Çalışma kayıtları","times"),link(t["project__name"],"project",t["project_id"])],
                columns=["Düzeltme tarihi","Önceki süre (dk)","Yeni süre (dk)","Gerekçe"] if history else [],rows=history)


@screen("times",TASK_ROLES,write=True)
def time_form(request,project_id=None,pk=None):
    actor=request.studio
    t=get_object_or_404(time_rows(request),pk=pk,member=actor) if pk else None
    p=project_for(request,t["project_id"] if t else project_id)
    allow_open(p)
    if t and t["status"] not in ("draft","returned"):
        raise PermissionDenied
    initial={k:t[k] for k in ("work_date","minutes","task_id","note")} if t else {"work_date":today(request)}
    form=TimeForm(form_data(request),p,request.user,initial=initial)
    def save(key,values):
        values["task_id"]=values["task_id"] or None
        result=save_once(request,"ui.save_time",key,[p.pk,pk,values],lambda:save_time(
            request.user,actor.organization_id,p.pk,entry_id=pk,**values))
        return reverse("time",args=[result])
    return posted(request,"Süre gir" if not pk else "Çalışma kaydını düzenle",form,save,reverse("times"),trail=[link(p.name,"project",p.pk)])


@screen("times",TASK_ROLES,write=True)
def time_action(request,pk,action):
    t=get_object_or_404(time_rows(request),pk=pk)
    actor=request.studio
    titles={"submit":"Onaya gönder","approve":"Çalışmayı onayla","return":"Çalışmayı iade et","correct":"Onaylı süreyi düzelt"}
    if action not in titles or t["project__state"]=="archived":
        raise PermissionDenied
    if action=="submit" and t["member_id"]!=actor.pk or action!="submit" and actor.role not in REVIEW:
        raise PermissionDenied
    form=CommandForm(form_data(request))
    if action in ("return","correct"):
        form.fields["reason"]=forms.CharField(label="Gerekçe",max_length=2000,widget=forms.Textarea(attrs={"rows":2}))
    if action=="correct":
        form.fields["corrected_minutes"]=forms.IntegerField(label="Yeni süre (dk)",min_value=1,max_value=1440)
    def save(key,values):
        if action=="submit":
            def submit():
                submit_time(request.user,actor.organization_id,t["project_id"],pk)
                return pk
            save_once(request,"ui.submit_time",key,[pk],submit)
        else:
            decide(request.user,actor.organization_id,pk,"time."+action,key,**values)
        return reverse("time",args=[pk])
    return posted(request,titles[action],form,save,reverse("time",args=[pk]),confirm=titles[action]+" işlemi uygulansın mı?",
                  facts=[("Çalışan",t["member__user__full_name"]),("Mevcut süre (dk)",t["minutes"]),("Durum",label(t["status"]))],
                  trail=[link(t["project__name"],"project",t["project_id"]),link("Çalışma kaydı","time",pk)])
