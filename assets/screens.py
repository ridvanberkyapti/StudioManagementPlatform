from django import forms
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import reverse

from assets.models import Asset, AssetTag, ProjectAsset, Tag
from assets.reports import license_risks
from assets.services import AssetLibrary, MANAGERS, READERS
from common.models import File
from core.models import Party
from core.work_queries import projects, search
from core.workspace import ListFilter, choice, day, link, listing, page_links, screen, show, workspace_form
from releases.workspace import field, select

CATEGORIES = dict(image="Görsel", model="3D model", animation="Animasyon", audio="Ses", code="Kod", other="Diğer")
STATUS = dict(allowed="İzinli", restricted="Kısıtlı", unknown="Bilinmiyor")
VISIBILITY = dict(internal="Stüdyo içi", client="Müşteri paylaşımına uygun")


def library(request):
    return AssetLibrary(request.user, request.studio.organization_id)


def accessible_files(request):
    rows = File.objects.filter(organization=request.studio.organization, archived_at=None)
    return rows if request.studio.role == "admin" else rows.filter(project__in=projects(request))


def available_tags(request, versions):
    tags = Tag.objects.filter(organization=request.studio.organization)
    if request.studio.role == "admin":
        return tags
    return tags.filter(pk__in=AssetTag.objects.filter(asset_id__in=versions.values("asset_id")).values("tag_id"))


def owners(request, versions):
    parties = Party.objects.filter(organization=request.studio.organization)
    if request.studio.role == "admin":
        return parties
    return parties.filter(Q(pk__in=versions.values("license__owner_party_id")) |
                          Q(pk__in=projects(request).values("client_party_id")))


def asset_for(request, pk):
    lib = library(request)
    rows = Asset.objects.filter(organization=request.studio.organization)
    if request.studio.role != "admin":
        rows = rows.filter(pk__in=lib._versions(request.studio).values("asset_id"))
    return get_object_or_404(rows, pk=pk)


def version_for(request, pk):
    return get_object_or_404(library(request)._versions(request.studio).select_related(
        "asset", "license__owner_party", "license__reviewed_by__user", "file"), pk=pk)


@screen("asset_catalog", READERS)
def catalog(request):
    lib = library(request)
    versions = lib._versions(request.studio)
    filters = ListFilter(request, {
        "search": search(), "category": choice("Kategori", CATEGORIES.items(), required=False),
        "tag": select("Etiket", available_tags(request, versions), "name", False),
        "engine": search("Motor"), "version": search("Sürüm"),
        "owner": select("Sahip firma", owners(request, versions), "name", False),
        "status": choice("Lisans", STATUS.items(), required=False),
        "project": select("Kullanılan proje", projects(request), "code", False),
        "updated_since": day("Güncelleme başlangıcı", False),
        "archive": choice("Katalog", [("archived", "Arşiv")], required=False),
    }, [("name", "Ada göre"), ("-updated_at", "Son güncellenen")])
    keys = ("search", "category", "tag", "engine", "version", "owner", "status", "project")
    args = {key: filters.values[key] for key in keys if filters.values.get(key)}
    rows = lib.catalog_rows(archived=filters.values.get("archive") == "archived", **args)
    if filters.values.get("updated_since"):
        rows = rows.filter(updated_at__date__gte=filters.values["updated_since"])
    actions = [link("Varlık oluştur", "asset_new")] if request.studio.role == "admin" else []
    if request.studio.role in MANAGERS:
        actions.append(link("Lisans riskleri", "asset_risks"))
    return listing(request, "Varlık kütüphanesi", rows, filters, filters.values.get("sort") or "name",
                   ["Varlık", "Kategori", "Paylaşım sınıfı", "Güncelleme"],
                   lambda a: [link(a.name,"asset",a.pk), CATEGORIES[a.category], VISIBILITY[a.visibility], a.updated_at], actions=actions)


@screen("asset_catalog", READERS)
def detail(request, pk):
    asset = asset_for(request, pk)
    lib = library(request)
    tags = AssetTag.objects.filter(asset=asset).order_by("tag__name").values_list("tag__name", flat=True)
    actions = []
    if not asset.archived_at:
        if request.studio.role in ("admin","member"):
            actions.append(link("Sürüm ekle", "asset_version_new", pk))
        if request.studio.role == "admin":
            actions.extend([link("Düzenle","asset_edit",pk), link("Etiketleri yönet","asset_tags",pk), link("Arşivle","asset_archive",pk)])
    versions = lib.history_rows(pk)
    filters = ListFilter(request,{"q":search("Sürüm etiketi")},[("created_at","İlk sürüm"),("-created_at","Son sürüm")])
    if filters.values.get("q"):
        versions = versions.filter(version_label__icontains=filters.values["q"])
    return listing(request, asset.name, versions, filters, filters.values.get("sort") or "created_at",
                ["Sürüm geçmişi","Motor","Uyumluluk","Sürüm notları"],
                lambda v:[link(v["version_label"],"asset_version",v["id"]),v["engine"],v["compatibility_note"],v["notes"]],
                facts=[("Kategori", CATEGORIES[asset.category]), ("Açıklama",asset.description),
                ("Etiketler", ", ".join(tags)), ("Paylaşım sınıfı",VISIBILITY[asset.visibility]), ("Durum","Arşiv" if asset.archived_at else "Etkin")],
                actions=actions, trail=[link("Varlık kütüphanesi","asset_catalog")])


