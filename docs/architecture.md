# Mimari

## Faz 4C · Ticari ekranlardan veritabanına

Sözleşme, teslimat, karar, teklif, alacak ve tahsis formları `CommercialProject` komutlarını, müşteri avansları `CustomerPayments` komutlarını çağırır. Teslimat tanımını düzenleme işlemi aynı transaction, audit ve idempotency dekoratörünü kullanır. Proje raporu tahsisleri alacak düzeyinde değerlendirir. Firma avansı için ödeme başına aktif tahsisler tüm projeler üzerinden düşülür, para birimleri ayrı tutulur. Bu son sütunu yönetici ve finans okuyabilir. Şema ve migration geçmişi önceki teslimle aynıdır. [Sorgu ve kabul sonuçları](frontend-4c-report.md)

## Faz 4B · Core ve Costing işlem ekranları

`core/workspace.py` seçili etkin üyelik, rol, HTTP yöntemi ve formun çalışma alanını doğrular. PostgreSQL’e yazan ekranlar servis çağrısını transaction içinde yapar. `core/management_services.py` proje ayarları, üyelik ataması ve stüdyo ayarları için mevcut komut altyapısını kullanır. Costing form komutları mevcut onay procedure’ü, kısıtlar, audit ve idempotency üzerinden yürür. Üye süre görünümü izinli alanları seçer. Bütçe ve tarifelerin okunmasında ayrıca proje finans izni aranır. AQ-02 mevcut SQL sonucunda sayfalanır. Veritabanı şeması Faz 3 ile aynıdır. [İstekler ve bileşenler](frontend-architecture.md) · [Kabul raporu](frontend-4b-report.md)

## Faz 4A · Sunum katmanı

Oturumdan seçilen organizasyon her istekte etkin üyelikle doğrulanır. Ortak header ve sidebar `shell.html` üzerinden paylaşılır. `core/dashboard.py` rolü, proje/kişi kapsamını ve güncel dosya paylaşımını veri okunmadan önce uygular. AQ-01 ve AQ-02 listeleri panelde 12 satırla sınırlıdır. Finansal toplamlar yetkili kapsamın tamamını kullanır. Bildirim kutusu yalnız seçilen üyeliğin alıcı kayıtlarını sayfalar. Bu fazda şema migration’ı yoktur. [View, şablon ve servis sınırları](frontend-architecture.md) · [UI bileşenleri](frontend-component-library.md)

## Faz 3 servis ve PostgreSQL sınırları

Proje yaşam döngüsü ve görev sorumlusu `core/services.py`, organizasyon kapsamı `core/access.py` içindedir. Aktör, istek anahtarı tekrar kullanıldığında da yetkilendirilir. Yeni migration’lar core.0006, costing.0004 ve core.0007’dir. İlki proje durumunu ve doğrudan/dolaylı iş kayıtlarını kilitler; ikincisi üretilen gider sütununu zorunlu kılar. Sonuncusu arşiv geçmişinin fiziksel silinmesini önler. Kalıcı satır içerikleri korundu.

FR-119 için contracts/sql/receivables.sql proje ve döviz başına defter hareketlerini toplar. common/exports.py kendi rol ve proje kontrolünü yapan rapor servislerine yönlendirir. common/inbox.py oturumdaki alıcının hâlâ görebildiği nesneyi çözer. CRM takip komutu organizasyonun yerel günü ve etkin fırsat sahibi üzerinden tekilleştirir. Son kullanıcı eylemleriyle audit aynı transaction’da, bildirim commit sonrasındadır. Sürekli teslim garantisi için işletim kararı açıktır.

[Katalog ve migration’lar](database-integrity-report.md) · [Yetki ve mahremiyet sınırları](security-audit-report.md) · [Değerleme ve ürün kararları](v3-decision-register.md)

## Uygulama sınırları

Tek Django dağıtımı, tek PostgreSQL veritabanı ve uygulama başına migration geçmişi kullanılır. Django Templates HTML üretir. Bootstrap 5 ortak temel şablonda yüklenir. Başlangıç sayfası herkese açık, salt okunur ve veritabanından bağımsızdır.

