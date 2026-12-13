from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from common.models import AuditEvent, Notification
from core.access import client_project_ids, require_membership
from costing.models import TimeEntry
from costing.services import own_time_entries
from contracts.models import Decision, DeliverableSubmission
from contracts.queries import client_visible_evidence
from crm.models import Opportunity
from qa.models import TestParticipant
from releases.models import Release


def recipient(user,org,pk):
    member = require_membership(user,org)
    return member,get_object_or_404(Notification, organization_id=org,recipient_member=member,pk=pk)


@login_required(login_url="home")
@require_POST
def mark_read(request,org,pk):
    member,notice = recipient(request.user,org,pk)
    html = request.get_preferred_type(["application/json","text/html"]) == "text/html"
    if html:
        html_workspace(request,member)
        if request.POST.get("workspace_id") != str(org):
            raise PermissionDenied
        if notice.target_path == reverse("notification_detail",args=[org,pk]):
            resolve_notice(request,member,notice)
    if notice.read_at is None:
        Notification.objects.filter(pk=pk,read_at=None).update(read_at=timezone.now(),updated_at=timezone.now())
    return redirect("inbox") if html else JsonResponse({"read":True})


def html_workspace(request,member):
    from core.shell import shell_context
    context = shell_context(request,"inbox")
    if context["member"] != member:
        raise PermissionDenied("Seçili stüdyo bu bildirime ait olmalıdır.")
    return context


@login_required(login_url="home")
@require_GET
def detail(request,org,pk):
    member,notice = recipient(request.user,org,pk)
    if request.get_preferred_type(["application/json","text/html"]) == "text/html":
        context = html_workspace(request,member)
        data,target = resolve_notice(request,member,notice)
        response = render(request,"commercial/notice.html",{**context,"page_title":"Bildirim","notice":notice,"target":target})
    else:
        data,_ = resolve_notice(request,member,notice)
        response = JsonResponse(data)
    response["Cache-Control"] = "private, no-store"
    response["Vary"] = "Accept, Cookie"
    return response


def resolve_notice(request,member,notice):
    org = member.organization_id
    request.studio = member
    target_url = None
    key = notice.event_key
    if key.startswith("crm.followup:"):
        if member.role not in ("admin","sales"):
            raise PermissionDenied
        row = get_object_or_404(Opportunity,pk=key.split(":")[1],organization_id=org,owner_member=member)
        data = {"opportunity":row.pk,"title":row.title,"stage":row.stage}
        target_url = reverse("opp",args=[row.pk])
    else:
        from uuid import UUID
        try:
            event_id = UUID(key.removeprefix("costing:"))
        except ValueError:
            raise Http404 from None
        event = get_object_or_404(AuditEvent,pk=event_id,organization_id=org)
        scope = {"pk":event.entity_id,"organization_id":org}
        if event.action in ("time.approve","time.return"):
            item = get_object_or_404(TimeEntry,member=member,**scope)
            visible = get_object_or_404(own_time_entries(user=request.user, org=org, project_id=item.project_id), pk=item.pk)
            data = {"entry":visible["id"],"minutes":visible["minutes"],"status":visible["status"]}
            target_url = reverse("time",args=[item.pk])
        elif event.action=="qa.invite" and member.role=="tester":
            item = get_object_or_404(TestParticipant,tester_member=member,contact__linked_user=request.user,**scope)
            data = {"participant":item.pk,"session":item.session_id,"status":item.status}
            target_url = reverse("playtest",args=[item.pk])
        elif event.action=="contracts.submit" and member.role=="client":
            item = get_object_or_404(client_visible_evidence(DeliverableSubmission.objects.all()),deliverable__client_visible=True,
                deliverable__project_id__in=client_project_ids(request.user,org,for_approval=True),**scope)
            data = {"deliverable":item.deliverable_id,"submission":item.submission_no}
            target_url = reverse("delivery",args=[item.deliverable_id])
        elif event.action in ("contracts.send_version","contracts.send_quote","contracts.new_request"):
            from contracts.workspace import READ, versions, quotes, requests_for
            require_membership(request.user,org,roles=READ)
            if event.action=="contracts.new_request":
                if member.role=="sales":
                    raise PermissionDenied
                rows,route = requests_for(request),"change"
            elif event.action=="contracts.send_version":
                rows,route = versions(request),"trade_version"
            else:
                rows,route = quotes(request),"trade_quote"
            item = get_object_or_404(rows,pk=event.entity_id)
            data = {"record":item.pk,"status":item.status}
            target_url = reverse(route,args=[item.pk])
        elif event.action=="contracts.decide" and member.role in ("admin","project_manager"):
            item = get_object_or_404(Decision,**scope)
            target = item.deliverable or (item.change_quote.change_request if item.change_quote_id else item.contract_version.contract)
            if member.role!="admin" and target.project.manager_member_id!=member.pk:
                raise PermissionDenied
            data = {"decision":item.pk,"project":target.project_id,"choice":item.choice}
            if item.deliverable_id:
                target_url = reverse("delivery",args=[item.deliverable_id])
            elif item.change_quote_id:
                target_url = reverse("trade_quote",args=[item.change_quote_id])
            else:
                target_url = reverse("trade_version",args=[item.contract_version_id])
        elif event.action=="release.preparing" and member.role in ("admin","project_manager"):
            items = Release.objects.filter(**scope)
            if member.role!="admin":
                items=items.filter(project__manager_member=member)
            item=get_object_or_404(items)
            data={"release":item.pk,"project":item.project_id,"state":item.state}
            target_url = reverse("release",args=[item.pk])
        else:
            raise Http404
    return data,target_url
