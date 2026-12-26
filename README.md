# Piksel — Oyun Stüdyosu Yönetim Platformu

**Piksel**, **Game Design Academia – Magna Mater Studio** iş birliğiyle geliştirilen; bağımsız ve orta ölçekli oyun stüdyolarının proje, ekip kapasitesi, maliyet, müşteri sözleşmesi/tahsilat, build/release kalite kapısı, playtest/QA, 2D/3D varlık kütüphanesi ve yayıncı CRM süreçlerini tek bir **PostgreSQL 17** ilişkisel veri tabanı çekirdeğinde birleştiren web platformudur.

- **Canlı Uygulama:** https://piksel-studio-platform.onrender.com/
- **Ders / Grup:** ESOGÜ Bilgisayar Mühendisliği — Veri Tabanı Yönetim Sistemleri (2026–2027 Güz), **Grup B-7**
- **Proje Ekibi:** Rıdvan Berk Yaptı (Koordinatör), Muhammed Mehmet Gökçe, Yusuf Göç

---

## Temel Mimari ve Teknik Özet

| Katman | Teknoloji | Öne Çıkan Özellikler |
|---|---|---|
| **Veri Tabanı (VTYS)** | PostgreSQL 17 (`btree_gist`) · Neon Serverless PG 17 | **54 uygulama tablosu** (46 çekirdek + 8 entegrasyon), bileşik `(organization_id, id)` tenant FK'ları, `GENERATED ALWAYS AS ... STORED`, `EXCLUDE USING gist` (`23P01`), **3 saklı yordam**, **3 görünüm**, **161 aktif tetikleyici** (77 PL/pgSQL fonksiyonu) ve **176 `RAISE EXCEPTION`** veritabanı hata koruyucusu. |
| **Uygulama (Backend)** | Python 3.12 · Django 5.2 · `psycopg 3.3.9` | 9 uygulamalı Modüler Monolit, Saf Django SSR, CSRF korumalı POST, `SELECT ... FOR UPDATE` satır kilitleme, `idempotency_records`, 9 parametreli karmaşık SQL raporu ve **197 otomatik test**. |
| **Arayüz & Stüdyo Araçları** | Django Templates · Vanilla CSS/JS · `@google/model-viewer` | Açık/Koyu tema + White-Label stüdyo vurgu renkleri, 3-gruplu sol menü, `Ctrl+K` komut paleti, 2D/3D `.glb` varlık galerisi, Unity/Unreal/Godot motor gruplama, Figma-uyumlu 24 ekranlık Oyun UI Wireframe Stüdyosu ve gerçek oyun kapakları. |
| **Harici Entegrasyonlar** | `Authlib`, `requests`, `openpyxl`, `defusedxml`, `reportlab` | Kapalı stüdyo **Google OIDC + GitHub OAuth 2.0**, çift modlu e-posta (**Brevo Port 443 HTTPS API** + yerel Mailpit SMTP), **Google Drive OAuth 2.0** (`drive.file`, Fernet şifreli token, otomatik oyun klasörleme & toplu aktarım), 5-format dışa / 4-format + Oyun Paketi (`.zip`) içe aktarım. |

---

## Uygulama Modülleri (9 Django Uygulaması)

- `core` — Çok kiracılı organizasyonlar, 7 rollü RBAC (`admin`, `finance`, `project_manager`, `member`, `sales`, `client`, `tester`), projeler ve deadline odaklı görevler.
- `costing` — Saatlik maliyet tarifeleri (`cost_rates` GiST), zaman kayıtları (`costing_approve_time`), dış giderler (`GENERATED STORED`), haftalık kapasite ve `aq01.sql` / `aq02.sql` raporları.
- `contracts` — Sürüm kontrollü sözleşmeler, teslimat kanıtları, ek iş teklifleri, Müşteri Portalı, faturalandırma, `sp_allocate_payment` ve `receivables.sql`.
- `releases` — Build arşivi, yayın kontrol listesi, `sp_mark_release_ready` kalite kapısı (`rd_gate`) ve `aq03.sql`.
- `qa` — KVKK açık rızalı Testçi Portalı, anketler, döngüsüz duplicate hata yönetimi (`WITH RECURSIVE`) ve `aq04_*.sql`.
- `assets` — Varlık kataloğu, sürümler, lisans risk denetimi ve `aq05.sql`.
- `crm` — Publisher / Co-Dev satış hattı, görüşmeler, gönderilen materyaller, tek seferlik proje dönüşümü ve `aq06.sql`.
- `common` — Token korumalı dosya kayıtları, `UPDATE/DELETE/TRUNCATE` korumalı `audit_events`, tekil bildirimler, `idempotency_records` ve 5-format rapor dışa aktarımı.
- `integrations` — Google/GitHub OAuth 2.0, Brevo HTTPS e-posta backend'i, üye aktivasyonu, Google Drive otomatik klasörleme, 2D/3D `.glb` medya, build hızlı geri bildirim, proje kapakları, UI Wireframe Stüdyosu, 4-format ve Oyun Paketi (`.zip`) içe aktarıcı.

---

## Yerel Kurulum ve Çalıştırma (Docker + PostgreSQL 17)

1. Ortam şablonunu kopyalayıp kendi yerel değerlerinizi girin:
   ```powershell
   Copy-Item .env.example .env
   ```
2. PostgreSQL 17 ve yerel e-posta yakalayıcıyı (Mailpit) başlatın:
   ```powershell
   docker compose up -d
   ```
3. Python sanal ortamını kurup bağımlılıkları yükleyin ve şemayı uygulayın:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements.txt
   .\.venv\Scripts\python.exe manage.py migrate --noinput
   ```
4. Uygulamayı başlatın:
   ```powershell
   .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
   ```

> **İlk Yönetici Oluşturma:** `.\.venv\Scripts\python.exe manage.py bootstrap_platform`
> **Canlı Sağlık Ucu:** `GET/HEAD /healthz/` (`0` veritabanı sorgusu, HTTP `200 OK`)

---

## Doğrulama, Test ve Gizlilik Denetimi

```powershell
# Django sistem ve şema kontrolleri
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py check_db

# Tam otomatik test paketi (197 test — PostgreSQL 17 üzerinde)
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput

# Depo gizlilik ve sır sızıntısı denetimi
.\.venv\Scripts\python.exe tools/check_repository_privacy.py
```

---

## Bulut Dağıtımı (Render + Neon PostgreSQL 17)

Proje kökündeki `render.yaml` ve `build.sh` dosyaları Render web servisi üzerinde `gunicorn` + `whitenoise` ile doğrudan çalışır. Gerekli ortam değişkenleri `.env.example` içinde belgelenmiştir; hiçbir parola, API anahtarı veya OAuth gizli anahtarı kaynak kod deposunda saklanmaz.
