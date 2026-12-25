# Piksel — Tasarım Sistemi ve Arayüz Yenileme Şartnamesi (`DESIGN.md`)

Bu doküman, **Piksel — Oyun Stüdyosu Yönetim Platformu**’nun tüm web ekranlarını (liste, detay, form, rapor, portal, ayarlar ve hata sayfaları) tek bir görsel dilde birleştiren tasarım sistemini ve uygulama kurallarını tanımlar.

---

## 1. Mimari Kısıtlar ve Test Güvenliği

- **Stack değişmez:** Saf **Django 5.2 SSR + Vanilla CSS + Vanilla JS** mimarisi korunur. React, Tailwind veya npm/bundler aracı eklenmez.
- **Sıfır dış bağımlılık (Offline & Render uyumlu):** Fontlar (`Plus Jakarta Sans`, `Inter`, `JetBrains Mono`) yalnızca `core/static/fonts/` altında self-hosted `.woff2` olarak sunulur ve WhiteNoise (`CompressedStaticFilesStorage`) ile servis edilir.
- **Veri ve test bütünlüğü (183 test):**
  - Veritabanı şema bütünlüğü (`46` domain modeli) korunur; mevcut uygulanmış migration’lara (`core.0008` vb.) asla dokunulmaz. White-Label seçenek genişletmesi yeni bir migration (`core/migrations/0009_...`) ile yapılır.
  - Tüm GET filtre parametre adları (`q`, `search`, `stage`, `status`, `week`, `sort`, `page_size` vb.) ve export `<a href="...">` linkleri HTML içinde aynen korunur.
  - View’ların şablona aktardığı ham `context["rows"]` yapısı bozulmaz (`Haftalık kapasite` `[8, 10, 0, 2]` ve `Build karşılaştırma` testleri nedeniyle); rozetler, ilerleme çubukları, para/tarih formatları ve monospace etiketler şablon/filtre katmanında ([templates/work/table.html](templates/work/table.html) ve [core/templatetags/studio.py](core/templatetags/studio.py)) render edilir.
  - `nav_groups` context’i düz 10 grupluk liste olarak korunur ([core/test_phase4a.py](core/test_phase4a.py)); 3 üst bölüm başlığı her gruba eklenen `section` etiketiyle şablonda çizilir.
  - Dashboard KPI alt bilgileri yalnızca [core/dashboard.py](core/dashboard.py)’de halihazırda hesaplanan context değerlerinden üretilir — sıfır ekstra SQL sorgusu eklenir.
  - Yalnızca iki test güncellemesi yapılır:
    1. [core/test_work_screens.py](core/test_work_screens.py) (`cost_report` HTML’inde `"25.00 TRY"` → `"25,00 TRY"`; CSV/JSON/XML export’ları makine-okunur `25.00` kalır).
    2. [integrations/test_phase2_v3_parity.py](integrations/test_phase2_v3_parity.py) (eski stüdyo tema seçenekleri yerine yeni White-Label vurgu rengi testine uyarlama).
- **Modern Web Guidance uyumu:** `<meta name="color-scheme" content="light dark">` + CSS `color-scheme`, native `<dialog closedby="any">` (Safari pointer-rect fallback’i ile), `overscroll-behavior: contain` (dialog + backdrop), `color-mix(in oklab, ...)`, `font-size-adjust: from-font`, `prefers-reduced-motion`, `@media (forced-colors: active)`, `rem` tipografi, `tabular-nums`, WCAG AA kontrast (`≥ 4.5:1` metin, `≥ 3:1` UI sınırları).

---

## 2. Renk Sistemi — Palet A (Monokrom Grafit & Sıcak Kağıt)

Varsayılan mor kimlik (`#6953C4` / `#A99AF5`) tamamen kaldırılır.

### 2.1 Temel Yüzey ve Metin Tokenları

