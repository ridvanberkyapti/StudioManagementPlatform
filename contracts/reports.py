from pathlib import Path
from django.core.exceptions import PermissionDenied
from django.db import connection
from core.access import financial_projects

SQL = (Path(__file__).with_name("sql") / "receivables.sql").read_text(encoding="utf-8")


def receivables(user, organization_id, project_id):
    if not financial_projects(user, organization_id).filter(pk=project_id).exists():
        raise PermissionDenied
    with connection.cursor() as cursor:
        cursor.execute(SQL, {"project": project_id, "org": organization_id})
        columns = [column.name for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
