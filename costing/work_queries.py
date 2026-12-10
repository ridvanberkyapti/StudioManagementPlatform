from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404

from common.commands import json_value
from common.services import execute_once
from core.access import financial_projects
from core.models import Project
from core.work_queries import projects
from costing.models import CostRate, TimeEntry


def finance_scope(request):
    return financial_projects(request.user,request.studio.organization_id)


def financial_project(request,pk):
    return get_object_or_404(finance_scope(request),pk=pk)


def time_rows(request):
    actor=request.studio
    rows=TimeEntry.objects.filter(organization_id=actor.organization_id,project__in=projects(request))
    if actor.role=="member":
        rows=rows.filter(member=actor)
    return rows.values("pk","member_id","member__user__full_name","project_id","project__name","project__state",
        "task_id","task__title","status","minutes","work_date","note","return_reason")


def with_rate(rows):
    rates=CostRate.objects.filter(member_id=OuterRef("member_id"),valid_from__lte=OuterRef("work_date")).filter(
        Q(valid_to__isnull=True)|Q(valid_to__gt=OuterRef("work_date")))
    return rows.annotate(has_rate=Exists(rates))


def save_once(request,action,key,values,save):
    """Draft and planning services have no request key. Keep their result and effect atomic."""
    def operation():
        obj=save()
        return {"id":str(getattr(obj,"pk",obj))}
    return execute_once(actor=request.studio,action=action,request_id=key,payload=json_value(values),operation=operation)["id"]