| Token | Açık Tema (`light`) | Koyu Tema (`dark`) | Kullanım |
| --- | --- | --- | --- |
| `--bg` | `#F3F2EE` | `#0E0F12` | Ana sayfa zemini (sıcak kağıt / derin grafit) |
| `--sidebar` | `#EBE9E3` | `#131519` | Sol gezinme çubuğu zemini |
| `--surface` | `#FFFFFF` | `#17191E` | Kart, tablo ve form yüzeyi |
| `--surface-2` | `#F8F7F4` | `#1E2128` | Tablo başlığı, ikincil yüzey, rozet/çip zemini |
| `--line` | `#DFDCD4` | `#272A33` | Net 1px hairline sınır |
| `--line-strong` | `#C8C4B9` | `#353945` | Input odak dışı sınır, hover ayracı |
| `--ink` | `#16171A` | `#F4F4F5` | Ana başlık ve gövde metni |
| `--quiet` | `#3F424A` | `#C4C7D0` | İkincil metin, etiketler, menü öğeleri |
| `--muted` | `#6C707A` | `#8B909E` | Yardımcı açıklama, tarih, alt bilgi |
| `--accent` | `#18191D` | `#F4F4F5` | Varsayılan Monokrom ana aksiyon ve vurgu |
| `--on` | `#FFFFFF` | `#111215` | `--accent` üzerindeki metin |
| `--soft` | `#E4E2DB` | `#252831` | Aktif menü öğesi ve yumuşak vurgu zemini |
| `--hover` | `color-mix(in oklab, var(--ink) 4%, var(--surface))` | `color-mix(in oklab, var(--ink) 5%, var(--surface))` | Satır ve buton hover yüzeyi |
| `--shadow-card` | `0 1px 2px rgba(22, 23, 26, .05)` | `0 1px 2px rgba(0, 0, 0, .28)` | Açık temada kart derinliği (solukluğu giderir) |

### 2.2 White-Label Stüdyo Vurgu Rengi (`Organization.theme_preset`)

- Üst sağdaki `#theme` seçicisinde her stüdyo için yalnızca 3 temiz seçenek yer alır: **`Açık tema`**, **`Koyu tema`**, **`Sistem tercihi`**.
- **Stüdyo ayarları**’ndaki `theme_preset` alanı genel **Stüdyo vurgu rengi** seçimine dönüşür ve sunucu tarafından `<html data-accent="{{ member.organization.theme_preset|default:'piksel' }}">` özniteliğiyle (sıfır FOUC) basılır.
- Canlı demo (`Magna Mater Studio`) ve yeni stüdyolar varsayılan olarak **`piksel` (Varsayılan Monokrom)** başlar; migration `0009` mevcut `magna_mater` / `gda_tech` kayıtlarını `piksel` varsayılanına veya uyumlu anahtarlara taşır (canlı demoda ilk açılış Palet A Monokrom olur, sunumda tek tıkla White-Label değiştirilebilir).
- **Kesin kural:** `data-accent` yalnızca ana aksiyon butonu (`.btn.primary`, `.primary`), aktif menü/sekme göstergesi, link vurgusu ve `:focus-visible` halkasını değiştirir — **semantik durum/risk rozetlerini ve grafikleri ASLA ezmez**.

| Anahtar | Görünen Ad | Açık `--accent` / `--on` / `--soft` | Koyu `--accent` / `--on` / `--soft` | Önizleme Noktası |
| --- | --- | --- | --- | --- |
| `piksel` | Varsayılan Monokrom | `#18191D` / `#FFFFFF` / `#E4E2DB` | `#F4F4F5` / `#111215` / `#252831` | `#18191D` |
| `magenta` | Magenta | `#C81E68` / `#FFFFFF` / `#FCE7F1` | `#FF4D94` / `#140910` / `#331424` | `#E11D74` |
| `cyan` | Cyan | `#0369A1` / `#FFFFFF` / `#E0F2FE` | `#38BDF8` / `#061822` / `#0F2736` | `#0EA5E9` |
| `orange` | Turuncu | `#C2410C` / `#FFFFFF` / `#FFEDD5` | `#FB923C` / `#1C0E06` / `#331B0E` | `#F97316` |
| `emerald` | Zümrüt | `#047857` / `#FFFFFF` / `#D1FAE5` | `#34D399` / `#061C14` / `#0E2B20` | `#10B981` |

---

## 3. Logo, Piksel-Art ve Tipografi

