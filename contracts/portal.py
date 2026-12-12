from django.db.models import CharField, F, Value

from contracts.workspace import deliveries, projects, quotes, requests_for, versions
from contracts.queries import client_visible_evidence
from contracts.models import DeliverableSubmission
from core.workspace import ListFilter, choice, link, listing, screen

@screen("portal",("client",))
def portal(request):
    approvals = projects(request,approval=True)
    visible = deliveries(request)
    from django.db.models import Exists, OuterRef
    evidence = client_visible_evidence(DeliverableSubmission.objects.filter(deliverable_id=OuterRef("pk"),
                                                                           submission_no=OuterRef("current_submission_no")))
    due = visible.filter(project__in=approvals,status="submitted",contract__status__in=("draft","active")).exclude(project__state="archived").filter(Exists(evidence))
    signed = versions(request).filter(contract__project__in=approvals,status="sent",contract__status__in=("draft","active")).exclude(contract__project__state="archived")
    offers = quotes(request).filter(change_request__project__in=approvals,status="sent",change_request__status="quoted",
                                   change_request__contract__status__in=("draft","active")).exclude(change_request__project__state="archived")
    f = ListFilter(request,{"type":choice("Karar türü",[("version","Sözleşme sürümü"),("delivery","Teslimat"),("quote","Ek iş teklifi")],required=False)},
                   [("-updated_at","En yeni"),("updated_at","En eski")])
    def group(rows,kind,title):
        return rows.order_by().annotate(kind=Value(kind,output_field=CharField()),caption=title).values("pk","updated_at","kind","caption")
    groups = {"delivery":group(due,"delivery",F("title")), "version":group(signed,"version",F("contract__title")),
              "quote":group(offers,"quote",Value("Ek iş teklifi",output_field=CharField()))}
    items = list(groups.values())
    rows = groups.get(f.values.get("type")) if f.values.get("type") else items[0].union(*items[1:])
    if rows is None: rows = items[0].none()
    names = {"delivery":"Teslimat","version":"Sözleşme sürümü","quote":"Ek iş teklifi"}
    return listing(request,"Müşteri alanı",rows,f,f.values.get("sort") or "-updated_at",
                   ["Onayınızı bekleyen kayıt","Tür","Son değişiklik"],lambda r:[
                       link(r["caption"],"trade_decision",r["kind"],r["pk"]),names[r["kind"]],r["updated_at"]],
                   facts=[("Paylaşılan teslimatlar",visible.count()),("Açtığınız talepler",requests_for(request).count())],
                   related=[link("Paylaşılan teslimatlar","deliveries"),link("Sözleşmeler","trade_contracts"),
                            link("Taleplerim","changes"),link("Teklifler","trade_quotes"),link("Bildirimler","inbox")])
