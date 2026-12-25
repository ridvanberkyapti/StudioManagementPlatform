from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re

from django import template
from django.utils import timezone
from django.utils.formats import number_format

register = template.Library()

LABELS = {
    "admin": "Yönetici", "finance": "Finans", "project_manager": "Proje yöneticisi",
    "member": "Ekip üyesi", "sales": "Satış", "client": "Müşteri", "tester": "Testçi",
    "manager": "Proje yöneticisi", "client_viewer": "Müşteri izleyicisi", "client_approver": "Müşteri onaycısı",
    "owned_mobile": "Mobil oyun", "owned_steam": "Steam oyunu", "client_codev": "Müşteri ortak geliştirme",
    "android": "Android", "ios": "iOS", "steam": "Steam", "web": "Web", "other": "Diğer",
    "todo": "Yapılacak", "blocked": "Engelli", "done": "Tamamlandı", "low": "Düşük",
    "normal": "Normal", "high": "Yüksek", "urgent": "Acil", "void": "İptal",
    "external_service": "Dış hizmet", "license": "Lisans", "equipment": "Ekipman",
    "travel": "Seyahat", "other_external": "Diğer dış gider",
    "idea": "Fikir", "planned": "Planlandı", "active": "Aktif", "paused": "Beklemede",
    "completed": "Tamamlandı", "archived": "Arşivde", "preparing": "Hazırlanıyor",
    "ready": "Hazır", "submitted": "Gönderildi", "approved": "Onaylandı", "returned": "İade edildi",
    "draft": "Taslak", "accepted": "Kabul edildi", "rejected": "Reddedildi",
    "revision_required": "Revizyon istendi", "in_progress": "Sürüyor", "cancelled": "İptal edildi",
    "identified": "Belirlendi", "contacted": "İletişime geçildi", "materials_sent": "Materyal gönderildi",
    "meeting": "Görüşme", "proposal": "Teklif", "won": "Kazanıldı", "lost": "Kaybedildi",
    "invited": "Davet edildi", "started": "Başladı", "withdrawn": "Çekildi",
    "new": "Yeni", "reviewing": "İnceleniyor", "quoted": "Teklif verildi",
    "available": "Kullanılabilir", "retired": "Emekliye ayrıldı", "released": "Yayımlandı",
    "waived": "Gerekçeli muaf", "open": "Açık", "closed": "Kapalı",
    "minor": "Düşük", "major": "Önemli", "critical": "Kritik", "blocker": "Engelleyici",
    "triaged": "İncelendi", "resolved": "Düzeltildi", "verified": "Doğrulandı",
    "reopened": "Yeniden açıldı", "duplicate": "Tekrar", "not_applicable": "Geçerli değil",
    "allowed": "İzinli", "restricted": "Kısıtlı", "unknown": "Bilinmiyor",
}

TR_MONTHS = ("Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara")

PLATFORM_MAP = {
    "steam": "Steam",
    "android": "Android",
    "ios": "iOS",
    "web": "Web",
    "other": "Diğer",
    "diğer": "Diğer",
}

POSITIVE_STATES = {
    "active", "Aktif", "completed", "done", "Tamamlandı", "approved", "Onaylandı",
    "accepted", "Kabul edildi", "accept", "Kabul", "ready", "Hazır", "released", "Yayımlandı",
    "won", "Kazanıldı", "available", "Kullanılabilir", "Etkin", "allowed", "İzinli", "Var",
    "Kapasite içinde", "Mevcut", "Bağlı", "verified", "Doğrulandı", "resolved", "Düzeltildi",
}

INFO_STATES = {
    "in_progress", "Sürüyor", "Çalışılıyor", "preparing", "Hazırlanıyor", "idea", "Fikir",
    "new", "Yeni", "posted", "recorded", "Kaydedildi", "contacted", "İletişime geçildi",
    "İletişim kuruldu", "meeting", "Görüşme", "started", "Başladı", "triaged", "İncelendi",
    "Hazır — bağlanabilir",
}

WARNING_STATES = {
    "paused", "Beklemede", "Bekliyor", "submitted", "sent", "Gönderildi", "reviewing",
    "İncelemede", "İnceleniyor", "materials_sent", "Materyal gönderildi", "proposal", "Teklif",
    "quoted", "Teklif verildi", "Teklif sunuldu", "high", "Yüksek", "major", "Önemli",
    "restricted", "Kısıtlı", "revision_required", "Revizyon istendi", "returned", "İade edildi",
    "invited", "Davet edildi", "Davet bekliyor", "Yapılandırma bekleniyor", "Tarife eksik",
    "Eski build’e ait", "Kısmi proje kapsamı", "Okunmamış", "Aksiyon bekliyor",
}

