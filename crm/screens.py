from django import forms
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone

from common.models import AuditEvent, File
from core.models import Contact, Membership, Party
from core.work_queries import projects, search
from core.workspace import ListFilter, choice, day, link, listing, money, page_links, screen, show, workspace_form
from crm.reports import pipeline
from crm.services import PublisherCRM, READERS, SALES
from releases.models import Build
from releases.workspace import field, select, worklist

KINDS = dict(client="Müşteri", publisher="Yayıncı", supplier="Tedarikçi", studio="Stüdyo", other="Diğer")
TYPES = dict(publisher_deal="Yayıncılık anlaşması", codev_sale="Ortak geliştirme")
STAGES = dict(identified="Belirlendi", contacted="İletişim kuruldu", materials_sent="Materyal gönderildi",
              meeting="Görüşme", proposal="Teklif", won="Kazanıldı", paused="Duraklatıldı", lost="Kaybedildi")
FLOW = ("identified","contacted","materials_sent","meeting","proposal","won")
CHANNELS = dict(call="Telefon",email="E-posta",meeting="Toplantı",other="Diğer")
QUEUES = dict(due="Vadesi gelenler",today="Bugün",overdue="Gecikmiş",unassigned="Atanmamış",no_action="Sonraki aksiyon eksik")


def service(request):
    return PublisherCRM(request.user,request.studio.organization_id)


def tenant(request,model):
    return model.objects.filter(organization_id=request.studio.organization_id)


def party_for(request,pk):
    return get_object_or_404(tenant(request,Party),pk=pk)


def crm_rows(request):
    _, rows = service(request)._read_scope()
    return rows.select_related("party","contact","owner_member__user")


def opportunity(request,pk):
    return get_object_or_404(crm_rows(request),pk=pk)


def new_name(label,limit=255,required=True):
    return forms.CharField(label=label,max_length=limit,required=required)


def moment(label):
    return forms.DateTimeField(label=label+" (UTC)",required=False,widget=forms.DateTimeInput(attrs={"type":"datetime-local"}))


@screen("opportunities", SALES)
def parties(request):
    return worklist(request,"Firmalar",tenant(request,Party),["Firma","Tür","Durum"],
                    lambda p:[link(p.name,"party",p.pk),KINDS[p.kind],"Etkin" if p.active else "Pasif"],"name","name",
                    {"kind":choice("Firma türü",KINDS.items(),required=False)},{"kind":"kind"},
                    actions=[link("Firma oluştur","party_new"),link("İçe aktar","import_parties"),link("Fırsatlar","opportunities")])


@screen("opportunities", SALES)
def directory_detail(request,pk,contact=False):
    obj = get_object_or_404(tenant(request,Contact).select_related("party"),pk=pk) if contact else party_for(request,pk)
    party = obj.party if contact else obj
    facts = ([("Firma",party.name),("E-posta",obj.email),("Telefon",obj.phone)] if contact else
             [("Tür",KINDS[obj.kind]),("Web sitesi",obj.website),("Vergi referansı",obj.tax_ref),("Durum","Etkin" if obj.active else "Pasif")])
    actions = ([link("Kişiyi düzenle","contact_edit",pk),link("Firma","party",party.pk)] if contact else
               [link("Firmayı düzenle","party_edit",pk),link("Kişi ekle","contact_new",pk),link("Fırsat aç","opp_new",pk),
                link("Firmanın fırsatları","opportunities",party=pk)])
    events = tenant(request,AuditEvent).filter(entity_type=obj._meta.db_table,entity_id=pk).order_by("-created_at")
    related = [link(c.name,"contact",c.pk) for c in tenant(request,Contact).filter(party=party).order_by("name","id")] if not contact else []
    labels = {"crm.party":"Firma oluşturuldu","crm.party_edit":"Firma düzenlendi","crm.contact":"Kişi oluşturuldu","crm.contact_edit":"Kişi düzenlendi"}
    filters=ListFilter(request,{"action":choice("İşlem",labels.items(),required=False)},[("-created_at","En yeni"),("created_at","En eski")])
    if filters.values.get("action"):
        events=events.filter(action=filters.values["action"])
    return listing(request,obj.name,events,filters,filters.values.get("sort") or "-created_at",["Kayıt geçmişi","İşlem"],
                   lambda e:[e.created_at,labels.get(e.action,e.action)],facts=facts,related=related,actions=actions,
                   trail=[link("Firmalar","parties")])


