"""Project cover art resolution, authorized streaming, and PM/Admin cover upload."""
from uuid import uuid4

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_GET

from common.models import AuditEvent
from core.access import project_summaries
from core.work_queries import project_for
from core.workspace import allow_open, screen
from integrations.media import resolve_active_membership_light, validate_preview_upload
from integrations.models import ProjectCover

# Official public Magna Mater Studio game covers (served from static/covers/ with balanced frames)
STATIC_PROJECT_COVERS: dict[str, tuple[str, str]] = {
    "MM-CURSE": ("covers/mm-curse.webp", "dark"),
    "MM-NUTR": ("covers/mm-nutr.webp", "auto"),
    "MM-UPPR": ("covers/mm-uppr.webp", "auto"),
    "MM-FULL": ("covers/mm-full.webp", "light"),
    "MM-GRID": ("covers/mm-grid.webp", "light"),
    "MM-GOOL": ("covers/mm-gool.webp", "light"),
    "MM-CRYS": ("covers/mm-crys.webp", "auto"),
    "MM-WEAP": ("covers/mm-weap.webp", "light"),
    "MM-PICK": ("covers/mm-pick.webp", "light"),
}


def uploaded_cover_versions(organization_id, project_ids=None) -> dict:
    """Single lightweight query returning {project_id: unix_ts} without fetching binary blobs."""
    qs = ProjectCover.objects.filter(organization_id=organization_id)
    if project_ids is not None:
        qs = qs.filter(project_id__in=project_ids)
    return {pid: int(ts.timestamp()) for pid, ts in qs.values_list("project_id", "updated_at")}


def resolve_project_cover(project_id, code: str | None, uploaded_map: dict | None = None, *, cover_obj=None) -> tuple[str, str]:
    """Return (url, tone) for a project cover, or ('', '') to fall back to procedural pixel canvas."""
    if cover_obj is not None:
        ts = int(cover_obj.updated_at.timestamp()) if cover_obj.updated_at else 1
        return f"{reverse('project_cover_image', args=[project_id])}?v={ts}", "auto"
    if uploaded_map and project_id in uploaded_map:
        return f"{reverse('project_cover_image', args=[project_id])}?v={uploaded_map[project_id]}", "auto"
    key = (code or "").strip().upper()
    if key in STATIC_PROJECT_COVERS:
        rel_path, tone = STATIC_PROJECT_COVERS[key]
        return static(rel_path), tone
    return "", ""


@require_GET
def serve_cover(request, pk):
    """Stream uploaded project cover art to authenticated members authorized for that project."""
    member = resolve_active_membership_light(request)
    if not member:
        raise PermissionDenied
    if not project_summaries(request.user, member.organization_id).filter(pk=pk).exists():
        raise Http404
    cover = get_object_or_404(ProjectCover, project_id=pk, organization_id=member.organization_id)
    resp = HttpResponse(bytes(cover.image_bytes), content_type=cover.image_mime)
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "private, max-age=300"
    return resp


@screen("projects", ("admin", "project_manager"), write=True)
def upload_cover(request, pk):
    if request.method != "POST":
        return redirect("project", pk=pk)
    project = project_for(request, pk)
    allow_open(project)
    uploaded = request.FILES.get("cover_image")
    if not uploaded:
        messages.error(request, "Lütfen PNG, JPG veya WebP biçiminde bir kapak görseli seçin.")
        return redirect("project", pk=pk)
    try:
        data, mime = validate_preview_upload(uploaded)
    except ValidationError as exc:
        messages.error(request, exc.messages[0] if getattr(exc, "messages", None) else str(exc))
        return redirect("project", pk=pk)

    with transaction.atomic():
        ProjectCover.objects.update_or_create(
            project=project,
            defaults={
                "organization_id": project.organization_id,
                "image_bytes": data,
                "image_mime": mime,
            },
        )
        AuditEvent.objects.create(
            organization_id=project.organization_id,
            actor_member=request.studio,
            action="project.cover_update",
            entity_type="projects",
            entity_id=project.pk,
            after_json={"mime": mime, "bytes": len(data)},
            request_id=f"project-cover:{uuid4().hex}",
        )
    messages.success(request, "Proje kapak görseli güncellendi.")
    return redirect("project", pk=pk)


@screen("projects", ("admin", "project_manager"), write=True)
def delete_cover(request, pk):
    if request.method != "POST":
        return redirect("project", pk=pk)
    project = project_for(request, pk)
    allow_open(project)
    with transaction.atomic():
        deleted, _ = ProjectCover.objects.filter(project=project, organization_id=project.organization_id).delete()
        if deleted:
            AuditEvent.objects.create(
                organization_id=project.organization_id,
                actor_member=request.studio,
                action="project.cover_update",
                entity_type="projects",
                entity_id=project.pk,
                after_json={"removed": True},
                request_id=f"project-cover-del:{uuid4().hex}",
            )
            messages.success(request, "Özel proje kapak görseli kaldırıldı.")
    return redirect("project", pk=pk)