DANGER_STATES = {
    "blocked", "Engelli", "urgent", "Acil", "critical", "Kritik", "blocker", "Engelleyici",
    "rejected", "Reddedildi", "reject", "Ret", "lost", "Kaybedildi", "cancelled", "void",
    "İptal", "İptal edildi", "reopened", "Yeniden açıldı", "unknown", "Bilinmiyor", "Yok",
    "Kapasite aşıldı",
}

NEUTRAL_STATES = {
    "planned", "Planlandı", "todo", "Yapılacak", "draft", "Taslak", "identified", "Belirlendi",
    "normal", "Normal", "low", "minor", "Düşük", "closed", "Kapalı", "Duraklatıldı",
    "archived", "Arşiv", "Arşivde", "Kapatıldı", "retired", "Emekliye ayrıldı",
    "superseded", "Yerini yeni sürüm aldı", "reversed", "Geri alındı", "withdrawn", "Çekildi",
    "duplicate", "Tekrar", "not_applicable", "Geçerli değil", "waived", "Gerekçeli muaf",
    "Pasif", "Kapasite tanımsız", "Açık uçlu", "Okunmuş", "Opsiyonel",
}

PILL_COLUMNS = {
    "Durum", "Aşama", "Öncelik", "Önem", "Sürüm durumu", "Son karar",
    "Güncel lisans", "İzin kaydı", "Bağlandığında", "Güncel", "Üyelik",
    "Plan durumu", "Tarife", "Kanıt geçerliliği", "Katılım",
    "Müşteri paylaşımı", "Müşteriyle paylaşım", "Karar", "Mevcut durum",
}

CODE_COLUMNS = {
    "Kod", "Sürüm", "Aday", "Build", "Referans", "Harici referans",
    "Dosya sürümü", "Sürüm referansı", "Commit", "Bildirilen build",
    "Düzeltilen build", "Doğrulanan build", "Sürüm geçmişi", "Kayıt kimliği",
    "İstek kimliği",
}

CATEGORY_COLUMNS = {
    "Tür", "Kategori", "Gider türü", "Sınıf", "Sınıflandırma", "Kanal",
    "Organizasyon rolü", "Proje rolü", "Paylaşım sınıfı", "Görünürlük",
    "Zorunluluk",
}

MONEY_COLUMN_KEYWORDS = (
    "Bütçe", "tutar", "Tutar", "Brüt", "Tahsilat", "Açık alacak", "Tahsis",
    "Kullanılabilir", "değer", "Değer", "fiyat", "Saatlik maliyet", "Gerçekleşen",
    "Net", "Vergi", "Toplam", "bakiye", "ödeme", "Onaylı işçilik", "Onaylı dış gider",
    "Onaylı ek iş", "Kayıtlı brüt", "Kalan bütçe", "Kalan tahmini maliyet",
)

NUMERIC_COLUMNS = {
    "Süre (dk)", "Tahmin (dk)", "Build no", "Sıra", "Gönderim", "Son gönderim",
    "Kapasite (sa)", "Planlanan (sa)", "Boş (sa)", "Aşım (sa)", "Doluluk (%)",
    "Görev tahmini (dk)", "Bugün", "Gecikmiş", "Aksiyon eksik",
    "Miktar", "Efor (dk)", "Örneklem", "Ortalama puan", "Katılımcı",
    "Tamamladı", "Tamamlanmadı", "Zorunlu yanıtı eksik", "Açık", "Kritik",
    "Engelleyici", "Önemli", "Düşük", "Zorunlu", "Eksik", "Eski kanıt",
    "Önceki süre (dk)", "Yeni süre (dk)", "Atama (sa)",
}

DUE_DATE_COLUMNS = {"Takip", "Takip tarihi", "Hedef", "Hedef tarih", "Vade"}

EXPORT_LABELS = {"CSV indir", "PDF indir", "XLSX indir", "JSON indir", "XML indir"}

ACCENT_SWATCHES = {
    "piksel": "#18191D",
    "Varsayılan Monokrom": "#18191D",
    "magenta": "#E11D74",
    "Magenta": "#E11D74",
    "cyan": "#0EA5E9",
    "Cyan": "#0EA5E9",
    "orange": "#F97316",
    "Turuncu": "#F97316",
    "emerald": "#10B981",
    "Zümrüt": "#10B981",
}

REPORT_ICONS = {
    "Proje maliyeti": "wallet",
    "Kapasite planı": "team",
    "Bütçe görünümü": "chart",
    "Sözleşme ve açık alacak": "contract",
    "Build bazlı hatalar": "bug",
    "Test sonuçları": "task",
    "Satış hattı": "contact",
    "Yayına hazırlık": "rocket",
    "Varlık lisans riskleri": "shield",
}

