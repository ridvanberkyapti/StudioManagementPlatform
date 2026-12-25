"""Curated Mobile & Steam Game UI Wireframe templates with Figma-ready SVG export, editor blueprints & deadline task export."""
from datetime import date
from html import escape
import re
from uuid import UUID, uuid4

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.safestring import mark_safe

from core.choices import Priority, TaskStatus
from core.services import ProjectWorkflow
from core.work_queries import projects
from core.workspace import screen

READERS = ("admin", "project_manager", "member")
EXPORTERS = ("admin", "project_manager")

PLATFORMS = (
    ("mobile", "Mobil (1080×1920 · 9:16)"),
    ("steam", "Steam / PC (1920×1080 · 16:9)"),
)

ARTBOARDS = {
    "mobile": {"width": 1080, "height": 1920, "label": "Mobil 9:16"},
    "steam": {"width": 1920, "height": 1080, "label": "Steam / PC 16:9"},
}

GENRES = [
    {
        "slug": "coop_horror",
        "name": "Co-op Korku & Hayatta Kalma",
        "reference": "CURSELINK · Phasmophobia / Lethal Company tarzı",
        "summary": "Düşük ışıkta yüksek okunabilirlik, minimal diegetic HUD ve hızlı co-op lobi akışı.",
        "screens": [
            {
                "id": "lobby",
                "title": "Co-op Lobi & Hazır Ekranı",
                "layout": "lobby",
                "checklist": [
                    "Oda kodu kopyalama ve gizlilik (Açık/Arkadaşlar) anahtarı",
                    "4 oyuncu slotu, sesli sohbet seviyesi ve 'Hazır' durumu",
                    "Harita / zorluk seçimi ve tek tık başlatma düğmesi",
                ],
            },
            {
                "id": "hud",
                "title": "Minimal Korku Oynanış HUD",
                "layout": "hud",
                "checklist": [
                    "Köşeye yaslı fener pili ve dayanıklılık (stamina) göstergesi",
                    "Üstte soluk hedef ipucu ve tehlike anında ince kenar vinyeti",
                    "Alt çubukta 4 hızlı eşya slotu ve ses seviyesi ikonu",
                ],
            },
            {
                "id": "inventory",
                "title": "Envanter & İpucu Not Defteri",
                "layout": "inventory",
                "checklist": [
                    "Karanlık ortamda gözü yormayan yarı saydam cam yüzey",
                    "Eşya inceleme önizlemesi ve hızlı kullan/bırak kısayolları",
                    "Toplanan belgeler ve harita sekmeleri",
                ],
            },
            {
                "id": "pause",
                "title": "Duraklatma, Grafik & Mikrofon Ayarları",
                "layout": "pause",
                "checklist": [
                    "1280×720 ile 4K arası taşmayan duyarlı ayar ızgarası",
                    "Mikrofon giriş testi, bas-konuş tuşu ve gamma kalibrasyonu",
                    "Maçtan güvenli ayrılma onay penceresi",
                ],
            },
        ],
    },
    {
        "slug": "arcade_casual",
        "name": "Arcade & Hyper-Casual",
        "reference": "Nut Revolt · Pick the Cup tarzı",
        "summary": "Tek başparmak erişim bölgesi, sıfır sürtünmeli tur döngüsü ve net ödül geri bildirimi.",
        "screens": [
            {
                "id": "home",
                "title": "Ana Menü & Tek Dokunuş Başlat",
                "layout": "home",
                "checklist": [
                    "Üstte altın/elmas bakiyesi, ayarlar ve günlük ödül ikonu",
                    "Merkezde canlı karakter vitrini ve yüksek skor rozeti",
                    "Alt üçte birlik başparmak alanında geniş 'OYNA' çağrısı",
                ],
            },
            {
                "id": "hud",
                "title": "Canlı Skor & Kombo HUD",
                "layout": "hud",
                "checklist": [
                    "Çentik/kamera güvenli bölgesine (Safe Area) uyumlu üst bar",
                    "Yüksek kontrastlı skor, kombo çarpanı ve duraklat düğmesi",
                    "Oynanış alanını kapatmayan geçici güçlendirme zamanlayıcısı",
                ],
            },
            {
                "id": "shop",
                "title": "Karakter & Kostüm Vitrini",
                "layout": "shop",
                "checklist": [
                    "Üstte seçili karakterin 3D/2D önizleme sahnesi",
                    "2×3 veya 3×3 nadirlik kenarlıklı kart ızgarası",
                    "Kilitli/Açık/Seçili durum rozetleri ve satın alma onayı",
                ],
            },
            {
                "id": "result",
                "title": "Tur Sonu, Rekor & İkinci Şans",
                "layout": "result",
                "checklist": [
                    "Yeni rekor vurgusu, toplanan ödül sayacı",
                    "Zamanlayıcılı 'Devam Et' (ikinci şans) teklifi",
                    "Tek dokunuşla 'Tekrar Oyna' ve ana menü geçişi",
                ],
            },
        ],
    },
    {
        "slug": "match3_puzzle",
        "name": "Match-3 & Bulmaca",
        "reference": "Cursed Match · Royal Match tarzı",
        "summary": "Net hedef okunabilirliği, hamle baskısı vurgusu ve LiveOps etkinlik şeritleri.",
        "screens": [
            {
                "id": "map",
                "title": "Bölüm Haritası & Enerji Çubuğu",
                "layout": "map",
                "checklist": [
                    "Kalp/can yenilenme sayacı ve altın bakiyesi üst çubuğu",
                    "Dikey kaydırılabilir düğüm haritası ve 3 yıldız rozetleri",
                    "Sağ/sol kenarda sınırlı süreli etkinlik kısayolları",
                ],
            },
            {
                "id": "board",
                "title": "Tahta HUD (Hedefler & Güçlendiriciler)",
                "layout": "board",
                "checklist": [
                    "Kalan hamle sayacı (<5 hamlede dikkat vurgusu)",
                    "Toplanacak taş ikonları ve kalan adet sayaçları",
                    "Alt şeritte 4 güçlendirici slotu ve adet rozetleri",
                ],
            },
            {
                "id": "pass",
                "title": "Sezon Bileti & Günlük Görevler",
                "layout": "pass",
                "checklist": [
                    "Ücretsiz ve Premium ödül şeridi yan yana hizalama",
                    "Kalan sezon süresi ve ilerleme kilometre taşları",
                    "Tek tıkla tüm hazır ödülleri topla düğmesi",
                ],
            },
            {
                "id": "result",
                "title": "Bölüm Zaferi & Yıldız Özeti",
                "layout": "result",
                "checklist": [
                    "3 yıldız dolum alanı, artan hamle bonusu dökümü",
                    "Kazanılan altın/sandık ilerleme çubuğu",
                    "Doğrudan 'Sonraki Bölüm' ana aksiyonu",
                ],
            },
        ],
    },
    {
        "slug": "sports_pvp",
        "name": "Spor & Kariyer PvP",
        "reference": "FULLCOURT · GOOL tarzı",
        "summary": "Canlı skor tabelası hiyerarşisi, eşleştirme gerilimi ve kariyer/kontrat yönetimi.",
        "screens": [
            {
                "id": "matchmaking",
                "title": "PvP Eşleştirme & Takım Karşılaştırma",
                "layout": "matchmaking",
                "checklist": [
                    "İki takım/oyuncu kartı: lig arması, OVR puanı ve kazanma serisi",
                    "Bahis/ödül havuzu ve saha/stadyum etiketi",
                    "Eşleşme iptal veya hazır onay düğmesi",
                ],
            },
            {
                "id": "match_hud",
                "title": "Maç İçi Skor Tabelası & Kontroller",
                "layout": "hud",
                "checklist": [
                    "Yayın grafiği tarzında kompakt üst skor + periyot/süre bandı",
                    "Şut/pas/sprint aksiyon düğmeleri ve zamanlama çubuğu",
                    "Oyuncu yorgunluk ve faul göstergesi",
                ],
            },
            {
                "id": "career",
                "title": "Kariyer Merkezi & Kontrat Masası",
                "layout": "character",
                "checklist": [
                    "Sporcu kartı, kondisyon ve yaklaşan fikstür özeti",
                    "Kulüp kontratı / sponsor teklif karşılaştırma kutuları",
                    "Antrenman ve yetenek geliştirme kısayolları",
                ],
            },
            {
                "id": "leaderboard",
                "title": "Lig Sıralaması & Sezon Ödülleri",
                "layout": "leaderboard",
                "checklist": [
                    "Yükselme (yeşil) ve düşme (kırmızı) bölge ayırıcıları",
                    "Alt kenara sabitlenmiş 'Kendi Sıran' şeridi",
                    "Sezon bitiş geri sayımı ve ilk 3 ödül önizlemesi",
                ],
            },
        ],
    },
    {
        "slug": "idle_tycoon",
        "name": "Idle / Tycoon & Yönetim",
        "reference": "Mobil gelir döngüsü & yükseltme odaklı",
        "summary": "Saniye başı gelir okunabilirliği, x1/x10/Max toplu alım ve çevrimdışı dönüş ekranı.",
        "screens": [
            {
                "id": "main_tycoon",
                "title": "Üretim Sahnesi & Gelir/sn Üst Çubuğu",
                "layout": "home",
                "checklist": [
                    "Kısaltılmış sayı formatı (1.25K, 4.8M) ve gelir/sn alt etiketi",
                    "Üst görev şeridi (sonraki hedef + tek tık ödül al)",
                    "Sağ kenarda geçici 2× hızlandırma ve mağaza erişimi",
                ],
            },
            {
                "id": "upgrade",
                "title": "Alt Çekmece Yükseltme Listesi",
                "layout": "upgrade",
                "checklist": [
                    "Üstte x1 / x10 / x100 / MAX satın alma çarpanı",
                    "İkon, seviye çubuğu, üretim artışı ve tek tık satın al düğmesi",
                    "Yetersiz bakiye durumunda açık pasif buton durumu",
                ],
            },
            {
                "id": "offline",
                "title": "Çevrimdışı Kazanç Karşılama Modalı",
                "layout": "result",
                "checklist": [
                    "Uzak kalınan süre ve biriken toplam gelir vurgusu",
                    "Standart 'Topla' ve '2× Katla' ikincil aksiyonu",
                    "Kapasite dolum sınırı ipucu (ör. maks. 8 saat)",
                ],
            },
            {
                "id": "prestige",
                "title": "Prestij & Kalıcı Çarpan Önizlemesi",
                "layout": "pass",
                "checklist": [
                    "Mevcut çarpan vs. sıfırlama sonrası kazanılacak çarpan",
                    "Sıfırlanacak ve korunacak öğelerin açık listesi",
                    "Yanlışlıkla tıklamayı önleyen onay adımı",
                ],
            },
        ],
    },
    {
        "slug": "rpg_roguelike",
        "name": "RPG & Roguelike",
        "reference": "Uppercart · Crystal Front · Hades / Balatro tarzı",
        "summary": "Hızlı okunabilir savaş HUD'u, 3'lü kart/yükseltme seçimi ve ekipman karşılaştırma.",
        "screens": [
            {
                "id": "combat",
                "title": "Savaş HUD (Can, Yetenekler, Mini Harita)",
                "layout": "hud",
                "checklist": [
                    "HP/kalkan ve kaynak barı + durum efektleri (buff/debuff)",
                    "4–6 yetenek slotu, tuş kısayolu ve soğuma (cooldown) sayacı",
                    "Sağ üstte oda bağlantılı kompakt mini harita",
                ],
            },
            {
                "id": "cards",
                "title": "3'lü Yükseltme / Kart Seçim Ekranı",
                "layout": "cards",
                "checklist": [
                    "Nadirlik rengi, ikon, kısa etki özeti ve sinerji etiketi",
                    "Klavye (1/2/3) veya dokunma ile anında seçim",
                    "Yeniden zar at (Reroll) sayacı ve maliyet gösterimi",
                ],
            },
            {
                "id": "character",
                "title": "Karakter, Ekipman & İstatistik Sayfası",
                "layout": "character",
                "checklist": [
                    "Merkezde karakter vitrini çevresinde 6 ekipman slotu",
                    "Yeni eşya karşılaştırmasında yeşil (+) / kırmızı (-) farklar",
                    "Yetenek ağacı veya set bonusu sekme geçişi",
                ],
            },
            {
                "id": "summary",
                "title": "Koşu Özeti & Meta İlerleme",
                "layout": "result",
                "checklist": [
                    "Ulaşılan kat, süre, verilen hasar ve kurulan sinerji özeti",
                    "Kalıcı para kazanımı ve açılan yeni öğeler",
                    "Hızlı 'Yeni Koşu' ve 'Kampa Dön' düğmeleri",
                ],
            },
        ],
    },
]

