"""Bounded projections for the active workspace. Full reports retain their own endpoints."""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count, Exists, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from common.models import Notification
from contracts.models import BillingItem, ChangeQuote, ChangeRequest, ContractVersion, Deliverable, DeliverableSubmission, PaymentAllocation
from contracts.queries import client_visible_evidence
from core.access import accessible_tasks, client_project_ids, financial_projects, project_summaries, require_membership
from costing.models import TimeEntry
from costing.reports import cost_overview, weekly_capacity
from crm.services import PublisherCRM
from qa.models import Bug, Response, TestParticipant
from releases.models import Release


def trade_summary(user, org):
    bills = BillingItem.objects.filter(organization_id=org, project__in=financial_projects(user, org), status="recorded")
    allocated = PaymentAllocation.objects.filter(billing_item_id=OuterRef("pk"), status="active",
        payment__status="posted").values("billing_item").annotate(total=Sum("allocated_original")).values("total")
    return bills.values("currency").annotate(
        balance=Sum("gross_original") - Coalesce(Sum(Subquery(allocated)), 0, output_field=BillingItem._meta.get_field("gross_original"))
    ).order_by("currency")[:12]


def customer_summary(user, org, member):
    visible = client_project_ids(user, org)
    approvals = client_project_ids(user, org, for_approval=True)
    deliveries = Deliverable.objects.filter(project_id__in=visible, organization_id=org, client_visible=True)
    evidence = client_visible_evidence(DeliverableSubmission.objects.filter(deliverable__in=deliveries))
    actionable = approvals.exclude(project__state="archived")
    current = evidence.filter(deliverable_id=OuterRef("pk"), submission_no=OuterRef("current_submission_no"))
    open_contracts = ("draft", "active")
    pending = (deliveries.filter(project_id__in=actionable, status="submitted", contract__status__in=open_contracts)
               .filter(Exists(current)).count()
               + ContractVersion.objects.filter(contract__project_id__in=actionable, status="sent",
                                                 contract__status__in=open_contracts).count()
               + ChangeQuote.objects.filter(change_request__project_id__in=actionable, status="sent",
                    change_request__contract__status__in=open_contracts, change_request__status="quoted").count())
    return {"deliveries": deliveries.order_by("-updated_at", "pk").values("pk", "title", "status")[:6],
            "pending_decisions": pending,
            "requests": ChangeRequest.objects.filter(project_id__in=visible, requester_member=member)
                        .order_by("-updated_at", "pk").values("pk", "title", "status")[:6],
            "evidence": evidence.order_by("-submitted_at", "pk").values(
                "deliverable__title", "evidence_file__external_url", "evidence_file__name", "evidence_file__version_ref",
                "evidence_build__file__external_url", "evidence_build__version_label")[:6]}


def workspace_summary(user, org):
    member = require_membership(user, org)
    role = member.role
    today = timezone.localdate(timezone=ZoneInfo(member.organization.timezone))
    week = today - timedelta(days=today.weekday())
    projects = project_summaries(user, org).order_by("name", "id")
    scope = projects.order_by().values("id")
    tasks = accessible_tasks(user, org).exclude(status__in=["done", "cancelled"]).order_by("due_date", "title", "pk")
    result = {"projects": projects[:12], "project_count": projects.count(), "tasks": tasks[:12],
              "task_count": tasks.count(), "overdue": tasks.filter(due_date__lt=today).count(),
              "blocked_overdue": tasks.filter(due_date__lt=today, status="blocked").count(),
              "show_projects": role not in ("client", "tester"), "show_tasks": role in ("admin", "project_manager", "member"),
              "week": week, "notices": Notification.objects.filter(recipient_member=member, organization_id=org,
                            read_at=None).order_by("-created_at", "pk")[:6]}
    if role == "admin":
        result["unmanaged_projects"] = projects.filter(state="active").filter(
            Q(manager_member__active=False) | Q(manager_member__user__is_active=False) |
            ~Q(manager_member__role__in=("admin", "project_manager"))).count()
    if role in ("admin", "finance", "project_manager", "member"):
        capacity = weekly_capacity(user, org, week, overview=True)
        result.update(capacity=capacity, excess=capacity[0]["excess_count"] if capacity else 0)
    if role in ("admin", "finance", "project_manager"):
        costs = cost_overview(user, org)
        result.update(costs=costs, missing=costs[0]["total_missing"] if costs else 0,
                      pending_time=costs[0]["total_pending"] if costs else 0)
    if role in ("admin", "finance"):
        result["balances"] = trade_summary(user, org)
    if role in ("admin", "project_manager"):
        result["review_count"] = TimeEntry.objects.filter(project_id__in=scope, status="submitted").count()
        if role == "project_manager":
            from costing.work_queries import with_rate
            # The approval queue covers all managed projects, including projects
            # without permission to see the employee's hourly amount.
            pending = TimeEntry.objects.filter(project_id__in=scope).exclude(status="approved")
            result["missing"] = with_rate(pending).filter(has_rate=False).count()
        result["critical"] = Bug.objects.filter(project_id__in=scope, severity__in=("critical", "blocker"),
                status__in=("open","triaged","in_progress","resolved","reopened")).count()
        result["releases"] = Release.objects.filter(project_id__in=scope, state__in=("ready","preparing")).order_by("target_date", "pk")[:6]
        result["deliveries"] = Deliverable.objects.filter(project_id__in=scope).order_by("-updated_at", "pk")[:6]
    if role in ("admin", "project_manager", "finance"):
        result["new_trade_requests"] = ChangeRequest.objects.filter(project_id__in=scope, status="new").order_by(
            "-created_at", "pk").values("pk", "title")[:6]
    if role == "member":
        own = TimeEntry.objects.filter(project_id__in=scope, member=member, organization_id=org)
        result["own_time"] = own.order_by("-work_date", "-created_at", "pk").values("pk", "work_date", "minutes", "status", "project__code")[:6]
        result["returned"] = own.filter(status="returned").count()
    if role in ("sales", "admin"):
        crm = PublisherCRM(user, org)
        due = crm.followups("due", today=today)
        opportunities = crm.opportunities()
        result.update(due.aggregate(follow_today=Count("pk", filter=Q(next_followup_on=today)),
                                    follow_late=Count("pk", filter=Q(next_followup_on__lt=today))))
        result.update(due_followups=due.values("title", "next_followup_on", "action")[:6],
                      opportunities=opportunities.values("title", "stage")[:6],
                      pipeline_rows=opportunities.order_by().values("stage", "currency")
                          .annotate(count=Count("pk"), amount=Sum("estimated_value_original")).order_by("stage", "currency")[:12])
    if role == "client":
        result.update(customer_summary(user, org, member))
    if role == "tester":
        counts = Response.objects.filter(participant_id=OuterRef("pk")).values("participant").annotate(n=Count("pk")).values("n")
        result["invitations"] = TestParticipant.objects.filter(organization_id=org, tester_member=member,
                contact__linked_user=user).select_related("session").annotate(answer_count=Coalesce(Subquery(counts), 0)
                ).order_by("-session__opens_at", "pk")[:6]
    return result
