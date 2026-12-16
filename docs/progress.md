# İlerleme kaydı · 16 Aralık 2026

## 16 Aralık 2026 · Faz 7A · Çalışma alanı

Rol bazlı menü grupları, kapsamlı toplamlar ve sınırlı önizlemeler, proje durum halkası, haftalık kapasite sütunları, proje sekmeleri ve ortak liste/form stilleri eklendi. [Tasarım ve üç Chrome görüntüsü](design-system.md) · [Bileşen davranışları](frontend-component-library.md)

İzole `test_studio_management` üzerinde `manage.py test core.test_ui core.test_phase4a core.test_work_screens common.test_center core.test_phase2a.Phase2ATests.test_scoped_access_matrix contracts.test_screens qa.test_screens crm.test_workspace integrations.test_account_decisions --keepdb --noinput` ile üç yeni regresyon dahil 55/55 geçti. Süre 22,391 sn. Chrome, salt okunur `studio_demo_4c` ile 1440 ve 390 px genişliklerde genel bakışı, proje listesini ve detayını, tema seçimini, daraltmayı, mobil menüyü ve onay iptalini doğruladı. Kontrollerde POST sayısı sıfır. Bu oturumun [yerel demosu](http://127.0.0.1:8009/) için `PIKSEL_DEMO_PORT=8009` ve `tools/serve_demo_5.py` kullanıldı.

## Faz 6B · Yerel sistem denetimi

Yetki ve audit regresyonları, sayfalama, rol pilotu, Chrome denetimi ve kurtarma tatbikatı tamamlandı. Son tam paket 171/171. İzlenebilirlik 179/188. [Sonuç ve açık maddeler](phase-6b-report.md)

## 13 Aralık 2026 · Faz 6A

Kontrollü ilk yönetici kurulumu, davet/parola belirleme, sahip doğrulamalı profil değişikliği, etkisiz proje yöneticisi uyarısı ve aşamaya bağlı CRM sorumluluğu kabul edildi. Maliyet tarifesi seçim tarihi test edildi, dört veri sözlüğü farkı uzlaştırıldı. PostgreSQL tam paketinde 168/168, 11 yeni test ve 11 gereksinim kapanışı. Kalıcı ortamda iki migration uygulandı, 46 iş tablosunun verisi korundu. [Sonuçlar ve kalan 21 gereksinim](phase-6a-report.md)

## 13 Aralık 2026 · Faz 5

Google hesabı bağlama ve giriş, commit sonrası bildirim e-postası, firma XLSX/JSON önizleme ve aktarımı, rapor indirmeleri ve Windows CRM takip komutu tamamlandı. 11 yeni testle PostgreSQL paketi 157/157 geçti. Ders entegrasyonlarının yerel kabulü ayrıca kaydedildi. V2.0 matrisinde 156/188 doğrulanmış madde var. [Testler, veri doğrulaması ve sağlayıcı bekleyen işlemler](phase-5-report.md)

## 13 Aralık 2026 · Faz 4F

Rapor, bildirim, dosya, denetim ve ayarlar ekranlarının ortak navigasyonu tamamlandı. Ayrılmış PostgreSQL veritabanında 146/146 test ve izole Chrome'da 3/3 senaryo geçti. FR-117, FR-119, FR-120 ve FR-122 kapandı. Matris 156/188 doğrulanmış gereksinim içeriyor. Kalıcı veri özeti korundu ve bekleyen migration sıfır. [Kabul kaydı ve kalan 32 madde](frontend-4f-report.md)

## 13 Aralık 2026 · Faz 4E

Varlık kütüphanesi ve Publisher CRM ekranları mevcut Piksel kabuğuna bağlandı. PostgreSQL’de 139/139 test, Chrome’da üç senaryo geçti. Gereksinim matrisinde 152/188 tam doğrulama var. [Kabul sonuçları ve açık kararlar](frontend-4e-report.md)

## 12 Aralık 2026 · Faz 4C

Ticari iş akışları ve müşteri portalı mevcut Piksel kabuğuna bağlandı. Ayrı PostgreSQL test paketine yedi ekran ve erişim testi eklendi. İzole Chrome koşusunda 240 EUR brüt, 100 EUR aktif tahsis ve 140 EUR açık alacak bağımsız hesapla karşılaştırıldı. Arşiv testinde geçersiz durum atlaması ve hata sayfalarında eksik tema seçimi düzeltildi. Kalıcı şema 25 proje migration’ında kaldı. [Nihai test süreleri, ekran görüntüleri, açık kararlar ve devir](frontend-4c-report.md)

## Faz 4B · Core ve Costing

Önceki çalışma ağacı korundu. Stüdyo, üyelik, proje, görev, süre onayı, tarife, dış gider, haftalık kapasite ve bütçe raporları Piksel kabuğunda çalışır. Test veritabanında ilk hedefli koşunun üç test kurulum hatası giderildi. Kapanış koşusu 113 önceki ve 9 yeni testle 122/122, 29,166 saniye. Chrome A–E ve ayrı işlemde yetkili stüdyo kurulumu geçti. İzole demo `studio_demo_4b` üzerinde çalışıyor. Kalıcı 54 tablonun içerik özeti tarayıcı koşuları öncesi ve sonrasında eşleşti. 46 iş tablosu, 25 proje migration’ı ve 305 indeks korundu.

48 görünümde iki tema ve altı genişlik, 18 görüntü, 19 temel ekran için SQL sayıları kaydedildi. Ana matriste 188 tekil kayıt, 158 backend ve 116 tam doğrulama var. Kapsam dışı ekranlar ve ürün kararları sonraki fazlara açık. [Kabul raporu](frontend-4b-report.md) · [Ekran envanteri](frontend-readiness.md)

## Faz 4A · Ortak Piksel arayüzü

Mevcut giriş, Canvas, üç tema ve menü tercihleri korundu. Panel ortak Django kabuğuna taşındı. Yedi rol için sorgu kapsamı, bildirim kutusu ve ortak bileşenler eklendi. Mobil menü gerçek üst çubuk yüksekliğini kullanır. 360 ve 390 px’de iki satırlı çubuk 100,5 px ölçüldü.

107 önceki ve altı yeni test ayrı PostgreSQL’de **113/113, 21,532 saniye**. Chrome ile iki organizasyon, altı genişlik, yedi rol, klavye ve form akışı geçti. 54 kalıcı tablonun içerik özeti başlangıçla eşleşti. Model farkı ve bekleyen migration sıfır. Yerel HTTP ortamında dört dağıtım uyarısı açık. Faz 4B kapsamı Core ve Costing işlem ekranlarıdır. [Ayrıntılı rapor](frontend-4a-report.md)

## Faz 3 · Sistem denetimi ve entegrasyon

phase-2e-complete tabanındaki 96 test ve 46 iş tablosu korundu. Üç yeni migration sonrası 25 proje + 15 Django migration’ı uygulanmış, bekleyen 0. İki şema uygulaması öncesinde şifreli yedek alındı. Her uygulamada 46 iş tablosunun içeriği öncesi/sonrası aynıydı. Üç migration geri/ileri kontrolü yalnız test veritabanında yapıldı.

Proje durum makinesi, arşivlenmiş projelerde INSERT/UPDATE/DELETE koruması, yetkili dizin/görev, döviz bazlı açık alacak, yedi rapor ailesinin CSV/PDF çıktısı, takip bildirimleri ve güncel kapsamlı hedefler tamamlandı. Üretilen giderin nullability farkı ve ortak video referanslarının maskeleme riski giderildi.

106 testlik ara koşu 18,203 sn sürdü. 107 testli ilk denemede yarış fixture temizliği hata verdi. Düzeltme ve paylaşım iptali regresyonu sonrası **107/107, 17,809 sn**. A–D iş akışları geçti. Normal Django check temiz, check --deploy yerel HTTP yapılandırmasında dört uyarı verdi. Yük ve tam kurtarma henüz doğrulanmadı.

188 madde tekil olarak değerlendirildi. Tam doğrulama FR 64/125, DR 40/46, NFR 2/17. 22 ekranlık envanter Faz 4 için hazır. Kaynak çelişkileri ve ürün onayı bekleyen kurallar açık tutuldu. Aşağıdaki faz kayıtları kendi tarihlerindeki sonuçları gösterir.

[Sistem denetimi](system-audit-report.md) · [Test günlüğü](integration-test-report.md) · [Gereksinim açıkları](requirements-gap-analysis.md) · [Ekranlar](frontend-readiness.md)

## Faz 2E · Assets ve Publisher CRM

Kalıcı PostgreSQL 17.12 üzerinde assets ve crm için 0001_initial ve 0002_rules uygulandı. Toplam 22 proje migration’ı, 46 mantıksal ve public şemasında 54 fiziksel tablo var. Dokuz yeni tabloda 9 PK, 59 FK, 10 UNIQUE, 7 CHECK, 2 ertelenebilir constraint trigger ve 54 indeks sayıldı. Yeni tablolarla parties üzerindeki sahiplik koruması dahil 20 yeni trigger etkin. costing_approve_time, btree_gist ve önceki 34 rd_ trigger’ı mevcut.

Önce yalnız test_studio_management üzerinde iki uygulama sıfıra alınıp dört migration yeniden uygulandı. Kalıcı şema değişikliğinden önce pg_dump -Fc arşivi bellekte alındı ve Windows kullanıcı DPAPI’si ile profil altındaki StudioManagementPlatform/backups dizinine şifreli yazıldı. Şifre çözümü özgün arşivle birebir kıyaslandı, pg_restore tüm girdileri çıktı cihazına okuyabildi. Canlı geri yükleme yapılmadı. Önceki 37 iş tablosunun UUID sıralı satır içeriklerinden türetilen özet kalıcı migration öncesi/sonrası aynı, dokuz yeni tabloda satır sayıları sıfır. Mevcut eski faz verileri korundu. Bekleyen migration ve model farkı yok, sistem kontrolü başarılı.

Ayrı test_studio_management üzerinde tam koşu `manage.py test --keepdb --noinput` ile **96/96, 9,783 saniye**. Önceki 79 teste 5 Assets, 8 CRM ve 4 bağımsız bağlantılı yarış testi eklendi. İlk doğrulamalarda AQ-05 JSONB dönüşümü düzeltildi, demo için build dosyasından ayrı sunum dosyası kullanıldı. Hata sonrası rollback testi mevcut trigger fonksiyonuyla çalıştırıldı; uygulama rolü için ek yetki gerekmedi.

Demo ayrıca test hedefinde dış transaction içinde iki kez çalıştırıldı, iki sonuç aynı ve dış işlem geri alındı. AQ-05 iki sürüm, bir güncel risk. AQ-06 bir bugünkü, bir gecikmiş takip, bir dönüşüm. Kalıcı veritabanına 2E demosu yüklenmedi. [Assets](assets-technical-report.md) · [CRM](crm-technical-report.md) · [İzlenebilirlik](requirements-traceability.md)

## Faz 2D · Build, yayın ve QA

PostgreSQL 17.12 üzerinde altı migration uygulandı. Kalıcı `studio_management` kataloğunda 37 iş tablosu doğrulandı. Sekiz yeni tabloda 8 PK, 76 FK, 12 CHECK, 19 UNIQUE kısıtı ve 65 indeks var. Özel SQL'in 34 etkin trigger'ı bulunuyor. Bekleyen migration ve model farkı sıfır. Kalıcı veritabanına playtest demosu yüklenmedi.

Son kod değişikliklerinden sonra ayrı `test_studio_management` üzerinde **79/79 test geçti** (7,492 saniye). Önceki 61 teste 16 iş akışı ve 2 bağımsız bağlantılı yarış testi eklendi. Django sistem kontrolü sorun bildirmedi. Özel SQL'in ters ve ileri kurulumunda trigger sayısı 34 → 0 → 34 oldu.

AQ-03 son demo durumunda hazırlığı engelleyen bir kritik hata gösterdi. AQ-04 iki puan için ortalama 4, iki katılımcı için bir tamamlanmış test ve bir eksik zorunlu cevap gösterdi. DR-18 dosya, build ve karma kanıtlarla doğrulandı. İlk koşularda yeni nullable dosya alanı beklentisi ve iki testin demo istek kimlikleriyle çakışması düzeltildi.

Paylaşılan hesaplar, ortak kanıtlar ve harici kopyalar için NFR-10 kısmen açık. Rıza metni ve saklama politikası V3.0 kararına, kullanıcı ekranları arayüz fazına bağlı. [Yayın teknik raporu](releases-technical-report.md) · [QA teknik raporu](qa-technical-report.md) · [Gereksinim ve test tablosu](requirements-traceability.md)

## Faz 2C · Sözleşme, teslimat, ek iş ve tahsilat

Kalıcı `studio_management` üzerinde `contracts.0001_commercial_schema`, `core.0005_commercial_schema` ve `contracts.0002_commercial_rules` uygulandı. PostgreSQL 17.12 kataloğunda 29 mantıksal iş tablosu doğrulandı. Bekleyen migration, Django sistem kontrolü hatası ve model farkı sıfır. Kalıcı veritabanındaki yeni sözleşme tablosu boş.

Ayrı `test_studio_management` üzerinde 61 test geçti. Önceki 39 test korunuyor. Faz 2A şema testi iki yeni nullable görev FK'sini de bekliyor. Yeni testler müşteri rolü ve paylaşımı, sürüm kilidi, kabul kararı, kalem toplamı, iki taraflı tahsis tavanı, ters işlem, rollback ve eşzamanlı yazmayı kapsıyor. Özel SQL migration'ı test veritabanında geri alınıp tekrar uygulandı.

Sentetik demoda 240 EUR brüt alacağa 100 EUR tahsis edildi. Aynı istek ve aynı demo ikinci kez mali etki üretmedi. Build kanıtı DR-26'yı, ticari ekranlar arayüz fazını bekliyor. İlk SQL sözdizimi ve test temizliği hataları, çözümleri ve katalog sayımları teknik rapordadır. [Faz 2C teknik raporu](contracts-technical-report.md)

## Stüdyo arayüzü

Giriş sayfası `/`, oturum gerektiren çalışma alanı `/panel/` adresindedir. Organizasyon seçimi ve çıkış CSRF korumalı POST kullanır. Panel her istekte etkin üyelikleri yeniden okur. Proje ve görev sorguları mevcut erişim yardımcılarından, maliyet ve haftalık kapasite verileri AQ-01 ve AQ-02 servislerinden gelir. Üye yalnız kendi kapasitesini görür. Proje yöneticisinin mali satırları finans yetkisine bağlıdır. Uyarılar erişilebilir gecikmiş görevlerden, kapasite aşımlarından, eksik tarifelerden ve üyeye ait okunmamış bildirimlerden hesaplanır.

Ortak şablon ve yerel Bootstrap 5.3.3 yardımcı sınıfları giriş ve panelde kullanılır. Açık, koyu ve sistem temaları desteklenir. Giriş ekranındaki izometrik sahne tarayıcıda Canvas ile çizilir. Yan menü masaüstünde daraltılır, telefonda düğmeyle açılır. Bu fazda şema değişikliği yapılmadı.

PostgreSQL test veritabanında 39/39 test geçti. Dört yeni test anonim erişimi, başarısız girişi, finans görünürlüğünü, müşteri kapsamını ve yetkisiz organizasyon geçişini kapsar. Chrome ile giriş ekranında tema seçiminin yenilemeden sonra korunması, parola görünürlüğü ve 390 piksel genişlikte yatay taşma kontrol edildi. Yerel sunucu 127.0.0.1:8000 adresinde PostgreSQL 17.12 bağlantısıyla başlatıldı. Statik dosyalar yerel geliştirme için `runserver --insecure` ile sunulur.

## Faz 2B · Maliyet ve ekip kapasitesi

**Kalıcı hedef:** PostgreSQL 17.12, `studio_management`, `studio_app`, 127.0.0.1:5432. Beş yeni tabloyla 18 mantıksal iş tablosuna ulaşıldı. Teknik tablolarla birlikte public şemasında 26 fiziksel tablo var. Uygulanan yeni migration'lar `core.0004_costing_foundation`, `costing.0001_costing_foundation`, `costing.0002_costing_rules` ve `costing.0003_decision_fields`.

| Doğrulama | Sonuç |
| --- | --- |
| Eklenti ve yetki | Başlangıçta iki veritabanında btree_gist yoktu. Uygulama rolünde veritabanı CREATE yetkisi yoktu. Yönetici iki hedefte eklentiyi kurdu. Katalogda sürüm 1.7 görüldü. Uygulama rolünde SUPERUSER, CREATEDB ve CREATEROLE kapalı kaldı. |
| Kalıcı şema | Beş costing tablosu, doğrulanmış 11 bileşik FK, GiST exclusion, etkin dokuz trigger ve PL/pgSQL `costing_approve_time` procedure'ü görüldü. Bekleyen migration ve model farkı yok. |
| Ayrı test veritabanı | `test_studio_management` üzerinde 35/35 geçti. Önceki 16 test, 14 yeni servis/bütünlük/rapor testi ve beş yeni yarış testi. Her yarış iki ayrı PostgreSQL backend PID'sinde çalıştı. |
| Özel SQL'in geri yolu | Yalnız test veritabanında costing.0002 geri alındı. İleri migration tekrar uygulanıp testler çalıştırıldı. |
| Demo | Ayrı bir test transaction'ında demo iki kez çağrıldı, rapor çıktıları alındı, transaction geri alındı. Kalıcı geliştirme veritabanına sentetik kayıt yüklenmedi. |

**Karşılaşılan engel.** Önceki oturumda otomatik onay incelemesi kullanım sınırına takıldığı için migration üretimi çalışmamıştı. Devam oturumunda dosyalar üretildi. Sandbox içindeki ilk üretim, PostgreSQL migration geçmişini okuyamadığını bildirdi. Ana sistemden bağlantı ve migration durumu ayrıca doğrulandı.

**Sonraki bağımlılıklar.** Sözleşme ve ödeme kayıtları eklendiğinde döviz kilidi genişletilecek. Diğer beş iş modülü, görevlerin sözleşme FK'leri ve web arayüzleri sonraki aşamalardadır. Tasarım kararları, SQL kodları ve ölçülen sonuçlar [ara raporda](costing-technical-report.md).

## Teslim edilen dosyalar

Başlangıçta çalışma alanında yalnızca referanslar vardı. Git deposu `main` dalıyla başlatıldı. Bu aşamadaki dosyalar yerel çalışma ağacında bulunur.

| Dosya veya dizin | Yapılan iş |
| --- | --- |
| `manage.py`, `config/` | Django komutları, PostgreSQL ayarları, uygulama kaydı, URL, ASGI ve WSGI |
| `core/models.py`, `core/migrations/0001_initial.py` | UUID tabanlı organizasyon ve e-posta ile giriş yapan özel kullanıcı |
| `common/models.py` | Soyut ortak zaman ve organizasyon modelleri |
| `core/management/commands/check_db.py` | Gerçek PostgreSQL bağlantısı için salt okunur sorgu |
| `core/tests.py` | Ana sayfa, kimlik doğrulama, e-posta kısıtı ve zaman damgaları için dört test |
| `core/`, `common/`, `costing/`, `contracts/`, `releases/`, `qa/`, `assets/`, `crm/` | Sekiz Django uygulamasının başlangıç paketleri ve migration dizinleri |
| `templates/base.html`, `templates/home.html` | Türkçe başlangıç sayfası ve Bootstrap 5 temel şablonu |
| `.env.example`, `.gitignore`, `requirements.txt`, [README](../README.md) | Ortam şablonu, Git dışlamaları, doğrudan bağımlılık sürümleri ve kurulum |
| [Mimari](architecture.md), [izlenebilirlik](requirements-traceability.md), bu kayıt | Mimari kararlar, V1.1/V2.0/sunum/ER farkları, ders teslimleri ve doğrulama sonuçları |

Yerel `.venv` Python 3.14.6 ile oluşturuldu. Django 5.2.20, psycopg 3.3.9 ve python-dotenv 1.2.4 kuruldu. Git sürümü 2.51.0.windows.2. Yerel `.env` için rastgele Django anahtarı üretildi. `.env.example` içindeki parola ve anahtar alanları boştur.

## Django sistem kontrolü ve Git

| Kontrol | Gözlenen sonuç |
| --- | --- |
| `python -m pip check` | Bağımlılık çakışması bulunmadı. |
| `python manage.py check` | 0 sorun. Bu komut tek başına veritabanı erişimini doğrulamaz. |
| `git check-ignore` | `.env` ve `.venv/` dışlanıyor, `.env.example` sürümlemeye açık. |

## Gerçek PostgreSQL bağlantısı ve migration

Kalıcı geliştirme veritabanı için bağlantı bilgisi sağlanmadı. PATH üzerinde `psql` veya `pg_isready` bulunamadı. Standart kurulum dizini görülmedi. Varsayılan `127.0.0.1:5432` adresine sandbox dışından yapılan `check_db` denemesi **zaman aşımına uğradı**. Bu adrese migration uygulanmadı.

Bağımsız doğrulama için Windows hizmeti kurmadan geçici bir PostgreSQL 17.6 kümesi başlatıldı. Sunucu yalnızca loopback arayüzünde ayrı bir port dinledi ve SCRAM parolası kullandı. Aşağıdaki sonuçlar bu kümeye aittir.

| Kontrol | Gözlenen sonuç |
| --- | --- |
| `check_db` | Gerçek SQL sorgusu PostgreSQL 17.6 ve `postgres` veritabanını döndürdü. |
| `migrate --noinput` | Boş veritabanında `core.0001_initial` dahil tüm migration'lar uygulandı. |
| `check --database default` | 0 sorun. |
| `makemigrations --check --dry-run` ve `migrate --check` | Model farkı ve bekleyen migration yok. |
| `manage.py test` | 4/4 geçti. Ayrı PostgreSQL test veritabanı oluşturuldu ve kaldırıldı. |
| Kapanış | Geçici PostgreSQL sunucusu durduruldu. |

Testler, UUID kullanıcının karma harfli e-posta ile girişini, parolanın özetlenmesini, doğrudan toplu eklemede ikinci e-postanın PostgreSQL tarafından reddini, organizasyon zaman damgalarının yeniden okumada korunmasını ve ana sayfanın sorgu yapmadan açılmasını kapsar.

## Faz 1 sonunda kalan işler

1. Kalıcı geliştirme veritabanının bağlantı değerlerini yerel ortama girip `check_db` ve `migrate` çalıştırmak. Adımlar [README](../README.md) içinde.
2. Sunumdaki FR-126–129 ve alan düzeyindeki uyuşmazlıkları ekiple netleştirmek. Yönergenin istediği V3.x, final ER ve değerlendirme çalışma kitabı için bu kararları izlemek.
3. Sonraki çekirdek adımında üyelik, firma ve proje ilişkilerini oluşturmak. Organizasyon filtresi, rol kontrolü, bileşik FK ve iki organizasyonla negatif testleri birlikte geliştirmek.
4. İş modüllerini sırayla ele almak. Mali kayıtla temel para birimini kilitlemek, gerekli karmaşık sorgular ve PL/pgSQL yordamları için iş akışlarını seçmek. Sonraki testleri PostgreSQL üzerinde sürdürmek.

## Kalıcı Windows geliştirme ortamı · 6 Aralık 2026

Faz 1 listesindeki ilk iş tamamlandı. Bu aşamada değişen proje dosyaları `.env` (yerel), `README.md` ve `docs/progress.md` oldu.

### İlk tanıda başarısız olan işlemler

| İşlem | Gözlenen sonuç |
| --- | --- |
| Kısıtlı oturumdan hizmet ve port sorgusu | Windows hizmet yöneticisi ve CIM erişimi reddetti. Denetim ana sistemde tekrarlandı. |
| Kurulum öncesi TCP bağlantısı | Ana sistemde 127.0.0.1:5432 için Winsock 10061 (bağlantı reddedildi). İlgili kurulum kaydı, hizmet, süreç ve port dinleyicisi bulunmadı. Standart sistem ve kullanıcı kurulum yollarında PostgreSQL/pgAdmin görülmedi. |
| İlk EDB indirmesi | curl bağlantısı aktarım sırasında sıfırlandı. Aynı kaynaktan Windows HTTP istemcisiyle indirme ve SHA-256 doğrulaması tamamlandı. |

Faz 1'deki zaman aşımı bu ölçümde tekrarlanmadı. O anda neden zaman aşımı kodu döndüğünü gösteren kayıt yok. Kurulum öncesinde doğrulanan engel, hedef portta bağlantıyı kabul edecek bir sunucunun bulunmamasıydı. Parola doğrulaması TCP bağlantısından sonra gerçekleşir.

### Tamamlanan kurulum ve kontroller

| İşlem | Doğrulanan sonuç |
| --- | --- |
| Kalıcı PostgreSQL | EDB Windows x64 sürümü 17.12 kuruldu. Yönetici yetkisi gerektirmeyen kullanıcı profili kurulumu seçildi. Veri dizini ve başlatma adımları [README](../README.md) içinde. |
| Ağ | Son kontrolde tek 5432 dinleyicisi 127.0.0.1 üzerindeydi. Sunucu çalışır durumda bırakıldı. |
| Rol ve kimlik bilgileri | SCRAM-SHA-256 kullanılıyor. Yerel uygulama parolası Git dışındaki `.env` dosyasında, yönetici kimlik bilgisi kullanıcı profilinde DPAPI korumasında. |
| Yetki denetimi | `pg_roles` üzerinde `rolsuper`, `rolcreatedb`, `rolcreaterole`, `rolreplication`, `rolbypassrls` değerlerinin beşi de false. SQL ile uygulama rolünün veritabanına bağlanabildiği, veritabanı düzeyinde CREATE yetkisi olmadığı ve public şemasında CREATE yetkisi bulunduğu görüldü. Her iki proje veritabanının sahibi postgres. |
| Django bağlantısı | `check_db` PostgreSQL 17.12 ve studio_management döndürdü. SQL oturumunda kullanıcı studio_app, sunucu 127.0.0.1, port 5432. `check --database default` sıfır sorun bildirdi. |
| Migration ve tablo denetimi | 16 migration uygulandı, `migrate --check` başarılı. `pg_tables` 10 tablo döndürdü. users ve organizations kimlik sütunlarının türü uuid. `django_migrations` içinde core.0001_initial mevcut. |
| Dört otomatik test | `manage.py test --keepdb --noinput --verbosity 2`, önceden ayrılmış test_studio_management üzerinde 4/4 geçti. Testler aynı sınırlı studio_app rolüyle çalıştı. |
| Kalıcılık | Aynı veri dizinindeki sunucu kontrollü biçimde durdurulup başlatıldı. Yeni sunucu oturumunda 10 tablo ve 16 migration yeniden okundu. Django bağlantısı başarılı, `makemigrations --check --dry-run` model farkı bulmadı. |

Doğrulanan tablolar: `organizations`, `users`, `users_groups`, `users_user_permissions`, `auth_group`, `auth_group_permissions`, `auth_permission`, `django_content_type`, `django_migrations`, `django_session`.

Windows hizmeti ve oturum açılışında otomatik başlatma tanımlanmadı. Sonraki oturumda PostgreSQL'i başlatmak için README'deki `pg_ctl` komutu kullanılabilir. Ürün gereksinimleri ve iş modülleriyle ilgili sonraki adımlar Faz 1 listesindeki 2–4. maddelerdir.

## Faz 2A · Core ve Common

### Tamamlanan işler

- Kalıcı PostgreSQL 17.12 üzerindeki `studio_management` veritabanına sırasıyla `core.0002_phase_2a`, `core.0003_scoped_relations`, `common.0001_phase_2a` ve `common.0002_scoped_relations_and_audit` uygulandı. Mevcut iki alan tablosu korundu.
- `pg_tables` içinde 21 public tablo görüldü. Eklenen 11 tablo memberships, parties, contacts, projects, project_platforms, project_members, tasks, files, audit_events, notifications ve idempotency_records. Migration kayıtlarının toplamı 20 oldu.
- `pg_constraint` içinde doğrulanmış 13 organizasyon FK'si ve 1 müşteri rolü FK'si, `pg_trigger` içinde etkin audit trigger'ı, `pg_indexes` içinde `audit_entity_history_idx` görüldü. Proje tutarlarının türü NUMERIC(18,2), zorunlu zaman alanlarının türü timestamptz. `check --database default` sıfır sorun, `migrate --check` başarı ve `makemigrations --check --dry-run` sıfır model farkı bildirdi.
- Ayrı `test_studio_management` üzerinde **16/16 test geçti**. Bunların dördü önceki fazdan. Yeni kontroller kısıt adlarını, nullable alanları, yetki kapsamlarını, audit dokunulmazlığını, işlemin geri alınmasını ve iki eşzamanlı isteğin tek iş etkisi üretmesini doğruladı. Sentetik demo iki çalıştırmada aynı kayıt sayılarını verdi. Kalıcı geliştirme veritabanına demo verisi yüklenmedi.
- Özel SQL migration'larının geri ve ileri SQL'i ayrı test veritabanında tek transaction içinde çalıştırıldı ve işlem sonunda geri alındı.
- Modeller `core/models.py` ve `common/models.py` içinde. Rol ve durumlar `core/choices.py`, erişim `core/access.py`, denetim ve işlem tekrarı `common/services.py`, demo `core/management/commands/seed_demo.py` içinde. [Kısıt ve test eşleştirmesi](requirements-traceability.md) alan bazındaki kabul kanıtlarını içerir.
 
### Karşılaşılan sorun

İlk test çalıştırmasında TRUNCATE denemesi, TestCase transaction'ındaki bekleyen ertelenmiş FK kontrollerine takıldı. Bu hata audit trigger'ının çalıştığını kanıtlamıyordu. Testte SQL denemesinden önce ertelenmiş kısıtlar doğrulandı. Son koşuda UPDATE, DELETE ve TRUNCATE için trigger'ın ürettiği SQLSTATE 23514 ayrı ayrı doğrulandı.

### Sonraki bağımlılıklar

Sözleşme modülünde iki görev bağlantısı, mali kayıtlarda temel döviz kilidi, dosya tüketicilerinde silme koruması ve iş olaylarında audit/bildirim entegrasyonu açık. Proje geçişleri, modül ekranları ve müşteri/testçi nesne erişimi ilgili iş akışlarıyla tamamlanacak. Kaynaklardaki açık maddeler [izlenebilirlik kaydında](requirements-traceability.md) izlenir.
