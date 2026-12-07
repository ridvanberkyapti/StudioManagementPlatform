from datetime import date
from pathlib import Path

from django.core.exceptions import PermissionDenied
from django.db import connection

from core.access import financial_projects, require_membership
from core.choices import Role

SQL = Path(__file__).with_name("sql")


def _rows(filename, parameters):
    with connection.cursor() as cursor:
        cursor.execute((SQL / filename).read_text(encoding="utf-8"), parameters)
        names = [column.name for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def project_costs(user, org, project_id=None):
    require_membership(user, org, roles=[Role.ADMIN, Role.FINANCE, Role.PROJECT_MANAGER])
    projects = financial_projects(user, org)
    if project_id is not None:
        projects = projects.filter(pk=project_id)
    ids = list(projects.values_list("pk", flat=True))
    if project_id is not None and not ids:
        raise PermissionDenied
    return _rows("aq01.sql", {"org": org, "projects": ids})


def weekly_capacity(user, org, week_start):
    actor = require_membership(user, org, roles=[Role.ADMIN, Role.FINANCE, Role.PROJECT_MANAGER, Role.MEMBER])
    if isinstance(week_start, str):
        week_start = date.fromisoformat(week_start)
    if week_start.weekday() != 0:
        raise ValueError("Hafta pazartesi başlamalıdır.")
    return _rows("aq02.sql", {"org": org, "week": week_start,
                              "self": actor.pk if actor.role == Role.MEMBER else None,
                              "manager": actor.pk if actor.role == Role.PROJECT_MANAGER else None})
