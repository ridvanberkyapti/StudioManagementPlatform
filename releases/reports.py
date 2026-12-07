from pathlib import Path
from django.db import connection
from releases.services import MANAGERS, ReleaseProject


def _rows(path,project,org):
    with connection.cursor() as cursor:
        cursor.execute(path.read_text(encoding="utf-8"),{"project":project,"org":org})
        columns = [c.name for c in cursor.description]
        return [dict(zip(columns,row)) for row in cursor.fetchall()]


def readiness(user,organization_id,project_id):
    ReleaseProject(user,organization_id,project_id).authorize(MANAGERS)
    return _rows(Path(__file__).parent/"sql"/"aq03.sql",project_id,organization_id)
