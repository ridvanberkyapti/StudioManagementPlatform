from uuid import uuid4

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import DatabaseError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from assets.models import Asset, AssetTag, ProjectAsset, Tag
from assets.reports import license_risks
from assets.services import AssetLibrary, MANAGERS, READERS
from common.models import AuditEvent, File
from core.models import Party
from core.work_queries import projects, search
from core.workspace import ListFilter, choice, day, link, listing, page_links, screen, show, workspace_form
from integrations.drive import DriveError, drive_configured, drive_connection_for, upload_to_drive
from integrations.media import (
    ENGINE_GROUPS,
    build_drive_folder_path,
    fallback_media_file_url,
    normalize_engine_label,
    sanitize_filename,
    validate_drive_source_upload,
    validate_glb_upload,
    validate_preview_upload,
)
from integrations.models import AssetMedia
from releases.workspace import field, select

CATEGORIES = dict(image="Görsel", model="3D model", animation="Animasyon", audio="Ses", code="Kod", other="Diğer")
STATUS = dict(allowed="İzinli", restricted="Kısıtlı", unknown="Bilinmiyor")
VISIBILITY = dict(internal="Stüdyo içi", client="Müşteri paylaşımına uygun")
ENGINE_CHOICES = [
    ("Unity", "Unity"),
    ("Unreal Engine", "Unreal Engine"),
    ("Godot", "Godot"),
    ("Diğer", "Diğer"),
]
MEDIA_DEFERRED = ("preview_bytes", "model_bytes")
BULK_DRIVE_BATCH_LIMIT = 12


def _unsynced_drive_media_qs(organization_id, project_id=None):
    qs = (
        AssetMedia.objects.filter(
            organization_id=organization_id,
            drive_file_id="",
            asset__archived_at__isnull=True,
            asset_version__isnull=False,
        )
        .filter(Q(model_size__gt=0) | ~Q(preview_mime=""))
        .exclude(asset_version__file__archived_at__isnull=False)
        .exclude(asset_version__file__project__state="archived")
        .select_related("asset", "asset_version", "asset_version__file__project")
    )
    if project_id:
        qs = qs.filter(
            Q(asset_version__file__project_id=project_id)
            | Q(asset_version__projectasset__project_id=project_id)
        ).distinct()
    return qs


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
        "asset", "license__owner_party", "license__reviewed_by__user", "file", "file__project"), pk=pk)


def safe_version_project(request, v, visible_project_ids=None):
    """Return v.file.project only if the actor has access to that project, avoiding cross-project name leaks."""
    if not (v and v.file and v.file.project_id):
        return None
    if request.studio.role == "admin":
        return v.file.project
    if visible_project_ids is not None:
        return v.file.project if v.file.project_id in visible_project_ids else None
    return v.file.project if projects(request).filter(pk=v.file.project_id).exists() else None


def can_edit_version_media(request, v) -> bool:
    """Allow media/Drive mutations only when asset, file, and owning project are active and in actor scope."""
    if v.asset.archived_at:
        return False
    if v.file and v.file.archived_at:
        return False
    if v.file and v.file.project and v.file.project.state == "archived":
        return False
    if request.studio.role == "admin":
        return True
    return bool(v.file and v.file.project_id and projects(request).filter(pk=v.file.project_id).exists())


def _engine_group_q(group: str) -> Q:
    if group == "unity":
        return Q(engine__icontains="unity")
    if group == "unreal":
        return Q(engine__icontains="unreal") | Q(engine__icontains="ue4") | Q(engine__icontains="ue5")
    if group == "godot":
        return Q(engine__icontains="godot")
    if group == "other":
        return ~(
            Q(engine__icontains="unity")
            | Q(engine__icontains="unreal")
            | Q(engine__icontains="ue4")
            | Q(engine__icontains="ue5")
            | Q(engine__icontains="godot")
        )
    return Q()


