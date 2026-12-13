"""Resolve historical notification targets from tenant-scoped business records."""
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse

from core.work_queries import projects


def commercial_target(request,event):
    from contracts import workspace as trade
    from contracts.finance_views import bills_for, payments_for
    from contracts.models import DeliverableSubmission, QuoteItem, PaymentAllocation, Decision
    role = request.studio.role
    table = event.entity_type
    pk = event.entity_id
    resources = {
        "contracts":(trade.READ,trade.contracts,"trade_contract"),"contract_versions":(trade.READ,trade.versions,"trade_version"),
        "change_requests":(("admin","finance","project_manager","client"),trade.requests_for,"change"),
        "change_quotes":(trade.READ,trade.quotes,"trade_quote"),
        "deliverables":(trade.DELIVERY_READ,trade.deliveries,"delivery"),
        "billing_items":(("admin","finance","project_manager"),bills_for,"bill"),
        "payments":(("admin","finance"),payments_for,"payment")}
    if table=="deliverable_submissions":
        entry = get_object_or_404(DeliverableSubmission,organization=request.studio.organization,pk=pk)
        if role not in trade.DELIVERY_READ:
            raise PermissionDenied
        delivery = get_object_or_404(trade.deliveries(request),pk=entry.deliverable_id)
        get_object_or_404(trade.submissions(request,delivery),pk=pk)
        table,pk = "deliverables",delivery.pk
    elif table=="quote_items":
        item = get_object_or_404(QuoteItem,organization=request.studio.organization,pk=pk)
        table,pk = "change_quotes",item.quote_id
    elif table=="payment_allocations":
        item = get_object_or_404(PaymentAllocation,organization=request.studio.organization,pk=pk)
        table,pk = "billing_items",item.billing_item_id
    elif table=="decisions":
        d = get_object_or_404(Decision,organization=request.studio.organization,pk=pk)
        if role=="client" and d.actor_member_id!=request.studio.pk:
            raise PermissionDenied
        table,pk = next((kind,key) for kind,key in (("deliverables",d.deliverable_id),("contract_versions",d.contract_version_id),
                                                   ("change_quotes",d.change_quote_id)) if key)
    if table not in resources:
        return None
    roles,scope,route = resources[table]
    if role not in roles:
        raise PermissionDenied
    item = get_object_or_404(scope(request),pk=pk)
    return reverse(route,args=[item.pk])


def production_target(request,event):
    from qa.models import Bug, Question, Response, TestParticipant, TestSession
    from releases.models import Build, Release, ReleaseCheck
    if event.entity_type=="files":
        from common.file_library import visible_files
        item = get_object_or_404(visible_files(request.studio),pk=event.entity_id)
        return reverse("file_detail",args=[item.pk])
    targets = {
        "builds":(Build,"project","build","pk"),"releases":(Release,"project","release","pk"),
        "release_checks":(ReleaseCheck,"release__project","release","release_id"),
        "bugs":(Bug,"project","bug","pk"),"test_sessions":(TestSession,"build__project","session","pk"),
        "questions":(Question,"session__build__project","session","session_id"),
        "test_participants":(TestParticipant,"session__build__project","participant_answers","pk"),
        "responses":(Response,"session__build__project","participant_answers","participant_id")}
    if event.entity_type not in targets:
        return None
    if request.studio.role not in ("admin","project_manager","member"):
        raise PermissionDenied
    model,path,route,field = targets[event.entity_type]
    if route=="participant_answers" and request.studio.role=="member":
        raise PermissionDenied
    obj = get_object_or_404(model,pk=event.entity_id,organization=request.studio.organization,**{path+"__in":projects(request)})
    return reverse(route,args=[getattr(obj,field)])
