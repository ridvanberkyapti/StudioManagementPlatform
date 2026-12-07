# Faz 2D · Build, yayın ve teslimat kanıtı

7 Aralık 2026. Bir yayın adayı ancak seçilen build kullanılabiliyorsa, zorunlu kontroller geçilmişse ve engelleyici hata kalmamışsa hazır duruma geçer. Hazırlık kararı ile bu kararı geçersiz kılan değişiklikler aynı PostgreSQL veritabanında uygulanır.

## Kaynak karşılaştırması ve V3.0 kararları

V2.0 §2.1.7, §3.5, Tablo 2.1 ve Şekil 5.5 aynı build, yayın ve kontrol listesini tarif eder. FR-64 bağlantıyı URL veya dosya olarak anlatır. DR-26 ve şekil zorunlu file_id gösterir. Uygulama URL'yi files.external_url içinde tutar. Dosya içeriği PostgreSQL'e yüklenmez.

| Konu | Uygulanan yorum ve onay durumu |
| --- | --- |
| Dosyanın projesi | DR-43 dosyayı organizasyona bağlar. Build ve QA kanıtları için projeyi de doğrulamak gerektiğinden files.project_id eklendi. Eski kayıtlar NULL kalabilir. Yeni build ve QA kanıtı açıkça aynı projeye atanmış etkin dosya gerektirir. Eski dosya temelli ticari gönderimler desteklenir. |
| Emekli build | FR-65 geçmişi korur. Yeni aday, yeni oturum, yeni hata, yeni build teslimatı ve yeni düzeltme/doğrulama referansı için etkin build aranır. Mevcut geçmiş bağlantıları korunur. Mevcut oturumun bitirilmesi ayrı bir işlemdir. |
| Açık hata | FR-70/74 açık critical ve blocker hataları belirtir. Bu uygulamada open, triaged, in_progress, resolved ve reopened açık sayılır. Doğrulama tamamlanmadan resolved engeli kalkmaz. Verified, closed, duplicate ve not_applicable engel sayılmaz. |
| Kontrol kanıtı | Teknik kontrol done olduğunda güncel build açıkça belirtilir. İşlevsel kontrol güncel adayı kaydeder. Diğer kategorilerde belirli bir build'e bağlı test kanıtı evidence_build_id ile belirtilir. Candidate değişince ilgili kontroller todo olur, eski build referansı ve stale işareti kalır. Test oturumları kendi build'lerinde tarihsel kayıt olarak kalır. |
| Muafiyet | FR-69 yetkili onay ister. Yönetici veya sorumlu proje yöneticisi gerekçe yazar. Muafiyet veren üye hem veritabanındaki üyelikle hem servisin doğruladığı aktörle eşleşir. |
| Hazır/released | Preparing → ready → released. Preparing veya ready iptal edilebilir. Ready yeniden preparing olabilir. Released ve cancelled kilitlidir. Kaynak düzeltilen yayına FK vermiyor. Aynı proje ve platformda correction_of ve correction_reason ile yeni preparing kaydı açılır. |
| Zorunlu madde sayısı | Kaynak asgari checklist uzunluğu tanımlamaz. Zorunlu madde yoksa aday ve hata koşulları yine denetlenir. Hazır olma otomatik onaylanmaz. |

Tablodaki kaynakta ayrıntılandırılmamış tercihler V3.0 ürün değerlendirmesine açıktır.

## Şema, yetki ve SQL

| Tablo | Temel kural |
| --- | --- |
| builds | UUID, zamanlar, organizasyon, proje, platform, sürüm etiketi, numara, build zamanı, commit, dosya, not, paylaşım ve durum. Proje + platform + numara tekil. Projenin tanımlı platformuna bileşik FK var. Kimlik ve artifact referansı sabit. |
| releases | Aday build, proje ve platform birlikte doğrulanır. Yayın zamanı released geçişinde PostgreSQL tarafından yazılır. Eski sürümü değiştirmeden gerekçeli düzeltme oluşturulur. |
| release_checks | Kategori, zorunluluk, sorumlu, tarih, dosya/build kanıtı, muafiyet ve stale durumu saklanır. Sorumlu aynı projede yetkili etkin üye olmalıdır. Released yayının listesi değiştirilemez. |

Admin ve proje yöneticisi yayın geçişlerini ve muafiyetleri yönetir. Atanmış ekip üyesi build kaydedebilir ve kendi veya atanmamış kontrolünü güncelleyebilir. `ReleaseProject.release_overview` bu roller için proje kapsamlı kayıtları getirir. AQ-03 raporu admin ve sorumlu proje yöneticisine açıktır. Testçi kendi etkin katılımından oturum build'ine, müşteri paylaşılan ticari teslimattan kanıt build'ine ulaşır.

PostgreSQL'de `rd_gate(release_id, candidate_build_id)` her engel için bir satır döndürür. Yayın geçişi ve AQ-03 bu işlevi birlikte kullanır. Kontrol başlıkları ile hatanın severity ve başlığı hatada görünür. `rd_recheck`, hata ekleme/durum/severity değişimi, build retire, dosya arşivleme veya checklist değişikliği sonrasında koşulları kaybeden ready yayınları preparing durumuna çeker.

```sql
SELECT reason FROM rd_gate(%s, %s) ORDER BY reason;
```

