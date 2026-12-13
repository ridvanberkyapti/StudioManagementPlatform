# Oyun Stüdyosu Yönetim Platformu

Güncel Faz 6B demosu [127.0.0.1:8008](http://127.0.0.1:8008/) adresindedir. Sentetik demo hesapları Git dışında tutulan `.env.demo-4c` dosyasında bulunur. [Yerel denetim, yeniden başlatma ve açık gereksinimler](docs/phase-6b-report.md)

## İlk yönetici ve kullanıcı davetleri

Yetkili işletim sorumlusu ilk yöneticiyi yerel konsolda `.\.venv\Scripts\python.exe manage.py bootstrap_platform` ile kurar. Sonraki kullanıcılar **Üyeler** ekranından davet edilir ve ilk parolalarını kendileri belirler. Yerel test mekanizması e-postayı bellekte tutar. [Kurulum, davet yenileme ve e-posta değişikliği](docs/phase-6a-report.md)

## Piksel · Faz 5

[İzole demoyu açın](http://127.0.0.1:8007/). Yönetici bilgileri yerel `.env.demo-4c` dosyasındaki `ADMIN_EMAIL` ve `ADMIN_PASSWORD` alanlarındadır. **Firmalar → İçe aktar** ekranında XLSX/JSON dosyasını önizleyebilir, rapor ekranlarında aynı biçimlerde indirebilirsiniz. Google girişi yapılandırıldığında etkinleşir. Bildirim e-postası varsayılan olarak kapalıdır.

Demo sunucusunu proje kökünde `.\.venv\Scripts\python.exe tools\serve_demo_5.py` ile başlatın. [Entegrasyon kurulumu ve Windows zamanlama](docs/integration-setup.md) · [Faz 5 kabul kaydı](docs/phase-5-report.md)

## Piksel · Faz 4C

[Sözleşme ve müşteri demosunu açın](http://127.0.0.1:8003/). Yerel `.env.demo-4c` dosyasında stüdyo yönetimi için `ADMIN_EMAIL` ve `ADMIN_PASSWORD`, karar verebilen müşteri için `APPROVER_*`, izleyici için `CLIENT_*` ve ikinci firma için `OTHER_CLIENT_*` alanları bulunur. Finans hesabında **Örnek Piksel Stüdyosu** seçilir. Tahsilatları incelemek için **Ticari raporlar** bölümünden bir Ay İskelesi projesini açın.

Bu bilgisayarda `studio_demo_4c` ayrı ve migrate edilmiş bir PostgreSQL veritabanıdır. Aşağıdaki komutları proje kökünde çalıştırın. Demo hazırlığı mevcut parolaları ve çekirdek örnekleri korur. Chrome senaryosu her koşuda yeni bir sentetik proje kaydeder.

```powershell
.\.venv\Scripts\python.exe tools/serve_demo_4c.py --prepare
.\.venv\Scripts\python.exe tools/serve_demo_4c.py
# Ayrı terminalde, Node'un Playwright modülüne ve yerel Chrome'a erişimi varken
.\.venv\Scripts\python.exe tools/commercial_browser_check.py
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput
```

[Ekranlar, roller, sorgu sayımları ve kabul sonuçları](docs/frontend-4c-report.md) · [Gereksinim matrisi](docs/requirements-matrix.md)

## Piksel · Faz 4B

Core ve Costing işlemleri için [yerel demoya giriş yapın](http://127.0.0.1:8002/). Yönetici e-postası ve parola bu bilgisayarda Git dışında tutulan `.env.demo-4b` dosyasının `ADMIN_EMAIL` ve `ADMIN_PASSWORD` alanlarındadır. Diğer altı rol için aynı dosyada rol adına karşılık gelen alanları kullanın. Projeler, görevler, çalışma onayı, tarifeler, dış giderler ve haftalık ekip planı gerçek PostgreSQL üzerinde çalışır.

| İşlem | Depo kökünden PowerShell komutu |
| --- | --- |
| Hazır demo şemasında sentetik hesapları ve örnekleri hazırla | `.\.venv\Scripts\python.exe tools\serve_demo_4b.py --prepare` |
| Yazılabilir demoyu başlat | `.\.venv\Scripts\python.exe tools\serve_demo_4b.py` |
| Ayrı test veritabanında tüm testler | `.\.venv\Scripts\python.exe manage.py test --keepdb --noinput` |
| Chrome senaryoları ve görüntüler | 8002 çalışırken, Node tarafından Playwright bulunabilen ikinci terminalde `.\.venv\Scripts\python.exe tools\work_browser_check.py` |

Her iki demo komutu bağlantıyı `studio_demo_4b` ile sınırlar. Yeni bir bilgisayarda önce bu adlı ayrı geliştirme veritabanını sınırlı uygulama rolüne tahsis edin ve yalnız bu hedefe `manage.py migrate` uygulayın. Bu bilgisayarda demo şeması hazırdır. Kabul koşusu 122/122 testtir. [Ekran ve yetki envanteri](docs/frontend-readiness.md) · [Kabul raporu ve görüntüler](docs/frontend-4b-report.md) · [188 gereksinim](docs/requirements-matrix.md)

## Piksel · Faz 4A inceleme ortamı

10 Aralık 2026. Giriş, yedi role özel panel, bildirim kutusu ve yönetici bileşen rehberi çalışır. PostgreSQL’de sekiz uygulama, 46 iş tablosu, 54 fiziksel tablo ve 25 proje migration’ı vardır. Faz 4A kapanışında 113/113 Django testi geçti. Chrome doğrulaması iki organizasyon ve altı ekran genişliğini kapsar.

Yerel salt okunur incelemeyi `.\.venv\Scripts\python.exe tools\serve_readonly.py` ile başlatın. [Giriş](http://127.0.0.1:8001/), [panel](http://127.0.0.1:8001/panel/), [bildirimler](http://127.0.0.1:8001/bildirimler/) ve [yönetici bileşen rehberi](http://127.0.0.1:8001/arayuz-rehberi/) aynı oturumu kullanır. Mevcut yerel demo hesabının e-posta ve parolası Git dışında tutulan `.env.demo` dosyasındadır. Normal geliştirme sunucusunun komutu aşağıdadır.

[Faz 4A kabulü ve görüntüler](docs/frontend-4a-report.md) · [Ortak sayfa yapısı](docs/frontend-architecture.md) · [Bileşen kitaplığı](docs/frontend-component-library.md)

| İşlem | Giriş noktası |
| --- | --- |
| Yerel uygulama | `.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000` ardından [giriş ekranı](http://127.0.0.1:8000/) |
| Veritabanı durumunu kontrol | `.\.venv\Scripts\python.exe manage.py migrate --check` ve `.\.venv\Scripts\python.exe manage.py check` |
| Test | `.\.venv\Scripts\python.exe manage.py test --keepdb --noinput` (test_studio_management) |
| CRM vadesi gelen bildirimleri işle | `.\.venv\Scripts\python.exe manage.py notify_followups` seçili veritabanına yazar. Otomatik zamanlayıcı ayrı işletim işidir. |
| Rapor indir | Oturum ve rapor yetkisiyle `/rapor/<org>/<rapor>.csv` veya `.pdf`. costs, receivables, readiness için project; capacity için pazartesi week; qa için project ve section (bugs/sessions/questions); licenses ve pipeline için organizasyon kapsamı. |

[Denetim ve ölçümler](docs/system-audit-report.md) · [Gereksinim matrisi](docs/requirements-matrix.md) · [Güncel devir](docs/HANDOVER.md) · [Frontend ekranları](docs/frontend-readiness.md)

ESOGÜ Bilgisayar Mühendisliği VTYS dersi, Grup B-7. Sekiz Django uygulaması toplam 46 iş tablosu içerir. [Mimari](docs/architecture.md) · [Gereksinim ve test eşleştirmesi](docs/requirements-traceability.md) · [Doğrulama sonuçları](docs/progress.md)

## Faz 2E · Varlık kütüphanesi ve Publisher CRM

`assets.services.AssetLibrary` varlık, sürüm, lisans ve proje kullanımını yönetir. `crm.services.PublisherCRM` firma/kişi, fırsat, takip ve dönüşüm işlemlerini sunar. İki servis de doğrulanmış kullanıcı ve organizasyon kimliği alır. AQ-05 ve AQ-06 sunucu tarafında yetkilendirilir. Modül ekranları Faz 4 kapsamındadır. [Assets raporu](docs/assets-technical-report.md) · [CRM raporu](docs/crm-technical-report.md)

Aşağıdaki ilk komut tekrar çalıştırılabilir demoyu iki kez çağıran entegrasyon testini çalıştırır. İkinci komut tam paketi ayrı PostgreSQL test veritabanında çalıştırır.

```powershell
.\.venv\Scripts\python.exe manage.py test crm.tests.CRMTests.test_synthetic_demo_and_evidence_snapshots --keepdb --noinput
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput
```

## Faz 2D · Build, yayın ve playtest

Yayın komutları `releases.services.ReleaseProject`, test oturumu, cevap ve hata komutları `qa.services.PlaytestProject` üzerinden çalışır. İkisi de doğrulanmış kullanıcı, organizasyon ve proje kimliği alır. AQ-03 için `releases.reports.readiness`, AQ-04 için `qa.reports.playtest_analysis` kullanılır. [Yayın teknik raporu](docs/releases-technical-report.md) · [QA teknik raporu](docs/qa-technical-report.md)

Aşağıdaki ilk komut ayrı PostgreSQL test veritabanında `seed_demo --playtest` senaryosunu tekrar çalıştırarak rapor değerlerini ve kayıtların çoğalmadığını denetler. İkinci komut önceki fazlarla birlikte tam paketi çalıştırır.

```powershell
.\.venv\Scripts\python manage.py test qa.tests.PlaytestTests.test_demo_reports_and_replay --keepdb --noinput
.\.venv\Scripts\python manage.py test --keepdb --noinput
```

## Faz 2C · Sözleşme, teslimat ve tahsilat

Ticari komutlar `contracts.services.CommercialProject(user, organization_id, project_id)` üzerinden çalışır. Her komut ilk argüman olarak bir istek kimliği alır. Aynı işlemi yeniden denerken aynı kimliği gönderin. Yetkili okuma için `contracts.queries.commercial_summary` kullanılır. [Modeller, örnek sonuçlar ve SQL](docs/contracts-technical-report.md)

Finans veya yönetici rolü, proje açılmadan müşteri avansı almak için `contracts.services.CustomerPayments(user, organization_id, client_party_id).post_payment(...)` kullanabilir. Tahsis proje kapsamındaki kaydedilmiş bir alacak üzerinden yapılır.

Ticari demoyu kalıcı geliştirme verilerini etkilemeden doğrulamak için proje kökünde aşağıdaki testi çalıştırın. Test, ayrı PostgreSQL veritabanında `seed_demo --contracts` komutunu iki kez çağırır.

```powershell
.\.venv\Scripts\python manage.py test contracts.tests.CommercialTests.test_demo_replay_and_arithmetic --keepdb --noinput
```

## Faz 2B kurulumu ve raporların çalıştırılması

Mevcut geliştirme ve test veritabanları hazırdır. Yeni bir kurulumda **her iki veritabanında** da veritabanı yöneticisi bir kez `CREATE EXTENSION IF NOT EXISTS btree_gist;` çalıştırmalıdır. Ardından uygulama hesabıyla şu komutları kullanın.

```powershell
.\.venv\Scripts\python manage.py check_db
.\.venv\Scripts\python manage.py migrate --noinput
.\.venv\Scripts\python manage.py test --keepdb --noinput
```

Sentetik maliyet örneğini bağlı geliştirme veritabanına eklemek için `.\.venv\Scripts\python manage.py seed_demo --costing` çalıştırın. Örnek tekrar çalıştırılabilir. Tarife oluşturulunca demo organizasyonunun temel para birimi kilitlenir. Sonuçları `manage.py shell` içinde okuyabilirsiniz.

```python
from core.management.commands.seed_demo import demo_id
from core.models import Membership
from costing.demo import DEMO_WEEK
from costing.reports import project_costs, weekly_capacity

admin = Membership.objects.get(pk=demo_id("member/admin"))
member = Membership.objects.get(pk=demo_id("member/member"))
project_costs(admin.user, admin.organization_id)
weekly_capacity(member.user, member.organization_id, DEMO_WEEK)
```

[Teknik rapor](docs/costing-technical-report.md) onay komutunu, SQL hesaplarını, test verilerini ve beklenen çıktıları içerir.

## Faz 2A geçişi ve demo

Önce `check_db` çıktısında `studio_management` hedefini doğrulayın. Faz 1 veritabanını yükseltmek veya yeni kuruluma aynı şemayı uygulamak için proje kökünde çalıştırın.

```powershell
.\.venv\Scripts\python manage.py check_db
.\.venv\Scripts\python manage.py migrate --noinput
.\.venv\Scripts\python manage.py showmigrations core common
.\.venv\Scripts\python manage.py test --keepdb --noinput
```

Sentetik örnekler için isteğe bağlı olarak `.\.venv\Scripts\python manage.py seed_demo` çalıştırın. Komut, bağlı veritabanında sabit UUID'lerle bir demo organizasyonu, yedi üyelik ve proje/görev/dosya/denetim örneklerini tek transaction içinde oluşturur. İkinci çalıştırma mevcut örnekleri korur. Demo kullanıcılarının oturum açılabilir parolası yoktur.

## Bu bilgisayarda geliştirmeye başlama

PostgreSQL 17.12, Windows kullanıcı profiline kuruldu. Sunucu yalnızca `127.0.0.1:5432` dinler. Veriler `%LOCALAPPDATA%\StudioManagementPlatform\PostgreSQL\17\data` dizininde kalır. Windows hizmeti ve otomatik başlatma yapılandırılmadı. Yeni bir Windows oturumunda gerekirse sunucuyu şu şekilde başlatın.

```powershell
$pgRoot = Join-Path $env:LOCALAPPDATA 'StudioManagementPlatform\PostgreSQL\17'
$pgCtl = Join-Path $pgRoot 'pgsql\bin\pg_ctl.exe'
$pgData = Join-Path $pgRoot 'data'
& $pgCtl -D $pgData status
if ($LASTEXITCODE -eq 3) { & $pgCtl -D $pgData -l (Join-Path $pgRoot 'server.log') -w start }
& (Join-Path $pgRoot 'pgsql\bin\pg_isready.exe') -h 127.0.0.1 -p 5432 -U studio_app -d studio_management
```

Proje kökünde Django bağlantısını sınayıp uygulamayı başlatın. Bu makinede başlangıç migration'ları uygulanmıştır.

```powershell
.\.venv\Scripts\python manage.py check_db
.\.venv\Scripts\python manage.py migrate --check
.\.venv\Scripts\python manage.py runserver
```

[Başlangıç sayfası](http://localhost:8000/) Bootstrap 5 yardımcı stillerini yerel static dosyasından yükler. PostgreSQL'i kontrollü kapatmak için Django sunucusunu ve diğer bağlantıları kapatıp aynı PowerShell oturumunda `& $pgCtl -D $pgData -m smart -w stop` çalıştırın.

## Roller, parolalar ve testler

| Ayar | Değer |
| --- | --- |
| Geliştirme veritabanı | `studio_management` |
| Test veritabanı | `test_studio_management` |
| Django bağlantı rolü | `studio_app` |
| Veritabanlarının sahibi | `postgres` |

Uygulama rolü iki proje veritabanına bağlanabilir ve bunların `public` şemasında migration tablolarını oluşturabilir. Veritabanı veya rol oluşturma, süper kullanıcı, replikasyon ve RLS atlama yetkileri kapalıdır. Test veritabanı önceden oluşturulduğu için Django testlerini `--keepdb` ile çalıştırın.

```powershell
.\.venv\Scripts\python manage.py check --database default
.\.venv\Scripts\python manage.py makemigrations --check --dry-run
.\.venv\Scripts\python manage.py test --keepdb --noinput
```

Django, uygulama parolasını Git dışındaki `.env` dosyasından okur. İşletim sistemi değişkenleri dosyaya göre önceliklidir. Bu makinedeki küme yöneticisinin kimlik bilgisi `$pgRoot\cluster-admin.credential.xml` içinde Windows DPAPI ile korunur. Aynı Windows hesabından yönetim gerektiğinde aşağıdaki komutlar parolayı ekrana yazmadan `psql` açar.

```powershell
try {
    $env:PGPASSWORD = (Import-Clixml -LiteralPath (Join-Path $pgRoot 'cluster-admin.credential.xml')).GetNetworkCredential().Password
    & (Join-Path $pgRoot 'pgsql\bin\psql.exe') -h 127.0.0.1 -p 5432 -U postgres -d studio_management
} finally {
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
}
```

## Yeni bir Windows makinesinde kurulum

1. Python 3.14 ve PostgreSQL 17 kurun. Bu bilgisayarda EDB'nin SHA-256 değeri doğrulanmış Windows x64 arşivi kullanıldı. Windows hizmeti ve pgAdmin istenirse etkileşimli kurucu da kullanılabilir. [PostgreSQL Windows dağıtımları](https://www.postgresql.org/download/windows/)
2. Proje kökünde sanal ortamı oluşturun. Aşağıdaki anahtar üretimi yalnızca yeni bir `.env` oluştururken çalışır.

   ```powershell
   py -3.14 -m venv .venv
   .\.venv\Scripts\python -m pip install -r requirements.txt
   if (!(Test-Path .env)) {
       Copy-Item .env.example .env
       .\.venv\Scripts\python -c "import secrets; from dotenv import set_key; set_key('.env', 'DJANGO_SECRET_KEY', secrets.token_urlsafe(54))"
   }
   ```

3. Yeni kümede PostgreSQL yöneticisi olarak `psql` açın. Aşağıdaki komutlar yeni adlar içindir. Aynı isimli bir veritabanı veya rol varsa önce sahibini ve kullanımını doğrulayın. `\password` parolayı gizli istemde alır.

   ```sql
   CREATE ROLE studio_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
   \password studio_app
   CREATE DATABASE studio_management;
   CREATE DATABASE test_studio_management;
   REVOKE ALL ON DATABASE studio_management, test_studio_management FROM PUBLIC;
   GRANT CONNECT ON DATABASE studio_management, test_studio_management TO studio_app;
   \connect studio_management
   CREATE EXTENSION IF NOT EXISTS btree_gist;
   GRANT USAGE, CREATE ON SCHEMA public TO studio_app;
   \connect test_studio_management
   CREATE EXTENSION IF NOT EXISTS btree_gist;
   GRANT USAGE, CREATE ON SCHEMA public TO studio_app;
   ```

4. Yerel `.env` dosyasına sunucu, port, veritabanı, uygulama rolü ve parolasını girin. `manage.py check_db` ile hedefi doğrulayın ve `manage.py migrate --noinput` çalıştırın. Ardından yukarıdaki test komutlarını uygulayın.
