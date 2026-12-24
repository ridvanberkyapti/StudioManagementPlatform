from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import reverse

from core.task_views import project_picker
from core.templatetags.studio import format_tr_money, state_label as label
from core.work_queries import filtered, project_filter, search
from core.workspace import CommandForm, ListFilter, allow_open, choice, choices, day, form_data, link, listing, options, posted, screen, show, today
from costing.models import CostRate, Expense, ExpenseStatus, ExpenseType
from costing.reports import project_costs
from costing.services import decide, rates_for_member, save_expense, set_rate
from costing.work_forms import ExpenseForm, RateForm, staff
from costing.work_queries import finance_scope, financial_project, save_once


FINANCE=("admin","finance")
REPORT=(*FINANCE,"project_manager")


@screen("costs",REPORT)
def project_rates(request,pk,employee):
    p=financial_project(request,pk)
    from core.work_forms import team
    target=get_object_or_404(team(p).select_related("user"),pk=employee)
    rows=rates_for_member(request.user,p.organization_id,employee,project_id=pk)
    f=ListFilter(request,{"date":day("Geçerli olduğu tarih",False)},[("-valid_from","En yeni"),("valid_from","En eski")])
    if f.values.get("date"):
        rows=rows.filter(valid_from__lte=f.values["date"]).filter(Q(valid_to__isnull=True)|Q(valid_to__gt=f.values["date"]))
    return listing(request,target.user.full_name+" · Tarifeler",rows,f,f.values.get("sort") or "-valid_from",
        ["Başlangıç","Bitiş (hariç)","Saatlik maliyet · "+request.studio.organization.base_currency],
        lambda r:[r.valid_from,r.valid_to or "Açık uçlu",r.hourly_base],trail=[link(p.name,"project",pk)])


@screen("rates",FINANCE)
def rates(request):
    org=request.studio.organization_id
    f=ListFilter(request,{"employee":choice("Çalışan",options(staff(org),"user__full_name"),required=False),
        "date":day("Geçerli olduğu tarih",False)},[("-valid_from","En yeni"),("valid_from","En eski"),("member__user__full_name","Çalışan")])
    rows=CostRate.objects.filter(organization_id=org).select_related("member__user")
    rows=filtered(rows,f.values,{"employee":"member_id","date":"valid_from__lte"})
    if f.values.get("date"):
        rows=rows.filter(Q(valid_to__gt=f.values["date"])|Q(valid_to__isnull=True))
    return listing(request,"Maliyet tarifeleri",rows,f,f.values.get("sort") or "-valid_from",
        ["Çalışan","Başlangıç","Bitiş (hariç)","Saatlik maliyet · "+request.studio.organization.base_currency],
        lambda r:[link(r.member.user.full_name,"rate_edit",r.pk),r.valid_from,r.valid_to or "Açık uçlu",r.hourly_base],
        actions=[link("Tarife tanımla","rate_create")])


@screen("rates",FINANCE,write=True)
def rate_form(request,pk=None):
    org=request.studio.organization_id
    r=get_object_or_404(CostRate,organization_id=org,pk=pk) if pk else None
    initial={k:getattr(r,k) for k in ("member_id","hourly_base","valid_from","valid_to")} if r else {"valid_from":today(request)}
    form=RateForm(form_data(request),org,r.member_id if r else None,initial=initial)
    def save(key,v):
        save_once(request,"ui.rate",key,[pk,v],lambda:set_rate(request.user,org,rate_id=pk,**v))
        return reverse("rates")
    return posted(request,"Tarifeyi düzenle" if r else "Tarife tanımla",form,save,reverse("rates"),
                  trail=[link("Maliyet tarifeleri","rates")],description="Saatlik maliyet · "+request.studio.organization.base_currency)


@screen("expenses",REPORT)
def expenses(request):
    scope=finance_scope(request)
    if request.studio.role=="project_manager" and not scope.exists():
        raise PermissionDenied
    fields={"project":project_filter(scope),"q":search("Açıklama veya belge"),"state":choice("Durum",choices(ExpenseStatus),required=False),
            "kind":choice("Gider türü",choices(ExpenseType),required=False),"start":day("Başlangıç",False),"end":day("Bitiş",False)}
    f=ListFilter(request,fields,[("-incurred_on","En yeni"),("incurred_on","En eski"),("amount_base","Baz tutar")])
    rows=Expense.objects.filter(project__in=scope).select_related("project")
    if f.values.get("q"):
        rows=rows.filter(Q(description__icontains=f.values["q"])|Q(document_ref__icontains=f.values["q"]))
    rows=filtered(rows,f.values,{"project":"project_id","state":"status","kind":"expense_type","start":"incurred_on__gte","end":"incurred_on__lte"})
    return listing(request,"Dış giderler",rows,f,f.values.get("sort") or "-incurred_on",
        ["Açıklama","Proje","Gider türü","Tarih","Özgün tutar","Baz tutar · "+request.studio.organization.base_currency,"Durum"],
        lambda e:[link(e.description,"expense",e.pk),link(e.project.code,"project",e.project_id),label(e.expense_type),e.incurred_on,
        format_tr_money(e.amount_original, e.currency),e.amount_base,label(e.status)],actions=[link("Gider oluştur","expense_pick")])