def _latest_version_map(versions_qs, asset_ids):
    latest = {}
    for v in (
        versions_qs.filter(asset_id__in=asset_ids)
        .select_related("license", "file__project")
        .order_by("asset_id", "-created_at", "-id")
    ):
        if v.asset_id not in latest:
            latest[v.asset_id] = v
    return latest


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
    archived = filters.values.get("archive") == "archived"
    rows = lib.catalog_rows(archived=archived, **args)
    if filters.values.get("updated_since"):
        rows = rows.filter(updated_at__date__gte=filters.values["updated_since"])
    if filters.errors:
        rows = rows.none()

    # Engine group tabs (separate from exact ?engine= filter tested by crm/test_workspace.py)
    engine_group = request.GET.get("engine_group", "all")
    if engine_group not in {code for code, _ in ENGINE_GROUPS}:
        engine_group = "all"

    # Compute engine tab counts using the exact same version-matching semantics as the tab filter
    base_ids = set(rows.values_list("pk", flat=True))
    scoped_v = versions.filter(asset_id__in=base_ids) if base_ids else versions.none()
    unity_ids = set(scoped_v.filter(_engine_group_q("unity")).values_list("asset_id", flat=True).distinct())
    unreal_ids = set(scoped_v.filter(_engine_group_q("unreal")).values_list("asset_id", flat=True).distinct())
    godot_ids = set(scoped_v.filter(_engine_group_q("godot")).values_list("asset_id", flat=True).distinct())
    known_ids = unity_ids | unreal_ids | godot_ids
    counts = {
        "all": len(base_ids),
        "unity": len(unity_ids),
        "unreal": len(unreal_ids),
        "godot": len(godot_ids),
        "other": len(base_ids - known_ids),
    }

    if engine_group == "unity":
        rows = rows.filter(pk__in=unity_ids)
    elif engine_group == "unreal":
        rows = rows.filter(pk__in=unreal_ids)
    elif engine_group == "godot":
        rows = rows.filter(pk__in=godot_ids)
    elif engine_group == "other":
        rows = rows.exclude(pk__in=known_ids)

    view_mode = request.GET.get("view", "gallery")
    if view_mode not in ("gallery", "table"):
        view_mode = "gallery"

    order = filters.values.get("sort") or "name"
    page = Paginator(rows.order_by(order, "pk"), filters.values.get("page_size") or 24).get_page(request.GET.get("page"))
    page_assets = list(page)
    page_ids = [a.pk for a in page_assets]

    latest_versions = _latest_version_map(versions, page_ids)
    version_ids = [v.pk for v in latest_versions.values()]
    media_by_version = {
        m.asset_version_id: m
        for m in AssetMedia.objects.filter(
            organization_id=request.studio.organization_id,
            asset_version_id__in=version_ids,
        ).defer(*MEDIA_DEFERRED)
    }
    fallback_media_qs = AssetMedia.objects.filter(
        organization_id=request.studio.organization_id,
        asset_id__in=page_ids,
    ).defer(*MEDIA_DEFERRED)
    if request.studio.role != "admin":
        fallback_media_qs = fallback_media_qs.filter(Q(asset_version__in=versions) | Q(asset_version__isnull=True))
    media_by_asset = {}
    for m in fallback_media_qs.order_by("-updated_at", "-id"):
        media_by_asset.setdefault(m.asset_id, m)

    tags_by_asset = {}
    for at in AssetTag.objects.filter(asset_id__in=page_ids).select_related("tag").order_by("tag__name"):
        tags_by_asset.setdefault(at.asset_id, []).append(at.tag.name)

    visible_projects = projects(request)
    visible_project_ids = None if request.studio.role == "admin" else set(visible_projects.values_list("pk", flat=True))

    projects_by_asset = {}
    for pa in (
        ProjectAsset.objects.filter(
            asset_version__asset_id__in=page_ids,
            project__in=visible_projects,
        )
        .select_related("project", "asset_version")
        .order_by("project__code")
    ):
        lst = projects_by_asset.setdefault(pa.asset_version.asset_id, [])
        if pa.project.code not in lst:
            lst.append(pa.project.code)

    cards = []
    table_rows = []
    for a in page_assets:
        v = latest_versions.get(a.pk)
        media = media_by_version.get(v.pk) if v else None
        if not media:
            media = media_by_asset.get(a.pk)
        license_status = STATUS.get(v.license.reuse_status, "Bilinmiyor") if v and hasattr(v, "license") else "Bilinmiyor"
        engine_label = normalize_engine_label(v.engine) if v and v.engine else "Belirtilmedi"
        safe_proj = safe_version_project(request, v, visible_project_ids)
        linked_projects = projects_by_asset.get(a.pk, [])
        if not linked_projects and safe_proj:
            linked_projects = [safe_proj.code]
        folder_path = (
            media.drive_folder_path
            if (media and media.drive_folder_path and (request.studio.role == "admin" or safe_proj is not None))
            else (build_drive_folder_path(safe_proj, v.engine if v else "", a.category) if v else "")
        )
        cards.append({
            "asset": a,
            "category_label": CATEGORIES[a.category],
            "visibility_label": VISIBILITY[a.visibility],
            "latest_version": v,
            "media": media,
            "has_preview": bool(media and media.preview_mime),
            "has_model": bool(media and media.model_size > 0),
            "has_drive": bool(media and media.drive_file_id),
            "engine_raw": v.engine if v else "",
            "engine_label": engine_label,
            "license_status": license_status,
            "tags": tags_by_asset.get(a.pk, [])[:3],
            "projects": linked_projects[:3],
            "folder_path": folder_path,
        })
        table_rows.append([
            link(a.name, "asset", a.pk),
            CATEGORIES[a.category],
            engine_label,
            license_status,
            VISIBILITY[a.visibility],
            a.updated_at,
        ])

    def _query_url(**overrides):
        params = request.GET.copy()
        params.pop("page", None)
        for k, val in overrides.items():
            if val is None or val == "":
                params.pop(k, None)
            else:
                params[k] = val
        encoded = params.urlencode()
        return f"{request.path}?{encoded}" if encoded else request.path

    engine_tabs = [
        {
            "code": code,
            "label": lbl,
            "count": counts.get(code, 0),
            "active": engine_group == code,
            "url": _query_url(engine_group=None if code == "all" else code),
        }
        for code, lbl in ENGINE_GROUPS
    ]

    actions = []
    if request.studio.role == "admin":
        actions.append(link("Hızlı varlık yükle", "asset_quick_upload"))
        actions.append(link("Varlık oluştur", "asset_new"))
    if request.studio.role in MANAGERS:
        actions.append(link("Lisans riskleri", "asset_risks"))

    drive_conn = drive_connection_for(request.studio.organization_id)
    active_project_id = filters.values.get("project") if not filters.errors else None
    unsynced_drive_count = (
        _unsynced_drive_media_qs(request.studio.organization_id, active_project_id).count()
        if (drive_conn and request.studio.role == "admin")
        else 0
    )
    return render(
        request,
        "assets/catalog.html",
        {
            **request.workspace,
            "page_title": "Varlık kütüphanesi",
            "filters": filters,
            "page": page_links(page),
            "actions": actions,
            "columns": ["Varlık", "Kategori", "Motor", "Güncel lisans", "Paylaşım sınıfı", "Güncelleme"],
            "rows": table_rows,
            "cards": cards,
            "view_mode": view_mode,
            "gallery_url": _query_url(view="gallery"),
            "table_url": _query_url(view="table"),
            "engine_tabs": engine_tabs,
            "engine_group": engine_group,
            "drive_conn": drive_conn,
            "drive_ready": drive_configured(),
            "unsynced_drive_count": unsynced_drive_count,
            "bulk_drive_batch": min(unsynced_drive_count, BULK_DRIVE_BATCH_LIMIT),
            "active_project_filter": str(active_project_id) if active_project_id else "",
        },
    )


