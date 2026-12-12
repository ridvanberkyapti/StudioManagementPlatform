from decimal import Decimal

from django import forms
from django.shortcuts import get_object_or_404
from django.urls import reverse

from contracts.models import Decision, QuoteItem
from contracts.services import TRADE
from contracts.workspace import (READ, amount, can_approve, can_price, command_form, contracts, deliveries,
    fx_fields, label, paragraph, project_trail, projects, quotes, requests_for, require, selection, service, status_field,
    submit_page, title_field, transition_field, writable)
from core.work_queries import filtered, search
from core.workspace import ListFilter, choice, link, listing, screen, today

REQUEST_READ = (*TRADE,"client")
REQUEST_STATES = ("new","reviewing","quoted","approved","rejected","cancelled","completed")
QUOTE_STATES = ("draft","sent","approved","rejected","superseded")
NEXT = {"new":["reviewing","cancelled"],"reviewing":["cancelled"],"quoted":["cancelled"],"approved":["completed","cancelled"]}

@screen("changes", REQUEST_READ)
def changes(request):
    f = ListFilter(request,{"q":search("Talep ara"),"project":selection("Proje",projects(request),"name",False),
        "status":choice("Durum",[(s,label(s)) for s in REQUEST_STATES],required=False)},[("-created_at","En yeni"),("title","Başlık")])
    rows = filtered(requests_for(request),f.values,{"q":"title__icontains","status":"status","project":"project_id"}).select_related("project")
    return listing(request,"Ek iş taleplerim" if request.studio.role=="client" else "Ek iş talepleri",rows,f,
        f.values.get("sort") or "-created_at",["Talep","Proje","Sınıf","Durum","Açılış"],
        lambda r:[link(r.title,"change",r.pk),r.project.name,label(r.classification),label(r.status),r.created_at],
        actions=[link("Talep için sözleşme seç","trade_contracts")] if request.studio.role!="client" or projects(request,approval=True).exists() else [])

@screen("changes", REQUEST_READ)
def change(request,pk):
    r = get_object_or_404(requests_for(request).select_related("project","contract","deliverable","requester_member__user"),pk=pk)
    f = ListFilter(request,{},[("-version_no","Son sürüm"),("version_no","İlk sürüm")])
    actions = []
    priced = can_price(request,r.project)
    if request.studio.role in TRADE and writable(r.project,r.contract):
        if r.status in NEXT: actions.append(link("Talep durumunu değiştir","change_status",pk))
        if r.status in ("reviewing","quoted") and priced: actions.append(link("Teklif hazırla","quote_create",pk))
    facts = [("Proje",r.project.name),("Sözleşme",r.contract.title),("Açıklama",r.description),
             ("Sınıflandırma",label(r.classification)),("Durum",label(r.status)),("İptal gerekçesi",r.cancellation_reason or None)]
    if r.deliverable_id and (request.studio.role!="client" or r.deliverable.client_visible):
        facts.append(("Teslimat",r.deliverable.title))
    if request.studio.role!="client": facts.append(("Talep sahibi",r.requester_member.user.full_name))
    return listing(request,r.title,quotes(request).filter(change_request=r),f,f.values.get("sort") or "-version_no",
                   ["Teklif","Durum"]+(["Tutar"] if priced else []),lambda q:[
                       link(f"Teklif {q.version_no}" + (" · Güncel" if q.pk == r.current_quote_id else ""), "trade_quote", q.pk),
                       label(q.status)]+([amount(q.total_original,q.currency)] if priced else []),
                   facts=facts,actions=actions,trail=project_trail(request,r.project)+[link("Talepler","changes")])

@screen("changes", REQUEST_READ, write=True)
def change_form(request,pk,transition=False):
    if transition:
        require(request.studio.role in TRADE)
        r = get_object_or_404(requests_for(request).select_related("contract__project"),pk=pk)
        c = r.contract
        fields = {"status":transition_field(request,r,"request_status",NEXT.get(r.status,())),
                  "reason":paragraph("İptal gerekçesi",False)}
    else:
        c = get_object_or_404(contracts(request).select_related("project"),pk=pk)
        if request.studio.role=="client":
            require(can_approve(request,c.project) and c.contractversion_set.filter(status="accepted").exists())
        fields = {"title":title_field(),"description":paragraph("Talep açıklaması"),
                  "classification":status_field(["extra","in_scope"],"Sınıflandırma"),
                  "deliverable_id":selection("İlgili teslimat",deliveries(request).filter(contract=c),"title",False)}
    require(writable(c.project,c))
    form = command_form(request,fields)
    def save(key,v):
        cmd = service(request,c.project)
        if transition: result = cmd.request_status(key,pk,**v)
        else:
            v["deliverable_id"] = v["deliverable_id"] or None
            result = cmd.new_request(key,pk,**v)
        return reverse("change",args=[result["id"]])
    return submit_page(request,"Talep durumu" if transition else "Ek iş talebi aç",form,save,link(c.title,"trade_contract",c.pk),
                       confirm="Talebin durumu güncellensin mi?" if transition else None)