| Uygulama | Sahip olduğu alan | Faz 2E durumu |
| --- | --- | --- |
| core | Organizasyon, kimlik, üyelik, firma/kişi, proje ve görev | Dokuz somut model, üyelik ve proje erişim sorguları |
| costing | Zaman, tarife, gider ve kapasite | Beş tablo, karar procedure'ü, bütünlük trigger'ları ve iki SQL raporu |
| contracts | Sözleşme, teslimat, karar ve tahsilat | 11 model, müşteri kararları, sürüm ve tahsis servisleri, proje kapsamlı okuma |
| releases | Build, release ve kontrol listesi | Üç tablo, hazır olma denetimi ve AQ-03 |
| qa | Playtest, yanıt ve hata bildirimi | Beş tablo, testçi rızası, hata yaşam döngüsü ve AQ-04 |
| assets | Varlık, sürüm, lisans ve etiket | Altı tablo, lisans kontrolü ve AQ-05 |
| crm | Fırsat, görüşme ve gönderilen materyal | Üç tablo, dönüşüm, takip ve AQ-06 |
| common | Ortak alanlar, dosya, denetim, bildirim ve işlem tekrarı | İki soyut model, dört somut model, denetim sorgusu ve işlem tekrarı servisi |

## Kimlik ve zaman

`AUTH_USER_MODEL = "core.User"` ilk migration üretilmeden ayarlandı. Organizasyon ve kullanıcı genel kayıtlardır. Her ikisi de `TimestampedModel` üzerinden UUIDv4 anahtar, `created_at` ve `updated_at` alır. PostgreSQL zaman damgalarını saat dilimiyle saklar. Django UTC kullanır. Organizasyonun `timezone` alanı ilerideki yerel gösterim içindir. Bu sürümde zaman damgalarını ORM yazar. Kısmi güncellemede `updated_at` alanı da güncellenmeli, toplu güncelleme ve native SQL yolları zamanı açıkça yazmalıdır.

`users` tablosunda ad soyad, e-posta, etkinlik ve Django'nun ürettiği parola özeti bulunur. Django'nun `password` alanı fiziksel olarak `password_hash` sütununa eşlenir. Oturum açma e-postayla yapılır. PostgreSQL'de `UNIQUE (lower(email))` doğrudan veya eşzamanlı yazmalarda da harf büyüklüğü farkıyla tekrarı engeller. Kimlik araması aynı küçük harf dönüşümünü kullanır. Django kimlik altyapısının teknik tabloları ve izin ilişkileri 46 mantıksal iş tablosu sayımına dahil edilmez. Yeni kullanıcı FK'lerinde `settings.AUTH_USER_MODEL` kullanılır.

## Organizasyon sınırı

`OrganizationScopedModel` soyuttur. 44 somut tabloda UUID ve zaman alanlarına zorunlu organizasyon FK'si ekler. ORM ilişkilerinde PROTECT, PostgreSQL tarafında FOREIGN KEY ilişkili kayıtların korunmasını sağlar.

Kullanıcı birden fazla organizasyonda farklı rollere sahip olabilir. Her organizasyon/kullanıcı çiftinin tek üyeliği vardır. `core.access.require_membership` kimliği doğrulanmış kullanıcıyı, hesabın ve üyeliğin güncel aktifliğini ve istendiğinde rolü denetler. Bu kontrolden geçen sorgular da hedef organizasyona göre filtrelenir. Yeni ekranların liste, detay, yazma ve dışa aktarma girişlerinde bu kapsamlar uygulanmalıdır.

Organizasyona bağlı iki satırı birleştiren her FK için ikinci bir bileşik FK vardır. Örneğin görevdeki `(organization_id, project_id)` projedeki benzersiz `(organization_id, id)` çiftine bağlanır. Bu 13 kısıt `core.0003` ve `common.0002` içindedir. Global kullanıcıya bağlantı tekil FK kullanır.

### Proje erişimi