@screen("asset_catalog", READERS)
def detail(request, pk):
    asset = asset_for(request, pk)
    lib = library(request)
    scoped_versions = lib._versions(request.studio)
    tags = list(AssetTag.objects.filter(asset=asset).order_by("tag__name").values_list("tag__name", flat=True))
    actions = []
    if not asset.archived_at:
        if request.studio.role in ("admin", "member"):
            actions.append(link("Sürüm ekle", "asset_version_new", pk))
        if request.studio.role == "admin":
            actions.extend([
                link("Düzenle", "asset_edit", pk),
                link("Etiketleri yönet", "asset_tags", pk),
                link("Arşivle", "asset_archive", pk),
            ])
    versions = lib.history_rows(pk)
    filters = ListFilter(request, {"q": search("Sürüm etiketi")}, [("created_at", "İlk sürüm"), ("-created_at", "Son sürüm")])
    if filters.values.get("q"):
        versions = versions.filter(version_label__icontains=filters.values["q"])

    latest_v = (
        scoped_versions
        .filter(asset_id=asset.pk)
        .select_related("file__project", "license")
        .order_by("-created_at", "-id")
        .first()
    )
    media = None
    if latest_v:
        media = (
            AssetMedia.objects.filter(organization_id=request.studio.organization_id, asset_version=latest_v)
            .defer(*MEDIA_DEFERRED)
            .first()
        )
    if not media:
        fb_qs = AssetMedia.objects.filter(organization_id=request.studio.organization_id, asset=asset).defer(*MEDIA_DEFERRED)
        if request.studio.role != "admin":
            fb_qs = fb_qs.filter(Q(asset_version__in=scoped_versions) | Q(asset_version__isnull=True))
        media = fb_qs.order_by("-updated_at", "-id").first()

    order = filters.values.get("sort") or "created_at"
    page = Paginator(versions.order_by(order, "pk"), filters.values.get("page_size") or 25).get_page(request.GET.get("page"))
    safe_proj = safe_version_project(request, latest_v)
    expected_folder = (
        media.drive_folder_path
        if (media and media.drive_folder_path and (request.studio.role == "admin" or safe_proj is not None))
        else (build_drive_folder_path(safe_proj, latest_v.engine if latest_v else "", asset.category) if latest_v else "")
    )
    return render(
        request,
        "assets/detail.html",
        {
            **request.workspace,
            "page_title": asset.name,
            "asset": asset,
            "latest_version": latest_v,
            "media": media,
            "expected_folder": expected_folder,
            "filters": filters,
            "page": page_links(page),
            "columns": ["Sürüm geçmişi", "Motor", "Uyumluluk", "Sürüm notları"],
            "rows": [
                [link(v["version_label"], "asset_version", v["id"]), v["engine"], v["compatibility_note"], v["notes"]]
                for v in page
            ],
            "facts": [
                ("Kategori", CATEGORIES[asset.category]),
                ("Açıklama", asset.description),
                ("Etiketler", ", ".join(tags)),
                ("Paylaşım sınıfı", VISIBILITY[asset.visibility]),
                ("Durum", "Arşiv" if asset.archived_at else "Etkin"),
            ],
            "actions": actions,
            "trail": [link("Varlık kütüphanesi", "asset_catalog")],
        },
    )


@screen("asset_catalog", ("admin",), write=True)
def asset_form(request, pk=None, mode="new"):
    lib = library(request)
    asset = asset_for(request, pk) if pk else None
    if asset and asset.archived_at and mode != "archive":
        raise PermissionDenied
    fields = {}
    initial = {}
    if mode == "tags":
        tags = Tag.objects.filter(organization=request.studio.organization)
        fields = {"name": forms.CharField(label="Yeni etiket", max_length=100, required=False),
                  "tag": select("Kayıtlı etiket", tags, "name", False),
                  "action": choice("İşlem", [("add", "Ekle"), ("remove", "Kaldır")])}
    elif mode != "archive":
        fields = {"name": forms.CharField(label="Varlık adı", max_length=255), "category": choice("Kategori", CATEGORIES.items()),
                  "description": field("Açıklama", False), "visibility": choice("Paylaşım sınıfı", VISIBILITY.items())}
        initial = {k: getattr(asset, k) for k in fields} if asset else {"visibility": "internal"}

    def save(key, data):
        if mode == "tags":
            if bool(data["name"]) == bool(data["tag"]) or (data["action"] == "remove" and not data["tag"]):
                raise forms.ValidationError("Bir etiket seçin veya eklemek için yeni bir ad girin.")
            tag = data["tag"] or lib.create_tag(data["name"], key)
            lib.tag(pk, tag, key, attach=data["action"] == "add")
            target = pk
        elif mode == "archive":
            target = lib.archive(pk, key)
        elif asset:
            target = lib.edit_asset(pk, key, **data)
        else:
            target = lib.create_asset(key, **data)
        return reverse("asset", args=[target])

    title = {"tags": "Etiketleri yönet", "archive": "Varlığı arşivle", "edit": "Varlığı düzenle", "new": "Varlık oluştur"}[mode]
    return workspace_form(request, title, fields, save, link(asset.name, "asset", pk) if asset else link("Katalog", "asset_catalog"),
                          initial=initial, confirm="Bu varlık arşivlensin mi?" if mode == "archive" else None)


