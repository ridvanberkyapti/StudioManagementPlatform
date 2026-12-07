# Faz 2D · Playtest ve QA teknik raporu

7 Aralık 2026. İki sentetik testçi aynı build için 5 ve 3 puan verdi. AQ-04 ortalamayı **4**, örneklem büyüklüğünü **2** olarak döndürdü. Bir katılımcı zorunlu metin sorusunu yanıtlamadığı için oturumu tamamlayamadı. Son PostgreSQL regresyon koşusunda **79 testin 79'u geçti**.

## Oturumdan cevaba

V2.0 §2.1.8, §3.6 ve Şekil 5.6 oturumu build'e, soruyu oturuma, cevabı katılımcı ve soruya bağlar. Sekiz yeni Faz 2D tablosunun beşi QA'ya aittir. Her biri UUID, zaman damgaları ve zorunlu organizasyon FK'sini kullanır.

| Tablo | Veri ve PostgreSQL koruması |
| --- | --- |
| test_sessions | Build, ad, amaç, yönerge, açılış ve kapanış zamanı. Açılış kapanıştan önce olmalı. Draft oturum open veya cancelled olabilir. Open oturum closed veya cancelled olabilir. Açılmış oturumun test koşulları kilitlenir. |
| test_participants | Oturum ve contact çifti tekil. İsteğe bağlı tester üyeliği contact'ın bağlı olduğu kullanıcıyla eşleşir. Cihaz, oynama dakikası, video dosyası ve yorum tutulur. Süre negatif olamaz. |
| questions | Oturum içinde sıra tekil. Soru metni, text/rating türü ve zorunluluk saklanır. Açılan oturumda ekleme, değiştirme ve silme reddedilir. |
| responses | Katılımcı ve soru çifti tekil. Ek session_id sütunu, iki bileşik FK ile iki ucun aynı oturumda olmasını sağlar. Rating 1–5 arasında tam sayı, metin yanıtı boşluk dışında en az bir karakter içermelidir. Eksik cevap için satır oluşturulmaz. |
| bugs | Bildirilen build sabittir. İsteğe bağlı oturum ve katılımcı aynı build ve oturumda olmalıdır. Ek project_id sütunu düzeltme build'i, doğrulama build'i ve duplicate hedefi için proje kapsamlı FK'leri mümkün kılar. |

Katılım invited → started → completed ilerler. Invited veya started durumunda withdrawn seçilebilir. Başlama, yanıtlama ve tamamlama açık oturumun zaman aralığını denetler; kapanış anı aralığın dışındadır. Tamamlama, her zorunlu soru için cevap arar. Testçi, katılımcı kaydı üzerinden kendi yanıtlarını düzenler. Yönetici ve proje yöneticisi oturum ve anketi yönetir. Atanmış ekip üyesi oturum ve soruları okuyabilir. [Servisler](../qa/services.py) · [Kısıtlar](../qa/migrations/sql/scope.sql)

## Rıza ve kişisel veri

Davet, consent_at üretmez. Doğrulanmış tester hesabı kendi daveti için açıkça consent=True gönderdiğinde PostgreSQL başlangıç zamanını sunucuda yazar. Rıza geçmişe dönük değiştirilemez. Portal build bağlantısını yalnızca rıza vermiş, başlamış katılımcıya, açık zaman aralığında ve etkin dosya/build için verir. Başka bir testçinin cihazı, videosu, yorumları ve cevapları bu projeksiyona girmez.

Tek organizasyona ait dış testçi hesabında kimlik maskeleme kullanıcının açık talebiyle tek transaction içinde çalışır. Hesap devre dışı bırakılır, parola kullanılamaz hâle getirilir, bağlı kişi bilgileri maskelenir, kişisel yorumlar ve cihaz alanları temizlenir. Özel videonun yerel bağlantısı kaldırılır. Geçmiş kararlar, UUID'ler, puan ve rıza zamanı korunur. Test, kapatılmış oturumdaki metin yanıtının maskeleme yoluyla gizlendiğini ve puanın korunduğunu doğrular. [Maskeleme servisi](../qa/privacy.py)

**NFR-10 kısmen tamamlandı.** Paylaşılan hesaplar veya başka iş kayıtlarında kullanılan video kanıtları inceleme gerektirir. Harici depodaki dosyanın imhası, saklama süresi, rıza metninin sürümlenmesi ve çoklu organizasyonlarda sorumluluğun kimde olduğu V3.0 için açık konulardır. Uygulama içi davet ve sunucu tarafı rıza işlemi çalışır. Rıza ekranı arayüz fazına, harici davet teslimi sağlayıcı entegrasyonuna bağlıdır.

