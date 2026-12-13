import json
import re
from io import BytesIO
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from defusedxml.ElementTree import fromstring
from django.core.exceptions import ValidationError
from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell

from core.choices import PartyKind
from core.models import Party

MAX_BYTES = 512 * 1024
MAX_ROWS = 200
FIELDS = {"name", "kind"}


def xlsx_export(rows, display):
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Rapor")
    if rows:
        sheet.append(list(rows[0]))
    for row in rows:
        cells = []
        for value in row.values():
            if value is None:
                cells.append(None)
            elif isinstance(value, (bool, float)) or (isinstance(value, (int, Decimal))
                    and len(Decimal(value).as_tuple().digits) <= 15):
                cells.append(value)
            else:
                # Excel stores 15 significant digits. Preserve longer values and identifiers as text.
                cell = WriteOnlyCell(sheet, value=display(value))
                cell.data_type = "s"
                cells.append(cell)
        sheet.append(cells)
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def excel_rows(data):
    with ZipFile(BytesIO(data)) as archive:
        parts = archive.infolist()
        if len(parts) > 100 or sum(p.file_size for p in parts) > 4 * 1024 * 1024:
            raise ValueError
        if len({p.filename for p in parts}) != len(parts):
            raise ValueError
        worksheets = []
        for part in parts:
            path = part.filename
            if not path.endswith((".xml", ".rels")):
                raise ValueError
            xml = fromstring(archive.read(part))
            if any(e.get("TargetMode") == "External" for e in xml.iter()):
                raise ValueError
            if xml.tag.endswith("}worksheet"):
                worksheets.append(path)
                for row in xml.findall(".//{*}sheetData/{*}row"):
                    if not 1 <= int(row.attrib["r"]) <= MAX_ROWS + 1:
                        raise ValueError
                    for cell in row:
                        if (not re.fullmatch(r"[AB][1-9][0-9]{0,2}", cell.get("r", ""))
                                or cell.find("{*}f") is not None):
                            raise ValueError
        if len(worksheets) != 1:
            raise ValueError
    book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    try:
        if len(book.worksheets) != 1:
            raise ValueError
        sheet = book.worksheets[0]
        sheet.reset_dimensions()
        records = iter(sheet.values)
        header = next(records, ())
        if len(header) != 2 or set(header) != FIELDS:
            raise ValueError
        return [dict(zip(header, values, strict=True)) for values in records]
    finally:
        book.close()


def unique_fields(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError
    return record


def read_upload(upload):
    if not upload or not 0 < upload.size <= MAX_BYTES:
        raise ValidationError("En fazla 512 KiB boyutunda bir dosya seçin.")
    ext = Path(upload.name).suffix.lower()
    try:
        data = upload.read(MAX_BYTES + 1)
        if ext == ".json":
            rows = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_fields)
        elif ext == ".xlsx":
            rows = excel_rows(data)
        else:
            raise ValueError
    except Exception as exc:
        raise ValidationError("Dosya okunamadı. JSON veya tek sayfalı, formülsüz XLSX kullanın.") from exc
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValidationError("Dosyada 1 ile 200 arasında kayıt olmalıdır.")
    return rows


def review(rows, org):
    result, seen = [], set()
    for number, row in enumerate(rows, start=1):
        name = kind = error = ""
        if not isinstance(row, dict) or row.keys() != FIELDS:
            error = "Yalnız name ve kind alanları gereklidir."
        else:
            name = row["name"].strip() if isinstance(row["name"], str) else ""
            kind = row["kind"] if isinstance(row["kind"], str) else ""
            if not name or len(name) > 255 or not name.isprintable() or name.startswith(("=", "+", "-", "@")):
                error = "Geçerli bir firma adı girin."
            elif kind not in PartyKind.values:
                error = "Firma türü geçersiz."
            elif name.casefold() in seen or Party.objects.filter(organization_id=org, name__iexact=name).exists():
                error = "Firma bu dosyada veya stüdyoda zaten var."
            seen.add(name.casefold())
        result.append({"number": number, "name": name[:255], "kind": kind[:16], "error": error})
    return result
