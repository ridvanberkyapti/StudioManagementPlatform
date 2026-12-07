# Faz 2E · Publisher CRM

V2.0 §2.1.10, §3.8, Tablo 2.1 ve Şekil 5.8’e göre CRM, mevcut Core firma/kişi kayıtlarını kullanır. Şekil 5.9 ortak dosya modelini içerir. FR-103–114 için servisler kullanılabilir. Günlük takip ve pipeline ekranları Faz 4’te yapılacaktır.

## Veri sözlüğü ve işlem sınırları

Her tablo UUID PK, zorunlu organization_id ve iki timestamptz taşır. Tüm nesne referansları UUID FK ve organizasyon uyumunu sağlayan bileşik FK ile korunur.

| Tablo | Alanlar |
| --- | --- |
| opportunities | project, contact, owner_member ve converted_project isteğe bağlı FK, party zorunlu FK. type varchar(20), title varchar(255), stage ve previous_stage varchar(20), next_followup_on date NULL, estimated_value_original numeric(18,2) NULL, currency varchar(3), lost_reason text. Organizasyon/aşama/takip tarihi indeksi. |
| activities | opportunity zorunlu, contact isteğe bağlı, occurred_at timestamptz, channel varchar(12), summary ve next_action text, followup_on date NULL. Teknik party_id fırsattan doldurulur. Fırsat/zaman/UUID indeksi. |
| opportunity_materials | opportunity zorunlu, file ve build isteğe bağlı, sent_at timestamptz, note text, evidence_snapshot jsonb. Teknik build_project_id güncel build/proje bileşik FK’sini taşır. Fırsat/zaman/UUID indeksi. |

Firma/kişi, görüşmenin fırsatı/firması ve gönderilen build/proje eşleşmeleri veritabanında korunur. Teknik bağlam alanları SQL tarafından yazılır. Aynı firma çok sayıda bağımsız fırsata sahip olabilir. İlk kayıt identified ile başlar. Tür publisher_deal veya codev_sale, tutar varsa negatif olmayan değer ve üç büyük harfli para birimi birlikte gerekir. Talep edilen tahmin bir muhasebe hareketi oluşturmaz. [Modeller](../crm/models.py) · [Kurallar](../crm/migrations/sql/rules.sql) · [Ters SQL](../crm/migrations/sql/rules_reverse.sql)

- **Satış aşaması.** identified → contacted → materials_sent → meeting → proposal → won. Etkin aşamadan paused veya lost seçilebilir. Paused yalnızca önceki aşamaya dönebilir veya gerekçeyle lost olabilir. Won/lost terminaldir. İlk oyun ve firma bağlamı sabittir. İstemcinin previous_stage alanına yazdığı değer geçiş geçmişini belirleyemez.
- **Görüşme.** Call/email/meeting/other kabul edilir. Sonuç anlamlı metin içermelidir. Trigger fırsat satırını kilitler. occurred_at ve eşitlikte UUID sırasına göre en yeni görüşme fırsatın takip tarihini belirler. Bu görüşmede tarih boşsa mevcut tarih temizlenir. Sonradan girilen daha eski görüşme takip tarihini geri almaz. Satış sorumlusu daha sonra tarihi elle düzenleyebilir. Geçmiş görüşmeler sabittir.
- **Materyal.** En az bir dosya veya build gerekir. Projesiz fırsata sadece organizasyon düzeyindeki dosya bağlanabilir. Projeli dosya ve build konu oyunuyla eşleşir. PostgreSQL dosyanın UUID/ad/kalıcı adres/sürümünü, build’in UUID/numara/etiket/platform/commit ve dosya sürümünü gönderim anında JSONB’ye alır. Etkin dosya ve dolu sürüm referansı gerekir. Geçmiş gönderimler UPDATE, DELETE ve TRUNCATE’a kapalıdır. Harici kaynağın saklama ve byte düzeyinde sürüm garantisi ayrı işletim konusudur.
- **Dönüşüm.** Satış servisi aktörü kontrol eder, istek kaydını alır, fırsat satırını FOR UPDATE ile kilitler. Won durumundaki fırsat için seçilen müşteri projesi aynı firmaya ait olmalıdır. Yayıncı için kendi konu oyunu, stüdyo mülkiyetindeyse mevcut hedef olarak kullanılabilir. Yeni client_codev yalnızca etkin client firması, uygun etkin yönetici, kod ve adla planned olarak oluşturulur. Eski firmayı yeniden kullanır. Yeni proje, bağlantı, audit ve istek sonucu birlikte commit edilir. Aynı dönüşüm mevcut proje kimliğini döndürür. Farklı hedef talebi hata verir. Bağlantı kurulduktan sonra doğrudan SQL ile silme/değiştirme reddedilir.
- **Erişim.** Admin ve sales firma/kişi, fırsat, sorumlu, aşama, görüşme, gönderim ve dönüşümü yönetir. Satış kullanıcısının yeni gönderiminde dosya kendisine ait veya müşteriye görünür olmalıdır; build ve dosyası paylaşılabilir olmalıdır. Finance organizasyon CRM listesini/geçmişini okur. Proje yöneticisi kendi konu veya dönüşüm projelerinin fırsatlarını okur; liste mali tahmini döndürmez. Admin dışındaki geçmiş sonuçları dosya URL’lerini, build dosyası ve commit metadata’sını çıkarır. Günlük satış kuyruğu ve AQ-06 admin/sales içindir. Member, client ve tester’a satış geçmişi açılmaz. [Servisler](../crm/services.py)