class QuickAssetUploadForm(forms.Form):
    name = forms.CharField(label="Varlık / prop adı", max_length=255)
    project = forms.ChoiceField(label="Oyun / proje (Drive klasörü için)", required=False)
    category = forms.ChoiceField(label="Kategori", choices=list(CATEGORIES.items()), initial="model")
    engine = forms.ChoiceField(label="Oyun motoru", choices=ENGINE_CHOICES, initial="Unity")
    engine_detail = forms.CharField(
        label="Motor sürümü / notu (opsiyonel)", max_length=80, required=False,
        widget=forms.TextInput(attrs={"placeholder": "Örn. Unity 6 URP, UE 5.4, Godot 4.3"}),
    )
    version_label = forms.CharField(label="Sürüm etiketi", max_length=100, initial="v1.0")
    visibility = forms.ChoiceField(label="Paylaşım sınıfı", choices=list(VISIBILITY.items()), initial="internal")
    reuse_status = forms.ChoiceField(label="Lisans durumu", choices=list(STATUS.items()), initial="allowed")
    description = forms.CharField(label="Kısa açıklama", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    preview_image = forms.FileField(
        label="2D Önizleme görseli (PNG / JPG / WebP · maks. 512 KB)", required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/png,image/jpeg,image/webp"}),
    )
    model_glb = forms.FileField(
        label="3D İnceleme modeli (.glb · maks. 4 MB)", required=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".glb,model/gltf-binary"}),
    )
    drive_file = forms.FileField(
        label="Google Drive kaynak dosyası (opsiyonel · .fbx, .blend, .unitypackage, .uasset, .zip · maks. 20 MB)",
        required=False,
    )
    upload_to_drive = forms.BooleanField(
        label="Bağlı Google Drive hesabında oyuna göre otomatik klasörleyip yükle",
        required=False, initial=True,
    )
    external_url = forms.URLField(
        label="Harici dosya / depo bağlantısı (Drive veya medya yüklenmiyorsa)", max_length=2048, required=False,
    )

    def __init__(self, *args, project_choices=(), drive_connected=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].choices = [("", "Genel stüdyo (proje seçilmedi)"), *project_choices]
        if not drive_connected:
            self.fields["drive_file"].disabled = True
            self.fields["drive_file"].help_text = "Kaynak paket yüklemek için önce Stüdyo Ayarları'ndan Google Drive bağlayın."
            self.fields["upload_to_drive"].initial = False
            self.fields["upload_to_drive"].disabled = True
            self.fields["upload_to_drive"].help_text = "Otomatik Drive yüklemesi için Stüdyo Ayarları'ndan Google Drive bağlayın."

    def clean_external_url(self):
        url = (self.cleaned_data.get("external_url") or "").strip()
        if url and ("?" in url or "#" in url):
            raise forms.ValidationError("Harici bağlantıda sorgu parametresi (?) veya parça (#) bulunamaz.")
        return url


