# Faz 2C · Sözleşmeden tahsilata

6 Aralık 2026. PostgreSQL 17.12 üzerinde sözleşme ve teklif sürümleri, müşteri kararları, teslimat kanıtı, faturalandırma, ödeme ve ters tahsis servisleri çalışıyor. Kalıcı `studio_management` şemasında 29 mantıksal iş tablosu doğrulandı. Ticari senaryo yalnızca `test_studio_management` üzerinde yürütüldü.

## Kaynakların karşılaştırılması ve V3.0 karar kaydı

V2.0 §2.1.6, §3.4, Tablo 2.1 ve Şekil 5.4 birlikte okundu. Şekil 5.4a sözleşmeden teklif kalemine, 5.4b müşteri kararından tahsise kadar aynı modelin ayrıntılarını gösteriyor. Aşağıdaki yorumlar uygulamadaki tercihlerdir. Ürün sahibi V3.0 hazırlanırken bunları değerlendirmelidir.

| Konu | Kaynak ve uygulama kararı |
| --- | --- |
| Müşteri | DR-15 projeyi listeler. ER ayrıca doğrudan müşteri FK'si içerir. Servis müşteriyi projeden alıp sözleşmeye yazar. Üç sütunlu FK proje müşterisinin mevcut sözleşmeden ayrılmasını engeller. Ek iş talebi ve alacak bu kapsamı devralır. |
| Sözleşme sürümü | DR-16 toplamları verir. ER kapsam dışı iş metni, özgün net/vergi ve baz net gösterir. Her iki alan kümesi korunur. Özgün toplam = net + vergi, baz toplam = yuvarla(özgün toplam × kur, 2). Vergi oranı varsayılmaz. Önceki kabul edilmiş sürüm geçmişte kabul edilmiş olarak kalır. |
| Teklif değeri | DR-20/21 ve FR-59 için teklif toplamı net ticari sınır kabul edildi. Her satırın miktar × birim fiyatı kuruşa yuvarlanır, sonra toplanır. Efor kalemdeki toplam dakikadır. Sıfır tutarlı teklif gönderilirken gerekçe ve en az bir kalem gerekir. |
| Kaynak sınırı | FR-59 her onaylı kaynağın net değeriyle karşılaştırılır. Planlanmış, hazır ve kaydedilmiş alacaklar bu haktan yer ayırır. İptal boşaltır. Aynı para biriminde özgün net esas alınır. Başka para biriminde alacağın tarihsel baz neti kaynağın kuru üzerinden karşılaştırılır. Birbirinin yerini alan kabul edilmiş sürümlere sözleşme genelinde ortak bir tavan konulması ayrı ürün kararıdır. |
| Tahsis para birimi | DR-25, aynı müşteri ve aynı özgün para birimindeki recorded kalemi şart koşar. Proje açılmadan müşteri avansı alınabilir. Tahsis sırasında proje kapsamı denetlenir. Ödeme ve fatura kendi kur snapshot'larını korur. Kur farkı muhasebesi ve çapraz döviz mahsuplaşması tanımlanmamıştır. |
| Son gönderim | DR-17 teslimat durumlarını listeler. Uygulama planlama, çalışmaya başlama, gönderme, son gönderim kararı sırasını uygular. Revizyon yeni kanıt gerektirir. Ret ve kabul terminal kararlardır. Kanıt paylaşımı ayrı bir erişim tercihidir. |
| Gönderim sırası | Aynı sözleşme veya talepte en yeni taslak gönderilebilir. Her gönderim eski bekleyen sürümü superseded yapar. Talepleri temsilciler kendi adlarına okur. Firma adına onaycı, başka bir temsilcinin veya stüdyonun başlattığı talebin karar bekleyen teklifini de görebilir. |
| Tarihsel kayıtlar | İptal, gerekçe ve durumla temsil edilir. Sözleşme kapanınca operasyonel alt kayıtlara yazma kapanır. Kabul edilmiş teslimatın tahsilatını sürdürmek mümkündür. Kullanılmış kanıtın içeriği ve bağlantısı kilitlenir. Dosyayı arşivleme veya müşteri erişimini kaldırma desteklenir. |
| Build kanıtı | DR-18 ve ER'de dosya veya build kullanılabilir. DR-26 kurulana kadar dosya zorunludur. Build & Release migration'ı nullable build FK'sini eklemeli, dosyayı nullable yapmalı ve en az bir kanıt kısıtı koymalıdır. Organizasyon, proje, görünürlük, geçerli build ve tarihsel silme testleri o faza aittir. |

## Veri modeli

