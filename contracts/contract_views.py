from django.db.models import Case, OuterRef, Subquery, When
from django.shortcuts import get_object_or_404
from django.urls import reverse

from contracts.models import ContractVersion, Decision
from contracts.services import TRADE
from contracts.workspace import (OPEN, READ, amount, can_approve, can_price, command_form, contracts, finance_projects,
    fx_fields, label, paragraph, project_trail, projects, require, selection, service, submit_page,
    title_field, transition_field, versions, writable)
from core.models import Party
from core.workspace import ListFilter, choice, day, link, listing, money, screen, today
from core.work_queries import filtered, search


@screen("trade_contracts", READ)
def contract_list(request):
    rows = contracts(request).select_related("project", "client_party")
    latest = ContractVersion.objects.filter(contract_id=OuterRef("pk")).order_by("-version_no")
    if request.studio.role == "client":
        latest = latest.exclude(status="draft")
    f = ListFilter(request, {
        "q": search("Başlık"), "project": selection("Proje", projects(request), "name", False),
        "customer": selection("Müşteri", Party.objects.filter(pk__in=rows.values("client_party_id")), "name", False),
        "status": choice("Durum", [(s,label(s)) for s in (*OPEN,"closed","cancelled")], required=False),
        "version": choice("Güncel sürüm", [(s,label(s)) for s in ("draft","sent","accepted","rejected","superseded")
                                          if request.studio.role != "client" or s != "draft"], required=False),
        "start": day("Oluşturma başlangıcı",False), "end": day("Oluşturma bitişi",False)},
        [("-created_at","En yeni"),("title","Başlık"),("status","Durum")])
    last_decision = Decision.objects.filter(contract_version__contract_id=OuterRef("pk")).order_by("-decided_at")
    rows = rows.annotate(number=Subquery(latest.values("version_no")[:1]), version_state=Subquery(latest.values("status")[:1]),
                         sent=Subquery(latest.filter(sent_at__isnull=False).values("sent_at")[:1]),
                         last_choice=Subquery(last_decision.values("choice")[:1]))
    rows = filtered(rows,f.values,{"q":"title__icontains","project":"project_id","customer":"client_party_id","status":"status",
                                    "version":"version_state","start":"created_at__date__gte","end":"created_at__date__lte"})
    priced = request.studio.role in (*TRADE,"client")
    if priced:
        price = Subquery(latest.values("total_original")[:1])
        if request.studio.role == "project_manager":
            price = Case(When(project_id__in=finance_projects(request),then=price))
        rows = rows.annotate(price=price, currency=Subquery(latest.values("currency")[:1]))
    def row(c):
        values = [link(c.title,"trade_contract",c.pk), c.project.name,c.client_party.name,label(c.status),
                  c.number,label(c.version_state),c.sent,label(c.last_choice)]
        return values+[amount(c.price,c.currency)] if priced else values
    return listing(request,"Sözleşmeler",rows,f,f.values.get("sort") or "-created_at",
                   ["Sözleşme","Proje","Müşteri","Durum","Sürüm","Sürüm durumu","Son gönderim","Son karar"]+
                   (["Sürüm değeri"] if priced else []),row,
                   actions=[link("Sözleşme oluştur","contract_create")] if request.studio.role in TRADE else [])


@screen("trade_contracts", READ)
def contract_detail(request, pk):
    c = get_object_or_404(contracts(request).select_related("project","client_party"),pk=pk)
    f = ListFilter(request,{},[("-version_no","En yeni sürüm"),("version_no","En eski sürüm")])
    rows = versions(request).filter(contract=c)
    priced = can_price(request,c.project)
    actions = []
    if writable(c.project,c) and request.studio.role in TRADE:
        actions += [link("Başlığı düzenle","contract_edit",pk),link("Durumu değiştir","contract_status",pk)]
        if priced:
            actions.append(link("Sürüm hazırla","version_create",pk))
        if request.studio.role in ("admin","project_manager"):
            actions.append(link("Teslimat oluştur","delivery_create",pk))
    if writable(c.project,c) and (request.studio.role in TRADE or
            (can_approve(request,c.project) and rows.filter(status="accepted").exists())):
        actions.append(link("Ek iş talebi aç","request_create",pk))
    return listing(request,c.title,rows,f,f.values.get("sort") or "-version_no",
                   ["Sürüm","Durum","Gönderim"]+(["Tutar"] if priced else []),
                   lambda v:[link(f"Sürüm {v.version_no}","trade_version",v.pk), label(v.status), v.sent_at]+
                            ([amount(v.total_original,v.currency)] if priced else []),
                   facts=[("Proje",c.project.name),("Müşteri",c.client_party.name),("Durum",label(c.status)),
                          ("İptal gerekçesi",c.cancellation_reason or None)],actions=actions,trail=project_trail(request,c.project),
                   related=[link("Teslimatlar","deliveries",contract=pk)] if request.studio.role!="sales" else [])