@screen("asset_catalog", ("admin",), write=True)
def quick_upload(request):
    org = request.studio.organization
    drive_conn = drive_connection_for(org.pk)
    open_projects = list(projects(request).exclude(state="archived").order_by("code"))
    project_choices = [(str(p.pk), f"{p.code} · {p.name}") for p in open_projects]
    project_map = {str(p.pk): p for p in open_projects}

    form = QuickAssetUploadForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        project_choices=project_choices,
        drive_connected=bool(drive_conn),
    )

    if request.method == "POST" and form.is_valid():
        cd = form.cleaned_data
        selected_project = project_map.get(cd.get("project") or "")
        engine_str = (cd.get("engine_detail") or "").strip() or cd["engine"]
        if cd["engine"] != "Diğer" and cd["engine"].lower() not in engine_str.lower():
            engine_str = f"{cd['engine']} ({engine_str})"

        preview_bytes, preview_mime = None, ""
        model_bytes, model_filename, model_size = None, "", 0
        drive_src_bytes, drive_src_name, drive_src_mime = None, "", ""

        try:
            if request.FILES.get("preview_image"):
                preview_bytes, preview_mime = validate_preview_upload(request.FILES["preview_image"])
            if request.FILES.get("model_glb"):
                model_bytes, model_filename, model_size = validate_glb_upload(request.FILES["model_glb"])
            if request.FILES.get("drive_file"):
                if not (drive_conn and cd.get("upload_to_drive")):
                    raise ValidationError("Google Drive kaynak dosyası yüklemek için Drive bağlantısı etkin olmalıdır.")
                drive_src_bytes, drive_src_name, drive_src_mime = validate_drive_source_upload(request.FILES["drive_file"])

            if not any((preview_bytes, model_bytes, drive_src_bytes, cd.get("external_url"))):
                raise ValidationError("En az bir 2D önizleme, 3D .glb modeli, Drive kaynak dosyası veya harici bağlantı girin.")

            media_id = uuid4()
            drive_file_id, drive_file_url = "", ""
            folder_path = build_drive_folder_path(selected_project, engine_str, cd["category"])

            if drive_conn and cd.get("upload_to_drive"):
                payload_bytes = drive_src_bytes or model_bytes or preview_bytes
                ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(preview_mime, ".bin")
                payload_name = (
                    drive_src_name
                    or model_filename
                    or f"{sanitize_filename(cd['name'], 'varlik')}{ext}"
                )
                payload_mime = drive_src_mime or ("model/gltf-binary" if model_bytes else preview_mime)
                if payload_bytes:
                    uploaded = upload_to_drive(
                        org.pk, payload_bytes, payload_name, payload_mime,
                        selected_project, engine_str, cd["category"],
                    )
                    drive_file_id = uploaded["file_id"]
                    drive_file_url = uploaded["file_url"]
                    folder_path = uploaded["folder_path"]

            if not any((preview_bytes, model_bytes, drive_file_id, cd.get("external_url"))):
                raise ValidationError("Kaydedilebilir bir medya, Drive dosyası veya harici bağlantı bulunamadı.")

            file_url = drive_file_url or cd.get("external_url") or fallback_media_file_url(media_id)
            file_display_name = (drive_src_name or model_filename or f"{cd['name']} ({cd['version_label']})")[:255]

            lib = library(request)
            req_base = f"quick-upload:{uuid4().hex}"
            with transaction.atomic():
                asset_id = lib.create_asset(
                    f"{req_base}:asset",
                    name=cd["name"],
                    category=cd["category"],
                    description=cd.get("description") or "",
                    visibility=cd["visibility"],
                )
                if selected_project:
                    file_id = lib.register_version_file(
                        selected_project.pk,
                        f"{req_base}:file",
                        name=file_display_name,
                        url=file_url,
                        version_ref=cd["version_label"],
                    )
                else:
                    file_obj = File.objects.create(
                        organization_id=org.pk,
                        project=None,
                        owner_member=request.studio,
                        name=file_display_name,
                        kind="archive",
                        visibility=cd["visibility"],
                        external_url=file_url,
                        version_ref=cd["version_label"],
                    )
                    file_id = file_obj.pk

                version_id = lib.add_version(
                    asset_id,
                    f"{req_base}:ver",
                    version_label=cd["version_label"],
                    file_id=file_id,
                    engine=engine_str,
                    notes=cd.get("description") or "",
                )
                AssetMedia.objects.create(
                    id=media_id,
                    organization_id=org.pk,
                    asset_id=asset_id,
                    asset_version_id=version_id,
                    preview_bytes=preview_bytes,
                    preview_mime=preview_mime,
                    model_bytes=model_bytes,
                    model_filename=model_filename,
                    model_size=model_size,
                    drive_file_id=drive_file_id,
                    drive_file_url=drive_file_url,
                    drive_folder_path=folder_path,
                )
                if cd["reuse_status"] != "unknown":
                    lib.review_license(
                        version_id,
                        f"{req_base}:lic",
                        reuse_status=cd["reuse_status"],
                    )
                if selected_project and cd["reuse_status"] == "allowed":
                    lib.link(
                        selected_project.pk,
                        version_id,
                        f"{req_base}:link",
                        purpose=f"{CATEGORIES[cd['category']]} ({normalize_engine_label(engine_str)})",
                    )

            msg = "Varlık galeriye eklendi."
            if drive_file_id:
                msg = f"Varlık kaydedildi ve Google Drive'da '{folder_path}' klasörüne yüklendi."
            messages.success(request, msg)
            return redirect("asset_version", pk=version_id)
        except (ValidationError, DriveError) as exc:
            err_text = " ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
            form.add_error(None, err_text)
        except DatabaseError:
            form.add_error(None, "Varlık veritabanı kurallarıyla uyuşmadığı için kaydedilemedi. Alanları ve harici adresi kontrol edin.")

    return render(
        request,
        "assets/quick_upload.html",
        {
            **request.workspace,
            "page_title": "Hızlı varlık yükle",
            "form": form,
            "drive_conn": drive_conn,
            "trail": [link("Varlık kütüphanesi", "asset_catalog")],
        },
    )


