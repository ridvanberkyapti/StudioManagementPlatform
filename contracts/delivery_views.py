from urllib.parse import urlsplit

from django import forms
from django.db.models import Q, OuterRef, Subquery
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse

from common.models import File
from contracts.models import Decision
from contracts.services import DELIVERY
from contracts.workspace import (DELIVERY_READ, OPEN, can_approve, command_form, contracts, deliveries, label, paragraph,
    project_trail, projects, quotes, require, selection, service, status_field, submissions, submit_page, title_field,
    transition_field, versions, writable)
from core.workspace import ListFilter, choice, day, link, listing, screen, today
from core.work_queries import filtered, search
from releases.models import Build


STATES = ("planned","in_progress","submitted","revision_required","accepted","rejected","cancelled")
NEXT = {"planned":["in_progress","cancelled"],"in_progress":["cancelled"],"revision_required":["in_progress","cancelled"]}

@screen("deliveries", DELIVERY_READ)
def delivery_list(request):
    rows = deliveries(request).select_related("project")
    fields = {"q":search("Teslimat ara"),"project":selection("Proje",projects(request),"name",False),
        "status":choice("Durum",[(s,label(s)) for s in STATES],required=False),
        "late":choice("Takvim",[("yes","Geciken teslimatlar")],required=False)}
    if request.studio.role != "member":
        fields["contract"] = selection("Sözleşme", contracts(request), "title", False)
    f = ListFilter(request, fields, [("due_date","Hedef tarihi"),("title","Başlık"),("-created_at","En yeni")])
    rows = filtered(rows,f.values,{"q":"title__icontains","project":"project_id","status":"status","contract":"contract_id"})
    if f.values.get("late"):
        rows = rows.filter(due_date__lt=today(request)).exclude(status__in=("accepted","cancelled","rejected"))
    return listing(request,"Teslimatlar",rows,f,f.values.get("sort") or "due_date",
                   ["Teslimat","Proje","Durum","Hedef","Son gönderim"],
                   lambda d:[link(d.title,"delivery",d.pk),d.project.name,label(d.status),d.due_date,d.current_submission_no],
                   actions=[link("Sözleşme seç","trade_contracts")] if request.studio.role in DELIVERY else [])

def delivery_for(request,pk):
    return get_object_or_404(deliveries(request).select_related("project","contract"),pk=pk)

def evidence_link(s, kind):
    return link("Dosyayı aç" if kind=="file" else "Build kanıtını aç","delivery_evidence",s.deliverable_id,s.pk,kind)

@screen("deliveries", DELIVERY_READ)
def delivery(request,pk):
    d = delivery_for(request,pk)
    actor = request.studio
    history = submissions(request,d)
    decision = Decision.objects.filter(deliverable=d,submission_no=OuterRef("submission_no"))
    history = history.annotate(decision_choice=Subquery(decision.values("choice")[:1]))
    f = ListFilter(request,{},[("-submission_no","Son gönderim"),("submission_no","İlk gönderim")])
    actions = []
    if writable(d.project,d.contract):
        if actor.role in DELIVERY:
            if d.status in ("planned","in_progress"):
                actions.append(link("Teslimatı düzenle","delivery_edit",pk))
            if d.status in NEXT:
                actions.append(link("Durumu değiştir","delivery_status",pk))
        if actor.role in (*DELIVERY,"member") and d.status in ("in_progress","revision_required"):
            actions.append(link("Kanıt gönder","delivery_submit",pk))
        if d.status=="submitted" and can_approve(request,d.project) and history.filter(submission_no=d.current_submission_no).exists():
            actions.append(link("Teslimat kararı","trade_decision","delivery",pk))
    if d.project.state!="archived" and actor.role in DELIVERY and (d.client_visible or d.contract.status in OPEN):
        actions.append(link("Paylaşımı yönet","delivery_share",pk))
    if actor.role in ("admin","finance") and d.project.state!="archived":
        actions.append(link("Faturalandırma kalemi oluştur","bill_create",pk))
    staff = actor.role!="client"
    def row(s):
        return [s.submission_no,s.submitted_at,s.note or None,label(s.decision_choice)]+(
            [s.submitted_by_member.user.full_name] if staff else [])+[
            evidence_link(s,"file") if s.evidence_file_id else None,evidence_link(s,"build") if s.evidence_build_id else None]
    return listing(request,d.title,history.select_related("submitted_by_member__user") if staff else history,f,
        f.values.get("sort") or "-submission_no",["Gönderim","Tarih","Açıklama","Karar"]+(["Gönderen"] if staff else [])+["Dosya","Build"],
        row,actions=actions,trail=project_trail(request,d.project)+[link("Teslimatlar","deliveries",project=d.project_id)],
        facts=[("Proje",d.project.name),("Durum",label(d.status)),("Açıklama",d.description or None),
               ("Kabul ölçütleri",d.acceptance_criteria),("Hedef",d.due_date),("Son gönderim",d.current_submission_no)]+
              ([("Müşteriyle paylaşım","Açık" if d.client_visible else "Kapalı")] if staff else []))

@screen("deliveries", DELIVERY_READ)
def evidence(request,pk,submission,kind):
    d = delivery_for(request,pk)
    s = get_object_or_404(submissions(request,d).select_related("evidence_file","evidence_build__file"),pk=submission)
    file = s.evidence_file if kind=="file" else (s.evidence_build.file if kind=="build" and s.evidence_build_id else None)
    if not file or file.archived_at or urlsplit(file.external_url).scheme not in ("http","https"):
        raise Http404
    response = HttpResponseRedirect(file.external_url)
    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response