### 3.1 4-Renkli Modüler Piksel Logosu ([templates/brand.html](templates/brand.html))

- Koyu kare arka plan (`#18191D`, `rx="7"`, koyu temada ince `1px` `#2E323D` çerçeve) içinde `P` harfi oluşturan piksel ızgarası:
  - Sol dikey gövde blokları: `#FFFFFF`
  - Sağ üst / orta piksel blokları (4 dengeli renk): **Zümrüt (`#10B981`)**, **Gökyüzü (`#38BDF8`)**, **Amber (`#F59E0B`)**, **Turuncu (`#F97316`)**.
- CSS’in `#sidebar .brand svg rect { fill: var(--accent); }` ve `.showcase .brand svg rect` ezme kuralları kaldırılır; logo her temada ve her White-Label vurgu renginde özgün 4-renkli kimliğini korur.

### 3.2 Piksel-Art Politikası (Seçenek 1)

- **Giriş ekranı izometrik ada ([core/static/studio.js](core/static/studio.js) → `drawWorld`):** Mor gökyüzü ve mor kule çatısı kaldırılır; derin grafit gece gökyüzü (`#14161D` / `#1D202A`), sıcak kiremit-amber kule çatısı (`#E07A47` / `#B5582C`), zümrüt çam/bayrak (`#10B981` / `#2E6B56`) ve sıcak taş dokularına çekilir.
- **Proje mini kapakları ([core/static/workspace.js](core/static/workspace.js) → `landscapes`):** Lila/mor palet azaltılır; 5 dengeli doğa/stüdyo paleti (çam-gökyüzü, gün batımı-kiremit, kuzey deniz-slate, çöl-amber, derin gece-zümrüt) kullanılır.
- **Dashboard KPI kartları ([templates/dashboard/metrics.html](templates/dashboard/metrics.html) + [templates/symbols.html](templates/symbols.html)):** Eski sabit renkli `collectibles.svg` sprite’ları yerine `32×32` `.kpi-icon` kutusu içinde `shape-rendering="crispEdges"` ile `16×16` keskin piksel ızgarasında çizilmiş **2-tonlu piksel ikonlar** (`i-px-folder`, `i-px-task`, `i-px-clock`, `i-px-coin`) ve 1 satırlık bağlam alt bilgisi (`.kpi-meta`) kullanılır. Her ikon gövdesinde `currentColor` (Açık/Koyu ve tüm White-Label temalarla uyumlu), vurgu pikselinde ise 4-renkli Piksel logosunun karşılık gelen rengini taşır:
  - **Aktif projeler (`i-px-folder`):** Piksel klasör (`currentColor`) + **Zümrüt (`#10B981`)** sekme ve aktif nokta
  - **Açık görevler (`i-px-task`):** Piksel kontrol kutusu (`currentColor`) + **Gökyüzü (`#38BDF8`)** piksel tik işareti
  - **Bekleyen onaylar (`i-px-clock`):** Piksel kum saati (`currentColor`) + **Amber (`#F59E0B`)** kum detayı
  - **Gerçekleşen maliyet (`i-px-coin`):** Piksel jeton yığını (`currentColor`) + **Turuncu (`#F97316`)** parıltı çekirdeği

### 3.3 Tipografi ve Veri Biçimlendirme

- **Font ailesi (self-hosted `.woff2`, Latin + Latin-Ext Türkçe tam destekli, `font-display: swap`, `font-size-adjust: from-font`):**
  - `--font-display`: `"Plus Jakarta Sans", "Inter", system-ui, sans-serif` → `h1`, `h2`, `.brand`, KPI büyük sayıları (`text-wrap: balance`).
  - `--font-sans`: `"Inter", system-ui, -apple-system, sans-serif` → tüm arayüz, formlar ve tablolar (`14px` / `0.875rem`, `line-height: 1.5`).
  - `--font-mono`: `"JetBrains Mono", ui-monospace, Consolas, monospace` → tüm tutarlar, tarihler, süreler, proje kodları (`MM-CURSE`), sürümler (`v0.8.2`), banka referansları (`CLONE-BNK-2026-881`), e-posta ikincil metinleri ve denetim işlem/kayıt kodları (`crm.stage`, `opportunities`), `font-variant-numeric: tabular-nums`.
