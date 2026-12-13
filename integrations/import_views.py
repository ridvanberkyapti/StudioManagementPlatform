from time import time
from uuid import uuid4

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.shortcuts import redirect, render

from core.models import Organization
from core.workspace import screen
from crm.services import PublisherCRM, SALES
from .exchange import read_upload, review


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
