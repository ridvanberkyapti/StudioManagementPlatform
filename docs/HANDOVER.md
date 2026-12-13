# StudioManagementPlatform · Proje devri

## 13 Aralık 2026 · Faz 6B denetimi

171/171 PostgreSQL testi, 179/188 doğrulanmış gereksinim. 46 iş tablosu ve 57 fiziksel tablo korundu. Kalıcı şema değişmedi. Ayrı ortamda RLS pilotu ve tam geri yükleme geçti. Güncel sentetik demo 8008 portundadır. Açık maddeler NFR-01, NFR-07, NFR-16 ve önceki altı politika/sağlayıcı maddesidir. [Kabul ve devir](phase-6b-report.md) · [Yük ölçümleri](phase-6b-performance.md) · [Kurtarma](phase-6b-recovery.md)

## 13 Aralık 2026 · Faz 6A devri

Yerel kabul etiketi `phase-6a-complete`. Ayrılmış PostgreSQL test veritabanında **168/168** test geçti. Kalıcı `studio_management` üzerinde 46 iş tablosu, 57 fiziksel tablo ve bekleyen sıfır migration var. 26 iş uygulaması ve 2 entegrasyon migration’ı uygulanmış durumda. 46 tablonun veri özeti korundu.

İlk yönetici için `bootstrap_platform`, yeni hesaplar için bir saatlik tek kullanımlık davet ve hesap sahibine özel doğrulamalı profil akışı kullanılabilir. Dashboard etkisiz proje yöneticisini gösterir. CRM ilk temas sonrası etkin sorumlu ister. 11 gereksinim kapandı, doğrulama **167/188**. FR-59 ve NFR-10 ürün politikası olarak açık. Dört sağlayıcı/işletim ve 15 nihai kabul maddesi bekliyor. [Kabul ve kurulum](phase-6a-report.md) · [Veri sözlüğü](phase-6a-data-dictionary.md) · [Açık satırlar](requirements-gap-analysis.md)

## 13 Aralık 2026 · Faz 5 devri

`phase-5-complete` yerel kabul etiketidir. Ayrı PostgreSQL test veritabanında 157/157 test geçti. 46 iş tablosuna ek olarak `integrations.0001_initial`, Google hesap bağı ve bildirim başına e-posta denemesi için iki teknik tablo oluşturur. Kalıcı şemada 56 fiziksel tablo, 25 önceki proje migration’ı ve bir entegrasyon migration’ı vardır. İş verisi özeti aynı kaldı.

`integrations/` Google OIDC, e-posta, firma içe aktarımı ve Excel serileştirmesini içerir. Rapor yetkisi `common/exports.py`, firma yazma işlemi mevcut CRM servisindedir. Yerel kabul imzalı test belirteçleri ve bellekte e-posta ile yapıldı. Gerçek Google/SMTP doğrulaması, zamanlanmış görevin işletime alınması ve harici dosya sağlayıcısı kararı açıktır. İzole demo portu 8007. [Kabul, ekranlar ve 32 açık madde](phase-5-report.md) · [Kurulum](integration-setup.md)

## 13 Aralık 2026 · Faz 4F devri

Rapor merkezi, bildirimler, dosya bağlantıları, denetim ve ayarlar Piksel kabuğuna bağlıdır. Raporlar modül servislerine gider. Bildirim detayı hedefin güncel yetkisini, dosya kütüphanesi müşterinin kanıt paylaşımını ve testçinin etkin katılımını denetler. Denetim ekranı yönetici ve finans rolünde salt okunurdur.