## Hata yaşam döngüsü ve yayın etkisi

Ana akış open → triaged → in_progress → resolved → verified → closed şeklindedir. Resolved veya verified aşamasında sorun sürüyorsa reopened seçilebilir. Reopened tekrar in_progress olur. Triaged aşamasında duplicate için aynı projede asıl hata, not_applicable için gerekçe zorunludur. Closed, duplicate ve not_applicable son durumlardır. Üye kendisine atanmış hatada çalışma ve çözüm ilerlemesini kaydeder. Triage, önem derecesi ve doğrulama kararları yönetici kapsamındadır.

Açık critical veya blocker, aday build'in yayınını engeller. Resolved aşaması doğrulama yapılana kadar bu hesaba dahildir. Yeni hata, önem yükseltme veya yeniden açma hazır yayını aynı transaction'da preparing durumuna döndürür. Recursive CTE duplicate zincirini takip eder. Organizasyon satırının fiziksel olarak güncellenmesi, iki PostgreSQL oturumu aynı anda A → B ve B → A yazarken zincirin iki ucunun birlikte kabul edilmesini önler. Yarış testinde bir bağlantı başarılı oldu, diğerine SQLSTATE 23514 döndü. [İş akışı SQL'i](../qa/migrations/sql/workflow.sql) · [Bağımsız bağlantı testleri](../releases/test_concurrency.py)

## AQ-04 ve kontrol hesabı

Yetkilendirme sorgulardan önce çalışır. Rapor admin ve ilgili proje yöneticisine açıktır. Ayrı parametreli sorgular hata, katılım ve cevapları kendi ayrıntı düzeyinde toplar. Örneğin soru başına örneklem yalnızca dolu rating değerlerinden gelir.

```sql
count(a.id) AS answers,
count(a.rating_value) AS rating_sample,
avg(a.rating_value) AS average_rating
```

| Demo ölçümü | PostgreSQL sonucu |
| --- | --- |
| Katılımcı | 2 davetli, 1 tamamlanmış, 1 tamamlanmamış |
| Eksik zorunlu yanıtı olan katılımcı | 1 |
| Rating sorusu | 2 cevap, ortalama 4 |
| Metin sorusu | 1 cevap, rating örneklemi 0, ortalama NULL |
| Açık hata | Web / klavye kırılımında 1 major; cihaz bilgisi olmayan kayıtta 1 critical; 0 blocker |

Build karşılaştırması için iki ayrı build'deki rating soruları seçilir. Soru metni, zorunluluk, amaç, yönerge ve platform eşit olmalı, aynı cihaz kırılımı kullanılmalıdır. Örneklemsiz tarafta ortalama NULL kalır. Bu ölçüt anlamsal eşdeğerliği otomatik olarak belirlemez. V3.0'da kontrollü soru kimliği ve test koşulu sınıflaması değerlendirilebilir. [Hata sorgusu](../qa/sql/aq04_bugs.sql) · [Oturum sorgusu](../qa/sql/aq04_sessions.sql) · [Soru sorgusu](../qa/sql/aq04_questions.sql) · [Rapor ve karşılaştırma servisi](../qa/reports.py)

## İşlem güvenilirliği ve doğrulama

İstek anahtarı, iş kaydı ve audit aynı transaction'dadır. Değişen içerikle yeniden kullanılan anahtar reddedilir. Davet, hata ataması ve otomatik yayın düşüşü bildirimleri commit sonrasında oluşturulur. Commit sonrasında dağıtıcı çalışamazsa bildirim kaybolabilir. Yanıt metni, cihaz tanımlayıcısı ve özel video URL'si kalıcı audit JSON'una kopyalanmaz.

Son tam paket ayrı test_studio_management üzerinde 7,492 saniyede çalıştı. Önceki 61 test ve 18 Faz 2D testi geçti. Testler rıza, kimlik maskeleme, yanlış oturum ve proje bağlantısı, kapalı oturum yazması, terminal hata durumları, kanıt görünürlüğü, rapor aritmetiği, eşzamanlılık, audit ve rollback kontrollerini kapsar. Kalıcı geliştirme veritabanına demo yüklenmedi. Özel SQL'in geri/ileri kontrolü ve katalog sayımları yayın raporundadır. [QA testleri](../qa/tests.py) · [Yayın teknik raporu](releases-technical-report.md) · [Gereksinim eşleştirmesi](requirements-traceability.md)
