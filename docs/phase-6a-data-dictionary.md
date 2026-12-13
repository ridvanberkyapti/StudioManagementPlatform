# Faz 6A · Onaylanan maliyet, sözleşme, lisans ve CRM alanları

Bu sözlük, V2.0'daki mantıksal adlarla PostgreSQL'deki alanların karşılığını verir. Para alanları `NUMERIC(18,2)`, kur alanları `NUMERIC(18,6)` kullanır. Dört sözlük uzlaştırması mevcut verinin ve hesaplamaların yorumunu belirler.

| Gereksinim ve tablo | Alan | Anlamı ve bütünlük kuralı |
| --- | --- | --- |
| DR-11 · `time_entries` | `work_date`, `minutes`, `approved_at` | Tarife, çalışmanın gerçekleştiği günün yarı açık geçerlilik aralığından seçilir. Snapshot onay anında yazılır. Onay tarihi ayrı tutulur. Aynı üye ve günde toplam en çok 1440 dakikadır. |
| DR-11 | `cost_snapshot` → `rate_snapshot_base` | Analizdeki mantıksal ad ve Python okuma özelliği. Fiziksel alan organizasyonun baz para birimi **/ saat** cinsinden onaylanmış tarifedir. |
| DR-11 | `cost_base` | Kaydın **toplam** baz maliyeti. Dakika × saatlik snapshot / 60, para hassasiyetinde. Örneğin 90 dakika ve saatlik 80 birim için toplam 120 birimdir. |
| DR-11 | `member_id`, `project_id`, `task_id`, `note`, `status`, `approved_by`, `request_id`, `return_reason` | Üye ve proje zorunlu. Görev ve not isteğe bağlı. Onaylayan, istek kimliği, iade gerekçesi ve durum işlem geçmişini tamamlar. Mevcut onay/düzeltme yolu korunur. |
| DR-12 · `expenses` | `project_id`, `description`, `expense_type`, `incurred_on` | Proje, açıklama, dış gider türü ve giderin gerçekleşme tarihi zorunlu. Türler `external_service`, `license`, `equipment`, `travel`, `other_external`. İç işçilik yalnızca çalışma saati kaydından maliyetlendirilir. |
| DR-12 | `currency`, `amount_original`, `fx_rate`, `fx_date`, `fx_source`, `amount_base` | Özgün döviz ve negatif olmayan tutar, pozitif kur, kur tarihi ve kaynağı. PostgreSQL baz tutarı özgün tutar × kur olarak üretir. `incurred_on` ile `fx_date` farklı amaçlara hizmet eder. |
| DR-12 | `document_ref`, `status`, `approved_by`, `void_reason` | Belge referansı isteğe bağlı. Durumlar `draft`, `approved`, `void`. Onayda onaylayan, iptalde gerekçe zorunludur. Onaylı mali değerler korunur. |
| DR-16 · `contract_versions` | `net_original`, `tax_original`, `total_original` | Sürüm dövizinde net, vergi ve **brüt toplam**. Brüt = net + vergi. Faturalandırma tavanının özgün dövizdeki dayanağı onaylı kaynağın net tutarıdır. |
| DR-16 | `currency`, `fx_rate`, `fx_date`, `fx_source`, `net_base`, `total_base` | Baz net = yuvarla(net × kur, 2). Baz brüt = yuvarla(brüt × kur, 2). Ayrı bir baz vergi alanı eklenmedi. Sürüm numarası sözleşme içinde tekildir. Gönderilmiş sürümün tutar, kapsam ve kur geçmişi korunur. |
| DR-37 · `project_assets` | `project_id`, `asset_version_id`, `purpose`, `checked_by_id`, `checked_at`, `exception_reason`, `status_at_check` | Proje + varlık sürümü tekildir. Analizdeki `checked_by` Django ilişkisidir, PostgreSQL sütunu `checked_by_id` adını taşır. Denetleyen üyelik ve saat dilimli denetim zamanı zorunlu. Amaç, kontrol anındaki durum ve varsa istisna gerekçesi kullanıma aittir. |
| DR-40 · `opportunities` | `owner_member_id`, `stage`, `previous_stage` | `identified` aşamasında atamasız kuyruğa izin verilir. `contacted`, `materials_sent`, `meeting`, `proposal` için aynı organizasyonda etkin satış veya yönetici üyeliği ve etkin hesap gerekir. `paused` önceki aşamanın kuralını taşır. Kapanışta ve sonrasında sorumlu kimliği korunur. İlk temastan önce kayıpta sorumlu isteğe bağlıdır. |

**FR-59 açık kalır.** Mevcut tavan kabul edilmiş kaynak sürümünün net tutarındadır. Biriken faturalamanın yeni revizyona devri, önceki sürümün yerini alma koşulu ve dövizler arası işlem finans onayı bekler. Bu karar DR-16'nın brüt gösterim tanımından bağımsızdır.

[Kararlar](v3-decision-register.md) · [188 gereksinimlik matris](requirements-matrix.md)
