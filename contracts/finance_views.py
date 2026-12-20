from decimal import Decimal

from django import forms
from django.db.models import DecimalField, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.urls import reverse

from contracts.models import BillingItem, ChangeQuote, ContractVersion, Payment, PaymentAllocation
from contracts.reports import receivables_page
from contracts.services import CustomerPayments, FINANCE, TRADE
from contracts.workspace import (amount, command_form, deliveries, finance_projects, fx_fields, label, paragraph,
    project_trail, require, selection, service, transition_field, submit_page)
from core.models import Party
from core.work_queries import filtered, search
from core.workspace import ListFilter, choice, day, link, listing, money, screen, today


def balances(rows, key, original):
    active = PaymentAllocation.objects.filter(**{key:OuterRef("pk")},status="active").order_by().values(key).annotate(value=Sum("allocated_original"))
    return rows.annotate(applied=Coalesce(Subquery(active.values("value")), Value(Decimal("0")),output_field=DecimalField()),
                         balance=F(original)-F("applied"))

def bills_for(request):
    return balances(BillingItem.objects.filter(project__in=finance_projects(request)).select_related("project","deliverable"),
                    "billing_item_id","gross_original")

def payments_for(request):
    return balances(Payment.objects.filter(organization_id=request.studio.organization_id).select_related("client_party"),
                    "payment_id","amount_original")

def fx_initial(request):
    return {"currency":request.studio.organization.base_currency,"fx_rate":1,"fx_date":today(request)}

@screen("bills", TRADE)
def bills(request):
    scope = finance_projects(request)
    require(request.studio.role!="project_manager" or scope.exists())
    f = ListFilter(request,{"q":search("Kalem veya belge"),"project":selection("Proje",scope,"name",False),
        "status":choice("Durum",[(s,label(s)) for s in ("planned","ready","recorded","void")],required=False)},
        [("-created_at","En yeni"),("due_date","Vade"),("description","Açıklama")])
    rows = filtered(bills_for(request),f.values,{"project":"project_id","status":"status"})
    if f.values.get("q"):
        rows = rows.filter(Q(description__icontains=f.values["q"])|Q(external_ref__icontains=f.values["q"]))
    return listing(request,"Faturalandırma kalemleri",rows,f,f.values.get("sort") or "-created_at",
        ["Kalem","Proje","Durum","Brüt","Tahsilat","Açık alacak","Vade"],lambda b:[
            link(b.description,"bill",b.pk),b.project.name,label(b.status),amount(b.gross_original,b.currency),
            amount(b.applied,b.currency),amount(b.balance,b.currency) if b.status=="recorded" else None,b.due_date],
        actions=[link("Teslimat seç","deliveries")] if request.studio.role in FINANCE else [],
        description="Stüdyonun ticari takip kayıtları. Resmî fatura düzenleme işlemi harici sistemde yürütülür.")

@screen("bills", TRADE)
def bill(request,pk):
    b = get_object_or_404(bills_for(request),pk=pk)
    actions = []
    if request.studio.role in FINANCE and b.project.state!="archived" and b.status!="void":
        actions.append(link("Durumu değiştir","bill_status",pk))
        if b.status=="recorded" and b.balance>0: actions.append(link("Uygun ödemeler","payment_pick",pk))
    base = request.studio.organization.base_currency
    version = b.contract_version if b.contract_version_id else b.change_quote
    facts = [("Proje",b.project.name),("Teslimat",b.deliverable.title),("Ticari kaynak",("Sözleşme sürümü " if b.contract_version_id else "Ek iş teklifi ")+str(version.version_no)),
             ("Durum",label(b.status)),("Net",amount(b.net_original,b.currency)),("Vergi",amount(b.tax_original,b.currency)),
             ("Brüt",amount(b.gross_original,b.currency)),("Kur",b.fx_rate),("Kur tarihi",b.fx_date),("Kur kaynağı",b.fx_source),
             ("Baz net",amount(b.net_base,base)),("Baz vergi",amount(b.tax_base,base)),("Vade",b.due_date),("Harici referans",b.external_ref or None),
             ("Tahsil edilen",amount(b.applied,b.currency)),("Açık alacak",amount(b.balance,b.currency) if b.status=="recorded" else None),
             ("İptal gerekçesi",b.void_reason or None)]
    return allocation_history(request,b.description,PaymentAllocation.objects.filter(billing_item=b),b.currency,facts,actions,project_trail(request,b.project))

