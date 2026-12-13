from uuid import UUID

from django.shortcuts import get_object_or_404

from common.models import AuditEvent
from core.models import Membership
from core.workspace import ListFilter, choice, day, link, listing, screen, show
from releases.workspace import select

ROLES = ("admin","finance")
# Historical payloads include free text and external addresses. Render only typed values.
ENUM_VALUES = set("""draft active completed closed cancelled submitted approved returned void sent accepted rejected
recorded posted reversed planned paused archived ready preparing released available retired internal client unknown
restricted allowed open started invited withdrawn todo done waived identified contacted materials_sent meeting proposal
won lost member admin finance project_manager sales tester critical major minor blocker accept reject revision_required""".split())
ENUM_FIELDS = {"state","status","stage","role","severity","choice","visibility","reuse_status","status_at_check"}


def summary(data):
    if not isinstance(data,dict):
        return None
    record = data.get("record",data)
    if not isinstance(record,dict):
        return None
    values = []
    for key,value in record.items():
        if key in ENUM_FIELDS and isinstance(value,str) and value in ENUM_VALUES:
            values.append(f"{key} = {value}")
        elif key in ("minutes","submission_no","version_no","build_number") and type(value) is int:
            values.append(f"{key} = {value}")
        elif key in ("active","archived","stale","client_visible") and type(value) is bool:
            values.append(f"{key} = {'Evet' if value else 'Hayır'}")
    return " · ".join(values) or None


@screen("audit",ROLES)
def audit(request):
    rows = AuditEvent.objects.filter(organization_id=request.studio.organization_id).select_related("actor_member__user")
    def values(key):
        return [(v,v) for v in rows.order_by(key).values_list(key,flat=True).distinct()]
    filters = ListFilter(request,{
        "action":choice("İşlem",values("action"),required=False),
        "actor":select("Kullanıcı",Membership.objects.filter(organization=request.studio.organization,pk__in=rows.values("actor_member_id")),"user__full_name",False),
        "entity":choice("Kayıt türü",values("entity_type"),required=False),
        "start":day("Başlangıç",False),"end":day("Bitiş",False)},
        [("-happened_at","En yeni"),("happened_at","En eski")])
    v = filters.values
    if v.get("start") and v.get("end") and v["start"]>v["end"]:
        filters.add_error("end","Bitiş tarihi başlangıçtan önce olamaz.")
    for key,path in [("action","action"),("actor","actor_member_id"),("entity","entity_type"),
                     ("start","happened_at__date__gte"),("end","happened_at__date__lte")]:
        if v.get(key):
            rows = rows.filter(**{path:v[key]})
    return listing(request,"Denetim kayıtları",rows,filters,v.get("sort") or "-happened_at",
                   ["İşlem","Zaman","Kullanıcı","Kayıt türü"],
                   lambda e:[link(e.action,"audit_detail",e.pk),e.happened_at,e.actor_member.user.full_name if e.actor_member else "Sistem",e.entity_type])


@screen("audit",ROLES)
def detail(request,pk):
    event = get_object_or_404(AuditEvent.objects.select_related("actor_member__user"),organization=request.studio.organization,pk=pk)
    try:
        request_ref = str(UUID(event.request_id))
    except ValueError:
        request_ref = "Serbest biçimli kimlik gizlendi"
    return show(request,event.action,trail=[link("Denetim kayıtları","audit")],facts=[
        ("Zaman",event.happened_at),("Kullanıcı",event.actor_member.user.full_name if event.actor_member else "Sistem"),
        ("Kayıt türü",event.entity_type),("Kayıt kimliği",event.entity_id),("İstek kimliği",request_ref),
        ("Önce",summary(event.before_json)),("Sonra",summary(event.after_json)),
        ("Gerekçe","Serbest metin kaydedildi" if event.reason else None)])