@screen("trade_contracts", TRADE, write=True)
def contract_form(request, pk=None, transition=False):
    c = get_object_or_404(contracts(request).select_related("project"),pk=pk) if pk else None
    if c:
        require(writable(c.project, None if transition else c))
    fields = {"title": title_field()}
    if c is None:
        fields["project_id"] = selection("Müşteri projesi",projects(request).exclude(state="archived"),"name")
    elif transition:
        states = {"draft":["active","cancelled"], "active":["closed","cancelled"]}
        fields = {"status": transition_field(request,c,"contract_status",states.get(c.status,())),
                  "reason": paragraph("İptal gerekçesi",False)}
    form = command_form(request,fields,{"title":c.title} if c else {"project_id":request.GET.get("project")})
    def save(key,values):
        p = c.project if c else get_object_or_404(projects(request),pk=values.pop("project_id"))
        commands = service(request,p)
        if not c:
            result = commands.create_contract(key,**values)
        elif transition:
            result = commands.contract_status(key,pk,**values)
        else:
            result = commands.edit_contract(key,pk,**values)
        return reverse("trade_contract",args=[result["id"]])
    back = link(c.title,"trade_contract",pk) if c else link("Sözleşmeler","trade_contracts")
    return submit_page(request,"Sözleşme durumu" if transition else ("Sözleşmeyi düzenle" if c else "Sözleşme oluştur"),
                       form,save,back,confirm="Sözleşmenin durumu değiştirilsin mi?" if transition else None)


@screen("trade_contracts", READ)
def version_detail(request, pk):
    v = get_object_or_404(versions(request).select_related("contract__project"),pk=pk)
    c = v.contract
    facts = [("Durum",label(v.status)),("Kapsam",v.scope_text),("Kapsam dışı",v.exclusions_text or None),("Gönderim",v.sent_at)]
    priced = can_price(request,c.project)
    if priced:
        facts += [("Net",amount(v.net_original,v.currency)),("Vergi",amount(v.tax_original,v.currency)),
                  ("Toplam",amount(v.total_original,v.currency))]
        if request.studio.role != "client":
            facts += [("Kur",v.fx_rate),("Kur tarihi",v.fx_date),("Kur kaynağı",v.fx_source),
                      ("Baz toplam",amount(v.total_base,request.studio.organization.base_currency))]
    actions = []
    if writable(c.project,c):
        if request.studio.role in TRADE and priced and v.status=="draft":
            actions += [link("Taslağı düzenle","version_edit",pk),link("Müşteriye gönder","version_send",pk)]
        if can_approve(request,c.project) and v.status=="sent":
            actions.append(link("Karar ver","trade_decision","version",pk))
    decision = Decision.objects.filter(contract_version=v).first()
    if decision:
        facts += [("Karar",label(decision.choice)),("Karar tarihi",decision.decided_at)]
    from core.workspace import show
    return show(request,f"{c.title} · Sürüm {v.version_no}",facts=facts,actions=actions,
                trail=project_trail(request,c.project)+[link(c.title,"trade_contract",c.pk)])


@screen("trade_contracts", TRADE, write=True)
def version_form(request, pk, mode):
    v = None if mode=="create" else get_object_or_404(versions(request).select_related("contract__project"),pk=pk)
    c = v.contract if v else get_object_or_404(contracts(request).select_related("project"),pk=pk)
    require(writable(c.project,c) and can_price(request,c.project))
    if v and (mode!="send" or request.method=="GET"):
        require(v.status=="draft")
    fields = {} if mode=="send" else {"scope_text":paragraph("Kapsam"),"exclusions_text":paragraph("Kapsam dışı",False),
                                "net_original":money("Net tutar"),"tax_original":money("Vergi"),**fx_fields()}
    initial = {k:getattr(v,k) for k in fields} if v else {
        "currency":request.studio.organization.base_currency,"fx_rate":1,"fx_date":today(request)}
    form = command_form(request,fields,initial)
    def save(key,values):
        cmd = service(request,c.project)
        action = {"create":cmd.new_version,"edit":cmd.edit_version,"send":cmd.send_version}[mode]
        result = action(key,pk,**values)
        return reverse("trade_version",args=[result["id"]])
    confirm = None
    facts = []
    if mode=="send":
        confirm = f"{v.scope_text} — {amount(v.total_original,v.currency)} tutarlı sürüm gönderilsin mi? Gönderim kapsamı ve tutarı kilitler."
        facts = [("Kapsam",v.scope_text),("Toplam",amount(v.total_original,v.currency))]
    return submit_page(request,{"create":"Sürüm hazırla","edit":"Taslak sürümü düzenle","send":"Sürümü gönder"}[mode],
                       form,save,link(c.title,"trade_contract",c.pk),confirm=confirm,facts=facts)