@screen("asset_catalog", READERS)
def version(request, pk):
    v = version_for(request, pk)
    info = library(request).version_detail(pk)
    license = v.license
    facts = [
        ("Motor", v.engine),
        ("Uyumluluk", v.compatibility_note),
        ("Sürüm notları", v.notes),
        ("Dosya sürümü", info["file_version"]),
        ("Sahip firma", license.owner_party.name if license.owner_party else None),
        ("Güncel lisans", STATUS[license.reuse_status]),
        ("Kullanım kısıtlamaları", license.restrictions_text),
        ("İnceleyen", license.reviewed_by.user.full_name if license.reviewed_by else None),
        ("İnceleme tarihi", license.reviewed_at),
    ]
    related = []
    if "file" in info and not v.file.archived_at:
        related.append({"label": info["file"]["name"], "url": info["file"]["url"]})
    actions = []
    if request.studio.role in MANAGERS:
        if not v.asset.archived_at:
            actions.append(link("Projeye bağla", "asset_link", pk))
        if can_review(request, v):
            actions.append(link("Lisansı incele", "asset_review", pk))
            facts.append(("Müşteri izni / sözleşme koşulu", license.client_permission_note))
            if license.source_url:
                related.append({"label": "Lisans kaynağı", "url": license.source_url})
            ids = [license.license_file_id, license.client_permission_file_id]
            for f in accessible_files(request).filter(pk__in=ids):
                related.append({"label": f.name, "url": f.external_url})

    usage = ProjectAsset.objects.filter(asset_version=v, project__in=projects(request)).select_related("project", "checked_by__user")
    filters = ListFilter(request, {"q": search("Proje kodu")}, [("project__code", "Proje kodu"), ("-checked_at", "Son kontrol")])
    if filters.values.get("q"):
        usage = usage.filter(project__code__icontains=filters.values["q"])
    order = filters.values.get("sort") or "project__code"
    page = Paginator(usage.order_by(order, "pk"), filters.values.get("page_size") or 25).get_page(request.GET.get("page"))

    media = (
        AssetMedia.objects.filter(organization_id=request.studio.organization_id, asset_version=v)
        .defer(*MEDIA_DEFERRED)
        .first()
    )
    drive_conn = drive_connection_for(request.studio.organization_id)
    safe_proj = safe_version_project(request, v)
    expected_folder = (
        media.drive_folder_path
        if (media and media.drive_folder_path and (request.studio.role == "admin" or safe_proj is not None))
        else build_drive_folder_path(safe_proj, v.engine, v.asset.category)
    )

    return render(
        request,
        "assets/version_detail.html",
        {
            **request.workspace,
            "page_title": f"{v.asset.name} · {v.version_label}",
            "version": v,
            "media": media,
            "drive_conn": drive_conn,
            "expected_folder": expected_folder,
            "can_edit_media": can_edit_version_media(request, v),
            "facts": facts,
            "related": related,
            "actions": actions,
            "filters": filters,
            "page": page_links(page),
            "columns": ["Proje", "Amaç", "Bağlandığında", "Güncel", "İstisna gerekçesi", "Kontrol eden", "Tarih"],
            "rows": [
                [
                    link(u.project.code, "project", u.project_id),
                    u.purpose,
                    STATUS[u.status_at_check],
                    STATUS[license.reuse_status],
                    u.exception_reason,
                    u.checked_by.user.full_name,
                    u.checked_at,
                ]
                for u in page
            ],
            "trail": [link("Varlık kütüphanesi", "asset_catalog"), link(v.asset.name, "asset", v.asset_id)],
        },
    )


@screen("asset_catalog", READERS, write=True)
def version_media_upload(request, pk):
    """Attach or update 2D preview / 3D .glb on an existing AssetVersion without touching immutable asset_versions."""
    if request.method != "POST":
        return redirect("asset_version", pk=pk)
    v = version_for(request, pk)
    if not can_edit_version_media(request, v):
        raise PermissionDenied("Bu sürümün medyası yalnızca etkin ve yetkili olduğunuz kaynak projede güncellenebilir.")
    preview_file = request.FILES.get("preview_image")
    model_file = request.FILES.get("model_glb")
    if not preview_file and not model_file:
        messages.error(request, "Yüklemek için bir 2D önizleme görseli veya 3D .glb modeli seçin.")
        return redirect("asset_version", pk=pk)

    try:
        updates = {}
        if preview_file:
            p_bytes, p_mime = validate_preview_upload(preview_file)
            updates["preview_bytes"] = p_bytes
            updates["preview_mime"] = p_mime
        if model_file:
            m_bytes, m_name, m_size = validate_glb_upload(model_file)
            updates["model_bytes"] = m_bytes
            updates["model_filename"] = m_name
            updates["model_size"] = m_size

        folder_path = build_drive_folder_path(safe_version_project(request, v), v.engine, v.asset.category)
        with transaction.atomic():
            media, created = AssetMedia.objects.get_or_create(
                asset_version=v,
                defaults={
                    "organization_id": request.studio.organization_id,
                    "asset": v.asset,
                    "drive_folder_path": folder_path,
                    **updates,
                },
            )
            if not created:
                for key, val in updates.items():
                    setattr(media, key, val)
                if not media.drive_folder_path:
                    media.drive_folder_path = folder_path
                media.save()
            AuditEvent.objects.create(
                organization_id=request.studio.organization_id,
                actor_member=request.studio,
                action="asset.media_upload",
                entity_type="asset_media",
                entity_id=media.pk,
                after_json={
                    "asset_version_id": str(v.pk),
                    "has_preview": bool(media.preview_mime),
                    "has_model": bool(media.model_size > 0),
                    "model_filename": media.model_filename,
                },
                request_id=f"media:{uuid4().hex}",
            )
        messages.success(request, "Varlık önizleme medyası kaydedildi.")
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    return redirect("asset_version", pk=pk)