@screen("deliveries", (*DELIVERY,"member"), write=True)
def delivery_form(request,pk,mode):
    if mode!="submit":
        require(request.studio.role in DELIVERY)
    d = None if mode=="create" else delivery_for(request,pk)
    c = d.contract if d else get_object_or_404(contracts(request).select_related("project"),pk=pk)
    require(c.project.state!="archived" and (c.status in OPEN or (mode=="share" and d.client_visible)))
    initial = {}
    confirm = None
    if mode in ("create","edit"):
        require(not d or d.status in ("planned","in_progress"))
        fields = {"title":title_field(),"description":paragraph("Açıklama",False),
                  "acceptance_criteria":paragraph("Kabul ölçütleri"),"due_date":day("Hedef tarih",False)}
        initial = {key:getattr(d,key) for key in fields} if d else {}
    elif mode=="status":
        fields = {"status":transition_field(request,d,"delivery_status",NEXT.get(d.status,()))}
        confirm = "Teslimatın durumu güncellensin mi?"
    elif mode=="share":
        fields = {"client_visible":forms.BooleanField(label="Müşteriyle paylaş",required=False)}
        initial = {"client_visible":d.client_visible}
        confirm = "Müşterinin bu teslimata erişimi değiştirilsin mi?"
    else:
        if request.method=="GET":
            require(d.status in ("in_progress","revision_required"))
        files = File.objects.filter(organization_id=c.organization_id,archived_at__isnull=True).filter(Q(project=d.project)|Q(project__isnull=True))
        builds = Build.objects.filter(project=d.project,status="available",file__archived_at__isnull=True).filter(
            Q(file__project=d.project) | Q(file__project__isnull=True))
        if request.studio.role=="member":
            files = files.filter(owner_member=request.studio)
        if d.client_visible:
            from contracts.queries import license_file_ids
            private = license_file_ids()
            files = files.filter(visibility="client").exclude(pk__in=private)
            builds = builds.filter(client_visible=True,file__visibility="client").exclude(file_id__in=private)
        fields = {"file_id":selection("Dosya kanıtı",files,"name",False),
                  "build_id":selection("Build kanıtı",builds,"version_label",False),"note":paragraph("Gönderim notu",False)}
        confirm = "Kanıt gönderilsin mi? Bu gönderim geçmişte korunur."
    form = command_form(request,fields,initial)
    def save(key,v):
        cmd = service(request,c.project)
        if mode=="submit":
            if not v["file_id"] and not v["build_id"]:
                from django.core.exceptions import ValidationError
                raise ValidationError("Bir dosya veya build kanıtı seçin.")
            v.update(file_id=v["file_id"] or None,build_id=v["build_id"] or None)
        action = {"create":cmd.new_delivery,"edit":cmd.edit_delivery,"share":cmd.share_delivery,
                  "status":cmd.delivery_status,"submit":cmd.submit}[mode]
        result = action(key,pk,**v)
        return reverse("delivery",args=[d.pk if d else result["id"]])
    back = link(d.title,"delivery",pk) if d else link(c.title,"trade_contract",c.pk)
    titles = {"create":"Teslimat oluştur","edit":"Teslimatı düzenle","share":"Müşteri paylaşımı",
              "status":"Teslimat durumu","submit":"Teslimat kanıtı gönder"}
    return submit_page(request,titles[mode],form,save,back,confirm=confirm)

@screen("portal", ("client",), write=True)
def decide(request,kind,pk):
    facts, related = [], []
    if kind=="delivery":
        item = delivery_for(request,pk)
        p, c, status, back = item.project,item.contract,"submitted",link(item.title,"delivery",pk)
        current = submissions(request,item).filter(submission_no=item.current_submission_no).first()
        require(current is not None)
        facts = [("Kabul ölçütleri",item.acceptance_criteria),("Gönderim numarası",current.submission_no)]
        if current.evidence_file_id: related.append(evidence_link(current,"file"))
        if current.evidence_build_id: related.append(evidence_link(current,"build"))
    elif kind=="version":
        item = get_object_or_404(versions(request).select_related("contract__project"),pk=pk)
        c = item.contract
        p, status, back = c.project,"sent",link(c.title,"trade_version",pk)
        facts = [("Kapsam",item.scope_text),("Sürüm",item.version_no)]
    elif kind=="quote":
        item = get_object_or_404(quotes(request).select_related("change_request__project","change_request__contract"),pk=pk)
        p, c, status = item.change_request.project,item.change_request.contract,"sent"
        back = link("Ek iş teklifi","trade_quote",pk)
        facts = [("Teklif sürümü",item.version_no)]
    else:
        raise Http404
    require(can_approve(request,p) and writable(p,c))
    if request.method=="GET":
        require(item.status==status)
    if kind!="delivery":
        from contracts.workspace import amount
        facts.append(("Toplam",amount(item.total_original,item.currency)))
    choices = ["accept","reject"]+(["revision_required"] if kind=="delivery" else [])
    fields = {"choice":status_field(choices,"Karar"),"comment":paragraph("Karar notu",False)}
    if kind=="delivery":
        fields["submission_no"] = forms.IntegerField(min_value=1,widget=forms.HiddenInput)
    form = command_form(request,fields,{"submission_no":getattr(item,"current_submission_no",None)})
    def save(key,v):
        target = {"delivery":"deliverable","quote":"change_quote","version":"contract_version"}[kind]
        service(request,p).decide(key,target,pk,**v)
        return back["url"]
    return submit_page(request,"Müşteri kararı",form,save,back,facts=facts,related=related,
                       confirm="Seçtiğiniz karar kayda geçecek ve değiştirilemeyecek. Onaylıyor musunuz?")
