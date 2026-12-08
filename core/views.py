from datetime import timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from common.models import Notification
from core.access import accessible_tasks, project_summaries, require_membership
from core.choices import Role
from core.models import Membership
from costing.reports import project_costs, weekly_capacity


class StudioLogin(LoginView):
    template_name = "home.html"
    redirect_authenticated_user = True
    next_page = "dashboard"


@login_required(login_url="home")
@require_POST
def switch_org(request, org):
    require_membership(request.user, org)
    request.session["studio_org"] = str(org)
    return redirect("dashboard")


@login_required(login_url="home")
def dashboard(request):
    memberships = list(Membership.objects.filter(user=request.user, active=True, user__is_active=True)
                       .select_related("organization").order_by("organization__name", "id"))
    member = next((m for m in memberships if str(m.organization_id) == request.session.get("studio_org")),
                  memberships[0] if memberships else None)
    context = {"memberships": memberships, "member": member}
    if member:
        org = member.organization_id
        today = timezone.localdate(timezone=ZoneInfo(member.organization.timezone))
        week = today - timedelta(days=today.weekday())
        projects = project_summaries(request.user, org).order_by("name")
        tasks = accessible_tasks(request.user, org).exclude(status__in=["done", "cancelled"]).order_by("due_date", "title")
        capacity = None
        if member.role in (Role.ADMIN, Role.FINANCE, Role.PROJECT_MANAGER, Role.MEMBER):
            capacity = weekly_capacity(request.user, org, week)
        costs = project_costs(request.user, org) if member.role in (Role.ADMIN, Role.FINANCE, Role.PROJECT_MANAGER) else []
        context.update(projects=projects[:12], tasks=tasks[:12], project_count=projects.count(),
                       task_count=tasks.count(), capacity=capacity, costs=costs, week=week,
                       overdue=tasks.filter(due_date__lt=today).count(),
                       blocked_overdue=tasks.filter(due_date__lt=today,status="blocked").count(),
                       excess=sum(1 for r in capacity or [] if r["excess_hours"] and r["excess_hours"] > 0),
                       missing=sum(r["missing_rate_entries"] for r in costs),
                       notices=Notification.objects.filter(recipient_member=member, organization_id=org,
                                                           read_at=None).order_by("-created_at")[:6],
                       show_projects=member.role not in (Role.CLIENT, Role.TESTER),
                       show_tasks=member.role in (Role.ADMIN, Role.PROJECT_MANAGER, Role.MEMBER),
                       role_name={"admin":"Yönetici","finance":"Finans","project_manager":"Proje yöneticisi",
                                  "member":"Ekip üyesi","client":"Müşteri","sales":"Satış","tester":"Testçi"}[member.role])
    return render(request, "dashboard.html", context)