@screen("asset_catalog", READERS, write=True)
def version_drive_sync(request, pk):
    """Upload a source package (or stored .glb/preview) to studio's Google Drive, updating only AssetMedia."""
    if request.method != "POST":
        return redirect("asset_version", pk=pk)
    v = version_for(request, pk)
    if not can_edit_version_media(request, v):
        raise PermissionDenied("Bu sürüm yalnızca etkin ve yetkili olduğunuz kaynak projede Google Drive'a aktarılabilir.")
    drive_conn = drive_connection_for(request.studio.organization_id)
    if not drive_conn:
        messages.error(request, "Önce Stüdyo Ayarları'ndan Google Drive hesabını bağlayın.")
        return redirect("asset_version", pk=pk)

    media = AssetMedia.objects.filter(organization_id=request.studio.organization_id, asset_version=v).first()
    try:
        if request.FILES.get("drive_file"):
            data, filename, mime = validate_drive_source_upload(request.FILES["drive_file"])
        elif media and media.model_bytes:
            data = bytes(media.model_bytes)
            filename = media.model_filename or f"{sanitize_filename(v.asset.name, 'model')}.glb"
            mime = "model/gltf-binary"
        elif media and media.preview_bytes:
            data = bytes(media.preview_bytes)
            ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(media.preview_mime, ".bin")
            filename = f"{sanitize_filename(v.asset.name, 'varlik')}{ext}"
            mime = media.preview_mime
        else:
            raise ValidationError("Drive'a aktarılacak bir dosya seçin veya önce 2D/3D önizleme yükleyin.")

        result = upload_to_drive(
            request.studio.organization_id,
            data,
            filename,
            mime,
            safe_version_project(request, v),
            v.engine,
            v.asset.category,
        )
        with transaction.atomic():
            media, _ = AssetMedia.objects.update_or_create(
                asset_version=v,
                defaults={
                    "organization_id": request.studio.organization_id,
                    "asset": v.asset,
                    "drive_file_id": result["file_id"],
                    "drive_file_url": result["file_url"],
                    "drive_folder_path": result["folder_path"],
                },
            )
            AuditEvent.objects.create(
                organization_id=request.studio.organization_id,
                actor_member=request.studio,
                action="asset.drive_sync",
                entity_type="asset_media",
                entity_id=media.pk,
                after_json={"drive_file_id": result["file_id"], "folder_path": result["folder_path"]},
                request_id=f"drive-sync:{uuid4().hex}",
            )
        messages.success(request, f"Dosya Google Drive'da '{result['folder_path']}' klasörüne aktarıldı.")
    except (ValidationError, DriveError) as exc:
        err = " ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
        messages.error(request, err)
    return redirect("asset_version", pk=pk)


@screen("asset_catalog", ("admin",), write=True)
def bulk_drive_sync(request):
    """Batch-upload up to 12 unsynced asset media items to Google Drive with automatic game/engine/category folders."""
    if request.method != "POST":
        return redirect("asset_catalog")
    project_id = (request.POST.get("project") or "").strip() or None
    return_url = f"{reverse('asset_catalog')}?project={project_id}" if project_id else reverse("asset_catalog")

    drive_conn = drive_connection_for(request.studio.organization_id)
    if not drive_conn:
        messages.error(request, "Önce Stüdyo Ayarları'ndan Google Drive hesabını bağlayın.")
        return redirect(return_url)

    qs = _unsynced_drive_media_qs(request.studio.organization_id, project_id).order_by("asset__name", "id")
    total_before = qs.count()
    if total_before == 0:
        messages.info(request, "Google Drive'a aktarılmayı bekleyen yeni varlık bulunmuyor.")
        return redirect(return_url)

    batch = list(qs[:BULK_DRIVE_BATCH_LIMIT])
    synced = 0
    failed = 0
    first_error = ""

    for media in batch:
        v = media.asset_version
        if media.model_bytes:
            data = bytes(media.model_bytes)
            filename = media.model_filename or f"{sanitize_filename(media.asset.name, 'model')}.glb"
            mime = "model/gltf-binary"
        elif media.preview_bytes and media.preview_mime:
            data = bytes(media.preview_bytes)
            ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(media.preview_mime, ".bin")
            filename = f"{sanitize_filename(media.asset.name, 'varlik')}{ext}"
            mime = media.preview_mime
        else:
            continue

        proj_obj = v.file.project if (v and v.file and v.file.project_id) else None
        if proj_obj is None and v:
            pa = ProjectAsset.objects.filter(asset_version=v).select_related("project").first()
            proj_obj = pa.project if pa else None
        try:
            res = upload_to_drive(
                request.studio.organization_id,
                data,
                filename,
                mime,
                proj_obj,
                v.engine if v else "",
                media.asset.category,
            )
            media.drive_file_id = res["file_id"]
            media.drive_file_url = res["file_url"]
            media.drive_folder_path = res["folder_path"]
            media.save(update_fields=["drive_file_id", "drive_file_url", "drive_folder_path", "updated_at"])
            synced += 1
        except DriveError as exc:
            failed += 1
            if not first_error:
                first_error = str(exc)

    remaining = max(0, total_before - synced)
    if synced:
        AuditEvent.objects.create(
            organization_id=request.studio.organization_id,
            actor_member=request.studio,
            action="assets.bulk_drive_sync",
            entity_type="asset_media",
            entity_id=drive_conn.pk,
            after_json={"synced": synced, "failed": failed, "remaining": remaining, "project_id": project_id or ""},
            request_id=f"bulk-drive:{uuid4().hex}",
        )
    if synced and remaining > 0:
        messages.success(
            request,
            f"{synced} varlık Google Drive'a otomatik klasörlenerek aktarıldı (kalan: {remaining}). Devam etmek için tekrar tıklayın.",
        )
    elif synced:
        messages.success(request, f"{synced} varlık Google Drive'a aktarıldı. Tüm uygun varlıklar artık senkronize.")
    if failed:
        messages.warning(request, f"{failed} varlık aktarılamadı: {first_error}")
    return redirect(return_url)


