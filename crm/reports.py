from pathlib import Path
from django.db import connection
from core.access import require_membership
from zoneinfo import ZoneInfo
from django.utils import timezone
from crm.services import SALES


SQL = (Path(__file__).with_name("sql") / "aq06.sql").read_text(encoding="utf-8")


def pipeline(user, organization_id, *, today=None):
    actor = require_membership(user, organization_id, roles=SALES)
    params = {"org": organization_id, "today": today or timezone.localdate(timezone=ZoneInfo(actor.organization.timezone))}
    with connection.cursor() as cursor:
        cursor.execute(SQL, params)
        columns = [col.name for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
