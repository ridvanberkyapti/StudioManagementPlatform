"""Fast, idempotent, trigger-safe Game Pack (.zip / directory) importer for Piksel."""
from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
from uuid import uuid4
import zipfile

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from assets.models import Asset, AssetLicense, AssetTag, AssetVersion, ProjectAsset, Tag
from common.models import AuditEvent, File
from core.choices import Platform, Priority, ProjectKind, ProjectState, TaskStatus
from core.models import Membership, Organization, Party, Project, ProjectMember, Task
from core.services import ProjectWorkflow
from core.workspace import link, screen
from integrations.media import (
    MAX_MODEL_BYTES,
    MAX_PREVIEW_BYTES,
    build_drive_folder_path,
    detect_raster_mime,
    fallback_media_file_url,
    sanitize_filename,
    validate_glb_bytes,
)
from integrations.models import AssetMedia, BuildFeedback, ProjectCover
from releases.models import Build
from releases.services import ReleaseProject

MAX_ZIP_BYTES = 45 * 1024 * 1024            # 45 MiB upload cap
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MiB zip-bomb cap
MAX_ASSETS_PER_PACK = 300
MAX_TASKS_PER_PACK = 300

VALID_CATEGORIES = {"image", "model", "animation", "audio", "code", "other"}
VALID_VISIBILITY = {"internal", "client"}
VALID_REUSE = {"allowed", "restricted", "unknown"}
VALID_STATES = {"idea", "planned", "active", "paused", "completed"}
STATE_PATHS = {
    "idea": [],
    "planned": ["planned"],
    "active": ["planned", "active"],
    "paused": ["planned", "active", "paused"],
    "completed": ["planned", "active", "completed"],
}


def _clean_url(raw: str | None) -> str:
    url = (raw or "").strip()
    if not url:
        return ""
    # Strip Google Drive sharing query fragments like ?usp=drivesdk so file_public_url_ck passes
    if "?" in url:
        url = url.split("?", 1)[0]
    if "#" in url:
        url = url.split("#", 1)[0]
    if not re.match(r"^https?://[^/@?#\s]+", url):
        raise ValidationError(f"Geçersiz dosya bağlantısı: {raw}")
    return url[:2048]


def _parse_date(raw) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError as exc:
        raise ValidationError(f"Geçersiz tarih biçimi: {raw}") from exc


def _parse_decimal(raw) -> Decimal | None:
    if raw is None or raw == "":
        return None
    try:
        val = Decimal(str(raw))
        if val < 0:
            raise InvalidOperation
        return val
    except InvalidOperation as exc:
        raise ValidationError(f"Geçersiz sayısal tutar: {raw}") from exc


def _validate_rel_path(rel: str | None) -> str:
    if not rel:
        return ""
    norm = str(rel).replace("\\", "/").strip().lstrip("/")
    pure = PurePosixPath(norm)
    if pure.is_absolute() or ".." in pure.parts:
        raise ValidationError(f"Güvensiz dosya yolu reddedildi: {rel}")
    return norm