MONEY_TEXT_RE = re.compile(r"^(-?[\d.,]+)\s+([A-Z]{3})$")
DOT_DATE_RE = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})$")


def _parse_decimal_text(raw):
    text = raw.strip()
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    return Decimal(text)


def format_tr_money(value, currency=None):
    if value is None or value == "":
        return None
    if isinstance(value, str):
        m = MONEY_TEXT_RE.match(value.strip())
        if m:
            raw_num, parsed_cur = m.groups()
            currency = currency or parsed_cur
            try:
                value = _parse_decimal_text(raw_num)
            except InvalidOperation:
                return value
        else:
            try:
                value = _parse_decimal_text(value)
            except InvalidOperation:
                return value
    formatted = number_format(value, decimal_pos=2, use_l10n=True, force_grouping=True)
    return f"{formatted} {currency}" if currency else formatted


def format_tr_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = timezone.localtime(value) if timezone.is_aware(value) else value
        return f"{dt.day} {TR_MONTHS[dt.month - 1]} {dt.year} · {dt:%H:%M}"
    if isinstance(value, date):
        return f"{value.day} {TR_MONTHS[value.month - 1]} {value.year}"
    if isinstance(value, str):
        m = DOT_DATE_RE.match(value.strip())
        if m:
            day_i, mon_i, year_i = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= mon_i <= 12:
                return f"{day_i} {TR_MONTHS[mon_i - 1]} {year_i}"
    return value


@register.filter
def state_label(value):
    return LABELS.get(value, value)


@register.filter
def activity_label(action):
    return {
        "core.project_state": "Proje durumu değiştirildi",
        "core.create_project": "Proje oluşturuldu",
        "core.edit_project": "Proje düzenlendi",
        "core.task": "Görev kaydedildi",
        "core.edit_studio": "Stüdyo güncellendi",
        "core.membership": "Üyelik güncellendi",
        "time.approve": "Çalışma kaydı onaylandı",
        "time.return": "Çalışma kaydı iade edildi",
        "expense.approve": "Dış gider onaylandı",
        "contracts.submit": "Teslimat gönderildi",
        "contracts.decide": "Müşteri kararı kaydedildi",
        "crm.party_create": "Firma oluşturuldu",
        "crm.create": "Satış fırsatı oluşturuldu",
        "crm.stage": "Fırsat aşaması güncellendi",
        "crm.activity": "Satış aktivitesi eklendi",
        "qa.invite": "Test daveti gönderildi",
        "releases.new_build": "Yeni build eklendi",
        "releases.retire": "Build emekliye ayrıldı",
        "releases.new_release": "Yayın paketi oluşturuldu",
        "releases.release_state": "Yayın durumu güncellendi",
        "assets.create": "Varlık oluşturuldu",
        "assets.media_upload": "Varlık medyası yüklendi",
        "assets.drive_sync": "Varlık Google Drive'a aktarıldı",
        "assets.bulk_drive_sync": "Varlıklar toplu olarak Drive'a aktarıldı",
        "asset.media_upload": "Varlık medyası yüklendi",
        "asset.drive_sync": "Varlık Google Drive'a aktarıldı",
        "drive.connect": "Google Drive bağlandı",
        "drive.disconnect": "Google Drive bağlantısı kaldırıldı",
        "build.feedback_create": "Build geri bildirimi eklendi",
        "build.feedback_toggle": "Build geri bildirim durumu değişti",
        "import.game_pack": "Oyun paketi içe aktarıldı",
        "project.cover_update": "Proje kapağı güncellendi",
    }.get(action, action)


@register.filter
def column_at(columns, index):
    return columns[index] if index < len(columns) else ""


@register.filter
def semantic_tone(value, hint=""):
    if value is None:
        return "neutral"
    val = str(value).strip()
    page, _, col = str(hint or "").partition("|")

    # Context-sensitive disambiguation for "Açık" / "open"
    if val in ("open", "Açık"):
        if page == "bugs":
            return "info"
        if page == "sessions" or col in ("Müşteri paylaşımı", "Müşteriyle paylaşım"):
            return "positive"
        return "info"

    # Context-sensitive disambiguation for "Yok" (only danger in license permission column)
    if val == "Yok":
        return "danger" if col == "İzin kaydı" else "neutral"

    # "Duraklatıldı" is neutral (CRM paused) while "Beklemede" is warning
    if val == "Duraklatıldı":
        return "neutral"

    if val in POSITIVE_STATES:
        return "positive"
    if val in DANGER_STATES:
        return "danger"
    if val in WARNING_STATES:
        return "warning"
    if val in INFO_STATES:
        return "info"
    if val in NEUTRAL_STATES:
        return "neutral"
    return "neutral"


@register.filter
def is_pill_column(column):
    return column in PILL_COLUMNS


