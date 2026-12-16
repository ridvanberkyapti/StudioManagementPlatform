from datetime import date
from pathlib import Path

from django.core.exceptions import PermissionDenied
from django.db import connection

from core.access import financial_projects, require_membership
from core.choices import Role

SQL = Path(__file__).with_name("sql")


def _rows(filename, parameters, *, summary=None):
    query = (SQL / filename).read_text(encoding="utf-8").strip().rstrip(";")
    if summary:
        query = f"""SELECT report.*, {summary} FROM ({query}) report
                    ORDER BY (available_hours IS NOT NULL OR planned_hours > 0) DESC,
                             excess_hours DESC NULLS LAST, planned_hours DESC, full_name, member_id
                    LIMIT 12"""
    with connection.cursor() as cursor:
        cursor.execute(query, parameters)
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


def _capacity_parameters(user, org, week_start):
    actor = require_membership(user, org, roles=[Role.ADMIN, Role.FINANCE, Role.PROJECT_MANAGER, Role.MEMBER])
    if isinstance(week_start, str):
        week_start = date.fromisoformat(week_start)
    if week_start.weekday() != 0:
        raise ValueError("Hafta pazartesi başlamalıdır.")
    return {"org": org, "week": week_start,
                              "self": actor.pk if actor.role == Role.MEMBER else None,
                              "manager": actor.pk if actor.role == Role.PROJECT_MANAGER else None}


def weekly_capacity(user, org, week_start, *, overview=False):
    # Resolve the last recorded capacity week across all visible staff before the preview limit.
    summary = """
        count(*) FILTER (WHERE excess_hours > 0) OVER () AS excess_count,
        max((SELECT max(c.week_start) FROM capacity_weeks c
             WHERE c.member_id = report.member_id AND c.organization_id = %(org)s
               AND c.week_start < %(week)s)) OVER () AS last_capacity_week
    """
    return _rows("aq02.sql", _capacity_parameters(user, org, week_start),
                 summary=summary if overview else None)


def capacity_page(user, org, week, number, size, sort):
    """Count and page the existing AQ-02 relation inside PostgreSQL."""
    from django.core.paginator import Paginator
    parameters=_capacity_parameters(user,org,week)
    query=(SQL / "aq02.sql").read_text(encoding="utf-8").strip().rstrip(";")
    order={"name":"full_name","excess":"excess_hours DESC NULLS LAST","planned":"planned_hours DESC"}[sort]
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT count(*) FROM ({query}) r",parameters)
        page=Paginator(range(cursor.fetchone()[0]),size).get_page(number)
        parameters.update(limit=size,offset=(page.number-1)*size)
        cursor.execute(f"SELECT * FROM ({query}) r ORDER BY {order}, member_id LIMIT %(limit)s OFFSET %(offset)s",parameters)
        columns=[field.name for field in cursor.description]
        return page,[dict(zip(columns,row)) for row in cursor.fetchall()]


def cost_overview(user, org):
    """Apply the existing AQ-01 to a scoped SQL subquery without loading every project ID."""
    require_membership(user, org, roles=[Role.ADMIN, Role.FINANCE, Role.PROJECT_MANAGER])
    allowed = financial_projects(user, org).order_by().values("id")
    scope, arguments = allowed.query.sql_with_params()
    report = (SQL / "aq01.sql").read_text(encoding="utf-8").strip().rstrip(";")
    report = report.replace("%(projects)s::uuid[]", "ARRAY(SELECT id FROM allowed)").replace("%(org)s", "%s")
    query = f"""WITH allowed AS ({scope})
        SELECT report.*, sum(missing_rate_entries) OVER () AS total_missing,
               sum(awaiting_approval) OVER () AS total_pending,
               sum(actual) OVER () AS total_actual
        FROM ({report}) report ORDER BY code, id LIMIT 12"""
    with connection.cursor() as cursor:
        cursor.execute(query, (*arguments, org))
        columns = [column.name for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