`project_summaries` finans alanlarını dışarıda bırakan bir projeksiyon döndürür. Admin, finance ve sales üyeleri organizasyon projelerini okuyabilir. Proje yöneticisi sorumlusu olduğu projeleri, ekip üyesi kendisine ekip rolüyle atanmış projeleri okur. `accessible_tasks` yöneticinin projelerini, ekip üyesinin ise atanmış projesindeki kendi görevlerini seçer. Admin tüm organizasyon görevlerini görebilir. `financial_projects` proje yöneticisi için ayrıca yönetici proje üyeliği ve `finance_access` ister.

Müşteri portalı için `client_project_ids` aynı firma ve uygun proje üyeliğini birlikte arar. Onay bağlamında yalnız `client_approver` geçer. Çağıran modül ayrıca paylaşılan nesnenin görünürlük kuralını uygulamalıdır. Testçi için genel proje veya görev erişimi verilmez. FR-20 için `project_members.required_org_role` üretilen teknik bir sütundur. Müşteri proje rollerinde değeri `client` olur. `(member_id, required_org_role)` FK'si hem hatalı atamayı hem de mevcut atamayla çelişen sonraki organizasyon rolü değişikliğini engeller.

### Yardımcı kayıtların yaşam döngüsü

- `AuditEvent` yeni olay olarak yazılır. Sistem olaylarında aktör boş olabilir. İş işlemi ve denetim kaydı çağıran servis tarafından aynı `atomic()` içinde yazılmalıdır. `audit_history` organizasyon, varlık türü ve UUID ile filtreler ve yalnız admin/finance rollerini kabul eder. PostgreSQL trigger'ı UPDATE, DELETE ve TRUNCATE komutlarını reddeder. Tablo sahibinin şemayı değiştirme yetkisi ayrı bir yönetim yetkisidir.
- Bildirimin alıcısı bir üyelik, tekrar anahtarı `(recipient_member_id, event_key)` çiftidir. İleride iş olayı bildirimleri commit sonrasında üretilecek. Dosyada URL ve metadata tutulur. URL kısıtı HTTP(S) adresi bekler, kullanıcı bilgisi ve yaygın gizli sorgu parametrelerini reddeder. Keyfi bir URL içindeki gizli veriyi otomatik olarak tanımak mümkün olmadığından kaynak sistem kalıcı, kimlik bilgisi içermeyen URL vermelidir.
- `execute_once` çağrısından **önce** kullanıcı ve işlem yetkisi, tekrar isteklerinde de kontrol edilir. Servis JSON yükünün anahtarları sıralanmış gösterimini SHA-256 ile özetler. Benzersiz istek kaydı, işlemin veritabanı etkisi ve JSON yanıt birlikte commit edilir. Aynı anahtar ve özet ilk yanıtı döndürür. Değişen özet `PayloadConflict` üretir. Callback hata verirse anahtar ve iş etkisi geri alınır. Callback içinde dış servise gönderim yapılmaz.

## ORM, native SQL ve PL/pgSQL

Costing yazma işlemleri [servislerde](../costing/services.py), okuma kapsamları ve parametreli raporlar [rapor katmanında](../costing/reports.py) bulunur. Kimliği doğrulanmış kullanıcıdan aktif organizasyon üyeliği çözülür. Üyenin kendi zaman listesi yalnız tarih, dakika, görev, açıklama, durum ve iade gerekçesini içerir. Proje yöneticisinin mali rapor okuması için yönetici olduğu projede finans erişimli yönetici üyeliği de gerekir.

PostgreSQL, üye satırını fiziksel bir UPDATE ile kilitleyerek hem günlük dakika toplamlarını hem aynı üyenin kapasite ve atama değişikliklerini sıralar. İlk kaydın eklenmesinde de kilitlenecek satır vardır. Farklı günlerdeki işlemlerin de aynı üye için sıraya girmesi, ek bir sayaç tablosundan kaçınmak için kabul edilen maliyettir. Tarifeler için GiST exclusion kısıtı kullanılır.

Zaman onayı `CALL costing_approve_time` ile başlar. Karar görünümünün INSTEAD OF trigger'ı zaman ve gider kararları için ortak SQL yoludur. Hedef satırı kilitler, aktör ve proje yetkisini denetler, idempotency kaydı, iş kaydı ve audit olayını aynı transaction'da yazar. Django onay/iade bildirimi için `on_commit` kullanır. Uygulama rolü bu geliştirme ortamında şemanın sahibidir. Uygulama kullanıcılarının doğrudan bu PostgreSQL kimliğiyle bağlanmaması gerekir. Ayrı son kullanıcı SQL kimliği veya RLS yapılandırılmadı.