@register.filter
def is_code_column(column):
    return column in CODE_COLUMNS


@register.filter
def is_category_column(column):
    return column in CATEGORY_COLUMNS


@register.filter
def is_money_column(column):
    if not column:
        return False
    return any(key in column for key in MONEY_COLUMN_KEYWORDS)


@register.filter
def is_numeric_column(column, page_name=""):
    if column == "Fırsat":
        return page_name == "crm_pipeline"
    return column in NUMERIC_COLUMNS or is_money_column(column)


@register.filter
def fmt_money(value, currency=None):
    return format_tr_money(value, currency)


@register.filter
def fmt_date(value):
    return format_tr_date(value)


@register.filter
def is_date_value(value):
    return isinstance(value, (date, datetime))


@register.filter
def is_past_due(value, column=""):
    if column not in DUE_DATE_COLUMNS or not isinstance(value, date):
        return False
    check = value.date() if isinstance(value, datetime) else value
    return check < timezone.localdate()


@register.filter
def split_platforms(value):
    if not value:
        return []
    parts = [part.strip() for part in str(value).split(",") if part.strip()]
    return [PLATFORM_MAP.get(p.lower(), p) for p in parts]


@register.filter
def is_positive_money(value):
    if value is None or value == "":
        return False
    if isinstance(value, (int, float, Decimal)):
        return value > 0
    text = str(value).strip()
    m = MONEY_TEXT_RE.match(text)
    raw = m.group(1) if m else text
    try:
        return _parse_decimal_text(raw) > 0
    except InvalidOperation:
        return False


@register.filter
def is_positive_num(value):
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


@register.filter
def clamp_pct(value):
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, min(100.0, num))


@register.filter
def pct_tone(value):
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "neutral"
    if num > 100:
        return "danger"
    if num >= 85:
        return "warning"
    return "positive"


@register.filter
def accent_swatch(value):
    return ACCENT_SWATCHES.get(str(value or "").strip(), "")


@register.filter
def report_icon(label):
    return REPORT_ICONS.get(label, "chart")


@register.simple_tag
def split_page_actions(actions, related):
    """Separate export links (CSV/PDF/XLSX/JSON/XML) and week navigation cleanly."""
    clean_actions = []
    clean_related = []
    week_links = []
    export_links = []

    for item in (actions or ()):
        if item.get("label") in EXPORT_LABELS:
            export_links.append(item)
        else:
            clean_actions.append(item)

    for item in (related or ()):
        lbl = item.get("label", "")
        if lbl in EXPORT_LABELS:
            export_links.append(item)
        elif lbl in ("Önceki hafta", "Sonraki hafta"):
            week_links.append(item)
        else:
            clean_related.append(item)

    return {
        "actions": clean_actions,
        "related": clean_related,
        "week_links": week_links,
        "exports": export_links,
    }


@register.filter
def filter_groups(form):
    """Split a ListFilter form into primary row fields and collapsible extra drawer fields."""
    if not form:
        return None
    fields = list(form)
    has_any_active = any(
        bool(f.value()) for f in fields if f.name not in ("page_size",)
    ) or any(bool(f.errors) for f in fields)

    if len(fields) <= 3:
        return {
            "primary": fields,
            "extra": [],
            "extra_active": 0,
            "open_extra": False,
            "has_active": has_any_active,
        }

    preferred = ("q", "search", "project", "state", "status", "stage", "queue", "category", "action")
    by_name = {f.name: f for f in fields}
    primary = []
    for name in preferred:
        if name in by_name and len(primary) < 3:
            primary.append(by_name[name])
    if len(primary) < 2:
        for f in fields:
            if f not in primary and f.name not in ("sort", "page_size") and len(primary) < 2:
                primary.append(f)

    primary_names = {f.name for f in primary}
    extra = [f for f in fields if f.name not in primary_names]
    extra_active = sum(
        1 for f in extra if (f.value() not in (None, "", [])) or bool(f.errors)
    )
    has_extra_errors = any(bool(f.errors) for f in extra)
    return {
        "primary": primary,
        "extra": extra,
        "extra_active": extra_active,
        "open_extra": has_extra_errors,
        "has_active": has_any_active,
    }


CLOSED_ROW_STATES = {
    "Tamamlandı", "Kabul edildi", "İptal", "İptal edildi", "Kapatıldı", "Kapalı",
    "Kazanıldı", "Kaybedildi", "Arşiv", "Arşivde", "Reddedildi", "Yayımlandı",
}


@register.filter
def is_row_closed(row):
    return any(isinstance(cell, str) and cell in CLOSED_ROW_STATES for cell in (row or ()))


@register.filter
def initial_letter(name):
    text = str(name or "").strip()
    return text[:1].upper() if text else "?"