@screen("asset_catalog", ("admin",), write=True)
def asset_form(request, pk=None, mode="new"):
    lib = library(request)
    asset = asset_for(request,pk) if pk else None
    if asset and asset.archived_at and mode != "archive":
        raise PermissionDenied
    fields = {}
    initial = {}
    if mode == "tags":
        tags = Tag.objects.filter(organization=request.studio.organization)
        fields = {"name":forms.CharField(label="Yeni etiket",max_length=100,required=False),
                  "tag":select("Kayıtlı etiket",tags,"name",False),
                  "action":choice("İşlem",[("add","Ekle"),("remove","Kaldır")])}
    elif mode != "archive":
        fields = {"name":forms.CharField(label="Varlık adı",max_length=255), "category":choice("Kategori",CATEGORIES.items()),
                  "description":field("Açıklama",False), "visibility":choice("Paylaşım sınıfı",VISIBILITY.items())}
        initial = {k:getattr(asset,k) for k in fields} if asset else {"visibility":"internal"}
    def save(key, data):
        if mode == "tags":
            if bool(data["name"]) == bool(data["tag"]) or (data["action"]=="remove" and not data["tag"]):
                raise forms.ValidationError("Bir etiket seçin veya eklemek için yeni bir ad girin.")
            tag = data["tag"] or lib.create_tag(data["name"],key)
            lib.tag(pk,tag,key,attach=data["action"]=="add")
            target = pk
        elif mode == "archive":
            target = lib.archive(pk,key)
        elif asset:
            target = lib.edit_asset(pk,key,**data)
        else:
            target = lib.create_asset(key,**data)
        return reverse("asset",args=[target])
    title = {"tags":"Etiketleri yönet","archive":"Varlığı arşivle","edit":"Varlığı düzenle","new":"Varlık oluştur"}[mode]
    return workspace_form(request,title,fields,save,link(asset.name,"asset",pk) if asset else link("Katalog","asset_catalog"),
                          initial=initial,confirm="Bu varlık arşivlensin mi?" if mode=="archive" else None)


@screen("asset_catalog", READERS)
def version(request, pk):
    v = version_for(request,pk)
    info = library(request).version_detail(pk)
    license = v.license
    facts = [("Motor",v.engine),("Uyumluluk",v.compatibility_note),("Sürüm notları",v.notes),("Dosya sürümü",info["file_version"]),
             ("Sahip firma",license.owner_party.name if license.owner_party else None),("Güncel lisans",STATUS[license.reuse_status]),
             ("Kullanım kısıtlamaları",license.restrictions_text),("İnceleyen",license.reviewed_by.user.full_name if license.reviewed_by else None),
             ("İnceleme tarihi",license.reviewed_at)]
    related = []
    if "file" in info and not v.file.archived_at:
        related.append({"label":info["file"]["name"], "url":info["file"]["url"]})
    actions = []
    if request.studio.role in MANAGERS:
        if not v.asset.archived_at:
            actions.append(link("Projeye bağla","asset_link",pk))
        if can_review(request,v):
            actions.append(link("Lisansı incele","asset_review",pk))
            facts.append(("Müşteri izni / sözleşme koşulu",license.client_permission_note))
            if license.source_url:
                related.append({"label":"Lisans kaynağı","url":license.source_url})
            ids = [license.license_file_id,license.client_permission_file_id]
            for f in accessible_files(request).filter(pk__in=ids):
                related.append({"label":f.name,"url":f.external_url})
    usage = ProjectAsset.objects.filter(asset_version=v,project__in=projects(request)).select_related("project","checked_by__user")
    filters = ListFilter(request,{"q":search("Proje kodu")},[("project__code","Proje kodu"),("-checked_at","Son kontrol")])
    if filters.values.get("q"):
        usage = usage.filter(project__code__icontains=filters.values["q"])
    return listing(request,f"{v.asset.name} · {v.version_label}",usage,filters,filters.values.get("sort") or "project__code",
                ["Proje","Amaç","Bağlandığında","Güncel","İstisna gerekçesi","Kontrol eden","Tarih"],
                lambda u:[link(u.project.code,"project",u.project_id),u.purpose,STATUS[u.status_at_check],STATUS[license.reuse_status],
                          u.exception_reason,u.checked_by.user.full_name,u.checked_at],
                facts=facts,related=related,actions=actions,trail=[link(v.asset.name,"asset",v.asset_id)])


def can_review(request,v):
    if request.studio.role == "admin":
        return True
    documents = {key for key in (v.license.license_file_id, v.license.client_permission_file_id) if key}
    scope = projects(request)
    return (request.studio.role=="project_manager" and scope.filter(pk=v.file.project_id).exists()
            and not ProjectAsset.objects.filter(asset_version=v).exclude(project__in=scope).exists()
            and (not documents or accessible_files(request).filter(pk__in=documents).count()==len(documents)))


