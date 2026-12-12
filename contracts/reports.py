from pathlib import Path
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.core.paginator import Paginator
from core.access import financial_projects, require_membership

SQL = (Path(__file__).with_name("sql") / "receivables.sql").read_text(encoding="utf-8")


def _report(user, organization_id, project_id, currency, sort, page_settings=None):
    project = financial_projects(user, organization_id).filter(pk=project_id).values("client_party_id").first()
    if project is None:
        raise PermissionDenied
    role = require_membership(user, organization_id).role
    credit = role in ("admin","finance")
    params = {"project": project_id, "org": organization_id, "customer": project["client_party_id"] if credit else None}
    query = "SELECT * FROM (" + SQL.strip().rstrip(";") + ") report"
    if currency:
        if len(currency)!=3 or not currency.isascii() or not currency.isalpha() or not currency.isupper():
            raise ValueError("Para birimi geçersiz.")
        params["currency"] = currency
        query += " WHERE currency=%(currency)s"
    if sort not in ("currency","-open","",None):
        raise ValueError("Sıralama geçersiz.")
    page = None
    with connection.cursor() as cursor:
        if page_settings:
            number,size = page_settings
            cursor.execute("SELECT count(*) FROM ("+query+") counted",params)
            page = Paginator(range(cursor.fetchone()[0]),size).get_page(number)
        query += " ORDER BY open_receivable DESC NULLS LAST, currency" if sort=="-open" else " ORDER BY currency"
        if page:
            query += " LIMIT %(size)s OFFSET %(offset)s"
            params.update(size=size,offset=(page.number-1)*size)
        cursor.execute(query,params)
        columns = [column.name for column in cursor.description]
        rows = [dict(zip(columns,row)) for row in cursor.fetchall()]
    if not credit:
        for row in rows:
            del row["customer_unallocated"]
    return page,rows


def receivables(user, organization_id, project_id, currency=None, sort=None):
    return _report(user,organization_id,project_id,currency,sort)[1]


def receivables_page(user, org, project, currency, page, size, sort):
    return _report(user,org,project,currency,sort,(page,size))