def _read_zip_bundle(uploaded_file) -> tuple[dict, callable]:
    """Safely open a Game Pack ZIP, enforce zip-bomb/zip-slip guards, and return (data, reader)."""
    if uploaded_file is None:
        raise ValidationError("Lütfen bir oyun paketi (.zip) dosyası seçin.")
    size = getattr(uploaded_file, "size", None)
    if size is not None and size > MAX_ZIP_BYTES:
        raise ValidationError("Oyun paketi ZIP boyutu en fazla 45 MB olabilir.")
    raw = uploaded_file.read(MAX_ZIP_BYTES + 1)
    if len(raw) > MAX_ZIP_BYTES:
        raise ValidationError("Oyun paketi ZIP boyutu en fazla 45 MB olabilir.")
    try:
        zf = zipfile.ZipFile(BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ValidationError("Geçerli bir .zip arşivi yükleyin.") from exc

    total_uncompressed = 0
    json_entry = None
    entries: dict[str, zipfile.ZipInfo] = {}
    for info in zf.infolist():
        if info.is_dir():
            continue
        name = info.filename.replace("\\", "/")
        pure = PurePosixPath(name)
        if pure.is_absolute() or ".." in pure.parts:
            raise ValidationError("ZIP içinde güvensiz klasör yolu tespit edildi.")
        total_uncompressed += info.file_size
        if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
            raise ValidationError("Açılmış ZIP boyutu 100 MB güvenlik sınırını aşıyor.")
        entries[name] = info
        if pure.name == "oyun_paketi.json" and (json_entry is None or len(pure.parts) < len(PurePosixPath(json_entry).parts)):
            json_entry = name

    if not json_entry:
        raise ValidationError("ZIP içinde 'oyun_paketi.json' bulunamadı.")

    prefix = ""
    if "/" in json_entry:
        prefix = json_entry.rsplit("/", 1)[0] + "/"

    try:
        data = json.loads(zf.read(json_entry).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError(f"oyun_paketi.json okunamadı: {exc}") from exc

    def read_media(rel_path: str) -> bytes | None:
        norm = _validate_rel_path(rel_path)
        for candidate in (prefix + norm, norm):
            if candidate in entries:
                return zf.read(entries[candidate])
        return None

    return data, read_media


def _validate_preview_bytes(data: bytes, label: str) -> tuple[bytes, str]:
    if len(data) > MAX_PREVIEW_BYTES:
        raise ValidationError(f"'{label}' önizleme görseli 512 KB sınırını aşıyor.")
    head = data[:256].lstrip().lower()
    if head.startswith((b"<svg", b"<?xml", b"<!doctype", b"<html", b"<script")):
        raise ValidationError(f"'{label}' SVG/HTML içerdiği için reddedildi.")
    mime = detect_raster_mime(data)
    if not mime:
        raise ValidationError(f"'{label}' geçerli PNG/JPG/WebP değil.")
    return data, mime


def _validate_model_bytes(data: bytes, label: str) -> bytes:
    if len(data) > MAX_MODEL_BYTES:
        raise ValidationError(f"'{label}' 3D modeli 4 MB sınırını aşıyor.")
    validate_glb_bytes(data)
    return data


def import_game_pack(
    user,
    organization_id,
    data: dict,
    read_media,
    *,
    mark_all_allowed: bool = False,
) -> dict:
    """Atomically and idempotently import a Game Pack JSON + media reader into an organization."""
    if not isinstance(data, dict) or not isinstance(data.get("project"), dict):
        raise ValidationError("oyun_paketi.json içinde geçerli bir 'project' nesnesi olmalıdır.")

    proj_data = data["project"]
    code = str(proj_data.get("code") or "").strip()[:64]
    name = str(proj_data.get("name") or "").strip()[:255]
    kind = str(proj_data.get("kind") or "owned_steam").strip()
    state = str(proj_data.get("state") or "active").strip()
    platforms = [p for p in (proj_data.get("platforms") or []) if p in Platform.values]
    if not code or not name:
        raise ValidationError("Proje kodu ('code') ve adı ('name') zorunludur.")
    if kind not in ProjectKind.values:
        raise ValidationError(f"Geçersiz proje türü: {kind}")
    if state not in VALID_STATES:
        raise ValidationError(f"Geçersiz proje durumu: {state}")

    tasks_in = data.get("tasks") or []
    assets_in = data.get("assets") or []
    builds_in = data.get("builds") or []
    feedbacks_in = data.get("build_feedbacks") or []
    parties_in = data.get("parties") or []

    if len(tasks_in) > MAX_TASKS_PER_PACK:
        raise ValidationError(f"Tek pakette en fazla {MAX_TASKS_PER_PACK} görev aktarılabilir.")
    if len(assets_in) > MAX_ASSETS_PER_PACK:
        raise ValidationError(f"Tek pakette en fazla {MAX_ASSETS_PER_PACK} varlık aktarılabilir.")

    # Optional project cover (explicit project.cover_file or common appicon/cover preview in archive)
    cover_bytes, cover_mime = None, ""
    cover_candidates = []
    if proj_data.get("cover_file"):
        cover_candidates.append(str(proj_data["cover_file"]).strip())
    cover_candidates.extend([
        "medya/onizlemeler/arayuz-appicon.webp",
        "medya/onizlemeler/arayuz-appicon.png",
        "medya/onizlemeler/kapak.webp",
        "medya/onizlemeler/kapak.png",
        "medya/onizlemeler/cover.webp",
        "medya/onizlemeler/cover.png",
    ])
    for cand in cover_candidates:
        raw_cov = read_media(cand)
        if raw_cov is not None and len(raw_cov) <= MAX_PREVIEW_BYTES:
            try:
                cover_bytes, cover_mime = _validate_preview_bytes(raw_cov, cand)
                break
            except ValidationError:
                continue

    # Pre-validate and load all media blobs BEFORE opening DB transaction
    prepared_assets = []
    all_raw_tags = set()
    for idx, a in enumerate(assets_in, 1):
        a_name = str(a.get("name") or "").strip()[:255]
        if not a_name:
            raise ValidationError(f"{idx}. varlık için 'name' boş olamaz.")
        cat = str(a.get("category") or "other").strip()
        if cat not in VALID_CATEGORIES:
            cat = "other"
        vis = str(a.get("visibility") or "internal").strip()
        if vis not in VALID_VISIBILITY:
            vis = "internal"
        reuse = "allowed" if mark_all_allowed else str(a.get("reuse_status") or "unknown").strip()
        if reuse not in VALID_REUSE:
            reuse = "unknown"

        prev_bytes, prev_mime = None, ""
        if a.get("preview_file"):
            raw_prev = read_media(a["preview_file"])
            if raw_prev is None:
                raise ValidationError(f"Eksik önizleme dosyası: {a['preview_file']}")
            prev_bytes, prev_mime = _validate_preview_bytes(raw_prev, a["preview_file"])

        glb_bytes, glb_name, glb_size = None, "", 0
        if a.get("model_glb_file"):
            raw_glb = read_media(a["model_glb_file"])
            if raw_glb is None:
                raise ValidationError(f"Eksik 3D model dosyası: {a['model_glb_file']}")
            glb_bytes = _validate_model_bytes(raw_glb, a["model_glb_file"])
            glb_name = sanitize_filename(Path(a["model_glb_file"]).name, "model.glb")
            glb_size = len(glb_bytes)

        drive_file_id = str(a.get("drive_file_id") or "").strip()[:128]
        drive_file_url = _clean_url(a.get("drive_file_url"))
        drive_folder_path = str(a.get("drive_folder_path") or "").strip()[:512]
        ext_url = _clean_url(a.get("external_url"))

        tags = [str(t).strip()[:100] for t in (a.get("tags") or []) if str(t).strip()]
        for tg in tags:
            all_raw_tags.add(tg)

        prepared_assets.append({
            "name": a_name,
            "category": cat,
            "engine": str(a.get("engine") or proj_data.get("engine") or "").strip()[:100],
            "version_label": str(a.get("version_label") or "v1.0").strip()[:255],
            "description": str(a.get("description") or "").strip(),
            "visibility": vis,
            "reuse_status": reuse,
            "purpose": str(a.get("purpose") or "Oyun içi varlık").strip()[:500],
            "tags": tags,
            "preview_bytes": prev_bytes,
            "preview_mime": prev_mime,
            "model_bytes": glb_bytes,
            "model_filename": glb_name,
            "model_size": glb_size,
            "drive_file_id": drive_file_id,
            "drive_file_url": drive_file_url,
            "drive_folder_path": drive_folder_path,
            "external_url": ext_url,
            "source_file": str(a.get("source_file") or "").strip(),
        })

    prepared_builds = []
    for b in builds_in:
        plat = str(b.get("platform") or (platforms[0] if platforms else "steam")).strip()
        if plat not in Platform.values:
            raise ValidationError(f"Geçersiz build platformu: {plat}")
        ver_lbl = str(b.get("version_label") or "").strip()[:255]
        bnum = int(b.get("build_number") or 1)
        furl = _clean_url(b.get("file_url"))
        if not ver_lbl or not furl:
            raise ValidationError("Her build kaydı için 'version_label' ve geçerli 'file_url' gereklidir.")
        prepared_builds.append({
            "platform": plat,
            "version_label": ver_lbl,
            "build_number": max(1, bnum),
            "commit_ref": str(b.get("commit_ref") or "").strip(),
            "notes": str(b.get("notes") or "").strip(),
            "client_visible": bool(b.get("client_visible", False)),
            "file_url": furl,
            "file_name": sanitize_filename(b.get("file_name") or f"{code}_{ver_lbl}.zip", "build.zip"),
        })

    with transaction.atomic():
        org = Organization.objects.select_for_update().get(pk=organization_id)
        actor = Membership.objects.select_related("user").get(
            organization=org, user=user, active=True, role="admin"
        )
        pm = (
            Membership.objects.filter(organization=org, active=True, user__is_active=True, role="project_manager")
            .order_by("id")
            .first()
            or actor
        )
        dev = (
            Membership.objects.filter(organization=org, active=True, user__is_active=True, role="member")
            .order_by("id")
            .first()
        )
        role_member = {"admin": actor, "project_manager": pm, "member": dev or pm}

        # 1. Parties
        party_by_name = {p.name.casefold(): p for p in Party.objects.filter(organization=org)}
        parties_created = 0
        for pd in parties_in:
            pname = str(pd.get("name") or "").strip()[:255]
            if pname and pname.casefold() not in party_by_name:
                pobj = Party.objects.create(
                    organization=org,
                    name=pname,
                    kind=pd.get("kind") if pd.get("kind") in ("client", "publisher", "supplier", "studio") else "studio",
                    website=_clean_url(pd.get("website")) or None,
                )
                party_by_name[pname.casefold()] = pobj
                parties_created += 1

        client_party = None
        if proj_data.get("client_party_name"):
            cname = str(proj_data["client_party_name"]).strip()
            client_party = party_by_name.get(cname.casefold())
            if not client_party and kind == "client_codev":
                client_party = Party.objects.create(organization=org, name=cname[:255], kind="client")
                party_by_name[cname.casefold()] = client_party

        # 2. Project (idempotent by code)
        project = Project.objects.filter(organization=org, code=code).first()
        project_created = False
        if not project:
            wf = ProjectWorkflow(user, org.pk)
            req_base = f"game-pack:{code}:{uuid4().hex[:10]}"
            pid = wf.create_project(
                f"{req_base}:create",
                code=code,
                name=name,
                kind=kind,
                manager_id=pm.pk,
                client_party_id=client_party.pk if client_party else None,
                start_date=_parse_date(proj_data.get("start_date")),
                target_date=_parse_date(proj_data.get("target_date")),
                budget_base=_parse_decimal(proj_data.get("budget_usd")),
                platforms=platforms,
            )
            project = Project.objects.get(pk=pid)
            ProjectMember.objects.get_or_create(
                organization=org, project=project, member=pm,
                defaults={"project_role": "manager", "finance_access": True},
            )
            if dev and dev.pk != pm.pk:
                ProjectMember.objects.get_or_create(
                    organization=org, project=project, member=dev,
                    defaults={"project_role": "member"},
                )
            for idx_st, next_state in enumerate(STATE_PATHS.get(state, [])):
                wf.transition(project.pk, next_state, f"{req_base}:st:{idx_st}")
            project.refresh_from_db()
            project_created = True

        if cover_bytes and cover_mime:
            ProjectCover.objects.update_or_create(
                project=project,
                defaults={
                    "organization": org,
                    "image_bytes": cover_bytes,
                    "image_mime": cover_mime,
                },
            )

        # 3. Tasks (idempotent by title inside project)
        existing_task_titles = set(Task.objects.filter(project=project).values_list("title", flat=True))
        new_tasks = []
        for t in tasks_in:
            title = str(t.get("title") or "").strip()[:255]
            if not title or title in existing_task_titles:
                continue
            t_status = t.get("status") if t.get("status") in TaskStatus.values else TaskStatus.TODO
            t_prio = t.get("priority") if t.get("priority") in Priority.values else Priority.NORMAL
            blocked_reason = str(t.get("blocked_reason") or "").strip()
            if t_status == "blocked" and not blocked_reason:
                blocked_reason = "Paket aktarımında engelli olarak işaretlendi."
            owner_key = t.get("owner_role")
            owner_obj = role_member.get(owner_key) if owner_key in role_member else None
            new_tasks.append(Task(
                organization=org,
                project=project,
                title=title,
                status=t_status,
                priority=t_prio,
                due_date=_parse_date(t.get("due_date")),
                owner_member=owner_obj,
                blocked_reason=blocked_reason,
            ))
            existing_task_titles.add(title)
        if new_tasks:
            Task.objects.bulk_create(new_tasks, batch_size=50)

        # 4. Builds & Build Feedbacks
        builds_created = 0
        build_by_label = {
            b.version_label: b for b in Build.objects.filter(organization=org, project=project)
        }
        rp = ReleaseProject(user, org.pk, project.pk)
        for b in prepared_builds:
            if b["version_label"] in build_by_label or Build.objects.filter(
                project=project, platform=b["platform"], build_number=b["build_number"]
            ).exists():
                continue
            bfile = File.objects.create(
                organization=org,
                project=project,
                owner_member=actor,
                name=b["file_name"],
                kind="build",
                visibility="client" if b["client_visible"] else "internal",
                version_ref=b["version_label"],
                external_url=b["file_url"],
            )
            res = rp.new_build(
                f"gp-build:{code}:{b['build_number']}:{uuid4().hex[:8]}",
                b["platform"],
                b["version_label"],
                b["build_number"],
                bfile.pk,
                notes=b["notes"],
                client_visible=b["client_visible"],
                commit_ref=b["commit_ref"],
            )
            build_by_label[b["version_label"]] = Build.objects.get(pk=res["id"])
            builds_created += 1

        feedbacks_created = 0
        for fb in feedbacks_in:
            target_b = build_by_label.get(str(fb.get("build_version_label") or "").strip())
            note = str(fb.get("note") or "").strip()[:2000]
            if not target_b or not note:
                continue
            if BuildFeedback.objects.filter(build=target_b, note=note).exists():
                continue
            cat = fb.get("category") if fb.get("category") in dict(BuildFeedback.CATEGORIES) else "general"
            rating = fb.get("rating")
            rating = int(rating) if isinstance(rating, int) and 1 <= rating <= 5 else None
            BuildFeedback.objects.create(
                organization=org,
                build=target_b,
                author_member=pm,
                category=cat,
                rating=rating,
                note=note,
                resolved=bool(fb.get("resolved", False)),
            )
            feedbacks_created += 1

        # 5. Tags (bulk-resolved via PostgreSQL asset_tag_key in 1 query!)
        tag_map: dict[str, Tag] = {}
        raw_to_norm: dict[str, str] = {}
        if all_raw_tags:
            raw_list = sorted(all_raw_tags)
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT t, asset_tag_key(t) FROM unnest(%s::text[]) AS t",
                    [raw_list],
                )
                for raw_t, norm_t in cursor.fetchall():
                    if norm_t:
                        raw_to_norm[raw_t] = norm_t
            norm_needed = set(raw_to_norm.values())
            existing_tags = {
                tg.normalized_name: tg
                for tg in Tag.objects.filter(organization=org, normalized_name__in=norm_needed)
            }
            new_tags = []
            seen_new = set()
            for raw_t in raw_list:
                norm_t = raw_to_norm.get(raw_t)
                if norm_t and norm_t not in existing_tags and norm_t not in seen_new:
                    new_tags.append(Tag(organization=org, name=raw_t, normalized_name=norm_t))
                    seen_new.add(norm_t)
            if new_tags:
                Tag.objects.bulk_create(new_tags, ignore_conflicts=True, batch_size=100)
            tag_map = {
                tg.normalized_name: tg
                for tg in Tag.objects.filter(organization=org, normalized_name__in=norm_needed)
            }

        # 6. Assets, Files, Versions, Licenses, ProjectAssets, AssetTags & AssetMedia (batched!)
        existing_asset_names = set(Asset.objects.filter(organization=org).values_list("name", flat=True))
        studio_owner = Party.objects.filter(organization=org, kind="studio").order_by("id").first()
        now = timezone.now()

        bulk_files = []
        bulk_assets = []
        bulk_versions = []
        bulk_licenses = []
        bulk_links = []
        bulk_tags = []
        bulk_media = []

        for item in prepared_assets:
            if item["name"] in existing_asset_names:
                continue
            existing_asset_names.add(item["name"])

            asset_id = uuid4()
            file_id = uuid4()
            version_id = uuid4()
            media_id = uuid4()

            folder_path = item["drive_folder_path"] or build_drive_folder_path(project, item["engine"], item["category"])
            file_url = (
                item["drive_file_url"]
                or item["external_url"]
                or fallback_media_file_url(media_id)
            )
            file_display = (
                item["model_filename"]
                or (Path(item["source_file"]).name if item["source_file"] else "")
                or f"{item['name']} ({item['version_label']})"
            )[:255]

            bulk_files.append(File(
                id=file_id,
                organization=org,
                project=project,
                owner_member=actor,
                name=file_display,
                kind="archive",
                visibility=item["visibility"],
                external_url=file_url,
                version_ref=item["version_label"],
            ))
            bulk_assets.append(Asset(
                id=asset_id,
                organization=org,
                name=item["name"],
                category=item["category"],
                description=item["description"],
                visibility=item["visibility"],
            ))
            bulk_versions.append(AssetVersion(
                id=version_id,
                organization=org,
                asset_id=asset_id,
                version_label=item["version_label"],
                file_id=file_id,
                engine=item["engine"],
                notes=item["description"],
                author_member=actor,
            ))
            bulk_licenses.append(AssetLicense(
                organization=org,
                asset_version_id=version_id,
                owner_party=studio_owner if item["reuse_status"] == "allowed" else None,
                reuse_status=item["reuse_status"],
                reviewed_by=actor if item["reuse_status"] != "unknown" else None,
                reviewed_at=now if item["reuse_status"] != "unknown" else None,
            ))
            bulk_links.append(ProjectAsset(
                organization=org,
                project=project,
                asset_version_id=version_id,
                purpose=item["purpose"],
                checked_by=actor,
                exception_reason="" if item["reuse_status"] == "allowed" else "Oyun paketi içe aktarımı — lisans incelemesi bekleniyor.",
            ))
            seen_tids = set()
            for raw_t in item["tags"]:
                norm_t = raw_to_norm.get(raw_t)
                tg_obj = tag_map.get(norm_t) if norm_t else None
                if tg_obj and tg_obj.pk not in seen_tids:
                    bulk_tags.append(AssetTag(organization=org, asset_id=asset_id, tag=tg_obj))
                    seen_tids.add(tg_obj.pk)

            bulk_media.append(AssetMedia(
                id=media_id,
                organization=org,
                asset_id=asset_id,
                asset_version_id=version_id,
                preview_bytes=item["preview_bytes"],
                preview_mime=item["preview_mime"],
                model_bytes=item["model_bytes"],
                model_filename=item["model_filename"],
                model_size=item["model_size"],
                drive_file_id=item["drive_file_id"],
                drive_file_url=item["drive_file_url"],
                drive_folder_path=folder_path,
            ))

        if bulk_files:
            File.objects.bulk_create(bulk_files, batch_size=50)
        if bulk_assets:
            Asset.objects.bulk_create(bulk_assets, batch_size=50)
        if bulk_versions:
            AssetVersion.objects.bulk_create(bulk_versions, batch_size=50)
        if bulk_licenses:
            AssetLicense.objects.bulk_create(bulk_licenses, batch_size=50)
        if bulk_links:
            ProjectAsset.objects.bulk_create(bulk_links, batch_size=50)
        if bulk_tags:
            AssetTag.objects.bulk_create(bulk_tags, ignore_conflicts=True, batch_size=150)
        if bulk_media:
            AssetMedia.objects.bulk_create(bulk_media, batch_size=12)

        summary = {
            "project_id": str(project.pk),
            "project_code": project.code,
            "project_name": project.name,
            "project_created": project_created,
            "parties_created": parties_created,
            "tasks_created": len(new_tasks),
            "builds_created": builds_created,
            "feedbacks_created": feedbacks_created,
            "assets_created": len(bulk_assets),
            "models_3d": sum(1 for m in bulk_media if m.model_size > 0),
            "previews_2d": sum(1 for m in bulk_media if m.preview_mime),
            "drive_linked": sum(1 for m in bulk_media if m.drive_file_id),
        }
        AuditEvent.objects.create(
            organization=org,
            actor_member=actor,
            action="import.game_pack",
            entity_type="projects",
            entity_id=project.pk,
            after_json=summary,
            request_id=f"game-pack:{uuid4().hex}",
        )
        return summary


def import_game_pack_zip(user, organization_id, uploaded_file, *, mark_all_allowed: bool = False) -> dict:
    data, reader = _read_zip_bundle(uploaded_file)
    return import_game_pack(user, organization_id, data, reader, mark_all_allowed=mark_all_allowed)


def import_game_pack_dir(user, organization_id, pack_dir: Path, *, mark_all_allowed: bool = False) -> dict:
    root = Path(pack_dir)
    json_path = root / "oyun_paketi.json"
    if not json_path.exists() and (root / "piksel_oyun_paketi" / "oyun_paketi.json").exists():
        root = root / "piksel_oyun_paketi"
        json_path = root / "oyun_paketi.json"
    if not json_path.exists():
        raise ValidationError(f"oyun_paketi.json bulunamadı: {pack_dir}")
    data = json.loads(json_path.read_text(encoding="utf-8"))

    def reader(rel_path: str) -> bytes | None:
        norm = _validate_rel_path(rel_path)
        target = (root / norm).resolve()
        if not str(target).startswith(str(root.resolve())):
            raise ValidationError(f"Güvensiz dosya yolu: {rel_path}")
        return target.read_bytes() if target.is_file() else None

    return import_game_pack(user, organization_id, data, reader, mark_all_allowed=mark_all_allowed)


@screen("import_hub", ("admin",), write=True)
def import_game_pack_view(request):
    error = None
    if request.method == "POST":
        mark_allowed = request.POST.get("mark_all_allowed") == "on"
        try:
            summary = import_game_pack_zip(
                request.user,
                request.studio.organization_id,
                request.FILES.get("file"),
                mark_all_allowed=mark_allowed,
            )
            messages.success(
                request,
                f"'{summary['project_code']} · {summary['project_name']}' oyun paketi aktarıldı: "
                f"{summary['assets_created']} varlık ({summary['models_3d']} adet 3D .glb, "
                f"{summary['previews_2d']} önizleme, {summary['drive_linked']} Drive bağlantısı), "
                f"{summary['tasks_created']} görev, {summary['builds_created']} build.",
            )
            return redirect("project", pk=summary["project_id"])
        except ValidationError as exc:
            error = " ".join(exc.messages)
        except DatabaseError:
            error = "Paket veritabanı kurallarıyla uyuşmadığı için aktarılamadı. Hiçbir kayıt eklenmedi."

    return render(
        request,
        "integrations/import_game_pack.html",
        {
            **request.workspace,
            "page_title": "Oyun Paketi (.zip) İçe Aktar",
            "error": error,
            "trail": [link("Toplu veri aktarımı", "import_hub")],
        },
    )
