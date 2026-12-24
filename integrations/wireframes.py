"""Curated Mobile & Steam Game UI Wireframe templates with parametric SVGs and 1-click task export."""
from uuid import UUID, uuid4

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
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
    ("mobile", "Mobil (9:16 Dikey)"),
    ("steam", "Steam / PC (16:9 Yatay)"),
)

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
                "estimate_minutes": 240,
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
                "estimate_minutes": 300,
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
                "estimate_minutes": 240,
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
                "estimate_minutes": 180,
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
                "estimate_minutes": 180,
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
                "estimate_minutes": 180,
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
                "estimate_minutes": 300,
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
                "estimate_minutes": 180,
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
                "estimate_minutes": 240,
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
                "estimate_minutes": 300,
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
                "estimate_minutes": 300,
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
                "estimate_minutes": 180,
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
                "estimate_minutes": 240,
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
                "estimate_minutes": 300,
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
                "estimate_minutes": 300,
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
                "estimate_minutes": 240,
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
                "estimate_minutes": 240,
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
                "estimate_minutes": 240,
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
                "estimate_minutes": 180,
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
                "estimate_minutes": 180,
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
                "estimate_minutes": 300,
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
                "estimate_minutes": 240,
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
                "estimate_minutes": 360,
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
                "estimate_minutes": 180,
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