On bir tablo UUID PK, zorunlu organizasyon, oluşturma ve güncelleme zamanı içerir. Para NUMERIC(18,2), kur NUMERIC(18,6) olarak saklanır. ORM üzerinden PROTECT ve PostgreSQL FK'leri hedef kayıtları korur.

| Tablo | İlişki ve temel kural |
| --- | --- |
| contracts | Proje ve müşteri tutarlı. İptal gerekçeli. |
| contract_versions | Sözleşme + sürüm tekil. Aynı anda bir bekleyen gönderim. Kapsam, kapsam dışı metin, para birimi, kur tarihi, kaynak ve değerler tarihsel. |
| deliverables | Sözleşme ile aynı proje. Kabul ölçütü zorunlu. Müşteriye paylaşım başlangıçta kapalı. |
| deliverable_submissions | Teslimat + gönderim numarası tekil. Birer artan numara, gönderen üye, dosya ve gönderim zamanı değişmez. |
| change_requests | Proje, sözleşme, istek sahibi, opsiyonel teslimat ve güncel teklif. Teslimat aynı sözleşmede, teklif aynı talepte olmalı. |
| change_quotes | Talep + sürüm tekil. Döviz, toplam, efor, gün etkisi ve bedelsizlik gerekçesi sürümde saklanır. |
| quote_items | Pozitif miktar, negatif olmayan birim fiyat ve efor. Taslak kalem değişikliği teklif toplamını aynı transaction'da günceller. |
| decisions | Üç hedeften biri zorunlu. Karar türü hedefe uygun olmalı. Gönderim FK'si ve üç koşullu tekillik aynı hedefte ikinci kararı engeller. |
| billing_items | Proje, teslimat, tek onaylı ticari kaynak. Brüt = net + vergi. Kur değeri, tarihi ve kaynağı ile baz net/vergi saklanır. |
| payments | Müşteri, ödeme tarihi, pozitif tutar, kur ve baz karşılık. Aktif tahsis varken ödeme iptali engellenir. |
| payment_allocations | Ödeme ve alacak arasında çoktan çoğa dağıtım. İptalde eski tutar, ters işlem tarihi, aktörü ve gerekçesi korunur. |

DR-09 için iki nullable görev FK'si tamamlandı. Her biri organizasyon, proje ve hedef UUID'yi birlikte doğrular. Önceki görevler boş bağlantıyla geçerlidir.

## İş akışları ve transaction sınırı

- Sözleşme draft → active → closed akışını izler. Draft veya active gerekçeyle cancelled olabilir. Sürüm draft → sent → accepted/rejected/superseded ilerler.
- Teslimat planned → in_progress → submitted ilerler. Müşteri accepted, rejected veya revision_required kararı verebilir. Revizyondan yeni gönderim yapılabilir veya çalışma yeniden açılabilir. Planned, in_progress ve revision_required aşamalarında iptal mümkündür.
- Ek iş new → reviewing → quoted → approved → completed ilerler. Quoted talep müşteri reddiyle rejected olur. Terminal olmayan talep gerekçeyle cancelled olabilir. Teklif draft → sent → approved/rejected/superseded ilerler. Onaydan sonra yeni iş için yeni talep gerekir.
- Alacak planned → ready → recorded ilerler. Ready geçişi teslimat kabulüne bağlıdır. Void son durumdur. Recorded alacak veya posted ödeme için aktif tahsisler gerekçeli olarak ters çevrilir, ardından gerekçeli iptal ve gerekirse yeni kayıt yapılır.
- Her yazma servisi aktif üyelik, işlem rolü ve proje kapsamını denetler. Organizasyon satırı kilitlendikten sonra kapsam tekrar okunur. Ortak `execute_once` iş kaydı, audit ve sonuç kimliğini birlikte commit eder. İçerik değişikliği `PayloadConflict` üretir. Karar INSERT'i hedefin durumunu aynı PostgreSQL işleminde değiştirir.
- Bildirim `on_commit` ile alıcı ve audit olayı başına kaydedilir. Kanıt gönderimi paylaşılmışsa müşteri onaycılarına, müşteri kararı proje yöneticisine ulaşır. Commit sonrası süreç kesilirse bildirim kaybolabilir. Kalıcı teslim kuyruğu yoktur. Ayrıntı ekranları açılana kadar bağlantı panele gider.

## SQL ve eşzamanlılık

