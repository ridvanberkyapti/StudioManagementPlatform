from datetime import date
from decimal import Decimal
from time import time
from uuid import uuid4

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from assets.services import AssetLibrary
from common.models import AuditEvent
from core.models import Organization
from core.services import ProjectWorkflow
from core.workspace import link, screen
from crm.services import PublisherCRM, SALES
from .exchange import (
    ENTITY_SPECS, build_template, read_upload, read_upload_with_hash, review, review_entity,
)


@screen("opportunities", SALES, write=True)
def import_parties(request):
    org = request.studio.organization_id
    actor = str(request.studio.pk)
    context = {**request.workspace, "page_title": "Firmaları içe aktar"}
    if request.method == "POST":
        preview = request.session.pop("party_preview", {})
        if request.POST.get("step") == "confirm":
            if (not preview or preview["actor"] != actor or preview["org"] != str(org)
                    or preview["key"] != request.POST.get("key") or preview["expires"] < time()):
                raise PermissionDenied("Önizlemeyi yeniden oluşturun.")
            try:
                with transaction.atomic():
                    Organization.objects.select_for_update().get(pk=org)
                    api = PublisherCRM(request.user, org)
                    api.member(SALES)
                    checked = review(preview["rows"], org)
                    if any(r["error"] for r in checked):
                        context.update(rows=checked, error="Veriler değişti. Dosyayı kontrol edin.")
                    else:
                        for row in checked:
                            api.create_party(f'{preview["key"]}:{row["number"]}', name=row["name"], kind=row["kind"])
                        messages.success(request, f"{len(checked)} firma içe aktarıldı.")
                        return redirect("parties")
            except DatabaseError:
                context["error"] = "İşlem tamamlanamadı. Bu dosyadan firma kaydedilmedi."
        else:
            try:
                checked = review(read_upload(request.FILES.get("file")), org)
                context["rows"] = checked
                if not any(r["error"] for r in checked):
                    key = str(uuid4())
                    request.session["party_preview"] = {"rows": [{"name": r["name"], "kind": r["kind"]} for r in checked],
                        "key": key, "actor": actor, "org": str(org), "expires": time() + 600}
                    context["key"] = key
            except ValidationError as exc:
                context["error"] = exc.messages[0]
    return render(request, "common/import_parties.html", context)


def _apply_entity_row(user, org, entity, key, row):
    data = row["data"]
    req_id = f"{key}:{row['number']}"
    if entity == "parties":
        PublisherCRM(user, org).create_party(
            req_id,
            name=data["name"],
            kind=data["kind"],
            website=data.get("website") or None,
            tax_ref=data.get("tax_ref") or None,
        )
    elif entity == "contacts":
        PublisherCRM(user, org).create_contact(
            req_id,
            party_id=data["_party_id"],
            name=data["name"],
            email=data.get("email") or None,
            phone=data.get("phone") or None,
        )
    elif entity == "projects":
        ProjectWorkflow(user, org).create_project(
            req_id,
            code=data["code"],
            name=data["name"],
            kind=data["kind"],
            manager_id=data["_manager_id"],
            client_party_id=data.get("_client_party_id") or None,
            start_date=date.fromisoformat(data["start_date"]) if data.get("start_date") else None,
            target_date=date.fromisoformat(data["target_date"]) if data.get("target_date") else None,
            budget_base=Decimal(data["budget_base"]) if data.get("budget_base") else None,
        )
    elif entity == "assets":
        AssetLibrary(user, org).create_asset(
            req_id,
            name=data["name"],
            category=data["category"],
            description=data.get("description") or "",
            visibility=data.get("visibility") or "internal",
        )


@screen("import_hub", SALES)
def import_hub(request):
    role = request.studio.role
    items = []
    for key, spec in ENTITY_SPECS.items():
        if role in spec["roles"]:
            items.append({
                "key": key,
                "label": spec["label"],
                "required": ", ".join(spec["required"]),
                "optional": ", ".join(spec["optional"]),
                "url": reverse("import_entity", args=[key]),
                "templates": [
                    {"fmt": fmt.upper(), "url": reverse("import_template", args=[key, fmt])}
                    for fmt in ("xlsx", "xml", "csv", "json")
                ],
            })
    return render(request, "common/import_data.html", {
        **request.workspace,
        "page_title": "Toplu veri aktarımı",
        "mode": "hub",
        "entities": items,
        "trail": [link("Rapor merkezi", "report_center")],
    })