Teslim etiketi `phase-4f-complete`. Gerçek PostgreSQL üzerinde 146/146 test ve izole Chrome'da 3/3 senaryo geçti. 156/188 gereksinim doğrulandı. Kalıcı veri özeti Faz 4E ile aynı. Katalogda 46 iş tablosu ve 25 proje migration'ı var, bekleyen migration sıfır. Demo adresi [127.0.0.1:8006](http://127.0.0.1:8006/), veri hedefi `studio_demo_4c`. [Başlatma komutları, ekran kanıtları ve kalan 32 gereksinim](frontend-4f-report.md)

## 13 Aralık 2026 · Faz 4E devri

Katalog, sürüm, lisans ve proje kullanım ekranları `assets/screens.py`; firma, kişi, fırsat, materyal, takip ve satış hattı ekranları `crm/screens.py` içindedir. PostgreSQL servisleri ve AQ-05/AQ-06 kullanılır. Kapsam FR-92–114 ve DR-34–42. Kaynak farkları FR-106, DR-37 ve DR-40’ta devam eder.

Teslim etiketi `phase-4e-complete`. Ayrılmış PostgreSQL test veritabanında 139/139 test, izole demoda 3/3 Chrome senaryosu geçti. 152/188 tam doğrulama var. Kalıcı veri özeti Faz 4D ile aynı, bekleyen migration sıfır. Demo portu 8005, yazma hedefi `studio_demo_4c`. [Faz 4E kabul kaydı, örnekler ve çalıştırma komutları](frontend-4e-report.md)

## 12 Aralık 2026 · Faz 4D devri

Build arşivi, yayın kontrol listesi, QA oturumları, anketler, hata takibi ve testçi portalı mevcut hizmetlere bağlıdır. Yetkili proje raporları AQ-03 ve AQ-04 üzerinden çalışır. URL’ler `releases/urls.py`, ekranlar `releases/screens.py`, `qa/screens.py` ve `qa/report_views.py` içindedir. Taslak soru düzenlemesi mevcut işlem, audit ve PostgreSQL soru kilidini kullanır.

Yerel teslim etiketi `phase-4d-complete`. Önceki 129 test ile beş yeni HTTP testi PostgreSQL’de geçti. Üç Chrome senaryosu yazılabilir `studio_demo_4c` veritabanında çalıştı. 8004 sunucusunun oturum çerezleri ayrıdır. 46 iş tablosu, 25 proje migration’ı ve kalıcı veri özeti korundu. Güncel tam doğrulama 140/188. Yeni oturum rıza sürümü ve saklama kararları için NFR-10’u açık tutmalıdır. [Kabul, çalıştırma ve kanıt](frontend-4d-report.md) · [Ekranlar](frontend-readiness.md) · [Açık maddeler](requirements-gap-analysis.md)

## 12 Aralık 2026 · Faz 4C devri

Teslim başlangıcı `phase-4b-complete`, teslim etiketi `phase-4c-complete`. `git rev-parse phase-4c-complete` yerel kapanış commit’ini verir. Ticari modülün 43 URL tanımı `contracts/urls.py` içinde. Firma, proje ataması, karar yetkisi ve güncel kanıt paylaşımı `contracts/workspace.py` ve `contracts/queries.py` üzerinden denetlenir. Yeni oturum önce senaryo sonuçlarını ve açık kararları okumalıdır. [Faz 4C kabulü](frontend-4c-report.md)

Kalıcı şema 46 iş tablosu, 54 fiziksel tablo, 25 proje migration’ı ve 305 indeks içerir. Test hedefi `test_studio_management`, yazılabilir tarayıcı hedefi `studio_demo_4c`. Yerel 8003 ve giriş bilgileri için [çalıştırma komutları](../README.md). 188 gereksinimin 127’si uygulanabilir katmanlarda doğrulandı. Sıradaki faz 4D için başlangıç noktası ilgili Release ve QA servisleri, mevcut Piksel kabuğu ve [ekran envanteridir](frontend-readiness.md).

## 10 Aralık 2026 · Faz 4B devri

`phase-4b-complete` yerel teslim etiketidir. `git rev-parse HEAD phase-4b-complete` ve `git status --short --branch` ile teslimi denetleyin. Kabul 122/122 PostgreSQL testi, 5 Chrome iş akışı ve izole kurulum senaryosu, 48 ekran/akış görünümü, 18 görüntü. 46 iş tablosu, 54 fiziksel tablo, 25 proje migration’ı ve 305 indeks var. Matrisin 188 satırından 158’i backend, 116’sı tüm uygulanabilir katmanlarda doğrulanmıştır.

Yazılabilir yerel [demoda](http://127.0.0.1:8002/) hesaplar `.env.demo-4b` içindedir. 8000/8001 önceki inceleme sunucularıdır. Gelecek oturum `core/work_urls.py`, `core/workspace.py`, modül form ve view dosyaları ve `core/test_work_screens.py` ile başlayabilir. Diğer modüller için mevcut Piksel kabuğunu, rol kontrollerini ve servis komutlarını kullanın. Bir sonraki geliştirme Faz 4C’dir. [Komutlar](../README.md) · [Kabul ve açık politikalar](frontend-4b-report.md) · [Yol envanteri](frontend-readiness.md)

## Faz 4A kapanış kaydı

**10 Aralık 2026 · Faz 4A.** Devralırken `git rev-parse HEAD phase-4a-complete` ve `git status --short --branch` ile sürümü doğrula. Yerel inceleme için `tools/serve_readonly.py` ve [giriş ekranı](http://127.0.0.1:8001/) kullanılır. Giriş bilgileri yalnız yerel `.env.demo` dosyasındadır.

Çalışma alanı şablonunu, yedi rolün panelini, bildirim listesini ve yönetici rehberini kullan. İki organizasyonlu tarayıcı verisini sadece ayrılmış test veritabanında oluştur. 113/113 Django testi geçti. 46 iş tablosu, 54 fiziksel tablo, 25 proje migration’ı ve 188 gereksinim var. 158 backend ve 106 tam doğrulama sürüyor. Üretim HTTPS, işletim ve ürün kararları açık. [Kabul kanıtı ve 21 görüntü](frontend-4a-report.md) · [Ortak yapı](frontend-architecture.md) · [22 ekranın envanteri](frontend-readiness.md).

## 8 Aralık 2026 · Faz 3 kapanışı

Sekiz Django uygulaması, 46 iş tablosu, 54 fiziksel tablo, 25 proje + 15 Django migration’ı. Nihai PostgreSQL test koşusu 107/107, 17,809 saniye. 188 gereksinimin her biri kaynak, servis, kısıt, test ve katman durumuna bağlı. 82 satırda ekran, entegrasyon, işletim, kısmi doğrulama, kaynak veya ürün kararı açık. Arşivlenmiş projede iş yazma ve silme engellenir. Ticari alacak ve dışa aktarma, takip bildirimleri ve nesneye yetkili geçiş hazır.

Başlangıç bağlantıları: [teknik sonuçlar ve komutlar](system-audit-report.md), [katalog ve şifreli yedekler](database-integrity-report.md), [matris](requirements-matrix.md), [güvenlik](security-audit-report.md), [entegrasyon](integration-test-report.md), [ürün kararları](v3-decision-register.md), [Faz 4’ün 22 ekranı](frontend-readiness.md). Kalıcı veritabanında demo çalıştırmadan ve önceki migration’ları geri almadan doğrula. Günlük yedek, tam izole restore ve üretim dağıtımı ileri faz işidir.

## Faz 2E kapanışı ve yeni başlangıç noktası

Yerel Git etiketi `phase-2e-complete` bu teslimi, `phase-2d-complete` önceki 37 tabloluk başlangıcı gösterir. Yeni oturumda `git rev-parse HEAD phase-2e-complete` ve `git status --short --branch` ile konumu kontrol edin. Sekiz uygulamada 46 iş tablosu, PostgreSQL public şemasında 54 fiziksel tablo ve 22 proje migration’ı vardır. İki yeni uygulamanın her birinde 0001_initial ve 0002_rules bulunur. Dokuz yeni tabloda kalıcı veri sayısı sıfırdır. Ayrı test veritabanında 96/96 geçti. Sonraki faz tüm FR/DR/NFR ve veri mimarisi denetimidir; Faz 3 henüz başlatılmadı.

| Yeni uygulama | DR | Şema | Giriş noktası |
| --- | --- | --- | --- |
| assets | 34–39 | assets, asset_versions, asset_licenses, project_assets, tags, asset_tags | AssetLibrary, license_risks (AQ-05) |
| crm | 40–42 | opportunities, activities, opportunity_materials | PublisherCRM, pipeline (AQ-06) |

Faz 2E yetki matrisi, ek alanlar ve V3.0 kararları, eşzamanlılık kanıtları ve test komutları [Assets raporu](assets-technical-report.md), [CRM raporu](crm-technical-report.md) ve [kabul kaydında](progress.md). Kapsamlı ekranlar, NFR-10’un açık bölümleri ve yedekten ayrı bir ortama gerçek geri yükleme tatbikatı ileriki fazlara kalır. Aşağıdaki Faz 2D envanteri, test sayıları ve plan o teslimin tarihsel kaydıdır.

### Şema geri dönüşü ve yedek

Kapanış yedeği Windows kullanıcı profilinde `%LOCALAPPDATA%\StudioManagementPlatform\backups\pre-phase-2e-20261207-204713.dump.dpapi` içindedir. Aynı Windows kullanıcısının DPAPI anahtarına bağlıdır. Git etiketi uygulama kaynaklarını taşır. Veriyi yeni makineye aktarmak ayrı bir işletim işlemidir.

Geri dönüş gerekirse önce yazmaları durdurup dokuz yeni tablonun doluluğunu ve sonraki migration bağımlılıklarını kontrol edin. Faz 2E verisi oluşmuşsa kopyasını almadan uygulamaları zero hedefine döndürmek veri kaybettirir. Test veritabanında denenmiş sıra CRM zero, Assets zero ve ardından tüm grafiğe migrate şeklindedir. Kalıcı veritabanında geri alma denenmedi. Faz 2D yedeğini kullanırken şifreyi aynı kullanıcı bağlamında DPAPI CurrentUser ile bellekte çözün. Custom-format arşivi pg_restore ile btree_gist hazırlanmış ayrı bir hedefe geri yükleyip şema ve veri kontrolleri tamamlandıktan sonra hedef değişimini planlayın. Arşivin tamamen okunabildiği doğrulandı; ayrı sunucuya gerçek geri yükleme tatbikatı Faz 6 kapsamındadır.

## Faz 2D’de ilk oturum ve aktarım durumu

1. Proje kökünü açın. Bu bilgisayardaki konum `C:\Users\pc\Desktop\StudioManagementPlatform`. [AGENTS.md](../AGENTS.md), [kaynak ve test eşleştirmesi](requirements-traceability.md), ardından çalışacağınız modülün teknik raporunu okuyun.
2. Yerel Git deposunda Faz 2D başlangıç noktası `phase-2d-complete` etiketidir. `git show --stat phase-2d-complete` ile kapsanan dosyaları, `git status --short --branch` ile güncel çalışma durumunu inceleyin.
3. Kaynak kodu, SQL, testler, teknik belgeler ve 11 ER diyagramı commit kapsamındadır. Kişisel bilgi içeren iki gereksinim analizi, ilk sunum ve proje yönergesinin asılları yalnızca yerel docs/reference klasöründe tutulur. Başka makinede bu belgeler için yetkili erişim gerekir. .env, .env.demo ve sanal ortam Git kapsamı dışındadır. Bağlantı bilgilerini hedef ortamda güvenli kanaldan sağlayın. PostgreSQL verileri ayrı taşınır.
4. Aşağıdaki salt okunur başlangıç kontrollerini çalıştırın. Yeni ortamın veri ve test veritabanları eksikse önce [kurulum adımlarını](../README.md) uygulayın. Geliştirme verilerinin taşınması isteniyorsa ayrı bir PostgreSQL yedek/geri yükleme işlemi planlayın.

## Kanıt düzeyi ve kilometre taşları

Bu devirde PostgreSQL'e salt okunur transaction ile bağlanıldı. Kalıcı studio_management sürümü **17.12**, 37 iş tablosu, btree_gist eklentisi ve aşağıdaki migration kayıtları doğrulandı. Test kaynaklarında **79 test yöntemi** sayıldı. Son tam koşu Faz 2D kapanışında ayrı test_studio_management üzerinde **79/79**, 7,492 saniyeydi. Devir sırasında veritabanını değiştirmeme talebi nedeniyle test, seed ve migrate uygulanmadı. [Koşu kaydı](progress.md)

| Aşama | Teslim edilen ve doğrulanan |
| --- | --- |
| Faz 1 | Windows geliştirme ortamı, sanal ortam, sekiz Django paketi, ortam değişkenleriyle PostgreSQL, ilk migration öncesinde UUID kullanıcı modeli, organizasyon ve ortak model tabanı. Kalıcı geliştirme/test veritabanları ayrı. 4 başlangıç testi. |
| Faz 2A | Core ve Common tamamlanınca 13 iş tablosu. Firma, kişi, üyelik, proje, görev, dosya, audit, bildirim ve idempotency. Organizasyon/proje güvenliği ve sentetik seed. Toplam 16 test. |
| Faz 2B | Beş maliyet/kapasite tablosu ile 18 tablo. PostgreSQL zaman onay procedure'ü, mali snapshot, kur kilidi, yarış kontrolleri, AQ-01 ve AQ-02. Toplam 35 test. |
| Temel arayüz | Oturum açma ve role göre panel, tema, CSRF korumalı organizasyon değiştirme/çıkış, erişim testleri. Dört ek test ile toplam 39. |
| Faz 2C | On bir ticari tablo ile 29 tablo. Sözleşme ve teklif sürümü, müşteri kararı, kanıt, alacak, ödeme ve ters tahsis. İki görev FK'si eklendi. Toplam 61 test. |
| Faz 2D | Sekiz build/yayın/QA tablosu ile 37 tablo. Hazırlık kontrolü, tester rızası, hata geçmişi, müşteri teslimatında build kanıtı, AQ-03 ve AQ-04. Toplam 79 test. |

## Mimari ve 37 iş tablosu

Tek Django dağıtımı, tek PostgreSQL ve uygulama başına migration geçmişi vardır. Yerel sanal ortamda Python 3.14.6; [bağımlılık sabitlemeleri](../requirements.txt) Django 5.2.20, psycopg[binary] 3.3.9 ve python-dotenv 1.2.4. Django auth, contenttypes, sessions ve migration kayıtları teknik tablolardır. Aşağıda DR numaraları her satırda soldan sağa ilerler.

| Uygulama | DR | Mevcut tablolar |
| --- | --- | --- |
| core (9) | 01–09 | organizations, users, memberships, parties, contacts, projects, project_platforms, project_members, tasks |
| costing (5) | 10–14 | cost_rates, time_entries, expenses, capacity_weeks, allocations |
| contracts (11) | 15–25 | contracts, contract_versions, deliverables, deliverable_submissions, change_requests, change_quotes, quote_items, decisions, billing_items, payments, payment_allocations |
| releases (3) | 26–28 | builds, releases, release_checks |
| qa (5) | 29–33 | test_sessions, test_participants, questions, responses, bugs |
| assets (0) | 34–39 | Uygulama paketi hazır. Altı iş tablosu Faz 2E kapsamında. |
| crm (0) | 40–42 | Uygulama paketi hazır. Üç iş tablosu Faz 2E kapsamında. |
| common (4) | 43–46 | files, audit_events, notifications, idempotency_records |

UUID ve zaman damgaları ortak tabandan gelir. Global kullanıcı ve organizasyon dışında 35 tablo organizasyona bağlıdır. Şema FK'leri veri tutarlılığını, sunucu tarafı rol ve proje kapsamları erişimi sağlar. AUTH_USER_MODEL ilk migration'dan itibaren core.User; e-posta harf duyarsız tekildir. Kimlik doğrulamada Django'nun parola özeti kullanılır.

## Kod haritası ve işlem yolları

| Giriş noktası | İş akışı ve korunacak davranış |
| --- | --- |
| [Core erişimi](../core/access.py), [modeller](../core/models.py) | require_membership, project_summaries, accessible_tasks, client_project_ids, financial_projects. Aktif üyelikten sonra rol, proje, firma, client_viewer/client_approver ve finance_access denetlenir. Kullanıcı birden çok organizasyona üye olabilir. |
| [Common](../common/services.py) | execute_once, istek yükünün SHA-256 özetini ve sonucu saklar. Aynı anahtar farklı içerikle gelirse PayloadConflict. audit_history yönetici/finans kapsamındadır. Dosyalar harici bağlantı ve metadata taşır; yeni build/QA kanıtlarında proje kapsamı gerekir. |
| [Maliyet servisleri](../costing/services.py) | set_rate, save_time, submit_time, save_expense, decide, set_capacity, set_allocation. Üye kendi saatini girer. Onay çalışma tarihindeki saatlik tarifeyi sabitler; toplam dakika/60 × saatlik tarife. Onaylı süre düzeltmesi gerekçe ve audit ister. Gider iptali, döviz kilidi, kapasite aşımı gerekçesi korunur. |
| [Ticari servisler](../contracts/services.py), [okuma](../contracts/queries.py) | CommercialProject üzerinden sözleşme/sürüm, teslimat/gönderim, talep/teklif, karar, alacak ve tahsis. CustomerPayments ile proje açılmadan müşteri avansı. Ticari kaynak tekil, alacak ready öncesinde teslimat kabul edilmiş olmalı. Tahsis aynı müşteri ve özgün para biriminde; iki ayrı aktif toplam ödeme ve alacak tavanlarını aşamaz. Düzeltme gerekçeli ters işlemle yapılır. |
| [Yayın servisleri](../releases/services.py) | ReleaseProject dosya/build kaydeder, adayı ve checklist'i yönetir. Eksik zorunlu kontrol, geçersiz/eski kanıt veya açık kritik/bloker hata ready'yi engeller. Yeni kritik hata hazır yayını aynı transaction'da preparing yapar. Released kaydı düzeltmek için gerekçeli yeni yayın açılır. |
| [QA servisleri](../qa/services.py), [gizlilik](../qa/privacy.py) | PlaytestProject oturum, davet, rızalı başlama, soru/cevap, tamamlama ve bug yaşam döngüsünü yönetir. Bildirilen, düzeltilen ve doğrulanan build ayrı tutulur. Duplicate zinciri döngü oluşturamaz. anonymize_external_tester açık talep üzerine tek organizasyondaki uygun testçi hesabını maskeler. |
| [Demo komutu](../core/management/commands/seed_demo.py) | seed_demo temel sentetik örnekleri kurar. --costing, --contracts, --playtest ilgili örnekleri ekler. Komut bağlı veritabanına yazar. Önce ayrılmış test ortamında tekrarlanabilirliği doğrulayın. Kapanışta kalıcı veritabanına 2C/2D demosu yüklenmedi. |

### PostgreSQL ve ileri sorgular

- Core/Common bileşik organizasyon FK'leri ve müşteri proje rolü kısıtları başka organizasyona yanlış referansı engeller. Audit UPDATE/DELETE/TRUNCATE'a kapalıdır. Bildirim alıcı + olay anahtarı, idempotency aktör + işlem + istek kimliği ile tekildir. [Core SQL](../core/migrations/0003_scoped_relations.py) · [Common SQL](../common/migrations/0002_scoped_relations_and_audit.py)
- Costing, [başlangıç, bitiş) tarifelerinde btree_gist exclusion kullanır. Üye satırı kilidi 1.440 dakika/gün ve kapasite toplamlarını korur. Gerçek PL/pgSQL procedure `costing_approve_time(org, actor, entry, request)` Django'dan CALL ile çağrılır. costing_decisions görünümünün INSTEAD OF trigger'ı karar, audit ve idempotency'yi atomik işler. [Costing SQL](../costing/migrations/sql/) · [Teknik rapor](costing-technical-report.md)
- Contracts, sürüm başına tek bekleyen gönderimi kısmi benzersiz indeksle korur. Karar tek hedeflidir ve teslimatta son gönderime bağlanır. Organizasyon, ödeme ve alacak kilitleri fazla tahsisi önler. Kabul edilmiş veya gönderilmiş mali geçmiş normal güncellemeye kapalıdır. [Contracts SQL](../contracts/migrations/sql/) · [Teknik rapor](contracts-technical-report.md)
- Release/QA için rd_gate hem rapor hem geçiş tarafından çağrılır. Hata, aday, dosya ve checklist değişimleri gate'i yeniden değerlendirir. Oturum açılınca soru yapısı kilitlenir. PostgreSQL cevap türü/oturum eşleşmesini, 1–5 aralığını, izinli geçişleri ve döngüsüz duplicate bağlantısını denetler. DR-18 dosya, build veya ikisini kabul eder; müşteriye açılan tüm kanıtların güncel görünürlüğü kontrol edilir. [Ortak SQL ve ters dosyalar](../qa/migrations/sql/) · [Yayın raporu](releases-technical-report.md) · [QA raporu](qa-technical-report.md)
- Servisler iç içe işlemlerde de rollback sınırını korur. Yeni bir komut eklerken audit'e eski/yeni durum ve gerekçeyi yazın; kişisel yorum, video URL'si veya sır yazmayın. on_commit bildirimleri işlem başarıyla bitince çalışır. Callback'ten önce süreç durursa bildirim kaybolabilir. Veritabanı sahibi rolüne ham SQL erişimi olan kişiyle uygulamanın son kullanıcı güven sınırı ayrıdır.

| Sorgu | Çağıran servis ve kontrol örneği |
| --- | --- |
| AQ-01 proje maliyet/bütçe | [project_costs](../costing/reports.py), [SQL](../costing/sql/aq01.sql). İşçilik ve gider ayrı gruplanır. Bekleyen/eksik tarifeli kayıtlar sayılır. |
| AQ-02 haftalık kapasite | weekly_capacity, [SQL](../costing/sql/aq02.sql). Plan, kapasite, aşım ve görev tahmini ayrı hesaplanır. Eksik kapasite korunur. |
| AQ-03 yayın hazırlığı | [readiness](../releases/reports.py), [SQL](../releases/sql/aq03.sql). Zorunlu/done/waived/eksik/eski kanıtlar ve açık severity sayıları. Demoda checklist tamamken 1 critical yayını engeller. |
| AQ-04 playtest/hata | [playtest_analysis ve compare_ratings](../qa/reports.py), [SQL](../qa/sql/). Oturum, soru ve cihaz/build düzeyleri ayrı. Demo puanları 5 ve 3, ortalama 4, örneklem 2; bir zorunlu metin cevabı eksik. |

### Migration geçmişi

Aşağıdaki adlar uygulama içindeki sıradır; uygulamalar arası kurulum Django bağımlılık grafiğini izler. Tüm grafiği migrate edin. Örneğin yalnız releases uygulamasını taşımak QA ve ticari kanıt kurallarını kurmaz.

| Uygulama | Uygulanmış migration'lar |
| --- | --- |
| core | 0001_initial → 0002_phase_2a → 0003_scoped_relations → 0004_costing_foundation → 0005_commercial_schema |
| common | 0001_phase_2a → 0002_scoped_relations_and_audit → 0003_release_qa_schema |
| costing | 0001_costing_foundation → 0002_costing_rules → 0003_decision_fields |
| contracts | 0001_commercial_schema → 0002_commercial_rules → 0003_release_qa_schema |
| releases | 0001_release_qa_schema |
| qa | 0001_release_qa_schema → 0002_release_qa_schema → 0003_release_qa_rules |
| Django | contenttypes 2, auth 12, sessions 1 |

Faz 2C görev–teslimat/ek iş FK'lerini, Faz 2D teslimat–build FK'sini kapattı. Son özel SQL migration'ının test veritabanında geri ve ileri uygulanmasında etkin rd_ trigger sayısı 34 → 0 → 34 oldu. Katalogda sekiz 2D tablosu için 76 FK, 12 CHECK, 8 PK, 19 UNIQUE ve 65 indeks raporlandı. Bunlar o sekiz tabloya ait sayılardır. Canlı build-only gönderimler varsa eski zorunlu dosya şemasına dönüş veri planı gerektirir.

## Test envanteri ve mevcut arayüz

| Test kaynağı | Sayı | Kanıt |
| --- | ---: | --- |
| core/tests.py | 4 | UUID kullanıcı, e-posta tekilliği, organizasyon ve altyapı |
| core/test_phase2a.py + common/tests.py | 11 + 1 | Katalog, bileşik FK, erişim, append-only audit ve yarışan istek |
| costing/tests.py + costing/test_concurrency.py | 14 + 5 | Snapshot, kur, süre, kapasite, SQL raporları ve bağımsız bağlantılar |
| core/test_ui.py | 4 | Giriş/panel, rol ve organizasyon erişimi |
| contracts/tests.py + contracts/test_concurrency.py | 19 + 3 | Müşteri görünürlüğü, sürüm, kanıt, fatura, ödeme, tahsis, yarış |
| qa/tests.py + releases/test_concurrency.py | 16 + 2 | Rıza, maskeleme, oturum, gate, rapor, eski kanıt, hazır/critical ve duplicate yarışları |

[URL yapılandırması](../config/urls.py) dört rota içerir. Giriş /, oturum gerektiren panel /panel/, organizasyon seçimi /organizasyon/<uuid>/ ve çıkış /cikis/. [View'lar](../core/views.py) güncel üyeliği çözer; proje/görev özetleri, AQ-01/AQ-02 ve uyarılar rol bazında süzülür. [Şablonlar](../templates/) ve [yerel statik dosyalar](../core/static/) ortak layout, daraltılabilir navigasyon, profil ve tema seçimini taşır. base.html yerel Bootstrap yardımcı CSS'sini yükler. piksel-theme tercihi localStorage'dan CSS yüklenmeden okunur. Tam modül ekranları ve müşteri/testçi self-servis arayüzleri ileride yapılacak.

## Kaynak farkları, kararlar ve açık kapsam

Yönerge ders teslimlerini, V2.0 ürün kapsamını belirler. [İzlenebilirlik kaydında](requirements-traceability.md) kaynak sürümleri, ER farkları ve test adları bulunur. Aynı dosyadaki eski faz notlarını en son fazın güncellemesiyle birlikte okuyun.

- V1.1 45 tablo, V2.0 46 tablo öngörür. Ayrı ve değişmez teslimat gönderimi DR-18 olarak eklenmiştir. V2.0 FR-01–125 ve NFR-01–17 içerir. Sunum 129 FR der; FR-126–129'un metni bilinmiyor. Sunumdaki 100 satır sınırı ve entegrasyon örneklerinin ürün kabulünü ayrıca kaydedin.
- Şekil 5.2 ortak alanların hepsini her kutuda göstermez. Global kullanıcı/organizasyon istisnasını V2.0'dan alın. FR-23'teki sahipsiz aktif proje uyarısı ile DR-06'nın zorunlu yöneticisi arasındaki fark açıktır.
- Şekil 5.3'te rate_snapshot_base saatlik, cost_base toplamdır; DR-11 cost_snapshot Python okuma adı olarak korunur. return_reason, incurred_on, void_reason ve expense_type kaynakları birleştirilmiştir. Gider türleri ve onaylı kayıtta tarih/proje düzeltme politikası V3.0 değerlendirmesindedir.
- Şekil 5.4/a sözleşmede doğrudan müşteri ve sürümde net/vergi gösterir. Uygulama proje müşterisini bileşik FK ile sözleşmede korur; brüt = net + vergi. FR-59 sınırı kabul edilmiş ticari kaynak başınadır. Birbirini izleyen kabul edilmiş sürümlerin ortak sözleşme tavanı ve teklif toplamının vergisel yorumu ürün kararı bekler.
- Şekil 5.5–5.6 ile birlikte okunan DR-26–33'e ek teknik alanlar vardır: dosya projesi, düzeltme yayını bağlantısı/gerekçesi, stale işareti, cevap oturumu ve hata projesi. Ready için resolved hata doğrulanana kadar açık kabul edilir. Benzer test koşulu için soru, amaç, yönerge, platform ve cihaz eşleşmesi aranır. Bu yorumları V3.0'da teyit edin.
- **Açık iş gereksinimleri:** FR-92–102 / DR-34–39 Assets; FR-103–114 / DR-40–42 CRM. FR-103/104'teki firma/kişi temeli Core'da vardır. DR-18 artık test edilmiştir. FR-18 genel proje geçişleri, FR-23 uyarı yorumu ve FR-25–29 görev davranışlarının tüm giriş noktaları Faz 3'te denetlenmeli. FR-63'ün sunucu kapsamı hazır, portal ekranı açık. FR-119'un kalan raporları, FR-120 CSV/PDF çıktıları, FR-121–122 bildirim kapsamı ve ilgili ayrıntıya yönlendirme tamamlanacak. FR-123–125 korumaları yeni tüketicilerde de doğrulanmalı.
- **NFR-10 kısmen tamamlandı:** Davet rıza oluşturmaz; doğrulanmış testçi açıkça başlatır. Tek organizasyondaki uygun hesabın maskeleme akışı testlidir. Paylaşılan hesaplar, ortak video kanıtı, harici dosya kopyaları, saklama süresi, imha sorumluluğu ve rıza metninin sürümü için karar gerekir. Harici URL'nin portalda gizlenmesi dış depodaki erişimi kendiliğinden sonlandırmaz.
- **Diğer NFR'ler:** NFR-01–04 için indeks ve kilitler mevcut; kapsamlı sayfalama, yük ölçümleri ve yanıt süresi kabulü açık. NFR-05–09 için hash, rol ve izolasyon denetimleri mevcut; yeni giriş noktaları ve eski harici bağlantılar ayrıca denetlenecek. NFR-11–15 kullanılabilirlik hedefleri tüm ekranlara yayılacak. NFR-16–17 periyodik yedekleme ve doğrulanmış geri yükleme tatbikatı için teslim kanıtı yok. Tüm FR/DR/NFR'ler için nihai uygunluk hükmü Faz 3 denetimine aittir.

## Windows ortamını devralma

Yerel PostgreSQL 17.12 kullanıcı profiline kuruludur. Servis olarak otomatik başlangıç varsaymayın. Bu makinede 127.0.0.1:5432 kullanılır; geliştirme studio_management, önceden hazırlanmış test hedefi test_studio_management. Uygulama rolü sınırlıdır. Yeni kurulumda yönetici her iki veritabanında btree_gist eklentisini hazırlar. Ortam anahtarları [.env.example](../.env.example) ve [settings.py](../config/settings.py) içinde; gerçek değerleri belgelere veya destek konuşmasına kopyalamayın.

```powershell
$pgRoot = Join-Path $env:LOCALAPPDATA 'StudioManagementPlatform\PostgreSQL\17'
$pgCtl = Join-Path $pgRoot 'pgsql\bin\pg_ctl.exe'
$pgData = Join-Path $pgRoot 'data'
& $pgCtl -D $pgData status
if ($LASTEXITCODE -eq 3) { & $pgCtl -D $pgData -l (Join-Path $pgRoot 'server.log') -w start }
```

Proje kökünden, varsa mevcut .venv kullanılır. Yeni makinede `py -m venv .venv` ve `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` ile ortam oluşturun. .env.example üzerinden yerel .env hazırlayın. Yapılandırılmış işletim sistemi değişkenleri önceliklidir. PostgreSQL veri kümesi veya DPAPI ile korunan yerel bilgiler başka hesaba kendiliğinden taşınmaz.

```powershell
.\.venv\Scripts\python.exe manage.py check_db
.\.venv\Scripts\python.exe manage.py check --database default
.\.venv\Scripts\python.exe manage.py showmigrations
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Yeni/eksik şemaya migration **uygulamak** gerektiğinde hedef adı doğrulandıktan sonra `manage.py migrate --noinput` kullanılır. Test ve geliştirme sunucusu için aşağıdaki komutları ayrı çalıştırın. --insecure yerel geliştirmede statik dosyaları sunmak içindir. Giriş adresi [yerel uygulama](http://127.0.0.1:8000/).

```powershell
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --insecure
```

## Yol haritası ve kabul ölçütleri (2E kapandı, 3–7 bekliyor)

| Faz | Yapılacak iş ve bağımlılıklar | Fazın kabul kanıtı |
| --- | --- | --- |
| **2E · Assets** | FR-92–102, DR-34–39 ve Şekil 5.7. assets, asset_versions, asset_licenses, project_assets, tags, asset_tags. Sürüm ve dosya/depo referansı, lisans ve müşteri izni, yeniden kullanım durumu, istisna yetkisi, organizasyon bazında normalleştirilmiş etiket ve katalog araması. Core projelerini, Common dosyalarını ve audit'i kullanın. | Yeni sürüm eski proje bağlantısını korur; izin yokken yeniden kullanım onayı engellenir; proje dışı bağ ve iç lisans belgesinin müşteriye sızması reddedilir. Eşzamanlı etiket/sürüm ve erişim testleri geçer. |
| **2E · Publisher CRM** | FR-103–114, DR-40–42 ve Şekil 5.8. opportunities, activities, opportunity_materials. Core parties/contacts'ı kullanın. Fırsat aşaması, paused dönüşü, takip kuyruğu, tarihsel dosya/build sürümü, won → mevcut/yeni proje dönüşümü. | İki eşzamanlı dönüşüm tek projeye ulaşır; aynı firma çoğaltılmaz, won gelir/ödeme yaratmaz. Materyal sürümü ve firma/kişi kapsamı test edilir. İki modül sonunda PostgreSQL kataloğundan **46 iş tablosu** doğrulanır. |
| **3 · Gereksinim ve mimari denetimi** | V2.0'ın 125 FR, 46 DR, 17 NFR maddesini tek tek model/servis/SQL/test/ekranla karşılaştırın. Şekil 5.1–5.9, nullability, FK, silme ve durum politikaları, kilit sırası, indeksler ve migration ters yollarını inceleyin. Ürün tercihlerini ekiple sonuçlandırın. | Kanıtlı çift yönlü matris, eksiklerin sahibi ve kabul testi, onaylanan V3.x alan sözlüğü ve final ER. Eksik FR numarası icat edilmez. |
| **4 · Humanize arayüz** | Ortak Django Templates, yerel Bootstrap 5, CSS değişkenleri ve vanilla JS ile tüm modüllerin liste/detay/form/karar ekranları. Doğal Türkçe, kompakt bileşenler, tutarlı çizgisel ikonlar, özgün tasarım. Açık varsayılan, koyu ve sistem tercihi; mobil gezinme, klavye odağı, yükleme, boş ve hata durumları. | Yedi rol, müşteri onaycı/görüntüleyici ve davetli testçi için uçtan uca senaryolar. Veri gerçek ve yetki kontrollü; tema yenilemede korunur, kişisel veya mali alanlar yetkisiz yanıta girmez. |
| **5 · Entegrasyonlar** | Ders teslimi ve ürün kapsamına göre sosyal giriş sağlayıcısı, hesap bağlama, e-posta/davet ve veri alışverişi biçimlerini netleştirin. CSV/PDF dışa aktarımını ve gerekiyorsa onaylanan içe aktarımı tanımlayın. Sağlayıcı sırları, hata/yeniden deneme ve denetim politikasını tasarlayın. | Yetki kapsamlı örnek alışveriş, tekrar isteğinde tek etki, güvenli hata ve test sağlayıcısında doğrulanmış akış. Gerçek sağlayıcı/mağaza yayını bugün kurulu kabul edilmez. |
| **6 · Sistem doğrulama ve işletim** | Tarayıcıdan uçtan uca rol testleri; tenant ve mahremiyet denetimi; sentetik yükte query planları, indeksler, kilit beklemeleri. NFR-10 kararları, düzenli PostgreSQL yedeği, erişim ve saklama politikası. | Ölçülmüş performans ve yarış sonuçları, güvenlik bulguları, ayrı ortamda geri yükleme ve veri bütünlüğü kontrolü, ölçülmüş kurtarma süresi ve veri kaybı aralığı. |
| **7 · Kurulum ve teslim** | Tekrarlanabilir kurulum, üretim ayarları, statik dosyalar, TLS, sınırlı roller, migration dağıtımı/geri dönüş ve izleme. Kullanıcı/yönetici kılavuzları, profesyonel teknik rapor ve dersin final teslimleri. | Temiz ortamdan doğrulanmış kurulum, smoke test, sürümlenmiş teslim paketi, işletim ve geri kurtarma kılavuzu. |

**Faz 2D devrinde kullanılan ölçüt:** Yeni oturumda bu kök, sekiz uygulama, docs/reference, özel SQL'ler ve iki devir belgesi görünüyorsa; PostgreSQL hedefi ve migration listesi eşleşiyorsa Faz 2E kaynak analizi başlayabilir. Farklı makinede önce dosya aktarımını ve bağımsız ortam kurulumunu doğrulayın.