@screen("trade_quotes", READ)
def quote_list(request):
    f = ListFilter(request,{"project":selection("Proje",projects(request),"name",False),
        "status":choice("Durum",[(s,label(s)) for s in QUOTE_STATES if s!="draft" or request.studio.role!="client"],required=False)},
        [("-created_at","En yeni"),("version_no","Sürüm")])
    rows = filtered(quotes(request),f.values,{"project":"change_request__project_id","status":"status"}).select_related("change_request__project")
    return listing(request,"Ek iş teklifleri",rows,f,f.values.get("sort") or "-created_at",["Teklif","Proje","Durum","Gönderim"],
                   lambda q:[link(f"Teklif {q.version_no}","trade_quote",q.pk),q.change_request.project.name,label(q.status),q.sent_at])

@screen("trade_quotes", READ)
def quote(request,pk):
    q = get_object_or_404(quotes(request).select_related("change_request__contract","change_request__project"),pk=pk)
    r = q.change_request
    priced = can_price(request,r.project)
    edit = request.studio.role in TRADE and priced and writable(r.project,r.contract) and q.status=="draft" and r.status in ("reviewing","quoted")
    actions = [link("Kalem ekle","item_create",pk),link("Teklifi gönder","quote_send",pk)] if edit else []
    if q.status=="sent" and can_approve(request,r.project) and writable(r.project,r.contract):
        actions.append(link("Teklif kararı","trade_decision","quote",pk))
    facts = [("Durum",label(q.status)),("Toplam efor (dk)",q.effort_minutes),("Takvime etkisi (gün)",q.delivery_effect_days),("Gönderim",q.sent_at)]
    if priced:
        facts += [("Teklif toplamı",amount(q.total_original,q.currency)),("Bedelsiz teklif gerekçesi",q.zero_price_reason or None)]
        if request.studio.role!="client":
            facts += [("Kur",q.fx_rate),("Kur kaynağı",q.fx_source),("Kur tarihi",q.fx_date),("Baz toplam",amount(q.total_base,request.studio.organization.base_currency))]
    trail = project_trail(request,r.project)
    if request.studio.role in TRADE or r.requester_member_id==request.studio.pk: trail.append(link(r.title,"change",r.pk))
    decision = Decision.objects.filter(change_quote=q).first()
    if decision: facts += [("Karar",label(decision.choice)),("Karar tarihi",decision.decided_at)]
    f = ListFilter(request,{"q":search("Kalem ara")},[("created_at","Eklenme sırası"),("description","Açıklama")])
    rows = filtered(QuoteItem.objects.filter(quote=q),f.values,{"q":"description__icontains"})
    return listing(request,f"Ek iş teklifi · Sürüm {q.version_no}",rows,f,f.values.get("sort") or "created_at",
        ["Kalem","Miktar","Efor (dk)"]+(["Birim fiyat"] if priced else []),lambda i:[
            link(i.description,"item_edit",i.pk) if edit else i.description,i.quantity,i.effort_minutes]+
            ([amount(i.unit_price,q.currency)] if priced else []),facts=facts,trail=trail,actions=actions)

@screen("trade_quotes", TRADE, write=True)
def quote_form(request,pk,mode):
    item = None
    if mode=="create":
        r = get_object_or_404(requests_for(request).select_related("project","contract"),pk=pk)
        q = None
    else:
        if mode=="edit_item":
            item = get_object_or_404(QuoteItem,pk=pk,quote__in=quotes(request))
        q = get_object_or_404(quotes(request).select_related("change_request__project","change_request__contract"),pk=item.quote_id if item else pk)
        r = q.change_request
    require(writable(r.project,r.contract) and can_price(request,r.project))
    if mode!="send" or request.method=="GET":
        require(r.status in ("reviewing","quoted") and (not q or q.status=="draft"))
    initial = {}
    if mode=="create":
        fields = {**fx_fields(),"delivery_effect_days":forms.IntegerField(label="Takvime etkisi (gün)"),
                  "zero_price_reason":paragraph("Bedelsiz teklif gerekçesi",False)}
        initial = {"currency":request.studio.organization.base_currency,"fx_rate":1,"fx_date":today(request),"delivery_effect_days":0}
    elif mode=="send":
        fields = {}
    else:
        fields = {"description":paragraph("Kalem açıklaması"),"quantity":forms.DecimalField(label="Miktar",max_digits=18,decimal_places=2,min_value=Decimal("0.01")),
                  "unit_price":forms.DecimalField(label="Birim fiyat · "+q.currency,max_digits=18,decimal_places=2,min_value=0),
                  "effort_minutes":forms.IntegerField(label="Toplam efor (dk)",min_value=0)}
        if item: initial = {k:getattr(item,k) for k in fields}
    form = command_form(request,fields,initial)
    def save(key,values):
        cmd = service(request,r.project)
        action = {"create":cmd.new_quote,"send":cmd.send_quote,"add_item":cmd.quote_item,"edit_item":cmd.edit_quote_item}[mode]
        result = action(key,pk,**values)
        return reverse("trade_quote",args=[q.pk if q else result["id"]])
    back = link("Teklif","trade_quote",q.pk) if q else link(r.title,"change",pk)
    titles = {"create":"Teklif hazırla","add_item":"Teklif kalemi ekle","edit_item":"Teklif kalemini düzenle","send":"Teklifi gönder"}
    return submit_page(request,titles[mode],form,save,back,confirm=(f"{amount(q.total_original,q.currency)} tutarlı teklif müşteriye gönderilsin mi? Kalemler kilitlenecek." if mode=="send" else None))