@screen("expenses",REPORT)
def expense_pick(request):
    return project_picker(request,"Gider için proje","expense_create",finance_scope(request).exclude(state="archived"))


def expense_for(request,pk):
    return get_object_or_404(Expense.objects.filter(project__in=finance_scope(request)).select_related("project"),pk=pk)


@screen("expenses",REPORT)
def expense(request,pk):
    e=expense_for(request,pk)
    actions=[]
    if e.project.state!="archived":
        if e.status=="draft":
            actions.append(link("Taslağı düzenle","expense_edit",pk))
            if request.studio.role in FINANCE:
                actions.append(link("Gideri onayla","expense_action",pk,"approve"))
        if e.status!="void" and request.studio.role in FINANCE:
            actions.append(link("Gideri iptal et","expense_action",pk,"void"))
    return show(request,e.description,actions=actions,trail=[link("Dış giderler","expenses"),link(e.project.name,"project",e.project_id)],
        facts=[("Durum",label(e.status)),("Gider türü",label(e.expense_type)),("Gider tarihi",e.incurred_on),
               ("Belge",e.document_ref or None),("Özgün tutar",format_tr_money(e.amount_original, e.currency)),
               ("Kur",e.fx_rate),("Kur tarihi",e.fx_date),("Kaynak",e.fx_source),
               ("Baz tutar",format_tr_money(e.amount_base, request.studio.organization.base_currency)),("İptal gerekçesi",e.void_reason)])


@screen("expenses",REPORT,write=True)
def expense_form(request,project_id=None,pk=None):
    e=expense_for(request,pk) if pk else None
    p=e.project if e else financial_project(request,project_id)
    allow_open(p)
    if e and e.status!="draft":
        raise PermissionDenied
    initial={k:getattr(e,k) for k in ExpenseForm.base_fields if k!="request_id"} if e else dict(
        incurred_on=today(request),fx_date=today(request),currency=request.studio.organization.base_currency,fx_rate=1)
    form=ExpenseForm(form_data(request),initial=initial)
    def save(key,v):
        result=save_once(request,"ui.expense",key,[p.pk,pk,v],lambda:save_expense(
            request.user,p.organization_id,p.pk,expense_id=pk,**v))
        return reverse("expense",args=[result])
    return posted(request,"Taslak gider" if e else "Gider oluştur",form,save,reverse("expenses"),trail=[link(p.name,"project",p.pk)])


@screen("expenses",FINANCE,write=True)
def expense_action(request,pk,action):
    e=expense_for(request,pk)
    allow_open(e.project)
    if action not in ("approve","void"):
        raise PermissionDenied
    form=CommandForm(form_data(request))
    if action=="void":
        form.fields["reason"]=forms.CharField(label="İptal gerekçesi",max_length=2000)
    title="Gideri onayla" if action=="approve" else "Gideri iptal et"
    def save(key,v):
        decide(request.user,e.organization_id,pk,"expense."+action,key,**v)
        return reverse("expense",args=[pk])
    return posted(request,title,form,save,reverse("expense",args=[pk]),confirm=title+" işlemi uygulansın mı?",
                  facts=[("Gider",e.description),("Özgün tutar",format_tr_money(e.amount_original, e.currency))],
                  trail=[link(e.project.name,"project",e.project_id),link("Gider","expense",pk)])


def exports(org,report,**params):
    return [link(fmt.upper()+" indir","export_report",org,report,fmt,**params) for fmt in ("csv","pdf","xlsx","json","xml")]


@screen("costs",REPORT)
def costs(request):
    scope=finance_scope(request)
    if request.studio.role=="project_manager" and not scope.exists():
        raise PermissionDenied
    return project_picker(request,"Bütçe ve maliyet raporları","cost_report",scope)


@screen("costs",REPORT)
def cost_report(request,pk):
    p=financial_project(request,pk)
    row=project_costs(request.user,p.organization_id,pk)[0]
    currency=request.studio.organization.base_currency
    money_fields=[("Bütçe","budget_base"),("Onaylı işçilik","labor"),("Onaylı dış gider","expenses"),
                  ("Gerçekleşen maliyet","actual"),("Kalan bütçe","remaining_budget"),("Kalan tahmini maliyet","remaining_estimate_base")]
    facts=[(name,format_tr_money(row[key], currency) if row[key] is not None else None) for name,key in money_fields]
    facts.extend([("Onaylanmamış çalışma",row["pending_entries"]),("Onay bekleyen",row["awaiting_approval"]),("Eksik tarifeli kayıt",row["missing_rate_entries"])])
    return show(request,"Bütçe ve maliyet",facts=facts,actions=exports(p.organization_id,"costs",project=pk),
        related=[link("Proje giderleri","expenses",project=pk),link("Eksik tarifeli kayıtlar","times",project=pk,rate="missing")],
        trail=[link("Raporlar","costs"),link(p.name,"project",pk)])