def render_wireframe_svg(layout: str, platform: str) -> str:
    """Render a crisp Palet A schematic SVG wireframe in 9:16 (mobile) or 16:9 (steam)."""
    is_mobile = platform == "mobile"
    w, h = (180, 300) if is_mobile else (320, 180)
    pad = 12

    # Base device bezel & safe area frame
    parts = [
        f'<svg class="wf-svg wf-{platform}" viewBox="0 0 {w} {h}" role="img" aria-hidden="true">',
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{16 if is_mobile else 10}" fill="var(--surface-2)" stroke="var(--line-strong)" stroke-width="1.5"/>',
    ]
    if is_mobile:
        # Notch / camera pill & home indicator
        parts.append(f'<rect x="{w // 2 - 22}" y="6" width="44" height="5" rx="2.5" fill="var(--line-strong)"/>')
        parts.append(f'<rect x="{w // 2 - 26}" y="{h - 9}" width="52" height="3.5" rx="2" fill="var(--line-strong)"/>')
        top = 18
        inner_h = h - 32
    else:
        # Steam / PC thin top chrome dots
        parts.append('<circle cx="14" cy="10" r="2.2" fill="var(--line-strong)"/><circle cx="22" cy="10" r="2.2" fill="var(--line-strong)"/><circle cx="30" cy="10" r="2.2" fill="var(--line-strong)"/>')
        parts.append(f'<line x1="1" y1="18" x2="{w - 1}" y2="18" stroke="var(--line)" stroke-width="1"/>')
        top = 24
        inner_h = h - 34

    iw = w - pad * 2
    x0 = pad

    def box(x, y, bw, bh, *, fill="var(--surface)", stroke="var(--line-strong)", rx=5, accent=False, tone=""):
        f = fill
        s = stroke
        if accent:
            f = "var(--accent)"
            s = "var(--accent)"
        elif tone == "emerald":
            f = "rgba(16,185,129,0.18)"
            s = "#10B981"
        elif tone == "sky":
            f = "rgba(56,189,248,0.18)"
            s = "#38BDF8"
        elif tone == "amber":
            f = "rgba(245,158,11,0.18)"
            s = "#F59E0B"
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="{rx}" fill="{f}" stroke="{s}" stroke-width="1"/>')

    def line(x, y, bw, bh=4, color="var(--muted)"):
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="{bh / 2:.1f}" fill="{color}" opacity="0.55"/>')

    if layout == "lobby":
        # Header bar + 4 player slots + ready CTA
        box(x0, top, iw, 22, rx=5)
        line(x0 + 8, top + 8, iw * 0.45, 5)
        box(x0 + iw - 48, top + 4, 42, 14, rx=4, tone="sky")
        if is_mobile:
            sy = top + 30
            for idx in range(4):
                box(x0, sy + idx * 42, iw, 36, rx=6, tone="emerald" if idx < 2 else "")
                parts.append(f'<circle cx="{x0 + 18}" cy="{sy + idx * 42 + 18}" r="10" fill="var(--line-strong)"/>')
                line(x0 + 36, sy + idx * 42 + 11, 64, 5)
                line(x0 + 36, sy + idx * 42 + 21, 40, 4)
            box(x0, top + inner_h - 32, iw, 28, rx=7, accent=True)
        else:
            col_w = (iw - 14) * 0.62
            sy = top + 30
            for idx in range(4):
                r, c = divmod(idx, 2)
                sw = (col_w - 8) / 2
                box(x0 + c * (sw + 8), sy + r * 44, sw, 38, rx=6, tone="emerald" if idx < 2 else "")
                line(x0 + c * (sw + 8) + 8, sy + r * 44 + 12, sw - 24, 5)
                line(x0 + c * (sw + 8) + 8, sy + r * 44 + 23, sw * 0.5, 4)
            rx_x = x0 + col_w + 10
            rw = iw - col_w - 10
            box(rx_x, sy, rw, 54, rx=6)
            line(rx_x + 8, sy + 12, rw - 16, 5)
            line(rx_x + 8, sy + 24, rw * 0.6, 4)
            box(rx_x, sy + 62, rw, 26, rx=6, accent=True)

    elif layout == "hud":
        # Top bars + clean center gameplay viewport + bottom slots/controls
        box(x0, top, iw * 0.42, 16, rx=4, tone="emerald")
        box(x0 + iw - 36, top, 36, 16, rx=4, tone="amber")
        # Crosshair / play focal point
        cx, cy = w / 2, top + inner_h * 0.48
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="16" fill="none" stroke="var(--line-strong)" stroke-dasharray="3 3"/>')
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.5" fill="var(--accent)"/>')
        if is_mobile:
            # Bottom thumb zone + 4 slots
            slot_w = (iw - 18) / 4
            by = top + inner_h - 36
            for i in range(4):
                box(x0 + i * (slot_w + 6), by, slot_w, 30, rx=5, tone="sky" if i == 0 else "")
            box(x0, by - 22, iw * 0.55, 12, rx=4, tone="amber")
        else:
            # Minimap top-right + bottom action bar
            box(x0 + iw - 48, top + 22, 48, 42, rx=5)
            slot_w = 26
            total_w = 5 * slot_w + 4 * 6
            sx = (w - total_w) / 2
            by = top + inner_h - 30
            for i in range(5):
                box(sx + i * (slot_w + 6), by, slot_w, 26, rx=5, tone="sky" if i == 0 else "")

    elif layout in ("inventory", "character"):
        if is_mobile:
            box(x0, top, iw, 74, rx=7)
            parts.append(f'<circle cx="{w / 2:.1f}" cy="{top + 37:.1f}" r="20" fill="var(--line-strong)" opacity="0.55"/>')
            gy = top + 84
            cw = (iw - 12) / 3
            for idx in range(9):
                r, c = divmod(idx, 3)
                box(x0 + c * (cw + 6), gy + r * 44, cw, 38, rx=5, tone="amber" if idx == 1 else "")
            box(x0, top + inner_h - 26, iw, 24, rx=6, accent=True)
        else:
            left_w = iw * 0.42
            box(x0, top, left_w, inner_h - 4, rx=7)
            parts.append(f'<circle cx="{x0 + left_w / 2:.1f}" cy="{top + inner_h * 0.45:.1f}" r="24" fill="var(--line-strong)" opacity="0.55"/>')
            gx = x0 + left_w + 10
            gw = iw - left_w - 10
            cw = (gw - 12) / 3
            for idx in range(6):
                r, c = divmod(idx, 3)
                box(gx + c * (cw + 6), top + r * 46, cw, 40, rx=5, tone="emerald" if idx == 0 else "")
            box(gx, top + 98, gw, 32, rx=6)
            line(gx + 8, top + 108, gw * 0.6, 5)
            line(gx + 8, top + 118, gw * 0.4, 4)

    elif layout == "pause":
        mw = iw * (0.86 if is_mobile else 0.56)
        mx = (w - mw) / 2
        mh = inner_h * 0.84
        my = top + (inner_h - mh) / 2
        box(mx, my, mw, mh, rx=8)
        line(mx + 14, my + 14, mw * 0.45, 6)
        for idx in range(3):
            ry = my + 34 + idx * 24
            line(mx + 14, ry, mw * 0.35, 4)
            box(mx + mw * 0.52, ry - 3, mw * 0.38, 10, rx=5, tone="sky" if idx == 0 else "")
        box(mx + 14, my + mh - 32, mw - 28, 22, rx=5, accent=True)

    elif layout == "home":
        box(x0, top, iw * 0.45, 16, rx=4, tone="amber")
        box(x0 + iw - 36, top, 36, 16, rx=4)
        cy = top + inner_h * (0.42 if is_mobile else 0.44)
        parts.append(f'<circle cx="{w / 2:.1f}" cy="{cy:.1f}" r="{34 if is_mobile else 28}" fill="var(--surface)" stroke="var(--line-strong)" stroke-width="1.5"/>')
        line(w / 2 - 36, top + 30, 72, 7)
        btn_w = iw if is_mobile else iw * 0.44
        box((w - btn_w) / 2, top + inner_h - 34, btn_w, 28, rx=7, accent=True)

    elif layout == "shop":
        box(x0, top, iw, 48 if is_mobile else 36, rx=6, tone="sky")
        gy = top + (58 if is_mobile else 44)
        cols = 2 if is_mobile else 4
        rows_n = 3 if is_mobile else 2
        cw = (iw - (cols - 1) * 6) / cols
        ch = (inner_h - (gy - top) - (rows_n - 1) * 6) / rows_n
        for r in range(rows_n):
            for c in range(cols):
                box(x0 + c * (cw + 6), gy + r * (ch + 6), cw, ch, rx=5, tone="amber" if (r == 0 and c == 0) else "")

    elif layout == "result":
        mw = iw * (0.90 if is_mobile else 0.62)
        mx = (w - mw) / 2
        my = top + 16
        mh = inner_h - 32
        box(mx, my, mw, mh, rx=8)
        for i in range(3):
            sx = w / 2 + (i - 1) * 24
            parts.append(f'<circle cx="{sx:.1f}" cy="{my + 26:.1f}" r="8" fill="#F59E0B" opacity="{1 if i < 2 else 0.35}"/>')
        line(w / 2 - 36, my + 46, 72, 7)
        box(mx + 14, my + 64, mw - 28, 28, rx=5, tone="emerald")
        box(mx + 14, my + mh - 34, mw - 28, 24, rx=6, accent=True)

    elif layout == "map":
        box(x0, top, iw, 18, rx=4, tone="amber")
        nodes = [(0.3, 0.78), (0.68, 0.62), (0.36, 0.46), (0.65, 0.30)] if is_mobile else [(0.16, 0.56), (0.38, 0.42), (0.62, 0.60), (0.84, 0.44)]
        pts = " ".join(f"{x0 + nx * iw:.1f},{top + ny * inner_h:.1f}" for nx, ny in nodes)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="var(--line-strong)" stroke-width="2" stroke-dasharray="4 3"/>')
        for idx, (nx, ny) in enumerate(nodes):
            cx, cy = x0 + nx * iw, top + ny * inner_h
            col = "#10B981" if idx < 2 else ("var(--accent)" if idx == 2 else "var(--surface)")
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="11" fill="{col}" stroke="var(--line-strong)" stroke-width="1.5"/>')

    elif layout == "board":
        box(x0, top, iw, 22, rx=5, tone="amber")
        side = min(iw, inner_h - 62)
        bx = (w - side) / 2
        by = top + 28
        box(bx, by, side, side, rx=6)
        cell = (side - 14) / 4
        for r in range(4):
            for c in range(4):
                tone = ("emerald", "sky", "amber", "")[(r + c) % 4]
                box(bx + 5 + c * (cell + 1.5), by + 5 + r * (cell + 1.5), cell - 1, cell - 1, rx=3, tone=tone)
        # Boosters bar
        bw = (iw - 18) / 4
        for i in range(4):
            box(x0 + i * (bw + 6), top + inner_h - 24, bw, 22, rx=4)

    elif layout in ("pass", "upgrade", "leaderboard"):
        box(x0, top, iw, 22, rx=5, tone="sky")
        row_count = 5 if is_mobile else 3
        ry = top + 30
        rh = (inner_h - 36) / row_count - 5
        for idx in range(row_count):
            tone = "emerald" if idx == 0 else ("amber" if idx == row_count - 1 else "")
            box(x0, ry + idx * (rh + 5), iw, rh, rx=5, tone=tone)
            line(x0 + 10, ry + idx * (rh + 5) + rh * 0.35, iw * 0.45, 4.5)
            box(x0 + iw - 44, ry + idx * (rh + 5) + 5, 36, max(12, rh - 10), rx=4, accent=(idx == 0))

    elif layout == "matchmaking":
        if is_mobile:
            box(x0, top + 8, iw, 82, rx=7, tone="sky")
            line(w / 2 - 12, top + 102, 24, 6)
            box(x0, top + 118, iw, 82, rx=7, tone="amber")
            box(x0, top + inner_h - 30, iw, 26, rx=6, accent=True)
        else:
            cw = (iw - 28) / 2
            box(x0, top + 10, cw, 92, rx=7, tone="sky")
            box(x0 + cw + 28, top + 10, cw, 92, rx=7, tone="amber")
            parts.append(f'<circle cx="{w / 2:.1f}" cy="{top + 56:.1f}" r="11" fill="var(--accent)"/>')
            box(w / 2 - 54, top + inner_h - 28, 108, 24, rx=6, accent=True)

    else:  # "cards" — 3-card roguelike draft
        cols = 3
        cw = (iw - 12) / 3
        ch = inner_h * (0.56 if is_mobile else 0.72)
        cy = top + 14
        tones = ("sky", "amber", "emerald")
        for i in range(cols):
            box(x0 + i * (cw + 6), cy, cw, ch, rx=6, tone=tones[i])
            line(x0 + i * (cw + 6) + 6, cy + ch * 0.55, cw - 12, 4.5)
            line(x0 + i * (cw + 6) + 6, cy + ch * 0.68, cw * 0.65, 3.5)
        box(w / 2 - 42, top + inner_h - 28, 84, 22, rx=5)

    parts.append("</svg>")
    return mark_safe("".join(parts))