- **Para formatı:** Tüm UI tabloları ve detay kartlarında tek Türk standardı: `25,00 TRY`, `480.000,00 TRY`, `21.600,00 EUR` — sağa yaslı (`text-align: end`), `monospace tabular-nums`. *(CSV/XLSX/JSON/XML export’ları makine-okunur ham formatta kalır.)*
- **Tarih formatı:** Tüm tablo ve detay ekranlarında tek okunaklı standart: **`14 Ara 2026`** (saat varsa **`14 Ara 2026 · 14:30`**), `white-space: nowrap`, `tabular-nums`.

---

## 4. Merkezi 5 Semantik Ton Haritası (`data-tone`)

Tüm rozetler (`.pill`) yalnızca metne göre değil, bağlama duyarlı `semantic_tone(value, column, page_name)` filtresiyle atanan `data-tone` özniteliğine göre boyanır. Renk tek başına kullanılmaz — nokta/ikon + net etiket + yüksek kontrastlı kenarlık birlikte verilir.

| `data-tone` | Açık (Metin / Zemin / Sınır) | Koyu (Metin / Zemin / Sınır) | Kapsadığı Değerler |
| --- | --- | --- | --- |
| `positive` | `#047857` / `#ECFDF5` / `#A7F3D0` | `#34D399` / `#0D261E` / `#174535` | `Aktif`, `Tamamlandı`, `Onaylandı`, `Kabul edildi`, `Kabul`, `Hazır`, `Yayımlandı`, `Kazanıldı`, `Kullanılabilir`, `Etkin`, `İzinli`, `Var`, `Kapasite içinde`, `Mevcut`, `Bağlı`, `Doğrulandı`, `Düzeltildi`, `Açık` *(Test oturumları & Müşteri paylaşımı bağlamında)* |
| `info` | `#0369A1` / `#F0F9FF` / `#BAE6FD` | `#38BDF8` / `#0C2233` / `#163C57` | `Sürüyor`, `Çalışılıyor`, `Hazırlanıyor`, `Fikir`, `Yeni`, `Kaydedildi`, `İletişime geçildi`, `İletişim kuruldu`, `Görüşme`, `Başladı`, `İncelendi`, `Hazır — bağlanabilir`, `Açık` *(Hata kayıtları bağlamında)* |
| `warning` | `#B45309` / `#FFFBEB` / `#FDE68A` | `#FBBF24` / `#291F0B` / `#4A3611` | `Beklemede`, `Bekliyor`, `Gönderildi`, `İncelemede`, `İnceleniyor`, `Materyal gönderildi`, `Teklif`, `Teklif verildi`, `Teklif sunuldu`, `Yüksek`, `Önemli`, `Kısıtlı`, `Revizyon istendi`, `İade edildi`, `Davet edildi`, `Davet bekliyor`, `Yapılandırma bekleniyor`, `Tarife eksik`, `Eski build’e ait`, `Kısmi proje kapsamı`, `Okunmamış` |
| `danger` | `#BE123C` / `#FFF1F2` / `#FECDD3` | `#FB7185` / `#2C1118` / `#521D2B` | `Engelli`, `Acil`, `Kritik`, `Engelleyici`, `Reddedildi`, `Ret`, `Kaybedildi`, `İptal`, `İptal edildi`, `Yeniden açıldı`, `Bilinmiyor` *(Lisans riski)*, `Yok` *(İzin kaydı)*, `Kapasite aşıldı`, gecikmiş tarih vurgusu |
| `neutral` | `#475569` / `#F1F5F9` / `#CBD5E1` | `#94A3B8` / `#1D2129` / `#303644` | `Planlandı`, `Yapılacak`, `Taslak`, `Belirlendi`, `Normal`, `Düşük`, `Kapalı`, `Duraklatıldı`, `Arşiv`, `Arşivde`, `Kapatıldı`, `Emekliye ayrıldı`, `Yerini yeni sürüm aldı`, `Geri alındı`, `Çekildi`, `Tekrar`, `Geçerli değil`, `Gerekçeli muaf`, `Pasif`, `Kapasite tanımsız`, `Açık uçlu`, `Okunmuş`, `Opsiyonel` |