@screen("opportunities", SALES,write=True)
def directory_form(request,pk=None,mode="party_new"):
    api = service(request)
    is_contact = mode.startswith("contact")
    edit = mode.endswith("edit")
    contact = get_object_or_404(tenant(request,Contact),pk=pk) if mode=="contact_edit" else None
    party = contact.party if contact else (party_for(request,pk) if pk else None)
    obj = (contact if is_contact else party) if edit else None
    fields = {"name":new_name("Ad soyad" if is_contact else "Firma adı")}
    if is_contact:
        fields.update(email=forms.EmailField(label="E-posta",required=False),phone=new_name("Telefon",64,False))
    else:
        fields.update(kind=choice("Tür",KINDS.items()),website=forms.URLField(label="Web sitesi",required=False),tax_ref=new_name("Vergi referansı",128,False))
        if edit:
            fields["active"]=forms.BooleanField(label="Etkin",required=False)
    def save(key,values):
        data = {k:(None if v=="" else v) for k,v in values.items()}
        if edit:
            result = api.update_directory(pk,key,contact=is_contact,**data)
        elif is_contact:
            result = api.create_contact(key,party_id=party.pk,**data)
        else:
            result = api.create_party(key,**data)
        return reverse("contact" if is_contact else "party",args=[result])
    title = {"party_new":"Firma oluştur","party_edit":"Firmayı düzenle","contact_new":"Kişi ekle","contact_edit":"Kişiyi düzenle"}[mode]
    return workspace_form(request,title,fields,save,link(party.name,"party",party.pk) if party else link("Firmalar","parties"),
                          initial={k:getattr(obj,k) for k in fields} if edit else None,confirm="Firma bilgileri güncellensin mi?" if mode=="party_edit" else None)


@screen("opportunities",READERS)
def opp_list(request):
    rows = crm_rows(request)
    firms = tenant(request,Party).filter(pk__in=rows.values("party_id"))
    filters = ListFilter(request,{"q":search(),"stage":choice("Aşama",STAGES.items(),required=False),
                                 "party":select("Firma",firms,"name",False),"project":select("Proje",projects(request),"code",False)},
                         [("title","Ada göre"),("next_followup_on","Takip tarihine göre"),("-updated_at","Son güncellenen")])
    v = filters.values
    if v.get("q"):
        rows = rows.filter(title__icontains=v["q"])
    for key in ("stage","party"):
        if v.get(key):
            rows = rows.filter(**{key:v[key]})
    if v.get("project"):
        rows = rows.filter(Q(project_id=v["project"])|Q(converted_project_id=v["project"]))
    actions = [link("Firma seç / fırsat aç","parties"),link("Satış hattı","crm_pipeline"),link("Takip kuyruğu","crm_followups")] if request.studio.role in SALES else []
    return listing(request,"Satış fırsatları",rows,filters,v.get("sort") or "title",["Fırsat","Firma","Aşama","Sorumlu","Takip"],
                   lambda o:[link(o.title,"opp",o.pk),o.party.name,STAGES[o.stage],o.owner_member.user.full_name if o.owner_member else "Atanmamış",
                             o.next_followup_on],actions=actions)