Özel SQL üç çiftten oluşur. Şema kısıtları organizasyon ve proje kapsamını, iş akışı trigger'ları durum ve toplamları, geçmiş korumaları ise kapatılmış kayıtları ve toplu silmeyi denetler. İleri ve ters dosyalar migration ile sürümlenir. [Şema SQL'i](../contracts/migrations/sql/schema.sql) · [İş akışı SQL'i](../contracts/migrations/sql/workflow.sql) · [Geçmiş koruması](../contracts/migrations/sql/history.sql)

```sql
-- Her müşteri kararının teslimatta var olan gönderime bağlanması
ALTER TABLE decisions ADD CONSTRAINT cc_submission_exists
    FOREIGN KEY (deliverable_id, submission_no)
    REFERENCES deliverable_submissions (deliverable_id, submission_no);
```

Tahsis sırasında `cc_allocation` ödeme ve alacak satırlarını sabit sırayla `FOR UPDATE` ile kilitler. İki ayrı aktif tahsis toplamını yeni tutarla karşılaştırır. Kontrol doğrudan INSERT için de çalışır. Ayrı bir CALL yolu açılmadı. Mevcut `costing_approve_time` gerçek procedure olarak katalogda doğrulandı.

```sql
-- cc_allocation içindeki alacak sınırının hesabı
SELECT COALESCE(sum(allocated_original), 0)
FROM payment_allocations
WHERE billing_item_id = bill.id AND status = 'active';
```

Ticari yazmanın başında organizasyon satırına fiziksel UPDATE yapılır. Böylece ilk tahsis veya ilk sürüm sırasında kilitlenecek alt satırın bulunmaması toplam kontrolünü zayıflatmaz. Aynı organizasyondaki bağımsız projeler de yazma sırasında sıralanır. Bu seçimin maliyeti yoğun stüdyo kullanımında kilit beklemesidir. Yük testi yapılmadı. Deadlock ve serialization failure için servis aynı istek kimliğiyle yeniden denenebilir hata döndürür.

Kapsam ve benzersizlik için bileşik FK'ler ve koşullu benzersiz indeksler kullanılır. İlk sözleşme sürümü, teklif, alacak veya ödeme mevcut `costing_mark_currency` işaretini aynı transaction'da yazar. İşaret baz dövizin sonradan değiştirilmesini önler. Sözleşme başlığının tek başına mali etkisi yoktur.

| Hata | Davranış |
| --- | --- |
| Yetkisiz rol, başka proje/firma, yetkisiz onay | Django PermissionDenied. PostgreSQL karar aktörü için 42501. |
| Geçersiz durum, kanıt, limit, kur, kilitli geçmiş | PostgreSQL 23514 ve Türkçe servis hatası. |
| Eksik zorunlu alan, kopuk kapsam, tekillik | 23502, 23503 veya 23505. |
| Aralık aşımı, eşzamanlı kilit çakışması | 22003, 40001 veya 40P01. |
| Aynı anahtar, farklı işlem içeriği | Ortak idempotency servisi önceki sonucu değiştirmeden isteği reddeder. |

## Sunucu tarafında yetkilendirme

| Rol | Ticari erişim |
| --- | --- |
| admin | Organizasyonun müşteri projelerinde iç ticari işlemler, teslimat, finans ve rapor. Müşteri adına karar için ayrı müşteri kimliği gerekir. |
| finance | Sözleşme, teklif, faturalandırma ve ödeme işlemleri. Teslimat ve kanıt okuma. |
| project_manager | Yönettiği projede sözleşme, teslimat ve teklif. Mali kalem ve tahsis okumak için ayrıca finans yetkili yönetici proje üyeliği gerekir. |
| member | Atandığı projede teslimatı görür, kendi dosyasıyla kanıt sunar, kendi gönderimlerini okur. |
| sales | Sözleşme ve teklif okuma. |
| client_viewer | Aktif müşteri üyeliği, aynı firma ve atanmış proje gerekir. Paylaşılan teslimatlar, kendi talepleri ve ticari paylaşımlar. Talep açabilir. |
| client_approver | Aynı firma/proje sınırında karar bekleyen sürüm, teklif veya en son paylaşılan gönderime karar verebilir. Bu iki müşteri yetkisi organizasyondaki client rolünün proje rolleridir. |
| tester | Ticari modüle erişimi yoktur. |

Okuma ve dışa aktarmaya veri hazırlama aynı yetkilendirilmiş projeksiyondan geçer. Çalışan ücretleri ve iç maliyet raporları müşteri projeksiyonunda yer almaz. Dosya paylaşımı ve arşiv durumu portal her okumada denetlenir. Harici dosya sunucusunun önceden kopyalanmış URL'lere erişimi iptal edebilmesi o sunucunun yeteneklerine bağlıdır. Uygulama servislerine oturumu doğrulanmış kullanıcı verilmelidir. Paylaşılan veritabanı sahibi kimliği son kullanıcıya verilmez.

## PostgreSQL doğrulaması

Üç migration kalıcı veritabanına uygulandı. Model farkı ve bekleyen migration sayısı sıfır. Django sistem kontrolünde sorun görülmedi.

Son SQL sürümünde ayrı test veritabanında `migrate contracts 0001` özel kuralları geri aldı. `migrate contracts 0002` kuralları tekrar kurdu. Katalogdaki Faz 2C trigger sayısı bu sırada **68 → 0 → 68** olarak ölçüldü. Ardından tam paket **61/61** geçti.

| Katalog denetimi | Ölçülen sonuç |
| --- | --- |
| pg_tables | 29 iş tablosu. Bunların 11'i contracts modülünde. |
| pg_constraint, yalnız 11 yeni tablo | 11 PK, 72 FK, 22 CHECK, 19 UNIQUE. Sayı, standart ve bileşik FK'leri birlikte içerir. |
| pg_index, yalnız 11 yeni tablo | 73 indeks. 35'i benzersiz, 5'i koşullu. |
| pg_trigger | Faz 2C'nin cc_ önekli 68 etkin kullanıcı trigger'ı. Buna mevcut files tablosundaki kanıt koruması da dahil. |
| pg_proc | 22 yeni cc_ trigger fonksiyonu. costing_approve_time hâlâ procedure türünde. |
| Çekirdek entegrasyonu | Görev–teslimat ve görev–ek iş için iki proje kapsamlı FK katalogda mevcut. |

## Demo ve test sonuçları

`seed_demo --contracts` iki sözleşme sürümü, bir kabul edilmiş teslimat, dosya kanıtı, müşteri kararları, iki kalemli ek iş teklifi, kaydedilmiş alacak ve kısmi ödeme üretir. Test senaryosunda 1 EUR = 40,20 TRY kullanıldı.

| Sonuç | Doğrulanan değer |
| --- | ---: |
| Sözleşme net + vergi | 1.000 + 200 = 1.200 EUR |
| Sözleşme baz toplamı | 48.240 TRY |
| Ek iş kalemleri | 2 × 75 + 1 × 50 = 200 EUR |
| Teklif baz toplamı ve eforu | 8.040 TRY ve 180 dakika |
| Alacak brütü | 240 EUR |
| Ödeme ve aktif tahsis | 100 EUR, ödeme baz karşılığı 4.020 TRY |
| Kalan alacak | 140 EUR |

Ayrı PostgreSQL veritabanında 39 önceki test ve 22 yeni test çalıştırıldı. Sürüm numaraları, çift gönderim ve fazla tahsis yarışlarında testler iki farklı PostgreSQL backend PID'si kullandı. Bir doğrudan INSERT yarışında kalan 30 birime iki ayrı ödemeden 25'er birim dağıtılmaya çalışıldı. Son aktif toplam 95 oldu. İkinci tahsis 23514 ile reddedildi. Aynı demo iki çalıştırmada aynı iş etkisini ve audit sayısını korudu. Kalıcı geliştirme veritabanında sözleşme sayısı doğrulama sonunda sıfırdı. [İş akışı testleri](../contracts/tests.py) · [Yarış testleri](../contracts/test_concurrency.py)

İlk SQL kurulumunda PL/pgSQL içindeki CASE ifadesinin parantezi düzeltildi. İlk testte Django test istemcisiyle aynı adı taşıyan müşteri fixture'ı yeniden adlandırıldı. Core şema testindeki tam nullable sütun beklentisine iki görev FK'si eklendi. Yarış testi temizliğinde bekleyen FK olayları ALTER TABLE işlemini engelledi. Temizlik artık yalnızca kendi sentetik organizasyonunu, ayrılmış test veritabanında ve kısıtları önce doğrulayan tek transaction içinde kaldırır. Özel SQL migration'ı test veritabanında geri alınıp yeniden uygulandı.

## Kalan bağımlılıklar

Build kanıtı, DR-26 ve ilgili migration/testler Build & Release fazını bekliyor. Projenin archived durumunda ticari yazmalar kapanır. Diğer modüllerin proje yaşam döngüsü ve yeniden açma komutları Core sorumluluğundadır. Ayrıntı ekranları, portal navigasyonu ve dosya formatında rapor sunumu arayüz/raporlama fazına aittir. V3.0 kararlarının ürün kabulü henüz alınmadı. [Madde bazında durum ve test eşleştirmesi](requirements-traceability.md#faz-2c--sözleşme-teslimat-ve-tahsilat)