- **Rozet kapsanan sütun & detay etiketleri:** `Durum`, `Aşama`, `Öncelik`, `Önem`, `Sürüm durumu`, `Son karar`, `Güncel lisans`, `İzin kaydı`, `Bağlandığında`, `Güncel`, `Üyelik`, `Plan durumu`, `Tarife`, `Kanıt geçerliliği`, `Katılım`, `Müşteri paylaşımı`, `Müşteriyle paylaşım`, `Okunma durumu` ve tüm [templates/dashboard/role_sections.html](templates/dashboard/role_sections.html) + [templates/ui/inbox_table.html](templates/ui/inbox_table.html) rozetleri.

---

## 5. Global Bileşenler ve Yapısal Düzeltmeler

1. **`:first-child` Mor Sızıntısı Düzeltmesi:** [core/static/studio.css](core/static/studio.css)’teki genel `nav a:first-child` kuralı kaldırılır; aktif durum yalnızca `#sidebar nav a[aria-current="page"]` ve `.tabs a[aria-current="page"]` ile belirlenir.
2. **Sol Menü 3-Grup Mimarisi ([core/shell.py](core/shell.py) + [templates/shell/sidebar.html](templates/shell/sidebar.html)):**
   - **Üretim:** `Projeler ve görevler`, `Build ve yayın`, `Test ve kalite`, `Varlık kütüphanesi`
   - **Ticaret & Finans:** `Finans ve maliyet`, `Sözleşme ve müşteri`, `Publisher CRM`
   - **Stüdyo:** `Ekip yönetimi`, `Raporlar`, `Ayarlar`
   - `nav_groups` düz liste yapısını korur; yalnızca yetkili grupların üst başlığı `{% ifchanged group.section %}` ile görünür.
3. **Yetki-Güvenli `Ctrl+K` Komut Paleti ([templates/shell/header.html](templates/shell/header.html) + [core/static/workspace.js](core/static/workspace.js)):**
   - Üst çubukta zarif `Ara… ⌘K / Ctrl+K` tetikleyici butonu.
   - Native `<dialog id="command-palette" closedby="any">` (Safari için outside-pointer fallback’i ile), canlı Türkçe-duyarlı filtreleme, `↑/↓` + `Enter` + `Esc` klavye kontrolü.
   - **İzolasyon garantisi:** Menü öğelerini yalnızca aktif oturumun yetkili `#sidebar nav` linklerinden ve hızlı aksiyonlardan DOM üzerinden okur — müşteri/testçi oturumlarında yetkisiz sayfa asla listelenmez.
4. **Ortak `Dışa aktar ▾` Menüsü ([templates/work/page.html](templates/work/page.html)):**
   - `Haftalık kapasite`, `Lisans riskleri`, `Satış hattı`, `Bütçe ve maliyet`, `Ticari durum`, `QA raporları` ve `Yayına hazırlık` ekranlarındaki 5 ayrı indirme butonu (`CSV / PDF / XLSX / JSON / XML indir`) tek bir `<details class="export-menu">` açılır menüsünde toplanır (tüm `<a href="...">` linkleri ve `"XML indir"` metni aynen HTML’de korunur).
   - `Lisans riskleri`ndeki `CSV indir`in rastgele primary buton olması bu ortak bileşenle ortadan kalkar.
5. **Kompakt ve Açılır Filtre Çubuğu ([templates/work/page.html](templates/work/page.html)):**
   - 4 veya daha fazla filtre alanı olan listelerde (`Projeler`, `Görevler`, `Çalışma kayıtları`, `Dış giderler`, `Sözleşmeler`, `Varlık kütüphanesi`, `Denetim kayıtları`, `Satış fırsatları` vb.):
     - İlk satırda: Arama alanı (`q` / `search` varsa) + en temel 1–2 filtre + **`+ Filtreler`** (`<details class="filter-drawer">`, aktif ek filtre varsa rozetle sayı gösterir ve hata/aktif filtre varsa vurgulanır) + **`Uygula`** + aktif filtre varsa **`Temizle`**.
     - İkincil filtreler, `Sıra` ve `Sayfa boyutu` açılır panelin düzenli ızgarasında yer alır — aynı `<form method="get">` içinde kaldıkları için tüm GET parametreleri ve sayfalama %100 korunur.

