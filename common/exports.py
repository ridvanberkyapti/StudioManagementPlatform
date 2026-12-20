"""Export only datasets selected through an authenticated report service."""
import csv
import json
import os
import re
from datetime import date
from io import BytesIO
from pathlib import Path
from uuid import UUID
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.utils import timezone
from django.views.decorators.http import require_GET
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from assets.reports import license_risks
from contracts.reports import receivables
from core.access import require_membership
from costing.reports import project_costs, weekly_capacity
from crm.reports import pipeline
from qa.reports import playtest_analysis
from releases.reports import readiness


def report_rows(user, org, report, params):
    if report in ("capacity","costs","receivables","qa","readiness","licenses"):
        require_membership(user, org, roles=("admin","finance","project_manager"))
    if report in ("costs","receivables","qa","readiness"):
        project = UUID(params["project"])
        if report == "receivables":
            return receivables(user,org,project,params.get("currency"),params.get("sort"))
        if report == "qa":
            section = params["section"]
            if section not in ("sessions","bugs","questions"):
                raise ValueError
            return playtest_analysis(user,org,project)[section]
        return {"costs":project_costs,"receivables":receivables,"readiness":readiness}[report](user,org,project)
    if report == "capacity":
        return weekly_capacity(user,org,date.fromisoformat(params["week"]))
    if report == "licenses":
        rows = license_risks(user,org)
        status = params.get("status")
        if status and status not in ("allowed","restricted","unknown"):
            raise ValueError
        return [r for r in rows if not status or r["reuse_status"]==status]
    if report == "pipeline":
        rows = pipeline(user,org)
        stage = params.get("stage")
        if stage and stage not in ("identified","contacted","materials_sent","meeting","proposal","won","lost","paused"):
            raise ValueError
        return [r for r in rows if not stage or r["stage"]==stage]
    raise Http404


def display(value):
    if isinstance(value,(list,dict)):
        return json.dumps(value,ensure_ascii=False,cls=DjangoJSONEncoder)
    return "" if value is None else str(value)


def xml_tag(name):
    cleaned = re.sub(r"[^A-Za-z0-9_.-]", "_", str(name)) or "field"
    if cleaned[0].isdigit() or cleaned[0] in ".-":
        return "_" + cleaned
    return cleaned


def xml_export(report, org, rows):
    root = ET.Element("report", {
        "name": str(report),
        "organization": str(org),
        "exportedAt": timezone.now().isoformat(),
    })
    for index, row in enumerate(rows, start=1):
        row_el = ET.SubElement(root, "row", {"index": str(index)})
        for key, value in row.items():
            col_el = ET.SubElement(row_el, xml_tag(key))
            if value is None:
                col_el.set("nil", "true")
            else:
                col_el.text = display(value)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def safe_spreadsheet_text(value, text):
    if isinstance(value, str) and (
        text.startswith(("=", "+", "-", "@", "\t", "\r"))
        or text.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + text
    return text


@login_required(login_url="home")
@require_GET
def export_report(request, org, report, fmt):
    selected = request.session.get("studio_org")
    if selected and selected != str(org):
        raise PermissionDenied("Rapora erişmek için ilgili stüdyoyu seçin.")
    if fmt not in ("csv","pdf","xlsx","json","xml"):
        raise Http404
    try:
        rows = report_rows(request.user,org,report,request.GET)
    except (KeyError,ValueError):
        return HttpResponseBadRequest("Rapor parametrelerini kontrol edin.")
    if fmt == "json":
        response = HttpResponse(json.dumps(rows, ensure_ascii=False, cls=DjangoJSONEncoder), content_type="application/json")
    elif fmt == "xml":
        response = HttpResponse(xml_export(report, org, rows), content_type="application/xml; charset=utf-8")
    elif fmt == "xlsx":
        from integrations.exchange import xlsx_export
        response = HttpResponse(xlsx_export(rows, display),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    elif fmt == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response.write("\ufeff")
        writer = csv.writer(response)
        if rows:
            writer.writerow(rows[0].keys())
        for row in rows:
            values = [safe_spreadsheet_text(value, display(value)) for value in row.values()]
            writer.writerow(values)
    else:
        buffer = BytesIO()
        styles = getSampleStyleSheet()
        paths = [Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"/"arial.ttf",
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
        font = next((p for p in paths if p.exists()),None)
        if font:
            pdfmetrics.registerFont(TTFont("StudioReport",str(font)))
            styles["BodyText"].fontName = "StudioReport"
        story = [Paragraph("StudioManagementPlatform / "+report,styles["Heading2"])]
        for row in rows:
            for key,value in row.items():
                story.append(Paragraph(escape(key)+" · "+escape(display(value)),styles["BodyText"]))
            story.append(Spacer(1,10))
        if not rows:
            story.append(Paragraph("Bu kapsamda kayıt yok.",styles["BodyText"]))
        SimpleDocTemplate(buffer).build(story)
        response = HttpResponse(buffer.getvalue(),content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{report}.{fmt}"'
    response["Cache-Control"] = "private, no-store"
    return response