@screen("opportunities",READERS)
def opp_detail(request,pk):
    obj = opportunity(request,pk)
    scope = {p.pk:p for p in projects(request).filter(pk__in=[obj.project_id,obj.converted_project_id])}
    facts = [("Firma",obj.party.name),("Tür",TYPES[obj.type]),("Aşama",STAGES[obj.stage]),("İletişim kişisi",obj.contact.name if obj.contact else None),
             ("Sorumlu",obj.owner_member.user.full_name if obj.owner_member else "Atanmamış"),("Sonraki takip",obj.next_followup_on),
             ("İlgili oyun",scope[obj.project_id].name if obj.project_id in scope else None),
             ("Dönüşen proje",scope[obj.converted_project_id].name if obj.converted_project_id in scope else None)]
    if request.studio.role != "project_manager":
        from core.templatetags.studio import format_tr_money
        facts.append(("Tahmini ticari değer",format_tr_money(obj.estimated_value_original, obj.currency) if obj.estimated_value_original is not None else None))
    if obj.stage=="lost":
        facts.append(("Kayıp gerekçesi",obj.lost_reason))
    if obj.stage=="paused":
        facts.append(("Dönülecek aşama",STAGES.get(obj.previous_stage)))
    actions = []
    if request.studio.role in SALES:
        if obj.stage not in ("won","lost"):
            actions.extend([link("Düzenle","opp_edit",pk),link("Aşama değiştir","opp_stage",pk)])
        actions.extend([link("Görüşme kaydet","opp_activity",pk),link("Materyal kaydet","opp_material",pk)])
        if obj.stage=="won" and not obj.converted_project_id:
            actions.append(link("Projeye dönüştür","opp_convert",pk))
    related = [link(scope[key].name,"project",key) for key in dict.fromkeys([obj.project_id,obj.converted_project_id]) if key in scope]
    sections = {"stages":"Aşama geçmişi","activities":"Görüşmeler","materials":"Gönderilen materyaller"}
    filters = ListFilter(request,{"section":choice("Geçmiş",sections.items(),required=False)},[("recent","En yeni"),("old","En eski")])
    section = filters.values.get("section") or "stages"
    if section=="stages":
        columns = ["Tarih","Önce","Sonra"]
        events = tenant(request,AuditEvent).filter(entity_type="opportunities",entity_id=pk,action__in=["crm.create","crm.stage"]).order_by("-created_at","-id")
        rows = [[e.created_at,STAGES.get((e.before_json or {}).get("stage")),STAGES[(e.after_json or {}).get("stage","identified")]] for e in events]
    else:
        history = service(request).history(pk)
        if section=="activities":
            columns = ["Görüşme tarihi","Kanal","Kişi","Sonuç","Sonraki aksiyon","Takip"]
            names = dict(tenant(request,Contact).filter(party=obj.party,pk__in=[r["contact_id"] for r in history[section]]).values_list("pk","name"))
            rows = [[r["occurred_at"],CHANNELS[r["channel"]],names.get(r["contact_id"]),r["summary"],r["next_action"],r["followup_on"]] for r in history[section]]
        else:
            columns = ["Gönderim tarihi","Dosya sürümü","Build sürümü","Build no","Not"]
            rows = []
            for r in history[section]:
                evidence = r["evidence_snapshot"]
                file,build = evidence.get("file",{}),evidence.get("build",{})
                rows.append([r["sent_at"],file.get("version_ref") or evidence.get("file_version"),
                             build.get("label") or evidence.get("build_label"),build.get("number") or evidence.get("build_number"),r["note"]])
    if filters.values.get("sort")=="old":
        rows.reverse()
    page = Paginator([] if filters.errors else rows,filters.values.get("page_size") or 25).get_page(request.GET.get("page"))
    return show(request,obj.title,facts=facts,related=related,actions=actions,filters=filters,
                columns=columns,rows=list(page),page=page_links(page),trail=[link("Satış fırsatları","opportunities")])