---

## 6. Ekran Bazlı Tasarım Kuralları

- **Giriş Ekranı ([templates/home.html](templates/home.html)) & Hesap Doğrulama ([templates/common/confirm_account.html](templates/common/confirm_account.html)):** Sağdaki giriş formu zarif bir kart yüzeyinin (`.login-card`: `background: var(--surface)`, `border: 1px solid var(--line)`, hafif gölge) içine oturtulur; sol izometrik ada Palet A’ya göre yeniden renklendirilir.
- **Genel Bakış ([templates/dashboard.html](templates/dashboard.html)):**
  - 4 KPI kartında vektörel ikon kutusu + 1 satırlık bağlam alt bilgisi (örn. `10 projeden 6’sı aktif`, `2 geciken · 1 engelli`, `Eksik tarife: 1`).
  - `Güncel projeler`de proje kodu (`MM-CURSE`) monospace mikro-etiketi.
  - `Proje durumları` donut grafiği birbirine karışmayan semantik renkler (`active`: Zümrüt, `idea`: Gökyüzü, `planned`: Arduvaz, `paused`: Amber, `completed`: Çam/Teal, `archived`: Soluk Gri).
  - `Haftalık kapasite` bar grafiğinde Palet A uyumlu iki net seri rengi (Planlanan: Gökyüzü / Grafit, Kapasite: Zümrüt).
  - [templates/dashboard/role_sections.html](templates/dashboard/role_sections.html) içindeki tüm rozetlere `data-tone` eklenir.
- **Projeler & Build/Yayın Ekranları:** `Platformlar` / `Platform` sütunları tüm ekranlarda (`Projeler`, `Build arşivi`, `Build detayı`, `Yayın detayı`, `Yayına hazırlık`) temiz mikro-rozetler (`Steam`, `Android`, `iOS`, `Web`); `Kod` ve `Sürüm` monospace çip (`.code-chip`).
- **Hata Kayıtları & Lisans Riskleri:** `Önem` (`Kritik`/`Engelleyici` → `danger`, `Önemli` → `warning`, `Düşük` → `neutral`), `Durum` (`Açık` → `info`, `Yeniden açıldı` → `danger`, `Kapalı` → `neutral`), `Güncel lisans` (`İzinli` → `positive`, `Kısıtlı` → `warning`, `Bilinmiyor` → `danger`) ve `İzin kaydı` (`Var` → `positive`, `Yok` → `danger`).
- **Haftalık Kapasite:** `Önceki hafta / Sonraki hafta` ayrı tarih gezgini (`.week-nav`); `Doluluk (%)` sütununda ham sayıdan şablonda çizilen ince yatay ilerleme çubuğu (`≥ %100` ise `danger`, `≥ %80` ise `warning`, diğerlerinde `positive`).
- **Üyeler:** İsim yanında küçük baş harf avatarı, kompakt rol etiketi, `Üyelik` sütunu semantik rozet, e-posta monospace/soluk ton.
- **Çalışma Kayıtları:** Toplam özet satırı `2.100 dk (35,0 sa)` şeklinde okunaklı özet çubuğuna dönüştürülür.
- **Faturalandırma & Ödemeler:** `Açık alacak > 0` tutarlara amber/kalın vurgu; banka referansları (`CLONE-BNK-2026-881`) monospace etiket; tüm tutarlar sağa yaslı `monospace tabular-nums`.
- **Satış Takipleri & Satış Hattı:** Bugünü geçmiş takip tarihleri kırmızı/gecikmiş vurgulu; `"Aksiyon bekliyor"` satırları uyarı tonlu; `Satış hattı`nda `Gecikmiş > 0` ve `Aksiyon eksik > 0` hücreleri belirgin uyarı vurgulu; üst aşama kartları sızıntısız temiz grid.
- **Rapor Merkezi, Ticari & Bütçe Raporları:** `Rapor merkezi` kartlarına kategori ikonları ve zarif hover; proje seçici tablolarında sağda ince `Raporu aç →` işareti ve dengeli sütun genişliği.
- **Toplu Veri Aktarımı ([templates/common/import_data.html](templates/common/import_data.html)):** 4 karttaki 4 şablon butonu (`XLSX`, `XML`, `CSV`, `JSON`) taşmayan 2×2 düzenli grid ve tüm kartlarda alt kenara hizalı.
- **Denetim Kayıtları & Dosyalar / Varlık Kütüphanesi:** `İşlem` (`crm.create`, `crm.stage`) ve `Kayıt türü` (`opportunities`) monospace olay çipleri; dosya/varlık kategorileri sade mikro-etiketler.
- **Profil & Stüdyo Ayarları:** `Profilimi düzenle` başlık aksiyonlarında düzgün hizalı; `Stüdyo ayarları`nda White-Label vurgu rengi renk noktası önizlemeli, `Mali kayıtlar nedeniyle kilitli` ifadesi zarif kilit rozetli.
- **Diğer Tüm Ekranlar (Detay, Form, Portallar, Bildirimler, Hata Sayfaları):**
  - [templates/403.html](templates/403.html) & [templates/404.html](templates/404.html): Ortalanmış temiz hata kartı + çalışan `.btn.secondary` dönüş butonu.
  - [templates/inbox.html](templates/inbox.html) & [templates/commercial/notice.html](templates/commercial/notice.html): Kompakt arama/durum çubuğu, `Okunmuş`/`Okunmamış` `data-tone` rozetleri.
  - [templates/common/import_parties.html](templates/common/import_parties.html) & [templates/components.html](templates/components.html): Yeni kart, form ve 5 semantik rozet ailesiyle tam uyumlu.
  - Tüm detay sayfaları (`.overview`, `.work-facts`, `.project-tools`, `.tabs`) ve oluşturma/düzenleme formları (`.work-form`) yeni Palet A kart, sınır ve odak stilleriyle güncellenir.

