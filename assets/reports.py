import json
from pathlib import Path
from django.db import connection
from core.access import require_membership
from assets.services import MANAGERS


SQL = (Path(__file__).with_name("sql") / "aq05.sql").read_text(encoding="utf-8")


def license_risks(user, organization_id):
    actor = require_membership(user, organization_id, roles=MANAGERS)
    params = {"org": organization_id, "admin": actor.role=="admin", "actor":actor.pk}
    with connection.cursor() as cursor:
        cursor.execute(SQL, params)
        columns = [col.name for col in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        for row in rows:
            row["projects"] = json.loads(row["projects"])
        return rows