@screen("opportunities",SALES,write=True)
def opp_form(request,pk,mode):
    api = service(request)
    obj = None if mode=="new" else opportunity(request,pk)
    party = obj.party if obj else party_for(request,pk)
    contacts = tenant(request,Contact).filter(party=party)
    members = tenant(request,Membership).filter(active=True,user__is_active=True)
    fields = {}
    initial = {}
    if mode in ("new","edit"):
        if obj and obj.stage in ("won","lost"):
            raise PermissionDenied
        fields = {"title":new_name("Fırsat adı"),"type":choice("Tür",TYPES.items()),"contact_id":select("İlgili kişi",contacts,"name",False),
                  "owner_member_id":select("Sorumlu",members.filter(role__in=SALES),"user__full_name",False),
                  "next_followup_on":day("Sonraki takip",False),"estimated_value_original":money("Tahmini ticari değer",False),
                  "currency":new_name("Para birimi",3,False)}
        if obj:
            initial = {k:getattr(obj,k) for k in fields}
        else:
            fields["project_id"] = select("İlgili oyun / proje",projects(request).exclude(state="archived"),"name",False)
    elif mode=="stage":
        if obj.stage in ("won","lost"):
            raise PermissionDenied
        choices = [("resume","Önceki aşamaya dön")] if obj.stage=="paused" else [(s,STAGES[s]) for s in [FLOW[FLOW.index(obj.stage)+1],"paused"]]
        fields = {"stage":choice("Yeni aşama",choices+[("lost","Kaybedildi")]),"reason":field("Kayıp gerekçesi",False)}
    elif mode=="activity":
        fields = {"occurred_at":moment("Görüşme tarihi"),"channel":choice("Kanal",CHANNELS.items()),"contact_id":select("İlgili kişi",contacts,"name",False),
                  "summary":field("Görüşme sonucu"),"next_action":field("Sonraki aksiyon",False),"followup_on":day("Takip tarihi",False)}
    elif mode=="material":
        files = tenant(request,File).filter(archived_at=None).filter(Q(project_id=obj.project_id)|Q(project_id=None)).filter(version_ref__isnull=False).exclude(version_ref="")
        builds = tenant(request,Build).filter(project_id=obj.project_id,file__archived_at=None)
        if request.studio.role=="sales":
            files = files.filter(Q(owner_member=request.studio)|Q(visibility="client"))
            builds = builds.filter(client_visible=True,file__visibility="client")
        fields = {"sent_at":moment("Gönderim tarihi"),"file_id":select("Sunum / dosya",files,"name",False),
                  "build_id":select("Build",builds,"version_label",False),"note":field("Gönderim notu",False)}
    else:
        if obj.stage!="won":
            raise PermissionDenied
        eligible = projects(request).exclude(state="archived")
        if party.kind=="publisher":
            eligible = eligible.filter(pk=obj.project_id).exclude(kind="client_codev")
        else:
            eligible = eligible.filter(kind="client_codev",client_party=party) if party.kind=="client" else eligible.none()
        fields = {"project_id":select("Mevcut uygun proje",eligible,"name",False)}
        if party.kind=="client" and party.active:
            fields.update(code=new_name("Yeni proje kodu",64,False),name=new_name("Yeni proje adı",255,False),
                          manager_id=select("Yeni proje yöneticisi",members.filter(role__in=("admin","project_manager")),"user__full_name",False))
    def save(key,data):
        for k in list(data):
            if (k.endswith("_id") or mode=="convert") and data[k]=="":
                data[k]=None
        if mode=="new":
            return reverse("opp",args=[api.create(key,party_id=pk,**data)])
        if mode=="edit":
            api.edit(pk,key,**data)
        elif mode=="stage":
            if data["stage"]=="lost" and not data["reason"]:
                raise forms.ValidationError("Kaybedilen fırsatın gerekçesini girin.")
            api.transition(pk,data["stage"],key,reason=data["reason"])
        elif mode=="activity":
            api.activity(pk,key,**data)
        elif mode=="material":
            if not (data["file_id"] or data["build_id"]):
                raise forms.ValidationError("Kaydedilecek dosyayı veya build’i seçin.")
            api.material(pk,key,**data)
        else:
            result = api.convert(pk,key,**data)
            return reverse("project",args=[result])
        return reverse("opp",args=[pk])+({"activity":"?section=activities","material":"?section=materials"}.get(mode,""))
    titles = dict(new="Fırsat oluştur",edit="Fırsatı düzenle",stage="Satış aşaması",activity="Görüşme kaydet",material="Materyal geçmişine ekle",convert="Projeye dönüştür")
    hints = dict(material="Daha önce yapılan gönderimin tarihini ve sürümünü kaydedin.",
                 convert="Mevcut bir projeyi seçin veya müşteri firması için yeni proje bilgilerini girin.")
    return workspace_form(request,titles[mode],fields,save,link(obj.title,"opp",pk) if obj else link(party.name,"party",pk),
                          initial=initial,description=hints.get(mode),confirm={"convert":"Fırsat bu projeye bağlansın mı?","stage":"Aşama güncellensin mi?"}.get(mode))