---

## 7. Uygulama ve Doğrulama Planı

1. **Faz 1 — Temel Kimlik ve Tokenlar:** Self-hosted fontlar (`core/static/fonts/`), `core/migrations/0009_...` White-Label seçenekleri, 4-renkli `brand.html` logosu, Palet A + `data-accent` + 5 semantik ton CSS tokenları, `theme.html` & `base.html` sadeleştirmesi, `home.html` + `drawWorld` recolor + `403/404` + `confirm_account.html`.
2. **Faz 2 — Shell, Ortak Bileşenler & Genel Bakış:** `:first-child` düzeltmesi, 3-gruplu sidebar (`section`), `Ctrl+K` komut paleti, ortak `Dışa aktar ▾` (7 ekran), kompakt açılır filtre bileşeni, tek para & tarih formatı, `dashboard` (vektörel KPI ikonları + alt bilgi + donut + `role_sections.html`).
3. **Faz 3 — Tüm Modül Listeleri, Detaylar, Formlar & Portallar:** `work/table.html` & `work/page.html` zengin hücre/rozet/çip/progress-bar motoru, platform rozetleri (`Build/Yayın/Proje`), `Çalışma kayıtları` saat özeti, `Haftalık kapasite` tarih gezgini, `Toplu veri aktarımı` 2×2 şablon ızgarası, `Rapor merkezi` ikonları, `Profil & Stüdyo ayarları`, `inbox`, `components`.
4. **Doğrulama:** Cache-bust `?v=2` → `?v=3`, tam 183 test paketi (`manage.py test`), `tools/check_repository_privacy.py`, ardından yerel sunucuyu açıp tarayıcıda masaüstü + mobilde **Giriş, Genel Bakış (Açık + Koyu), Projeler, Görevler, Hata Kayıtları, Satış Hattı, Rapor Merkezi ve Detay/Ayar ekranlarının** ekran görüntüsüyle kontrolü ve en az 1 görsel ince ayar turu.