Servis organizasyon satırını hedef kayıttan önce kilitler. Doğrudan SQL yazmalarında sekiz tablonun yazma trigger'ı organizasyon satırını fiziksel olarak günceller. Aday ve kanıt doğrulamasında ilgili dosya ve build üzerinde paylaşılmış kilit alınır. Böylece iki işlem farklı alt satırlar eklerken de ortak bir kilit vardır. Farklı projelerin aynı stüdyo içinde yazma beklemesi bu tercihin maliyetidir. Doğrudan SQL satır kilidini önce aldıysa PostgreSQL bir işlemi deadlock nedeniyle geri alabilir. Tam transaction aynı istek kimliğiyle yeniden denenebilir. Yük ve yüksek izolasyon düzeyi için ayrı performans ölçümü yapılmadı. [Kapsam kısıtları](../qa/migrations/sql/scope.sql) · [Gate ve geçiş trigger'ları](../qa/migrations/sql/workflow.sql)

Ana komut, audit ve idempotency kaydı atomiktir. Aday değişiminde kontrol geçmişi, otomatik ready → preparing geçişinde önceki ve sonraki yayın durumu trigger tarafından audit edilir. Servis commit sonrasında ilgili üyeye bildirim yazar. Aynı alıcı ve audit olayının ikincisi engellenir. Ham SQL uygulama bildirim dağıtıcısını çalıştırmaz. Commit ile callback arasındaki kesinti için kalıcı teslim kuyruğu yoktur.

## DR-18 ve müşteri görünürlüğü

deliverable_submissions.evidence_build_id gerçek builds tablosunu gösterir. Kanıt dosyası nullable oldu. PostgreSQL CHECK en az bir dosya veya build ister. Build aynı proje ve organizasyonda, yeni gönderim anında etkin olmalıdır. Paylaşılan gönderimde bağlı **her** kanıt müşteri erişimine uygun olmalıdır. Build paylaşımına ek olarak build dosyasının görünürlüğü ve arşiv durumu okunur. Portal sorgusu ve müşteri kabul kararı güncel erişimi tekrar denetler. Build paylaşımı geri alındığında karma gönderimin dosya ve build URL'leri birlikte gizlenir. Eski dosya gönderimlerinin idempotency yükü önceki sürümle uyumludur. [Gönderim ve karar SQL'i](../qa/migrations/sql/submissions.sql) · [Ticari okuma projeksiyonu](../contracts/queries.py)

## AQ-03 ve demo

Kontroller release'e, hatalar build'e göre ayrı ayrı gruplanır. Sonuçlar sonra birleştirilir. Bir build'in üç kontrolü varsa tek bir kritik hata üç kez sayılmaz. [Tam AQ-03 sorgusu](../releases/sql/aq03.sql)

| Sentetik son durum | Sonuç |
| --- | --- |
| Aday | Web 1.0.2 |
| Zorunlu / done / waived / eksik | 1 / 1 / 0 / 0 |
| Güncelliğini yitirmiş kontrol | 0. Aday değişince yeniden açılan teknik kontrol yeni build ile tamamlandı. |
| Açık critical / blocker | 1 / 0 |
| Yayın | preparing. Engel olarak “Kapanış hatası” listelendi. |

Önceki kritik hatanın doğrulanması hazır geçişini mümkün kıldı. Yeni kritik hata eklendiğinde geçmişteki ready kaydı audit'te kaldı. Benzer senaryoda severity yükseltme ve reopened geçişi de test edildi. İki bağımsız backend PID'siyle ready güncellemesi ve doğrudan critical INSERT yarıştı. Kritik hata kaydedildi ve yayın preparing kaldı. [Yarış testleri](../releases/test_concurrency.py)

## Kurulum ve doğrulama

Kalıcı PostgreSQL 17.12 studio_management üzerinde 37 iş tablosu doğrulandı. Faz 2D'nin sekiz tablosunda 8 PK, 76 FK, 12 CHECK, 19 UNIQUE kısıtı ve 65 indeks bulunuyor. İndekslerin 27'si benzersiz. Bu sayımlar iki modülü birlikte kapsar. pg_trigger içinde 34 etkin rd_ trigger'ı, pg_proc içinde 18 rd_ işlevi görüldü. DR-18 build FK'si ve kanıt CHECK'i doğrulanmış durumda. costing_approve_time katalogda procedure olarak duruyor.

Migration sırası common.0003, releases.0001, contracts.0003, qa.0001, qa.0002 ve qa.0003 oldu. Son migration uygulamalar arası özel SQL'i kurar. Tüm migration grafiği için bekleyen işlem ve model farkı sıfır. Ayrı test_studio_management üzerinde özel SQL geri alınıp yeniden kuruldu. Trigger sayısı **34 → 0 → 34** oldu. Eski şemaya dönüşte canlı build-only teslimatlar için ayrıca veri dönüşüm planı gerekir. Geliştirme geçmişi geri alınmadı.

Tam pakette **79 test** geçti. Kalıcı veritabanında build sayısı sıfırdı. Demo ayrı test veritabanında yürütüldü. İlk regresyon koşusunda Core kataloğu testinin nullable dosya alanları beklentisi yeni project_id sütununu bildirdi. İki yeni testte demo ile aynı istek anahtarının kullanılması mevcut yanıtın dönmesine veya içerik çakışmasına yol açtı. Testlere ayrı anahtarlar verildi. [İş akışı ve rapor testleri](../qa/tests.py) · [Madde bazında izlenebilirlik](requirements-traceability.md)