## Takip, rapor ve test

`followups` today, overdue, due, unassigned ve no_action kuyruklarını sunar. Gün, UTC zaman damgasından organizasyonun IANA zaman diliminde çözülür. Won dönüşüm takibi pipeline’da görünür. Won, lost ve paused günlük satış kuyruğundan çıkarılır. Sonraki aksiyon son görüşmeden okunur. `opportunities` firma, konu proje ve aşama filtreleri sağlar.

AQ-06 her fırsat için LATERAL alt sorgularla son görüşme ve son materyali seçer. Aşama/firma/sorumlu/para birimi gruplarını ve aşama toplamını verir. Bugün, gecikmiş, atanmamış, aksiyonsuz ve dönüşmüş sayıları koşullu toplamlardır. Bir fırsatın birden fazla gönderimi tutarını çoğaltmaz. Tahmin girilmemiş grupta toplam NULL kalır. [AQ-06](../crm/sql/aq06.sql) · [Rapor servisi](../crm/reports.py)

| Test demosu, 7 Aralık 2026 | Tahmini değer | Bugün | Gecikmiş | Dönüşen |
| --- | ---: | ---: | ---: | ---: |
| identified / TRY | 1.000,00 | 1 | 0 | 0 |
| identified / USD | 1.000,00 | 0 | 1 | 0 |
| won / para birimi girilmemiş | NULL | 0 | 0 | 1 |

Tablo 2.1 CRM okumasını finance ve proje yöneticisine, yönetimi sales ve admin’e verir. V3.0 onayı bekleyen tercihler: FR-114 atanmamış takibi için DR-40’taki zorunlu sorumlu NULL olabilir. Paused dönüşü için previous_stage, FR-113 için sürüm snapshot’ı eklendi. Yayıncıyı otomatik müşteriye çevirme yoktur. İki ticari kimliğe birden ihtiyaç duyan firmalar için ürün kararı açık. E-posta kanalı bir görüşme kaydıdır. Gerçek e-posta, sağlayıcı ve geri yükleme tatbikatı sonraki fazlardadır.

Sekiz CRM iş akışı testi 64 aşama çifti, müşteri/proje/kişi kapsamı, tarihler, tarihsel sürüm, mevcut ve yeni proje, finansal yan etkilerin yokluğu, tekrarlar ve gerçek bağlantı hatasında tüm transaction’ın geri alınmasını kapsar. Ortak yarış paketinde iki bağlantının aynı won fırsattan tek proje oluşturduğu doğrulanır. [CRM testleri](../crm/tests.py) · [Yarış testi](../assets/test_concurrency.py) · [Demo komutu](../crm/management/commands/demo_phase2e.py) · [Kabul kaydı](progress.md)
