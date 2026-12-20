import csv
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from defusedxml.ElementTree import fromstring
from django.core.exceptions import ValidationError
from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell

from assets.models import Asset
from core.choices import PartyKind, ProjectKind
from core.models import Contact, Membership, Party, Project

MAX_BYTES = 512 * 1024
MAX_ROWS = 200
FIELDS = {"name", "kind"}
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
ASSET_CATEGORIES = {"model", "animation", "audio", "image", "code", "other"}
ASSET_VISIBILITIES = {"internal", "client"}

ENTITY_SPECS = {
    "parties": {
        "label": "Firmalar",
        "item_tag": "party",
        "required": ("name", "kind"),
        "optional": ("website", "tax_ref"),
        "roles": ("admin", "sales"),
        "redirect": "parties",
        "sample": [
            {"name": "Örnek Yayıncı", "kind": "publisher", "website": "https://example.invalid", "tax_ref": "TR-12345"},
        ],
    },
    "projects": {
        "label": "Projeler",
        "item_tag": "project",
        "required": ("code", "name", "kind", "manager_email"),
        "optional": ("client_party_name", "start_date", "target_date", "budget_base"),
        "roles": ("admin",),
        "redirect": "projects",
        "sample": [
            {
                "code": "PRJ-ORNEK",
                "name": "Örnek Oyun",
                "kind": "owned_steam",
                "manager_email": "yonetici@example.invalid",
                "client_party_name": "",
                "start_date": "2027-01-10",
                "target_date": "2027-06-30",
                "budget_base": "250000.00",
            },
        ],
    },
    "contacts": {
        "label": "Kişiler",
        "item_tag": "contact",
        "required": ("party_name", "name"),
        "optional": ("email", "phone"),
        "roles": ("admin", "sales"),
        "redirect": "parties",
        "sample": [
            {"party_name": "Örnek Yayıncı", "name": "Ada Yılmaz", "email": "ada@example.invalid", "phone": "+905550000000"},
        ],
    },
    "assets": {
        "label": "Varlıklar",
        "item_tag": "asset",
        "required": ("name", "category"),
        "optional": ("description", "visibility"),
        "roles": ("admin",),
        "redirect": "asset_catalog",
        "sample": [
            {"name": "Çevre Kaya Paketi", "category": "model", "description": "Düşük poligonlu paket", "visibility": "internal"},
        ],
    },
}


