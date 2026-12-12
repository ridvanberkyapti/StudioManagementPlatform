"""Materialized, role-scoped projections for portal, reports and exports."""
from django.core.exceptions import PermissionDenied
from django.db.models import F, Q

from core.access import client_project_ids, financial_projects
from contracts.models import (
    BillingItem, ChangeQuote, ChangeRequest, ContractVersion, Decision, Deliverable,
    DeliverableSubmission, Payment, PaymentAllocation, QuoteItem,
)
from contracts.services import CommercialProject


def license_file_ids():
    from assets.models import AssetLicense
    records = AssetLicense.objects.order_by()
    return records.filter(license_file__isnull=False).values("license_file_id").union(
        records.filter(client_permission_file__isnull=False).values("client_permission_file_id"))


def client_visible_evidence(rows):
    private = license_file_ids()
    return rows.filter(
        Q(evidence_file__project_id__isnull=True) | Q(evidence_file__project_id=F("deliverable__project_id")),
        Q(evidence_build__file__project_id__isnull=True) | Q(evidence_build__file__project_id=F("deliverable__project_id")),
        Q(evidence_file__isnull=True) | Q(evidence_file__visibility="client", evidence_file__archived_at__isnull=True),
        Q(evidence_build__isnull=True) | Q(evidence_build__client_visible=True, evidence_build__file__visibility="client",
                                            evidence_build__file__archived_at__isnull=True),
    ).exclude(evidence_file_id__in=private).exclude(evidence_build__file_id__in=private)


def commercial_summary(user, organization_id, project_id, *, export=False):
    context = CommercialProject(user, organization_id, project_id)
    context.authorize(("admin", "finance", "project_manager", "member", "sales", "client"))
    role = context.actor.role
    if export and role not in ("admin", "finance", "project_manager"):
        raise PermissionDenied("Ticari raporu dışa aktarma yetkiniz yok.")
    p = context.project
    result = {}
    if role != "sales":
        deliveries = Deliverable.objects.filter(project=p)
        if role == "client":
            deliveries = deliveries.filter(client_visible=True)
        result["deliverables"] = list(deliveries.values("id", "title", "status", "acceptance_criteria", "current_submission_no"))
        evidence = DeliverableSubmission.objects.filter(deliverable__in=deliveries)
        if role == "client":
            evidence = client_visible_evidence(evidence)
        elif role == "member":
            evidence = evidence.filter(submitted_by_member=context.actor)
        result["submissions"] = list(evidence.values("deliverable_id", "submission_no", "note", "evidence_file__external_url",
                                                     "evidence_build_id", "evidence_build__file__external_url"))
    if role != "member":
        versions = ContractVersion.objects.filter(contract__project=p)
        requests = ChangeRequest.objects.filter(project=p)
        quotes = ChangeQuote.objects.filter(change_request__project=p)
        if role == "client":
            versions = versions.exclude(status="draft")
            requests = requests.filter(requester_member=context.actor)
            quotes = quotes.exclude(status="draft")
            quote_scope = Q(change_request__in=requests)
            if client_project_ids(user, organization_id, for_approval=True).filter(project_id=p.pk).exists():
                quote_scope |= Q(status="sent", change_request__status="quoted") | Q(decision__actor_member=context.actor)
            quotes = quotes.filter(quote_scope).distinct()
        result["versions"] = list(versions.values("id", "contract_id", "contract__title", "version_no", "scope_text",
                                                  "exclusions_text", "status", "currency", "total_original"))
        result["requests"] = list(requests.values("id", "title", "description", "status", "current_quote_id"))
        result["quotes"] = list(quotes.values("id", "change_request_id", "version_no", "currency", "total_original", "status"))
        result["items"] = list(QuoteItem.objects.filter(quote__in=quotes).values("quote_id", "description", "quantity", "unit_price"))
        if role != "client" or client_project_ids(user, organization_id, for_approval=True).filter(project_id=p.pk).exists():
            targets = Q(contract_version__in=versions) | Q(change_quote__in=quotes)
            if role != "sales":
                targets |= Q(deliverable__in=deliveries)
            result["decisions"] = list(Decision.objects.filter(targets).values(
                "contract_version_id", "change_quote_id", "deliverable_id", "submission_no", "choice", "decided_at"))
    if financial_projects(user, organization_id).filter(pk=p.pk).exists():
        bills = BillingItem.objects.filter(project=p)
        result["billing"] = list(bills.values("id", "status", "currency", "gross_original", "net_base", "tax_base"))
        result["allocations"] = list(PaymentAllocation.objects.filter(billing_item__in=bills).values(
            "billing_item_id", "payment_id", "status", "allocated_original", "payment__currency"))
        if role in ("admin", "finance"):
            result["customer_payments"] = list(Payment.objects.filter(
                organization_id=organization_id, client_party_id=p.client_party_id,
            ).values("id", "status", "currency", "paid_on", "amount_original", "amount_base"))
    return result