@screen("opportunities",SALES)
def followups(request):
    filters = ListFilter(request,{"queue":choice("Takip grubu",QUEUES.items(),required=False),"q":search()},
                         [("next_followup_on","Takip tarihine göre"),("title","Ada göre")])
    v = filters.values
    rows = service(request).followups(v.get("queue") or "due")
    if v.get("q"):
        rows = rows.filter(title__icontains=v["q"])
    return listing(request,"Satış takipleri",rows,filters,v.get("sort") or "next_followup_on",["Fırsat","Aşama","Takip tarihi","Sonraki aksiyon"],
                   lambda r:[link(r["title"],"opp",r["id"]),STAGES[r["stage"]],r["next_followup_on"],r["action"] or "Aksiyon bekliyor"],
                   actions=[link("Satış hattı","crm_pipeline"),link("Tüm fırsatlar","opportunities")])


@screen("opportunities",SALES)
def pipeline_view(request):
    data = pipeline(request.user,request.studio.organization_id)
    counts = {r["stage"]:r["stage_total"] for r in data}
    stages = [dict(label=STAGES[s],count=int(counts.get(s,0)),url=reverse("opportunities",query={"stage":s})) for s in STAGES]
    filters = ListFilter(request,{"stage":choice("Aşama",STAGES.items(),required=False)},[("stage","Aşama sırası"),("-count","Fırsat sayısı")])
    rows = [r for r in data if not filters.errors and (not filters.values.get("stage") or r["stage"]==filters.values["stage"])]
    rows.sort(key=lambda r:-r["opportunities"] if filters.values.get("sort")=="-count" else list(STAGES).index(r["stage"]))
    page = Paginator(rows,filters.values.get("page_size") or 25).get_page(request.GET.get("page"))
    parties = dict(tenant(request,Party).filter(pk__in=[r["party_id"] for r in page]).values_list("pk","name"))
    owners = dict(tenant(request,Membership).filter(pk__in=[r["owner_member_id"] for r in page]).values_list("pk","user__full_name"))
    return render(request,"crm/pipeline.html",{**request.workspace,"page_title":"Satış hattı","stages":stages,"filters":filters,
                  "columns":["Aşama","Firma","Sorumlu","Fırsat","Tahmini değer","Döviz","Bugün","Gecikmiş","Aksiyon eksik"],
                  "rows":[[STAGES[r["stage"]],parties[r["party_id"]],owners.get(r["owner_member_id"],"Atanmamış"),r["opportunities"],
                           r["estimated_value"],r["currency"],r["today"],r["overdue"],r["missing_action"]] for r in page],
                  "page":page_links(page),"actions":[link("Takip kuyruğu","crm_followups"),link("Fırsatlar","opportunities")],
                  "related":[link(fmt.upper()+" indir","export_report",request.studio.organization_id,"pipeline",fmt,
                                  stage=filters.values.get("stage") or "") for fmt in ("csv","pdf","xlsx","json","xml")] if not filters.errors else []})