def can_review(request, v):
    if request.studio.role == "admin":
        return True
    documents = {key for key in (v.license.license_file_id, v.license.client_permission_file_id) if key}
    scope = projects(request)
    return (request.studio.role == "project_manager" and scope.filter(pk=v.file.project_id).exists()
            and not ProjectAsset.objects.filter(asset_version=v).exclude(project__in=scope).exists()
            and (not documents or accessible_files(request).filter(pk__in=documents).count() == len(documents)))


@screen("asset_catalog", READERS, write=True)
def version_form(request, pk, mode):
    lib = library(request)
    v = None if mode == "new" else version_for(request, pk)
    asset = v.asset if v else asset_for(request, pk)
    files = accessible_files(request)
    initial = {}
    if mode == "new":
        if request.studio.role not in ("admin", "member") or asset.archived_at:
            raise PermissionDenied
        fields = {"version_label": forms.CharField(label="Sürüm", max_length=255),
                  "file_id": select("Kayıtlı dosya", files.filter(version_ref__isnull=False).exclude(version_ref=""), "name", False),
                  "url": forms.URLField(label="Yeni dosya / depo adresi", max_length=2048, required=False),
                  "file_project": select("Yeni dosyanın projesi", projects(request).exclude(state="archived"), "name", False),
                  "version_ref": forms.CharField(label="Yeni dosyanın sürümü veya commit referansı", max_length=255, required=False),
                  "engine": forms.CharField(label="Motor", max_length=100, required=False),
                  "compatibility_note": field("Uyumluluk", False), "notes": field("Sürüm notları", False)}
    elif mode == "review":
        if not can_review(request, v):
            raise PermissionDenied
        fields = {"owner_party_id": select("Sahip firma", owners(request, lib._versions(request.studio)), "name", False),
                  "source_url": forms.URLField(label="Kaynak adresi", required=False),
                  "license_file_id": select("Lisans belgesi", files, "name", False), "reuse_status": choice("Yeniden kullanım", STATUS.items()),
                  "restrictions_text": field("Kullanım kısıtlamaları", False), "client_permission_note": field("Müşteri izni / sözleşme koşulu", False),
                  "client_permission_file_id": select("Müşteri izin belgesi", files, "name", False)}
        initial = {k: getattr(v.license, k) for k in fields}
    else:
        if request.studio.role not in MANAGERS or asset.archived_at:
            raise PermissionDenied
        fields = {"project": select("Proje", projects(request).exclude(state="archived"), "name"), "purpose": field("Kullanım amacı"),
                  "exception_reason": field("Yönetici istisnasının gerekçesi", v.license.reuse_status != "allowed")}

    def save(key, data):
        target = pk
        if mode == "new":
            url, project, ref = (data.pop(k) for k in ("url", "file_project", "version_ref"))
            if data["file_id"] and any((url, project, ref)):
                raise forms.ValidationError("Kayıtlı dosya seçtiğinizde yeni dosya alanlarını boş bırakın.")
            if not data["file_id"]:
                if not all((url, project, ref)):
                    raise forms.ValidationError("Kayıtlı dosya seçin veya yeni dosyanın adresini, projesini ve sürümünü girin.")
                data["file_id"] = lib.register_version_file(project, key, name=asset.name, url=url, version_ref=ref)
            target = lib.add_version(pk, key, **data)
        elif mode == "review":
            for name in ("owner_party_id", "license_file_id", "client_permission_file_id"):
                data[name] = data[name] or None
            lib.review_license(pk, key, **data)
        else:
            lib.link(data.pop("project"), pk, key, **data)
        return reverse("asset_version", args=[target])

    return workspace_form(request, {"new": "Sürüm ekle", "review": "Lisans incelemesi", "link": "Projede kullanım"}[mode],
                          fields, save, link(asset.name, "asset", asset.pk), initial=initial,
                          description="Kullanım istisnası bu proje için kaydedilir. Müşteri izni lisans incelemesinde belgelenir." if mode == "link" else None,
                          confirm="Lisans kararı kaydedilsin mi?" if mode != "new" else None)


@screen("asset_catalog", MANAGERS)
def risks(request):
    filters = ListFilter(request, {"status": choice("Güncel lisans", STATUS.items(), required=False)}, [("name", "Ada göre"), ("-name", "Ada göre azalan")])
    data = license_risks(request.user, request.studio.organization_id)
    rows = [r for r in data if not filters.errors and (not filters.values.get("status") or filters.values["status"] == r["reuse_status"])]
    rows.sort(key=lambda r: (r["name"], r["version_label"], r["version_id"]), reverse=filters.values.get("sort") == "-name")
    page = Paginator(rows, filters.values.get("page_size") or 25).get_page(request.GET.get("page"))
    return show(request, "Lisans riskleri", filters=filters, page=page_links(page), columns=["Varlık / sürüm", "Güncel lisans", "Sahip", "İzin kaydı", "Kullanılan projeler"],
                rows=[[link(r["name"] + " · " + r["version_label"], "asset_version", r["version_id"]), STATUS[r["reuse_status"]], r["owner"],
                       "Var" if r["permission_recorded"] else "Yok", ", ".join(p["project"] for p in r["projects"])] for r in page],
                actions=[link(fmt.upper() + " indir", "export_report", request.studio.organization_id, "licenses", fmt,
                              status=filters.values.get("status") or "") for fmt in ("csv", "pdf", "xlsx", "json", "xml")] if not filters.errors else [],
                trail=[link("Katalog", "asset_catalog")])