GENRE_MAP = {g["slug"]: g for g in GENRES}

# Figma-native resolved hex palettes (zero CSS vars so Ctrl+V / drag-drop into Figma preserves exact colors!)
SVG_PALETTES = {
    "light": {
        "bg": "#F3F2EE",
        "frame": "#EBE9E3",
        "safe": "#D2CEC4",
        "neutral": ("#FFFFFF", "#C9C5BB", "#18191D"),
        "panel": ("#F8F7F4", "#D5D1C7", "#3F424A"),
        "accent": ("#18191D", "#18191D", "#FFFFFF"),
        "emerald": ("#ECFDF5", "#10B981", "#065F46"),
        "sky": ("#F0F9FF", "#0EA5E9", "#075985"),
        "amber": ("#FFFBEB", "#F59E0B", "#92400E"),
        "danger": ("#FEF2F2", "#EF4444", "#991B1B"),
    },
    "dark": {
        "bg": "#0E0F12",
        "frame": "#131519",
        "safe": "#2C303A",
        "neutral": ("#1C1F26", "#353945", "#F4F4F5"),
        "panel": ("#17191E", "#2C303A", "#C4C7D0"),
        "accent": ("#F4F4F5", "#F4F4F5", "#111215"),
        "emerald": ("#064E3B", "#10B981", "#A7F3D0"),
        "sky": ("#0C4A6E", "#38BDF8", "#BAE6FD"),
        "amber": ("#78350F", "#F59E0B", "#FDE68A"),
        "danger": ("#7F1D1D", "#F87171", "#FECACA"),
    },
}