@screen("import_hub", SALES)
def import_template(request, entity, fmt):
    spec = ENTITY_SPECS.get(entity)
    if spec is None or fmt not in ("xlsx", "xml", "csv", "json"):
        raise Http404
    if request.studio.role not in spec["roles"]:
        raise PermissionDenied("Bu varlık türü için şablon indirme yetkiniz yok.")
    payload, content_type = build_template(entity, fmt)
    response = HttpResponse(payload, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{entity}_sablon.{fmt}"'
    response["Cache-Control"] = "private, no-store"
    return response


@screen("import_hub", SALES, write=True)
def import_entity(request, entity):
    spec = ENTITY_SPECS.get(entity)
    if spec is None:
        raise Http404
    if request.studio.role not in spec["roles"]:
        raise PermissionDenied("Bu varlık türünü içe aktarma yetkiniz yok.")

    org = request.studio.organization_id
    actor = str(request.studio.pk)
    session_key = f"bulk_import_preview:{entity}"
    required = set(spec["required"])
    allowed = required | set(spec["optional"])
    context = {
        **request.workspace,
        "page_title": f"{spec['label']} içe aktar",
        "mode": "entity",
        "entity": entity,
        "spec": spec,
        "required_text": ", ".join(spec["required"]),
        "optional_text": ", ".join(spec["optional"]),
        "templates": [
            {"fmt": fmt.upper(), "url": reverse("import_template", args=[entity, fmt])}
            for fmt in ("xlsx", "xml", "csv", "json")
        ],
        "trail": [link("Toplu veri aktarımı", "import_hub")],
    }
    if request.method == "POST":
        preview = request.session.pop(session_key, {})
        if request.POST.get("step") == "confirm":
            if (not preview or preview["actor"] != actor or preview["org"] != str(org)
                    or preview["key"] != request.POST.get("key") or preview["expires"] < time()):
                raise PermissionDenied("Önizlemeyi yeniden oluşturun.")
            try:
                with transaction.atomic():
                    Organization.objects.select_for_update().get(pk=org)
                    checked = review_entity(entity, preview["rows"], org)
                    if any(r["error"] for r in checked):
                        context.update(rows=checked, error="Veriler değişti. Dosyayı kontrol edin.")
                    else:
                        for row in checked:
                            _apply_entity_row(request.user, org, entity, preview["key"], row)
                        AuditEvent.objects.create(
                            organization_id=org,
                            actor_member=request.studio,
                            action=f"import.{entity}",
                            entity_type=entity,
                            entity_id=org,
                            request_id=preview["key"],
                            after_json={
                                "format": preview["format"],
                                "count": len(checked),
                                "batch_hash": preview["batch_hash"],
                            },
                        )
                        messages.success(request, f"{len(checked)} kayıt ({spec['label']}) atomik olarak içe aktarıldı.")
                        return redirect(spec["redirect"])
            except (DatabaseError, ValidationError, PermissionDenied):
                context["error"] = "İşlem tamamlanamadı. Bu dosyadan hiçbir kayıt eklenmedi."
        else:
            try:
                raw_rows, batch_hash, fmt = read_upload_with_hash(
                    request.FILES.get("file"),
                    entity=entity,
                    required_fields=required,
                    allowed_fields=allowed,
                )
                checked = review_entity(entity, raw_rows, org)
                duplicate_batch = AuditEvent.objects.filter(
                    organization_id=org,
                    action=f"import.{entity}",
                    after_json__batch_hash=batch_hash,
                ).exists()
                context.update(rows=checked, batch_hash=batch_hash[:16], duplicate_batch=duplicate_batch)
                if not any(r["error"] for r in checked):
                    key = str(uuid4())
                    stored_rows = [
                        {k: v for k, v in r["data"].items() if not k.startswith("_")}
                        for r in checked
                    ]
                    request.session[session_key] = {
                        "rows": stored_rows,
                        "key": key,
                        "actor": actor,
                        "org": str(org),
                        "format": fmt,
                        "batch_hash": batch_hash,
                        "expires": time() + 600,
                    }
                    context["key"] = key
            except ValidationError as exc:
                context["error"] = exc.messages[0]
    return render(request, "common/import_data.html", context)
