"""Shared projections and form helpers for commercial screens."""
from decimal import Decimal

from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef, Q
from django.utils.formats import number_format

from contracts.models import ChangeQuote, ChangeRequest, Contract, ContractVersion, Deliverable, DeliverableSubmission
from contracts.queries import client_visible_evidence
from contracts.services import CommercialProject, TRADE
from core.access import client_project_ids, financial_projects, project_summaries
from core.models import Project
from core.templatetags.studio import state_label
from core.workspace import CommandForm, choice, link, options, posted

READ = (*TRADE, "sales", "client")
DELIVERY_READ = (*TRADE, "member", "client")
OPEN = ("draft", "active")
LABELS = {
    "closed": "Kapatıldı", "sent": "Gönderildi", "superseded": "Yerini yeni sürüm aldı",
    "reviewing": "İncelemede", "quoted": "Teklif sunuldu", "extra": "Ek iş", "in_scope": "Kapsam içi",
    "posted": "Kaydedildi", "recorded": "Kaydedildi", "reversed": "Geri alındı",
    "accept": "Kabul", "reject": "Ret", "active": "Etkin",
}

def label(value):
    return LABELS.get(value, state_label(value))

def amount(value, currency):
    return f"{number_format(value, decimal_pos=2, use_l10n=True, force_grouping=True)} {currency}" if value is not None else None

def projects(request, *, approval=False):
    member = request.studio
    if member.role == "client":
        ids = client_project_ids(request.user, member.organization_id, for_approval=approval)
    else:
        ids = project_summaries(request.user, member.organization_id).values("id")
    return Project.objects.filter(organization_id=member.organization_id, pk__in=ids, client_party__isnull=False)

def can_approve(request, project):
    return request.studio.role == "client" and projects(request, approval=True).filter(pk=project.pk).exists()

def finance_projects(request):
    return financial_projects(request.user, request.studio.organization_id).filter(client_party__isnull=False)

def can_price(request, project):
    return (request.studio.role in ("admin", "finance", "client") or
            (request.studio.role == "project_manager" and finance_projects(request).filter(pk=project.pk).exists()))

def writable(project, contract=None):
    return project.state != "archived" and (contract is None or contract.status in OPEN)

def require(condition):
    if not condition:
        raise PermissionDenied

def contracts(request):
    rows = Contract.objects.filter(project__in=projects(request))
    if request.studio.role == "client":
        shared = ContractVersion.objects.filter(contract_id=OuterRef("pk")).exclude(status="draft")
        rows = rows.filter(Exists(shared))
    return rows

def versions(request):
    rows = ContractVersion.objects.filter(contract__in=contracts(request))
    return rows.exclude(status="draft") if request.studio.role == "client" else rows

def deliveries(request):
    rows = Deliverable.objects.filter(project__in=projects(request))
    return rows.filter(client_visible=True) if request.studio.role == "client" else rows

def submissions(request, delivery):
    rows = DeliverableSubmission.objects.filter(deliverable=delivery)
    if request.studio.role == "client":
        return client_visible_evidence(rows)
    return rows.filter(submitted_by_member=request.studio) if request.studio.role == "member" else rows

def requests_for(request):
    rows = ChangeRequest.objects.filter(project__in=projects(request))
    return rows.filter(requester_member=request.studio) if request.studio.role == "client" else rows

def quotes(request):
    rows = ChangeQuote.objects.filter(change_request__project__in=projects(request))
    if request.studio.role != "client":
        return rows
    # Approval scope includes pending offers on requests initiated by another representative.
    from django.db.models import F
    assigned = Q(change_request__project__in=projects(request, approval=True))
    visible = (Q(change_request__requester_member=request.studio) |
               assigned & (Q(status="sent", change_request__status="quoted", change_request__current_quote_id=F("pk")) |
                           Q(decision__actor_member=request.studio)))
    return rows.exclude(status="draft").filter(visible).distinct()

def project_trail(request, project):
    if request.studio.role == "client":
        return [link("Müşteri alanı", "portal"), link(project.name, "trade_contracts", project=project.pk)]
    return [link(project.name, "project", project.pk)]

def service(request, project):
    return CommercialProject(request.user, request.studio.organization_id, project.pk)

def command_form(request, fields=None, initial=None):
    form = CommandForm(request.POST if request.method == "POST" else None, initial=initial)
    form.fields.update(fields or {})
    return form

def paragraph(title, required=True):
    return forms.CharField(label=title, required=required, max_length=12000, widget=forms.Textarea(attrs={"rows":3}))

def title_field():
    return forms.CharField(label="Başlık", max_length=255)

def status_field(states, title="Yeni durum"):
    return choice(title, [(s,label(s)) for s in states])

def transition_field(request, row, action, allowed):
    """A retried POST may arrive after the transition removed its own form."""
    states = list(allowed)
    if request.method == "POST":
        from common.models import IdempotencyRecord
        previous = IdempotencyRecord.objects.filter(
            organization_id=request.studio.organization_id, actor_member=request.studio,
            action="contracts."+action, request_id=request.POST.get("request_id", ""),
            response_json__id=str(row.pk),
        ).values_list("response_json__status", flat=True).first()
        if previous and previous not in states:
            states.append(previous)
    require(states)
    return status_field(states)

def selection(title, rows, column, required=True):
    return choice(title, options(rows, column), required=required)

def fx_fields():
    from core.workspace import day
    return {"currency": forms.RegexField(r"^[A-Z]{3}$", label="Para birimi", max_length=3),
            "fx_rate": forms.DecimalField(label="Baz para birimine kur", min_value=Decimal("0.000001"), max_digits=18, decimal_places=6),
            "fx_date": day("Kur tarihi"), "fx_source": forms.CharField(label="Kur kaynağı", max_length=255)}

def submit_page(request, title, form, callback, back, **kwargs):
    return posted(request, title, form, callback, back["url"], trail=kwargs.pop("trail", [back]), **kwargs)