def _layer(
    idx: int,
    name: str,
    label: str,
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    rx: int = 20,
    tone: str = "neutral",
    kind: str = "panel",
    label_align: str = "center",
) -> dict:
    return {
        "id": f"L{idx}",
        "name": name,
        "kind": kind,
        "label": label,
        "label_align": label_align,
        "x": int(x),
        "y": int(y),
        "w": int(w),
        "h": int(h),
        "rx": int(rx),
        "tone": tone,
    }


def build_screen_blueprint(genre_slug: str, screen_def: dict, platform: str) -> dict:
    """Build an editable, 8px-snapped Figma-ready layer blueprint on 1080x1920 (mobile) or 1920x1080 (steam)."""
    ab = ARTBOARDS[platform]
    W, H = ab["width"], ab["height"]
    is_mobile = platform == "mobile"
    layout = screen_def["layout"]
    layers: list[dict] = []

    def add(name, label, x, y, w, h, *, rx=20, tone="neutral", kind="panel", label_align="center"):
        layers.append(
            _layer(
                len(layers) + 1,
                name,
                label,
                x,
                y,
                w,
                h,
                rx=rx,
                tone=tone,
                kind=kind,
                label_align=label_align,
            )
        )

    if is_mobile:
        mx, top, iw = 64, 120, W - 128  # 952px inner width
        if layout == "lobby":
            add("Header_Bar", "CO-OP LOBİ", mx, top, 592, 112, tone="neutral", kind="bar")
            add("Room_Code", "ODA: MM-482", mx + 616, top, 336, 112, tone="sky", kind="badge")
            for i in range(4):
                ready = i < 2
                add(f"Player_Slot_{i + 1}", f"OYUNCU {i + 1} · {'HAZIR' if ready else 'BEKLENİYOR'}",
                    mx, top + 152 + i * 216, iw, 184, tone="emerald" if ready else "neutral", kind="card")
            add("Map_Select", "HARİTA: TERK EDİLMİŞ HASTANE · ZORLUK: NORMAL", mx, top + 1040, iw, 176, tone="panel")
            add("Voice_Status", "MİKROFON: AÇIK  ·  BAS-KONUŞ", mx, top + 1248, iw, 128, tone="amber")
            add("CTA_Start", "MAÇI BAŞLAT (2/4)", mx, H - 272, iw, 144, rx=28, tone="accent", kind="button")

        elif layout == "hud":
            add("Top_Status_Bar", "SKOR 14.250  ·  HP %88", mx, top, 560, 104, tone="emerald", kind="bar")
            add("Timer_Pause", "04:12  |  ||", mx + 584, top, 368, 104, tone="amber", kind="badge")
            add("Objective_Banner", "HEDEF: JENERATÖRÜ ÇALIŞTIR", mx + 120, top + 136, iw - 240, 80, rx=40, tone="panel")
            add("Gameplay_Viewport", "OYNANIŞ ALANI (GÜVENLİ BÖLGE)", mx, top + 264, iw, 960, rx=28, tone="panel")
            add("Stamina_Bar", "STAMİNA / ENERJİ ÇUBUĞU", mx, H - 456, 560, 88, rx=16, tone="amber", kind="bar")
            slot_w = (iw - 72) // 4
            for i in range(4):
                add(f"Quick_Slot_{i + 1}", f"SLOT {i + 1}", mx + i * (slot_w + 24), H - 336, slot_w, 200,
                    tone="sky" if i == 0 else "neutral", kind="slot")

        elif layout in ("inventory", "character"):
            add("Header_Title", "KARAKTER & ENVANTER", mx, top, iw, 104, tone="neutral", kind="bar")
            add("Character_Stage", "3D KARAKTER / EŞYA ÖNİZLEME SAHNESİ", mx, top + 136, iw, 440, rx=28, tone="panel")
            cw = (iw - 48) // 3
            for idx in range(9):
                r, c = divmod(idx, 3)
                add(f"Item_Slot_{idx + 1}", f"EŞYA {idx + 1}", mx + c * (cw + 24), top + 616 + r * 248, cw, 224,
                    tone="amber" if idx == 1 else ("emerald" if idx == 0 else "neutral"), kind="slot")
            add("Item_Inspector", "SEÇİLİ ÖĞE ÖZELLİKLERİ (+15 GÜÇ)", mx, top + 1376, iw, 136, tone="sky")
            add("CTA_Equip", "KUŞAN / KULLAN", mx, H - 248, iw, 128, rx=24, tone="accent", kind="button")

        elif layout == "pause":
            add("Modal_Backdrop", "DURAKLATMA & AYARLAR", mx, top + 160, iw, 1440, rx=32, tone="panel", kind="backdrop", label_align="top")
            add("Setting_Graphics", "GRAFİK KALİTESİ · YÜKSEK", mx + 48, top + 340, iw - 96, 152, tone="sky", kind="slider")
            add("Setting_Audio", "ANA SES & MİKROFON EŞİĞİ", mx + 48, top + 528, iw - 96, 152, tone="neutral", kind="slider")
            add("Setting_Sensitivity", "KAMERA HASSASİYETİ · 65%", mx + 48, top + 716, iw - 96, 152, tone="neutral", kind="slider")
            add("Setting_Language", "DİL: TÜRKÇE / ENGLISH", mx + 48, top + 904, iw - 96, 152, tone="neutral")
            add("CTA_Resume", "OYUNA DEVAM ET", mx + 48, top + 1144, iw - 96, 144, rx=24, tone="accent", kind="button")
            add("Btn_Leave", "ANA MENÜYE DÖN", mx + 48, top + 1320, iw - 96, 128, rx=24, tone="danger", kind="button")

        elif layout == "home":
            add("Currency_Bar", "ALTIN 2.450  ·  ELMAS 80", mx, top, 608, 104, tone="amber", kind="bar")
            add("Settings_Btn", "AYARLAR", mx + 632, top, 320, 104, tone="neutral", kind="button")
            add("Game_Logo", "OYUN LOGOSU / SEZON 1", mx + 96, top + 192, iw - 192, 184, rx=28, tone="panel")
            add("Hero_Showcase", "CANLI 3D KARAKTER VİTRİNİ", mx + 64, top + 432, iw - 128, 680, rx=36, tone="neutral")
            add("Daily_Reward", "GÜNLÜK ÖDÜL", mx, top + 1168, 460, 144, tone="emerald", kind="button")
            add("Shop_Shortcut", "MAĞAZA", mx + 492, top + 1168, 460, 144, tone="sky", kind="button")
            add("CTA_Play", "OYNA", mx, H - 280, iw, 160, rx=32, tone="accent", kind="button")

        elif layout == "shop":
            add("Shop_Header", "MAĞAZA · KOSTÜMLER", mx, top, 592, 104, tone="neutral", kind="bar")
            add("Wallet_Pill", "1.850 ALTIN", mx + 616, top, 336, 104, tone="amber", kind="badge")
            add("Featured_Stage", "ÖNE ÇIKAN KOSTÜM ÖNİZLEME (3D)", mx, top + 136, iw, 360, rx=28, tone="sky")
            cw = (iw - 24) // 2
            for idx in range(6):
                r, c = divmod(idx, 2)
                add(f"Shop_Card_{idx + 1}", f"KOSTÜM #{idx + 1} · $2.99", mx + c * (cw + 24), top + 536 + r * 320, cw, 296,
                    tone="amber" if idx == 0 else ("emerald" if idx == 1 else "neutral"), kind="card")
            add("CTA_Buy", "SATIN AL / KUŞAN", mx, H - 248, iw, 128, rx=24, tone="accent", kind="button")

        elif layout == "result":
            add("Result_Card", "TUR TAMAMLANDI", mx, top + 160, iw, 1360, rx=32, tone="panel", kind="backdrop", label_align="top")
            add("Stars_Badge", "★ ★ ★  YENİ REKOR!", mx + 96, top + 280, iw - 192, 160, rx=24, tone="amber", kind="badge")
            add("Score_Summary", "TOPLAM SKOR: 28.400", mx + 64, top + 488, iw - 128, 224, tone="neutral")
            add("Reward_Box", "+450 ALTIN  ·  +1 SANDIK", mx + 64, top + 752, iw - 128, 224, tone="emerald")
            add("Btn_Revive", "2× ÖDÜL / DEVAM ET", mx + 64, top + 1024, iw - 128, 136, rx=24, tone="sky", kind="button")
            add("CTA_Replay", "SONRAKİ BÖLÜM / TEKRAR OYNA", mx + 64, top + 1200, iw - 128, 152, rx=24, tone="accent", kind="button")

        elif layout == "map":
            add("Lives_Energy", "CAN 5/5 (18:24)  ·  ALTIN 1.240", mx, top, iw, 104, tone="amber", kind="bar")
            add("Event_Left", "ETKİNLİK", mx, top + 144, 240, 128, tone="sky", kind="badge")
            add("Event_Right", "TURNUVA", mx + iw - 240, top + 144, 240, 128, tone="emerald", kind="badge")
            nodes = [(180, 1240, "LVL 11 · ★★★", "emerald"), (600, 1000, "LVL 12 · ★★★", "emerald"),
                     (220, 760, "LVL 13 · AKTİF", "accent"), (580, 520, "LVL 14 · KİLİTLİ", "neutral")]
            for i, (nx, ny, lbl, tn) in enumerate(nodes, 1):
                add(f"Level_Node_{i}", lbl, nx, ny, 312, 144, rx=72, tone=tn, kind="badge")
            add("Bottom_Nav", "HARİTA  |  TAKIM  |  MAĞAZA  |  PROFİL", mx, H - 240, iw, 128, rx=24, tone="panel", kind="bar")

        elif layout == "board":
            add("Moves_Badge", "HAMLE: 18", mx, top, 280, 160, rx=24, tone="amber", kind="badge")
            add("Targets_Bar", "HEDEFLER: 12 ELMAS · 8 SANDIK", mx + 304, top, iw - 304, 160, rx=24, tone="neutral", kind="bar")
            add("Puzzle_Board", "8×8 EŞLEŞTİRME TAHTASI", mx, top + 208, iw, 960, rx=28, tone="panel")
            bw = (iw - 72) // 4
            for i in range(4):
                add(f"Booster_{i + 1}", f"GÜÇ #{i + 1}", mx + i * (bw + 24), top + 1232, bw, 200,
                    tone="sky" if i == 0 else "neutral", kind="slot")
            add("Progress_Strip", "YILDIZ İLERLEME ÇUBUĞU", mx, H - 232, iw, 104, rx=20, tone="emerald")

        elif layout in ("pass", "upgrade", "leaderboard"):
            hdr = {"pass": "SEZON BİLETİ · 14 GÜN", "upgrade": "YÜKSELTMELER · x1 / x10 / MAX", "leaderboard": "ALTIN LİG · SIRALAMA"}[layout]
            add("Header_Strip", hdr, mx, top, iw, 112, tone="sky", kind="bar")
            for idx in range(6):
                tn = "emerald" if idx == 0 else ("amber" if idx == 1 else ("danger" if idx == 5 and layout == "leaderboard" else "neutral"))
                add(f"Row_{idx + 1}", f"#{idx + 1} · ÖĞE / KADEMELİ SATIR", mx, top + 152 + idx * 216, iw, 184, tone=tn, kind="card")
            add("Sticky_Footer", "KENDİ SIRAN / TÜMÜNÜ TOPLA", mx, H - 256, iw, 136, rx=24, tone="accent", kind="button")

        elif layout == "matchmaking":
            add("Arena_Header", "PVP EŞLEŞTİRME · ÖDÜL: 500 ALTIN", mx, top, iw, 112, tone="neutral", kind="bar")
            add("Team_A_Card", "SENİN TAKIMIN · OVR 84 · SERİ 3G", mx, top + 176, iw, 480, rx=28, tone="sky", kind="card")
            add("VS_Badge", "VS", W // 2 - 120, top + 696, 240, 128, rx=64, tone="accent", kind="badge")
            add("Team_B_Card", "RAKİP TAKIM · OVR 83 · LİG II", mx, top + 864, iw, 480, rx=28, tone="amber", kind="card")
            add("CTA_Ready", "MAÇA GİR / HAZIR", mx, H - 272, iw, 144, rx=28, tone="accent", kind="button")

        else:  # "cards"
            add("Draft_Header", "BİR YÜKSELTME SEÇ (KAT 4)", mx, top, iw, 112, tone="neutral", kind="bar")
            tones = ("sky", "amber", "emerald")
            labels = ("NADİR · +25% KRİTİK", "EPİK · ZİNCİR YILDIRIM", "DESTANSI · KALKAN YENİLE")
            for i in range(3):
                add(f"Draft_Card_{i + 1}", labels[i], mx, top + 160 + i * 416, iw, 384, rx=28, tone=tones[i], kind="card")
            add("Btn_Reroll", "YENİDEN ZAR AT (15 ALTIN)", mx, H - 256, iw, 136, rx=24, tone="accent", kind="button")

    else:
        # Steam / PC 1920 x 1080 widescreen artboard
        mx, top, iw = 72, 64, W - 144  # 1776px inner width
        if layout == "lobby":
            add("Top_Nav", "CURSELINK · CO-OP LOBİ", mx, top, 1184, 96, tone="neutral", kind="bar")
            add("Room_Code", "ODA KODU: MM-482 [KOPYALA]", mx + 1216, top, 560, 96, tone="sky", kind="badge")
            col_w = 1080
            sw = (col_w - 32) // 2
            for i in range(4):
                r, c = divmod(i, 2)
                ready = i < 2
                add(f"Player_Slot_{i + 1}", f"OYUNCU {i + 1} · {'HAZIR' if ready else 'BEKLENİYOR'}",
                    mx + c * (sw + 32), top + 136 + r * 352, sw, 320, tone="emerald" if ready else "neutral", kind="card")
            rx_x, rw = mx + col_w + 48, iw - col_w - 48
            add("Map_Preview", "HARİTA: TERK EDİLMİŞ HASTANE\nZORLUK: KABUS", rx_x, top + 136, rw, 360, rx=24, tone="panel")
            add("Voice_Settings", "MİKROFON & SESLİ SOHBET AYARLARI", rx_x, top + 528, rw, 160, tone="amber")
            add("CTA_Start", "MAÇI BAŞLAT (2/4)", rx_x, top + 720, rw, 136, rx=24, tone="accent", kind="button")

        elif layout == "hud":
            add("Top_Left_Vitals", "CAN %88  ·  STAMİNA %72  ·  FENER %64", mx, top, 680, 96, tone="emerald", kind="bar")
            add("Objective_Top", "HEDEF: JENERATÖR ODASINI BUL", mx + 728, top, 520, 88, rx=44, tone="panel")
            add("Minimap_Box", "MİNİ HARİTA / RADAR", mx + iw - 336, top, 336, 288, rx=20, tone="amber")
            add("Crosshair_Safe", "MERKEZ OYNANIŞ ALANI (16:9 SAFE AREA)", mx + 384, top + 208, 1008, 496, rx=28, tone="panel")
            slot_w = 160
            total_w = 5 * slot_w + 4 * 24
            sx = (W - total_w) // 2
            for i in range(5):
                add(f"Hotbar_Slot_{i + 1}", f"[{i + 1}]", sx + i * (slot_w + 24), H - 216, slot_w, 144,
                    tone="sky" if i == 0 else "neutral", kind="slot")

        elif layout in ("inventory", "character"):
            add("Top_Tabs", "ENVANTER  |  KARAKTER  |  NOT DEFTERİ  |  HARİTA", mx, top, iw, 96, tone="neutral", kind="bar")
            add("Hero_Stage", "3D KARAKTER / EŞYA ÖNİZLEME", mx, top + 136, 680, 800, rx=28, tone="panel")
            gx, gw = mx + 712, iw - 712
            cw = (gw - 48) // 3
            for idx in range(6):
                r, c = divmod(idx, 3)
                add(f"Slot_{idx + 1}", f"SLOT {idx + 1}", gx + c * (cw + 24), top + 136 + r * 240, cw, 216,
                    tone="emerald" if idx == 0 else ("amber" if idx == 1 else "neutral"), kind="slot")
            add("Details_Card", "SEÇİLİ EŞYA AÇIKLAMASI & İSTATİSTİKLER", gx, top + 624, gw, 168, tone="sky")
            add("CTA_Use", "KUŞAN / KULLAN [E]", gx, top + 824, 480, 112, rx=20, tone="accent", kind="button")

        elif layout == "pause":
            mw, mx_m = 1040, (W - 1040) // 2
            add("Pause_Modal", "DURAKLATMA & AYARLAR (720p – 4K DUYARLI)", mx_m, top + 40, mw, 872, rx=28, tone="panel", kind="backdrop", label_align="top")
            add("Opt_Resolution", "ÇÖZÜNÜRLÜK & TAM EKRAN · 1920×1080", mx_m + 56, top + 176, mw - 112, 112, tone="sky", kind="slider")
            add("Opt_Audio", "ANA SES / MİKROFON GİRİŞ TESTİ", mx_m + 56, top + 312, mw - 112, 112, tone="neutral", kind="slider")
            add("Opt_Controls", "TUŞ ATAMALARI & FARE HASSASİYETİ", mx_m + 56, top + 448, mw - 112, 112, tone="neutral", kind="slider")
            add("Opt_Subtitles", "ALT YAZI: TÜRKÇE · BÜYÜK BOYUT", mx_m + 56, top + 584, mw - 112, 112, tone="neutral")
            add("CTA_Resume", "DEVAM ET [ESC]", mx_m + 56, top + 744, 448, 112, rx=20, tone="accent", kind="button")
            add("Btn_Quit", "ANA MENÜYE ÇIK", mx_m + 536, top + 744, 448, 112, rx=20, tone="danger", kind="button")

        elif layout == "home":
            add("Menu_Column", "OYUN LOGOSU", mx, top + 48, 560, 200, rx=24, tone="panel")
            add("CTA_Continue", "DEVAM ET / OYNA", mx, top + 296, 560, 128, rx=20, tone="accent", kind="button")
            add("Btn_Coop", "CO-OP LOBİ", mx, top + 456, 560, 112, rx=20, tone="sky", kind="button")
            add("Btn_Settings", "AYARLAR", mx, top + 600, 560, 112, rx=20, tone="neutral", kind="button")
            add("Btn_Exit", "ÇIKIŞ", mx, top + 744, 560, 112, rx=20, tone="neutral", kind="button")
            add("Live_Scene", "3D CANLI ARKA PLAN SAHNESİ", mx + 608, top + 48, iw - 608, 808, rx=28, tone="panel")

        elif layout == "shop":
            add("Shop_Top", "KOSTÜM & EKİPMAN MAĞAZASI", mx, top, 1248, 96, tone="neutral", kind="bar")
            add("Balance_Badge", "BAKİYE: 2.450 ALTIN", mx + 1280, top, 496, 96, tone="amber", kind="badge")
            add("Preview_Stage", "3D ÖNİZLEME", mx, top + 136, 560, 800, rx=28, tone="sky")
            gx, gw = mx + 592, iw - 592
            cw = (gw - 48) // 3
            for idx in range(6):
                r, c = divmod(idx, 3)
                add(f"Shop_Item_{idx + 1}", f"ÖĞE #{idx + 1}", gx + c * (cw + 24), top + 136 + r * 320, cw, 296,
                    tone="amber" if idx == 0 else "neutral", kind="card")
            add("CTA_Buy", "SATIN AL / KUŞAN", gx, top + 808, 448, 128, rx=20, tone="accent", kind="button")

        elif layout == "result":
            mw, mx_m = 1120, (W - 1120) // 2
            add("Result_Panel", "KOŞU / BÖLÜM ÖZETİ", mx_m, top + 48, mw, 864, rx=28, tone="panel", kind="backdrop", label_align="top")
            add("Stars_Row", "★ ★ ★  ZAFER!", mx_m + 240, top + 144, mw - 480, 120, rx=24, tone="amber", kind="badge")
            add("Stats_Left", "SKOR: 42.800 · SÜRE: 18:45", mx_m + 56, top + 304, 488, 280, tone="neutral")
            add("Rewards_Right", "KAZANILAN ÖDÜLLER & AÇILANLAR", mx_m + 576, top + 304, 488, 280, tone="emerald")
            add("Btn_Camp", "KAMPA DÖN", mx_m + 56, top + 736, 488, 120, rx=20, tone="neutral", kind="button")
            add("CTA_Next", "YENİ KOŞU / SONRAKİ", mx_m + 576, top + 736, 488, 120, rx=20, tone="accent", kind="button")

        elif layout == "map":
            add("Top_Map_Bar", "SEFER HARİTASI  ·  ENERJİ 5/5  ·  ALTIN 1.240", mx, top, iw, 96, tone="amber", kind="bar")
            nodes = [(144, 520, "BÖLÜM 1 · ★★★", "emerald"), (560, 340, "BÖLÜM 2 · ★★★", "emerald"),
                     (984, 560, "BÖLÜM 3 · AKTİF", "accent"), (1400, 380, "BÖLÜM 4 · KİLİTLİ", "neutral")]
            for i, (nx, ny, lbl, tn) in enumerate(nodes, 1):
                add(f"Stage_{i}", lbl, nx, ny, 344, 168, rx=84, tone=tn, kind="badge")
            add("Footer_Bar", "HARİTA  |  GÖREVLER  |  MAĞAZA  |  AYARLAR", mx, H - 184, iw, 112, rx=20, tone="panel", kind="bar")

        elif layout == "board":
            add("Left_Goals", "HAMLE: 18\nHEDEFLER: 12 ELMAS", mx, top + 64, 448, 824, rx=24, tone="amber")
            add("Center_Board", "8×8 BULMACA TAHTASI", mx + 488, top + 64, 800, 824, rx=24, tone="panel")
            for i in range(4):
                add(f"Booster_{i + 1}", f"GÜÇLENDİRİCİ #{i + 1}", mx + 1328, top + 64 + i * 212, 448, 184,
                    tone="sky" if i == 0 else "neutral", kind="slot")

        elif layout in ("pass", "upgrade", "leaderboard"):
            hdr = {"pass": "SEZON BİLETİ · ÜCRETSİZ & PREMİUM", "upgrade": "YÜKSELTME MERKEZİ · x1 / x10 / MAX", "leaderboard": "SEZON LİDERLİK TABLOSU"}[layout]
            add("Top_Strip", hdr, mx, top, iw, 96, tone="sky", kind="bar")
            for idx in range(4):
                tn = "emerald" if idx == 0 else ("amber" if idx == 1 else "neutral")
                add(f"Row_{idx + 1}", f"#{idx + 1} · KADEMELİ SATIR & ÖDÜL", mx, top + 136 + idx * 168, iw, 144, tone=tn, kind="card")
            add("CTA_Claim", "TÜMÜNÜ TOPLA / YÜKSELT", mx + iw - 480, H - 192, 480, 120, rx=20, tone="accent", kind="button")

        elif layout == "matchmaking":
            add("Top_Banner", "PVP EŞLEŞTİRME · ARENA", mx, top, iw, 96, tone="neutral", kind="bar")
            add("Team_Left", "TAKIM A · OVR 84", mx, top + 144, 760, 560, rx=28, tone="sky", kind="card")
            add("VS_Circle", "VS", W // 2 - 96, top + 360, 192, 128, rx=64, tone="accent", kind="badge")
            add("Team_Right", "TAKIM B · OVR 83", mx + iw - 760, top + 144, 760, 560, rx=28, tone="amber", kind="card")
            add("CTA_Ready", "HAZIR / MAÇA BAŞLA", W // 2 - 280, H - 224, 560, 136, rx=24, tone="accent", kind="button")

        else:  # "cards" — 3-card roguelike draft
            add("Draft_Top", "3'LÜ YÜKSELTME SEÇİMİ — [1] [2] [3]", mx, top, iw, 96, tone="neutral", kind="bar")
            cw = (iw - 64) // 3
            tones = ("sky", "amber", "emerald")
            labels = ("[1] NADİR\n+25% KRİTİK HASAR", "[2] EPİK\nZİNCİR YILDIRIM", "[3] DESTANSI\nKALKAN YENİLE")
            for i in range(3):
                add(f"Card_{i + 1}", labels[i], mx + i * (cw + 32), top + 144, cw, 616, rx=28, tone=tones[i], kind="card")
            add("Btn_Reroll", "YENİDEN ZAR AT (15 ALTIN) [R]", W // 2 - 260, H - 208, 520, 120, rx=20, tone="accent", kind="button")

    return {
        "genre": genre_slug,
        "screen_id": screen_def["id"],
        "title": screen_def["title"],
        "platform": platform,
        "width": W,
        "height": H,
        "layers": layers,
    }


def _safe_svg_id(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", name or "Layer").strip("_")
    return cleaned or "Layer"


def render_figma_svg(blueprint: dict, *, theme: str = "light", compact_preview: bool = False) -> str:
    """Render a Figma-native layered SVG with resolved hex colors (zero CSS vars)."""
    pal = SVG_PALETTES["dark" if theme == "dark" else "light"]
    W, H = blueprint["width"], blueprint["height"]
    is_mobile = blueprint["platform"] == "mobile"
    art_id = _safe_svg_id(f"{blueprint['genre']}_{blueprint['screen_id']}_{blueprint['platform']}")

    if compact_preview:
        svg_open = f'<svg class="wf-svg wf-{blueprint["platform"]}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(blueprint["title"])}">'
    else:
        svg_open = f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">'

    parts = [
        svg_open,
        f'  <g id="{art_id}">',
        f'    <rect id="Artboard_Background" x="0" y="0" width="{W}" height="{H}" rx="{48 if is_mobile else 24}" fill="{pal["bg"]}" stroke="{pal["safe"]}" stroke-width="6"/>',
    ]

    if is_mobile:
        parts.append(f'    <g id="Safe_Area_Guides">')
        parts.append(f'      <rect x="{W // 2 - 120}" y="28" width="240" height="28" rx="14" fill="{pal["safe"]}"/>')
        parts.append(f'      <rect x="{W // 2 - 150}" y="{H - 44}" width="300" height="16" rx="8" fill="{pal["safe"]}"/>')
        parts.append(f'      <rect x="48" y="96" width="{W - 96}" height="{H - 184}" rx="28" fill="none" stroke="{pal["safe"]}" stroke-width="3" stroke-dasharray="14 10"/>')
        parts.append("    </g>")
    else:
        parts.append(f'    <g id="Safe_Area_Guides">')
        parts.append(f'      <rect x="56" y="48" width="{W - 112}" height="{H - 96}" rx="18" fill="none" stroke="{pal["safe"]}" stroke-width="3" stroke-dasharray="14 10"/>')
        parts.append("    </g>")

    for layer in blueprint["layers"]:
        fill, stroke, ink = pal.get(layer.get("tone", "neutral"), pal["neutral"])
        x, y, w, h, rx = layer["x"], layer["y"], layer["w"], layer["h"], layer.get("rx", 20)
        gid = _safe_svg_id(layer["name"])
        lines = [ln.strip() for ln in str(layer.get("label", "")).split("\n") if ln.strip()]
        is_top_label = layer.get("label_align") == "top" or layer.get("kind") == "backdrop"
        max_len = max(8, max((len(l) for l in lines), default=8))
        if is_top_label:
            font_size = max(24, min(36, int((w / max_len) * 1.35)))
        else:
            font_size = max(24, min(40, int(min((w / max_len) * 1.45, h * 0.34))))
        parts.append(f'    <g id="{gid}">')
        parts.append(f'      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="4"/>')
        if lines:
            cx = x + w / 2
            line_h = font_size * 1.25
            if is_top_label:
                start_y = y + 36 + font_size * 0.85
            else:
                start_y = y + h / 2 - (len(lines) - 1) * line_h / 2 + font_size * 0.35
            for idx, ln in enumerate(lines):
                ly = start_y + idx * line_h
                parts.append(
                    f'      <text x="{cx:.0f}" y="{ly:.0f}" fill="{ink}" font-family="Inter, Segoe UI, Arial, sans-serif" '
                    f'font-size="{font_size}" font-weight="700" text-anchor="middle">{escape(ln)}</text>'
                )
        parts.append("    </g>")

    parts.append("  </g>")
    parts.append("</svg>")
    return "\n".join(parts)


@screen("wireframe_templates", READERS)
def panel(request):
    platform = request.GET.get("platform", "mobile")
    if platform not in {code for code, _ in PLATFORMS}:
        platform = "mobile"

    genre_slug = request.GET.get("genre", GENRES[0]["slug"])
    active_genre = GENRE_MAP.get(genre_slug, GENRES[0])

    screens = []
    blueprints = {}
    for s in active_genre["screens"]:
        bp = build_screen_blueprint(active_genre["slug"], s, platform)
        blueprints[s["id"]] = bp
        screens.append({
            **s,
            "blueprint": bp,
            "svg": mark_safe(render_figma_svg(bp, theme="light", compact_preview=True)),
            "download_url": reverse("wireframe_download_svg", args=[active_genre["slug"], s["id"], platform]),
            "layer_count": len(bp["layers"]),
        })

    open_projects = list(projects(request).exclude(state="archived").order_by("code")) if request.studio.role in EXPORTERS else []

    return render(
        request,
        "integrations/wireframes.html",
        {
            **request.workspace,
            "page_title": "Oyun UI Wireframe stüdyosu",
            "platforms": PLATFORMS,
            "active_platform": platform,
            "artboard": ARTBOARDS[platform],
            "genres": GENRES,
            "active_genre": active_genre,
            "screens": screens,
            "blueprints": blueprints,
            "palettes": SVG_PALETTES,
            "open_projects": open_projects,
            "can_export": request.studio.role in EXPORTERS,
        },
    )


@screen("wireframe_templates", READERS)
def download_svg(request, genre, screen_id, platform):
    """Download a clean, layered Figma/Penpot-ready standalone SVG wireframe."""
    active_genre = GENRE_MAP.get(genre)
    if not active_genre or platform not in ARTBOARDS:
        raise Http404
    screen_def = next((s for s in active_genre["screens"] if s["id"] == screen_id), None)
    if not screen_def:
        raise Http404
    theme = "dark" if request.GET.get("theme") == "dark" else "light"
    bp = build_screen_blueprint(genre, screen_def, platform)
    svg_text = render_figma_svg(bp, theme=theme, compact_preview=False)
    filename = f"piksel-wireframe-{genre}-{screen_id}-{platform}.svg"
    resp = HttpResponse(svg_text.encode("utf-8"), content_type="image/svg+xml; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


@screen("wireframe_templates", EXPORTERS, write=True)
def export_tasks(request):
    if request.method != "POST":
        return redirect("wireframe_templates")
    platform = request.POST.get("platform", "mobile")
    genre_slug = request.POST.get("genre", "")
    project_id = request.POST.get("project_id", "")
    raw_due = (request.POST.get("due_date") or "").strip()
    selected_ids = list(dict.fromkeys(request.POST.getlist("screens")))

    active_genre = GENRE_MAP.get(genre_slug)
    if not active_genre or platform not in {code for code, _ in PLATFORMS}:
        messages.error(request, "Geçersiz tür veya platform seçimi.")
        return redirect("wireframe_templates")

    if not selected_ids:
        messages.error(request, "Görev olarak aktarmak için en az bir wireframe ekranı seçin.")
        return redirect(f"{reverse('wireframe_templates')}?platform={platform}&genre={genre_slug}")

    try:
        target_uuid = UUID(project_id)
    except (ValueError, TypeError):
        messages.error(request, "Geçerli bir hedef proje seçin.")
        return redirect(f"{reverse('wireframe_templates')}?platform={platform}&genre={genre_slug}")

    due_date = None
    if raw_due:
        try:
            due_date = date.fromisoformat(raw_due)
        except ValueError:
            messages.error(request, "Geçersiz hedef tarih biçimi.")
            return redirect(f"{reverse('wireframe_templates')}?platform={platform}&genre={genre_slug}")

    target_project = get_object_or_404(projects(request), pk=target_uuid)
    if target_project.state == "archived":
        raise PermissionDenied("Arşivlenmiş projeye wireframe görevi aktarılamaz.")

    screen_map = {s["id"]: s for s in active_genre["screens"]}
    chosen = [screen_map[sid] for sid in selected_ids if sid in screen_map]
    if not chosen:
        messages.error(request, "Seçilen ekranlar bulunamadı.")
        return redirect(f"{reverse('wireframe_templates')}?platform={platform}&genre={genre_slug}")

    platform_label = "Mobil" if platform == "mobile" else "Steam/PC"
    wf = ProjectWorkflow(request.user, request.studio.organization_id)
    batch_id = uuid4().hex

    with transaction.atomic():
        for idx, scr in enumerate(chosen, start=1):
            kwargs = {
                "title": f"[UI Wireframe · {platform_label}] {scr['title']} ({active_genre['name']})"[:255],
                "status": TaskStatus.TODO,
                "priority": Priority.NORMAL,
            }
            if due_date:
                kwargs["due_date"] = due_date
            wf.save_task(target_project.pk, f"wireframe:{batch_id}:{idx}", **kwargs)

    messages.success(
        request,
        f"{len(chosen)} UI wireframe ekranı '{target_project.code} · {target_project.name}' projesine görev olarak aktarıldı.",
    )
    return redirect(f"{reverse('tasks')}?project={target_project.pk}")
