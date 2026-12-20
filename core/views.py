from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from common.models import Notification
from core.access import require_membership
from core.dashboard import workspace_summary
from core.forms import ComponentExampleForm
from core.shell import shell_context


class StudioLogin(LoginView):
    template_name = "home.html"
    redirect_authenticated_user = True
    next_page = "dashboard"

    def get_context_data(self, **kwargs):
        from integrations.google import configured
        from integrations.social import provider_configured
        return super().get_context_data(
            google_enabled=configured(),
            github_enabled=provider_configured("github"),
            discord_enabled=provider_configured("discord"),
            **kwargs,
        )


@require_http_methods(["GET", "HEAD"])
def healthz(request):
    """Lightweight liveness check (zero DB queries so serverless DBs stay asleep)."""
    return HttpResponse("ok", content_type="text/plain")


@login_required(login_url="home")
@require_POST
def switch_org(request, org):
    require_membership(request.user, org)
    request.session["studio_org"] = str(org)
    return redirect("dashboard")


@login_required(login_url="home")
@require_GET
def dashboard(request):
    context = shell_context(request, "dashboard")
    if context["member"]:
        context.update(workspace_summary(request.user, context["member"].organization_id,
                                         current_only=request.GET.get("capacity") == "current"))
    return render(request, "dashboard.html", context)


@login_required(login_url="home")
@require_GET
def inbox(request):
    context = shell_context(request, "inbox")
    member = context["member"]
    if member is None:
        raise PermissionDenied
    rows = Notification.objects.filter(organization_id=member.organization_id, recipient_member=member)
    context["unread_count"] = rows.filter(read_at__isnull=True).count()
    query = request.GET.get("q", "").strip()[:160]
    status = request.GET.get("state", "all")
    order = request.GET.get("sort", "newest")
    if query:
        rows = rows.filter(message__icontains=query)
    if status in ("unread", "read"):
        rows = rows.filter(read_at__isnull=status == "unread")
    else:
        status = "all"
    if order not in ("newest", "oldest"):
        order = "newest"
    rows = rows.order_by("created_at" if order == "oldest" else "-created_at", "pk")
    context.update(page_title="Bildirimler", query=query, state=status, sort=order,
                   page=Paginator(rows, 12).get_page(request.GET.get("page")))
    return render(request, "inbox.html", context)


@login_required(login_url="home")
@require_http_methods(["GET", "POST"])
def components(request):
    context = shell_context(request, "components")
    if not context["member"] or context["member"].role != "admin":
        raise PermissionDenied
    show_form = request.GET.get("sekme") == "form" or request.method == "POST"
    form = ComponentExampleForm(request.POST if request.method == "POST" else None) if show_form else None
    if request.method == "POST":
        if form.is_valid():
            messages.success(request, "Örnek form doğrulandı.")
        else:
            messages.error(request, "İşaretli alanları kontrol edin.")
    tabs = [{"url": "?sekme=tablo", "title": "Tablo", "active": not show_form},
            {"url": "?sekme=form", "title": "Form", "active": show_form}]
    if not show_form:
        totals = Notification.objects.filter(organization_id=context["member"].organization_id,
                                             recipient_member=context["member"]).aggregate(
            total=Count("pk"), read=Count("pk", filter=Q(read_at__isnull=False)))
        context["maximum"] = totals["total"]
        context["points"] = ([{"label": "Okunmuş", "value": totals["read"]},
                              {"label": "Okunmamış", "value": totals["total"] - totals["read"]}]
                             if totals["total"] else [])
    return render(request, "components.html", {**context, "form": form, "tabs": tabs,
                                               "page_title": "Bileşen rehberi"})