@screen("asset_catalog", READERS, write=True)
def version_form(request, pk, mode):
    lib = library(request)
    v = None if mode=="new" else version_for(request,pk)
    asset = v.asset if v else asset_for(request,pk)
    files = accessible_files(request)
    initial = {}
    if mode=="new":
        if request.studio.role not in ("admin","member") or asset.archived_at:
            raise PermissionDenied
        fields = {"version_label":forms.CharField(label="Sürüm",max_length=255),
                  "file_id":select("Kayıtlı dosya",files.filter(version_ref__isnull=False).exclude(version_ref=""),"name",False),
                  "url":forms.URLField(label="Yeni dosya / depo adresi",max_length=2048,required=False),
                  "file_project":select("Yeni dosyanın projesi",projects(request).exclude(state="archived"),"name",False),
                  "version_ref":forms.CharField(label="Yeni dosyanın sürümü veya commit referansı",max_length=255,required=False),
                  "engine":forms.CharField(label="Motor",max_length=100,required=False),
                  "compatibility_note":field("Uyumluluk",False),"notes":field("Sürüm notları",False)}
    elif mode=="review":
        if not can_review(request,v):
            raise PermissionDenied
        fields = {"owner_party_id":select("Sahip firma",owners(request,lib._versions(request.studio)),"name",False),
                  "source_url":forms.URLField(label="Kaynak adresi",required=False),
                  "license_file_id":select("Lisans belgesi",files,"name",False),"reuse_status":choice("Yeniden kullanım",STATUS.items()),
                  "restrictions_text":field("Kullanım kısıtlamaları",False),"client_permission_note":field("Müşteri izni / sözleşme koşulu",False),
                  "client_permission_file_id":select("Müşteri izin belgesi",files,"name",False)}
        initial = {k:getattr(v.license,k) for k in fields}
    else:
        if request.studio.role not in MANAGERS or asset.archived_at:
            raise PermissionDenied
        fields = {"project":select("Proje",projects(request).exclude(state="archived"),"name"),"purpose":field("Kullanım amacı"),
                  "exception_reason":field("Yönetici istisnasının gerekçesi",v.license.reuse_status!="allowed")}
    def save(key,data):
        target = pk
        if mode=="new":
            url, project, ref = (data.pop(k) for k in ("url","file_project","version_ref"))
            if data["file_id"] and any((url,project,ref)):
                raise forms.ValidationError("Kayıtlı dosya seçtiğinizde yeni dosya alanlarını boş bırakın.")
            if not data["file_id"]:
                if not all((url,project,ref)):
                    raise forms.ValidationError("Kayıtlı dosya seçin veya yeni dosyanın adresini, projesini ve sürümünü girin.")
                data["file_id"] = lib.register_version_file(project,key,name=asset.name,url=url,version_ref=ref)
            target = lib.add_version(pk,key,**data)
        elif mode=="review":
            for name in ("owner_party_id","license_file_id","client_permission_file_id"):
                data[name] = data[name] or None
            lib.review_license(pk,key,**data)
        else:
            lib.link(data.pop("project"),pk,key,**data)
        return reverse("asset_version",args=[target])
    return workspace_form(request,{"new":"Sürüm ekle","review":"Lisans incelemesi","link":"Projede kullanım"}[mode],
                          fields,save,link(asset.name,"asset",asset.pk),initial=initial,
                          description="Kullanım istisnası bu proje için kaydedilir. Müşteri izni lisans incelemesinde belgelenir." if mode=="link" else None,
                          confirm="Lisans kararı kaydedilsin mi?" if mode!="new" else None)


@screen("asset_catalog", MANAGERS)
def risks(request):
    filters = ListFilter(request,{"status":choice("Güncel lisans",STATUS.items(),required=False)},[("name","Ada göre"),("-name","Ada göre azalan")])
    data = license_risks(request.user,request.studio.organization_id)
    rows = [r for r in data if not filters.errors and (not filters.values.get("status") or filters.values["status"]==r["reuse_status"])]
    rows.sort(key=lambda r:(r["name"],r["version_label"],r["version_id"]),reverse=filters.values.get("sort")=="-name")
    page = Paginator(rows,filters.values.get("page_size") or 25).get_page(request.GET.get("page"))
    return show(request,"Lisans riskleri",filters=filters,page=page_links(page),columns=["Varlık / sürüm","Güncel lisans","Sahip","İzin kaydı","Kullanılan projeler"],
                rows=[[link(r["name"]+" · "+r["version_label"],"asset_version",r["version_id"]),STATUS[r["reuse_status"]],r["owner"],
                       "Var" if r["permission_recorded"] else "Yok",", ".join(p["project"] for p in r["projects"])] for r in page],
                actions=[link(fmt.upper()+" indir","export_report",request.studio.organization_id,"licenses",fmt,
                              status=filters.values.get("status") or "") for fmt in ("csv","pdf","xlsx","json","xml")] if not filters.errors else [],
                trail=[link("Katalog","asset_catalog")])