@screen("bills", FINANCE, write=True)
def bill_form(request,pk,transition=False):
    b = get_object_or_404(bills_for(request),pk=pk) if transition else None
    d = b.deliverable if b else get_object_or_404(deliveries(request).select_related("project","contract"),pk=pk)
    p = d.project
    require(p.state!="archived")
    if b:
        states = {"planned":["ready","void"],"ready":["recorded","void"],"recorded":["void"]}
        fields = {"status":transition_field(request,b,"billing_status",states.get(b.status,())),
                  "reason":paragraph("İptal gerekçesi",False)}
        back = link(b.description,"bill",b.pk)
    else:
        versions = ContractVersion.objects.filter(contract=d.contract,status="accepted")
        offers = ChangeQuote.objects.filter(change_request__contract=d.contract,status="approved").filter(
            Q(change_request__deliverable__isnull=True)|Q(change_request__deliverable=d))
        sources = [("v:"+str(v.pk),f"Sözleşme {v.version_no} · {amount(v.net_original,v.currency)}") for v in versions.order_by("version_no")]
        sources += [("q:"+str(q.pk),f"{q.change_request.title} · Teklif {q.version_no} · {amount(q.total_original,q.currency)}")
                    for q in offers.select_related("change_request").order_by("created_at")]
        fields = {"source":choice("Onaylanmış ticari kaynak",sources),"description":paragraph("Kalem açıklaması"),
                  "net_original":money("Net tutar"),"tax_original":money("Vergi"),**fx_fields(),
                  "due_date":day("Vade",False),"external_ref":forms.CharField(label="Harici referans",required=False,max_length=255)}
        back = link(d.title,"delivery",d.pk)
    form = command_form(request,fields,fx_initial(request))
    def save(key,v):
        cmd = service(request,p)
        if b: result = cmd.billing_status(key,pk,**v)
        else:
            kind,source = v.pop("source").split(":")
            v["contract_version_id" if kind=="v" else "change_quote_id"] = source
            result = cmd.new_bill(key,d.pk,**v)
        return reverse("bill",args=[result["id"]])
    return submit_page(request,"Alacak durumu" if b else "Faturalandırma kalemi oluştur",form,save,back,
        description="Net tavan onaylı kaynak sürümü üzerinden denetlenir. Hazır durumuna geçiş teslimat kabulü gerektirir.",
        confirm="Alacağın durumu değiştirilsin mi?" if b else None)

@screen("payments", FINANCE)
def payments(request,bill_id=None):
    b = get_object_or_404(bills_for(request),pk=bill_id) if bill_id else None
    rows = payments_for(request)
    if b:
        require(b.status=="recorded" and b.project.state!="archived")
        rows = rows.filter(client_party_id=b.project.client_party_id,currency=b.currency,status="posted",balance__gt=0)
    f = ListFilter(request,{"q":search("Firma veya ödeme referansı"),"date":day("Ödeme tarihi",False)},
                   [("-paid_on","En yeni"),("amount_original","Özgün tutar")])
    if f.values.get("q"):
        rows = rows.filter(Q(client_party__name__icontains=f.values["q"]) | Q(external_ref__icontains=f.values["q"]))
    rows = filtered(rows,f.values,{"date":"paid_on"})
    def row(p):
        target = link(p.client_party.name,"allocation_create",p.pk,b.pk) if b else link(p.client_party.name,"payment",p.pk)
        return [target,p.paid_on,label(p.status),p.external_ref or None,amount(p.amount_original,p.currency),amount(p.applied,p.currency),
                amount(p.balance,p.currency) if p.status=="posted" else None]
    return listing(request,"Tahsis için ödeme seç" if b else "Müşteri ödemeleri",rows,f,f.values.get("sort") or "-paid_on",
                   ["Müşteri","Tarih","Durum","Referans","Tutar","Tahsis","Kullanılabilir"],row,
                   actions=[link("Ödeme kaydet","payment_create")],trail=[link(b.description,"bill",b.pk)] if b else [])