def safe_text(text):
    if isinstance(text, str) and (
        text.startswith(FORMULA_PREFIXES)
        or text.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + text
    return text


def is_unsafe_formula(text):
    return isinstance(text, str) and (
        text.startswith(FORMULA_PREFIXES)
        or text.lstrip().startswith(("=", "+", "-", "@"))
    )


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
            elif isinstance(value, (bool, float)) or (
                isinstance(value, (int, Decimal))
                and len(Decimal(value).as_tuple().digits) <= 15
            ):
                cells.append(value)
            else:
                # Excel stores 15 significant digits. Preserve longer values and identifiers as text.
                cell = WriteOnlyCell(sheet, value=safe_text(display(value)))
                cell.data_type = "s"
                cells.append(cell)
        sheet.append(cells)
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def excel_rows(data, required_fields=FIELDS, allowed_fields=None):
    allowed = set(allowed_fields or required_fields)
    max_col_letter = chr(ord("A") + max(len(allowed), 1) - 1)
    cell_pattern = rf"[A-{max_col_letter}][1-9][0-9]{{0,2}}"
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
                        if (
                            not re.fullmatch(cell_pattern, cell.get("r", ""))
                            or cell.find("{*}f") is not None
                        ):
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
        if (
            not header
            or any(not isinstance(h, str) for h in header)
            or len(set(header)) != len(header)
            or not set(required_fields).issubset(header)
            or not set(header).issubset(allowed)
        ):
            raise ValueError
        return [dict(zip(header, values, strict=True)) for values in records]
    finally:
        book.close()


def csv_rows(data, required_fields=FIELDS, allowed_fields=None):
    allowed = set(allowed_fields or required_fields)
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(StringIO(text, newline=""), restkey="__extra__", restval=None)
    header = reader.fieldnames
    if (
        not header
        or len(set(header)) != len(header)
        or not set(required_fields).issubset(header)
        or not set(header).issubset(allowed)
    ):
        raise ValueError
    rows = []
    for row in reader:
        if "__extra__" in row:
            raise ValueError
        rows.append(row)
    return rows


def xml_rows(data, entity="parties", required_fields=FIELDS, allowed_fields=None):
    allowed = set(allowed_fields or required_fields)
    root = fromstring(data)
    item_tag = ENTITY_SPECS.get(entity, {}).get("item_tag", "party")
    valid_tags = {item_tag, "row", "item"}
    rows = []
    for idx, node in enumerate(list(root), start=1):
        if node.tag not in valid_tags:
            raise ValueError(f"/{root.tag}/{node.tag}[{idx}] geçersiz kayıt etiketi.")
        record = {}
        for child in list(node):
            if list(child):
                raise ValueError(f"/{root.tag}/{node.tag}[{idx}]/{child.tag} iç içe alan desteklenmez.")
            if child.tag in record or child.tag not in allowed:
                raise ValueError(f"/{root.tag}/{node.tag}[{idx}]/{child.tag} geçersiz veya yinelenen alan.")
            record[child.tag] = child.text or ""
        if not set(required_fields).issubset(record):
            raise ValueError(f"/{root.tag}/{node.tag}[{idx}] zorunlu alanlar eksik.")
        rows.append(record)
    return rows


def unique_fields(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError
    return record


def read_upload_with_hash(upload, *, entity="parties", required_fields=FIELDS, allowed_fields=None):
    if not upload or not 0 < upload.size <= MAX_BYTES:
        raise ValidationError("En fazla 512 KiB boyutunda bir dosya seçin.")
    ext = Path(upload.name).suffix.lower()
    allowed = set(allowed_fields or required_fields)
    try:
        data = upload.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValidationError("En fazla 512 KiB boyutunda bir dosya seçin.")
        batch_hash = sha256(data).hexdigest()
        if ext == ".json":
            rows = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_fields)
        elif ext == ".xlsx":
            rows = excel_rows(data, required_fields=required_fields, allowed_fields=allowed)
        elif ext == ".csv":
            rows = csv_rows(data, required_fields=required_fields, allowed_fields=allowed)
        elif ext == ".xml":
            rows = xml_rows(data, entity=entity, required_fields=required_fields, allowed_fields=allowed)
        else:
            raise ValueError
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(
            "Dosya okunamadı. JSON, CSV, XML (XXE/DTD kapalı) veya tek sayfalı, formülsüz XLSX kullanın."
        ) from exc
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValidationError("Dosyada 1 ile 200 arasında kayıt olmalıdır.")
    return rows, batch_hash, ext.lstrip(".")


def read_upload(upload):
    rows, _, _ = read_upload_with_hash(upload, entity="parties", required_fields=FIELDS, allowed_fields=FIELDS)
    return rows


def review(rows, org):
    """Legacy strict validator for /firmalar/aktar/ (name and kind only)."""
    result, seen = [], set()
    for number, row in enumerate(rows, start=1):
        name = kind = error = ""
        if not isinstance(row, dict) or row.keys() != FIELDS:
            error = "Yalnız name ve kind alanları gereklidir."
        else:
            name = row["name"].strip() if isinstance(row["name"], str) else ""
            kind = row["kind"] if isinstance(row["kind"], str) else ""
            if not name or len(name) > 255 or not name.isprintable() or is_unsafe_formula(name):
                error = "Geçerli bir firma adı girin."
            elif kind not in PartyKind.values:
                error = "Firma türü geçersiz."
            elif name.casefold() in seen or Party.objects.filter(organization_id=org, name__iexact=name).exists():
                error = "Firma bu dosyada veya stüdyoda zaten var."
            seen.add(name.casefold())
        result.append({"number": number, "name": name[:255], "kind": kind[:16], "error": error})
    return result


def _clean_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    raise ValueError("Metin değeri bekleniyor.")


def review_entity(entity, rows, org):
    spec = ENTITY_SPECS[entity]
    required = set(spec["required"])
    allowed = required | set(spec["optional"])
    result, seen = [], set()

    for number, row in enumerate(rows, start=1):
        error = ""
        clean = {}
        if not isinstance(row, dict) or not required.issubset(row.keys()) or not set(row.keys()).issubset(allowed):
            error = f"İzin verilen alanlar: {', '.join(spec['required'] + spec['optional'])}."
        else:
            try:
                for key in spec["required"] + spec["optional"]:
                    val = row.get(key)
                    if key == "budget_base" and isinstance(val, (int, Decimal)) and not isinstance(val, bool):
                        clean[key] = str(Decimal(val))
                    else:
                        clean[key] = _clean_text(val)
            except (ValueError, InvalidOperation):
                error = "Alan değeri geçersiz biçimde."

        if not error:
            for key, val in clean.items():
                if not val:
                    continue
                if key == "phone" and re.fullmatch(r"\+[0-9][0-9 \-()]*", val):
                    continue
                if not val.isprintable() or is_unsafe_formula(val):
                    error = f"{key} alanında geçersiz veya formül benzeri değer var."
                    break

        if not error and entity == "parties":
            name, kind = clean["name"], clean["kind"]
            if not name or len(name) > 255:
                error = "Geçerli bir firma adı girin."
            elif kind not in PartyKind.values:
                error = "Firma türü geçersiz."
            elif clean["website"] and not re.match(r"^https?://", clean["website"]):
                error = "Web sitesi http:// veya https:// ile başlamalıdır."
            elif name.casefold() in seen or Party.objects.filter(organization_id=org, name__iexact=name).exists():
                error = "Firma bu dosyada veya stüdyoda zaten var."
            seen.add(name.casefold())

        elif not error and entity == "projects":
            code, name, kind, mgr_email = clean["code"], clean["name"], clean["kind"], clean["manager_email"]
            if not code or len(code) > 64 or not name or len(name) > 255:
                error = "Geçerli proje kodu ve adı girin."
            elif kind not in ProjectKind.values:
                error = "Proje türü geçersiz."
            elif code.casefold() in seen or Project.objects.filter(organization_id=org, code__iexact=code).exists():
                error = "Proje kodu bu dosyada veya stüdyoda zaten var."
            else:
                manager = Membership.objects.filter(
                    organization_id=org,
                    user__email__iexact=mgr_email,
                    role__in=("admin", "project_manager"),
                    active=True,
                    user__is_active=True,
                ).first()
                if manager is None:
                    error = "Etkin yönetici e-postası bu stüdyoda bulunamadı."
                else:
                    clean["_manager_id"] = str(manager.pk)
            if not error and (kind == "client_codev" or clean["client_party_name"]):
                party = Party.objects.filter(
                    organization_id=org, name__iexact=clean["client_party_name"], kind="client", active=True
                ).first()
                if party is None:
                    error = "Müşteri firması (kind=client) stüdyoda bulunamadı."
                else:
                    clean["_client_party_id"] = str(party.pk)
            if not error:
                for df in ("start_date", "target_date"):
                    if clean[df]:
                        try:
                            date.fromisoformat(clean[df])
                        except ValueError:
                            error = f"{df} YYYY-AA-GG biçiminde olmalıdır."
                            break
            if not error and clean["start_date"] and clean["target_date"] and clean["target_date"] < clean["start_date"]:
                error = "Hedef tarih başlangıç tarihinden önce olamaz."
            if not error and clean["budget_base"]:
                try:
                    budget = Decimal(clean["budget_base"])
                    if budget < 0 or budget.as_tuple().exponent < -2:
                        raise InvalidOperation
                except InvalidOperation:
                    error = "Bütçe sıfır veya pozitif, en fazla 2 ondalıklı olmalıdır."
            seen.add(code.casefold())

        elif not error and entity == "contacts":
            party_name, name, email = clean["party_name"], clean["name"], clean["email"]
            if not party_name or not name or len(name) > 255:
                error = "Firma adı ve kişi adı zorunludur."
            else:
                party = Party.objects.filter(organization_id=org, name__iexact=party_name, active=True).first()
                if party is None:
                    error = "İlgili firma stüdyoda bulunamadı."
                else:
                    clean["_party_id"] = str(party.pk)
                    key = (party.pk, name.casefold(), email.casefold())
                    if key in seen or Contact.objects.filter(organization_id=org, party=party, name__iexact=name).exists():
                        error = "Bu kişi bu firmada veya dosyada zaten var."
                    seen.add(key)

        elif not error and entity == "assets":
            name, category = clean["name"], clean["category"]
            visibility = clean["visibility"] or "internal"
            clean["visibility"] = visibility
            if not name or len(name) > 255:
                error = "Geçerli bir varlık adı girin."
            elif category not in ASSET_CATEGORIES:
                error = "Varlık kategorisi geçersiz."
            elif visibility not in ASSET_VISIBILITIES:
                error = "Görünürlük yalnızca internal veya client olabilir."
            elif name.casefold() in seen or Asset.objects.filter(organization_id=org, name__iexact=name, archived_at__isnull=True).exists():
                error = "Varlık bu dosyada veya stüdyoda zaten var."
            seen.add(name.casefold())

        display_label = clean.get("name") or clean.get("code") or ""
        summary_hint = clean.get("kind") or clean.get("category") or clean.get("party_name") or ""
        result.append({
            "number": number,
            "data": clean,
            "label": display_label[:255],
            "summary": summary_hint[:100],
            "error": error,
        })
    return result


def build_template(entity, fmt):
    spec = ENTITY_SPECS[entity]
    headers = list(spec["required"] + spec["optional"])
    rows = [{h: r.get(h, "") for h in headers} for r in spec["sample"]]
    if fmt == "json":
        return json.dumps(rows, ensure_ascii=False, indent=2).encode("utf-8"), "application/json; charset=utf-8"
    if fmt == "csv":
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)
        return ("\ufeff" + stream.getvalue()).encode("utf-8"), "text/csv; charset=utf-8"
    if fmt == "xlsx":
        return xlsx_export(rows, lambda v: "" if v is None else str(v)), (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    if fmt == "xml":
        root = ET.Element("import", {"entity": entity})
        for row in rows:
            item = ET.SubElement(root, spec["item_tag"])
            for k, v in row.items():
                el = ET.SubElement(item, k)
                el.text = str(v)
        return ET.tostring(root, encoding="utf-8", xml_declaration=True), "application/xml; charset=utf-8"
    raise ValueError("Desteklenmeyen şablon biçimi.")