@screen("wireframe_templates", READERS)
def panel(request):
    platform = request.GET.get("platform", "mobile")
    if platform not in {code for code, _ in PLATFORMS}:
        platform = "mobile"

    genre_slug = request.GET.get("genre", GENRES[0]["slug"])
    active_genre = GENRE_MAP.get(genre_slug, GENRES[0])

    screens = [
        {
            **s,
            "svg": render_wireframe_svg(s["layout"], platform),
        }
        for s in active_genre["screens"]
    ]
    open_projects = list(projects(request).exclude(state="archived").order_by("code")) if request.studio.role in EXPORTERS else []

    return render(
        request,
        "integrations/wireframes.html",
        {
            **request.workspace,
            "page_title": "Oyun UI Wireframe şablonları",
            "platforms": PLATFORMS,
            "active_platform": platform,
            "genres": GENRES,
            "active_genre": active_genre,
            "screens": screens,
            "open_projects": open_projects,
            "can_export": request.studio.role in EXPORTERS,
        },
    )


@screen("wireframe_templates", EXPORTERS, write=True)
def export_tasks(request):
    if request.method != "POST":
        return redirect("wireframe_templates")
    platform = request.POST.get("platform", "mobile")
    genre_slug = request.POST.get("genre", "")
    project_id = request.POST.get("project_id", "")
    selected_ids = request.POST.getlist("screens")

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
            wf.save_task(
                target_project.pk,
                f"wireframe:{batch_id}:{idx}",
                title=f"[UI Wireframe · {platform_label}] {scr['title']} ({active_genre['name']})"[:255],
                status=TaskStatus.TODO,
                priority=Priority.NORMAL,
                estimate_minutes=scr["estimate_minutes"],
            )

    messages.success(
        request,
        f"{len(chosen)} UI wireframe ekranı '{target_project.code} · {target_project.name}' projesine görev olarak aktarıldı.",
    )
    return redirect(f"{reverse('tasks')}?project={target_project.pk}")