@screen("payments", FINANCE)
def payment(request,pk):
    p = get_object_or_404(payments_for(request),pk=pk)
    actions = []
    if p.status=="posted":
        if p.balance>0: actions.append(link("Alacak seç ve tahsis et","bill_pick",pk))
        if p.applied==0: actions.append(link("Ödemeyi iptal et","payment_void",pk))
    facts = [("Müşteri",p.client_party.name),("Durum",label(p.status)),("Tarih",p.paid_on),("Ödeme",amount(p.amount_original,p.currency)),
             ("Baz tutar",amount(p.amount_base,request.studio.organization.base_currency)),("Kur",p.fx_rate),
             ("Kur tarihi",p.fx_date),("Kur kaynağı",p.fx_source),("Harici referans",p.external_ref or None),
             ("Tahsis edilen",amount(p.applied,p.currency)),("Tahsis edilmemiş",amount(p.balance,p.currency) if p.status=="posted" else None),
             ("İptal gerekçesi",p.void_reason or None)]
    return allocation_history(request,"Müşteri ödemesi",PaymentAllocation.objects.filter(payment=p),p.currency,facts,actions,[link("Ödemeler","payments")])

def allocation_history(request,title,rows,currency,facts,actions,trail):
    f = ListFilter(request,{"status":choice("Tahsis durumu",[(s,label(s)) for s in ("active","reversed")],required=False)},
                   [("-created_at","En yeni"),("created_at","En eski")])
    rows = filtered(rows,f.values,{"status":"status"}).select_related("billing_item__project","reversed_by__user","payment")
    def row(a):
        can_reverse = request.studio.role in FINANCE and a.status=="active" and a.billing_item.project.state!="archived"
        return [link(a.billing_item.description,"bill",a.billing_item_id),a.payment.external_ref or a.payment.paid_on,
                amount(a.allocated_original,currency),label(a.status),a.reversal_reason or None,a.reversed_at,
                a.reversed_by.user.full_name if a.reversed_by_id else None,link("Geri al","allocation_reverse",a.pk) if can_reverse else None]
    return listing(request,title,rows,f,f.values.get("sort") or "-created_at",
                   ["Alacak","Ödeme","Tahsis","Durum","Gerekçe","Ters işlem tarihi","İşlemi yapan","İşlem"],row,
                   facts=facts,actions=actions,trail=trail)

@screen("payments", FINANCE, write=True)
def payment_form(request,pk=None):
    p = get_object_or_404(payments_for(request),pk=pk) if pk else None
    if p:
        require(p.status=="posted" or request.method=="POST")
        fields = {"reason":paragraph("İptal gerekçesi")}
    else:
        clients = Party.objects.filter(organization_id=request.studio.organization_id,kind="client",active=True)
        fields = {"client_party_id":selection("Müşteri firma",clients,"name"),"paid_on":day("Ödeme tarihi"),
                  "amount_original":forms.DecimalField(label="Özgün tutar",max_digits=18,decimal_places=2,min_value=Decimal("0.01")),
                  **fx_fields(),"external_ref":forms.CharField(label="Ödeme referansı",max_length=255,required=False)}
    form = command_form(request,fields,{**fx_initial(request),"paid_on":today(request)})
    def save(key,v):
        party = p.client_party_id if p else v.pop("client_party_id")
        cmd = CustomerPayments(request.user,request.studio.organization_id,party)
        result = cmd.void_payment(key,p.pk,**v) if p else cmd.post_payment(key,**v)
        return reverse("payment",args=[result["id"]])
    return submit_page(request,"Ödemeyi iptal et" if p else "Ödeme kaydet",form,save,link("Ödemeler","payments"),
                       confirm="Bu ödeme kaydı iptal edilsin mi?" if p else None)

@screen("payments", FINANCE)
def bill_pick(request,pk):
    p = get_object_or_404(payments_for(request),pk=pk,status="posted")
    rows = bills_for(request).filter(status="recorded",project__client_party=p.client_party,currency=p.currency,balance__gt=0).exclude(project__state="archived")
    f = ListFilter(request,{"q":search("Alacak ara")},[("due_date","Vade"),("description","Açıklama")])
    rows = filtered(rows,f.values,{"q":"description__icontains"})
    return listing(request,"Tahsis için alacak seç",rows,f,f.values.get("sort") or "due_date",["Alacak","Proje","Brüt","Açık bakiye"],
        lambda b:[link(b.description,"allocation_create",p.pk,b.pk),b.project.name,amount(b.gross_original,b.currency),amount(b.balance,b.currency)],
        facts=[("Ödeme",amount(p.amount_original,p.currency)),("Kullanılabilir",amount(p.balance,p.currency))],trail=[link("Ödeme","payment",p.pk)])