Temel döviz, ilk mali kaydın transaction'ında kilitlenir. Tarifeler, çalışma ve gider kayıtlarına ek olarak sözleşme sürümü, teklif, alacak ve ödeme aynı kalıcı işareti yazar. [Faz 2B SQL ve doğrulama raporu](costing-technical-report.md)

## Ticari işlemler

Sözleşme, teslimat, ek iş ve tahsilat tek Django modülü içinde çalışır. Core görevleri teslimat ve ek iş talebine opsiyonel olarak bağlanır. Migration sırası önce 11 ticari tabloyu, sonra iki görev alanını, son olarak bileşik kapsam kısıtlarını ve PostgreSQL iş akışlarını kurar.

Yazma servisleri kimliği doğrulanmış kullanıcıdan güncel üyeliği çözer. PostgreSQL organizasyon satırını kilitler, ödeme tahsisinde ayrıca ödeme ve alacağı sabit sırayla kilitler. Karar ve gönderim hedefleri trigger ile aynı işlemde güncellenir. Müşteri okuma projeksiyonu kendi firması, atandığı proje, paylaşım ve onay yetkisiyle sınırlıdır. Audit ve tekrarlı istek kaydı iş işlemiyle birlikte, uygulama içi bildirim commit sonrasında yazılır. Build kanıtı DR-26 ile tamamlandı. İlgili build ve dosyanın güncel paylaşım durumu müşteri projeksiyonunda birlikte denetlenir. [Ticari veri modeli, SQL ve V3.0 kararları](contracts-technical-report.md)

Basit kayıt işlemleri Django ORM üzerinden yürür. Organizasyon FK'leri ve PL/pgSQL trigger'larının ileri/geri SQL'i sahip uygulamanın migration'ında sürümlenir. İlk iki karmaşık rapor sorgusu ve maliyet onay procedure'ü costing modülündedir.

## Yayın hazırlığı ve QA

Her test oturumu tek bir build üzerinde çalışır. Soru ve katılımcı aynı oturumun çocuklarıdır. Ticari teslimat ise aynı projenin build’ini kanıt olarak gösterebilir. Hazırlık denetimi ve AQ-03 ortak rd_gate işlevini kullanır. AQ-04 katılım, yanıt ve hataları ayrı sorgularla toplar. Dosyanın opsiyonel proje alanı eski kanıt kayıtlarını korurken yeni build ve QA kanıtlarında proje eşleşmesini sağlar. [Yayın mimarisi](releases-technical-report.md) · [QA ve veri erişimi](qa-technical-report.md)

## Assets ve Publisher CRM

Dokuz yeni iş tablosu ortak UUID/organizasyon/zaman tabanını kullanır. İki yeni servis giriş noktası yetkili kullanıcıdan etkin üyeliği her çağrıda çözer. Kritik komutlarda Common istek kaydı, iş etkisi ve AuditEvent aynı işlemde yazılır. İstek anahtarı aynı yükte sonucu yeniden verir, farklı yükü reddeder. Bildirim veya harici gönderim bu fazın parçası değildir. Veritabanı sahibi rolünü kullanan ham SQL oturumu uygulama kullanıcı yetkilendirmesinin dışında kalır.

Lisans incelemesi tek lisans satırında FOR UPDATE, proje kullanımı aynı lisans üzerinde FOR SHARE alır. İki kaynak yazması çakıştığında başarısız transaction bütünüyle geri alınır. CRM dönüşümünde kilit sırası istek kaydı → fırsat → proje oluşturma/bağlama → audit şeklindedir. Görüşmelerde aynı fırsat satırı takip tarihini sıralar. Etiket ve proje/sürüm çiftleri PostgreSQL benzersiz indeksleriyle yarışları çözer. Ayrıntılar ve SQL envanteri için [Assets teknik raporu](assets-technical-report.md) ve [CRM teknik raporu](crm-technical-report.md).