@screen("payments", FINANCE, write=True)
def allocation_form(request,pk,bill_id=None):
    a = None if bill_id else get_object_or_404(PaymentAllocation.objects.filter(billing_item__in=bills_for(request)),pk=pk)
    b = get_object_or_404(bills_for(request),pk=bill_id or a.billing_item_id)
    p = get_object_or_404(payments_for(request),pk=a.payment_id if a else pk,client_party_id=b.project.client_party_id,currency=b.currency)
    require(b.project.state!="archived")
    if request.method=="GET":
        require(a.status=="active" if a else p.status=="posted" and b.status=="recorded")
    fields = {"reason":paragraph("Ters işlem gerekçesi")} if a else {
        "amount":forms.DecimalField(label="Tahsis edilecek tutar · "+p.currency,min_value=Decimal("0.01"),max_digits=18,decimal_places=2)}
    facts = [("Müşteri",p.client_party.name),("Ödeme",amount(p.amount_original,p.currency)),("Tahsis toplamı",amount(p.applied,p.currency)),
             ("Kullanılabilir ödeme",amount(p.balance,p.currency)),("Alacak",b.description),("Brüt",amount(b.gross_original,b.currency)),
             ("Alacağa tahsis edilen",amount(b.applied,b.currency)),("Açık alacak",amount(b.balance,b.currency))]
    def save(key,v):
        cmd = service(request,b.project)
        if a: cmd.reverse_allocation(key,a.pk,**v)
        else: cmd.allocate(key,p.pk,b.pk,**v)
        return reverse("bill",args=[b.pk])
    return submit_page(request,"Tahsisi geri al" if a else "Ödeme tahsisi",command_form(request,fields),save,
        link(b.description,"bill",b.pk),facts=facts,description="Bakiyeler kayıt sırasında yeniden denetlenir.",
        confirm="Tahsis geri alınsın mı? Geçmiş kayıt korunur." if a else "Seçilen tutar bu alacağa tahsis edilsin mi?")

@screen("trade_reports", TRADE)
def report(request,pk=None):
    from core.task_views import project_picker
    scope = finance_projects(request)
    require(request.studio.role!="project_manager" or scope.exists())
    if not pk:
        return project_picker(request,"Ticari raporlar","trade_report",scope)
    p = get_object_or_404(scope,pk=pk)
    f = ListFilter(request,{"currency":forms.RegexField(r"^[A-Z]{3}$",label="Para birimi",required=False,max_length=3)},
                   [("currency","Para birimi"),("-open","Açık alacak")])
    from core.workspace import page_links, show
    page, data = None,[]
    if not f.errors:
        page,data = receivables_page(request.user,p.organization_id,p.pk,f.values.get("currency"),request.GET.get("page"),
                                     f.values.get("page_size") or 25,f.values.get("sort"))
    credit = request.studio.role in FINANCE
    cols = ["Para birimi","Kabul edilmiş sözleşme (net)","Onaylı ek iş","Değerlenmiş teslimat (net)","Kayıtlı brüt","Tahsilat","Açık alacak"]
    keys = ["approved_contract_net","approved_quote_value","valued_delivery_net","recorded_gross","collected","open_receivable"]
    if credit:
        cols.append("Firma genelinde tahsis edilmemiş ödeme")
        keys.append("customer_unallocated")
    params = {"project":pk}
    if f.values.get("currency"): params["currency"]=f.values["currency"]
    if f.values.get("sort"): params["sort"]=f.values["sort"]
    return show(request,"Ticari durum ve açık alacak",filters=f,columns=cols,
        rows=[[r["currency"]]+[amount(r[k],r["currency"]) for k in keys] for r in data],
        facts=[("Proje",p.name)]+([("Değerlenmemiş kabul edilmiş teslimatlar",data[0]["unvalued_deliveries"])] if data else []),
        page=page_links(page) if page else None,trail=project_trail(request,p),
        actions=[link(fmt.upper()+" indir","export_report",p.organization_id,"receivables",fmt,**params) for fmt in ("csv","pdf","xlsx","json","xml")] if not f.errors else [],
        description="Alacak ve tahsilat proje kapsamındadır."+(" Tahsis edilmemiş ödeme, firmanın tüm projelerde kalan avansıdır." if credit else ""))
