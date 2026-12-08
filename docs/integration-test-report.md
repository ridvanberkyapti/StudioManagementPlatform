# Faz 3 · Bütünleşik testler

8 Aralık 2026 · Ayrılmış test_studio_management · Django test runner, gerçek PostgreSQL 17.12. Senaryolar ORM, uygulama servisleri, PL/pgSQL, rapor SQL’i ve oturumlu Django test istemcisini birlikte kullanır. Bunlar tarayıcı otomasyonu değildir. TestCase içindeki commit callback’leri gerektiğinde captureOnCommitCallbacks ile açıkça yürütüldü; ayrı bağlantı gerektiren yarışlar gerçek commit kullanır.

| Senaryo | Akış ve bağımsız beklenti | Gözlenen |
| --- | --- | --- |
| A · Müşteri oyunu | Kod geliştirme fırsatı → won → aynı firmada yeni proje → ekip/görev. 90 dk × 120 / 60 = 180 baz işçilik. Sürüm/lisans → proje, build → playtest → hata ve yayın, paylaşılan gönderim → müşteri kabulü. Sözleşme neti 1.000 EUR, onaylı teklif 200, değerlenmiş teslimat 200, ayrıca bir değerlenmemiş teslimat. | AQ-01 180. Kayıtlı brüt 240 EUR, tahsil 100, açık 140 EUR. Çalışan, müşteri onaycısı, testçi ve proje yöneticisi güncel hedefi okuyabildi. Atama kaldırılınca 403, kanıt paylaşımı kaldırılınca 404. |
| B · Stüdyo oyunu | Owned proje → ekip ve kapasite → görev ve sürüm → build ve playtest. 20 saatten 12 atanınca 8 boş. 90 görev dakikasına iptal edilmiş 60 dakika eklenmemeli. | AQ-02 12/8/90. Kritik hata ready yayını preparing’e döndürdü. Düzeltme/doğrulama ile tekrar hazır. Yayıncı fırsatı ve build materyali AQ-06’da 250 USD. |
| C · İzolasyon ve hata | İki organizasyondan geçerli kimlikler, atama, geçersiz atlama, gerekçesiz açma, tekrar istek ve arşiv. Bağımsız bağlantı arşiv kilidinden sonra yeni görev yazmayı dener. | Yetkisiz geçiş reddi, başarısız istek anahtarları yok, yeniden açma gerekçesi audit’te. Tek arşiv audit’i, yeni yazmaya 23514, arşiv kaydı ve geçmiş görev için DELETE’e 23514. Kapatılan üyelik eski bildirimden 403 alır. |
| D · Finans uçları | 240 EUR brüt alacak → 100 + 40 EUR tahsis = 140 tahsil, 100 açık. Kalan 140 iken 141 tahsis reddedilmeli. İlk tarife 120, sonra 180. Önceki onay 90 dakikadan 60’a gerekçeyle düzeltilir. 5 EUR × 4 gider iptal edilir. | Defter 240/140/100 EUR. AQ-01 gerçekleşen 220, kalan bütçe 780, eksik tarife 1. Eski snapshot korunur. Yetkisiz üye export 403; yetkili CSV’de 100.00, PDF’de geçerli dosya imzası. |

Kaynak yöntemleri test_client_delivery_from_won_opportunity, test_owned_capacity_release_and_publisher, test_scope_archive_and_reopen ve test_financial_edges_and_export. Destekleyen testler aynı dizindeki arşiv yarışı, dizin, katalog, gizlilik, takip komutu ve dışa aktarma regresyonlarıdır. [Senaryolar](../core/test_phase3.py) · [Bağımsız bağlantı testi](../core/test_lifecycle_race.py)

## İşlem ve tekrar doğrulaması

- Ortak idempotency testinde aynı aktör/işlem/anahtar ve aynı içerik tek sonuç verir. Başka içerik reddedilir, başarısız etkiyle birlikte anahtar geri alınır. SQL karar yolu yetkiyi yeniden denetler. Fırsat dönüşümü, ödeme tahsisi ve sürüm gönderimi ayrı yarışlarla kapsanır.
- İş ve audit aynı transaction içindedir. Dış transaction rollback olduğunda onay, audit, anahtar ve bildirim artığı oluşmaz. Commit sonrasındaki süreç çökmesini taklit eden bir teslim garantisi bulunmuyor.
- Günlük süre, tarih aralığı, kapasite, ödeme, release/hata, lisans izni ve proje arşivi testleri ayrı PostgreSQL bağlantıları kullanır. Arşiv testinde farklı backend PID ve beklenen SQLSTATE doğrulandı.

## Koşu günlüğü

| Aşama | Sonuç |
| --- | --- |
| Faz 2E tabanı | 96/96, 9,914 sn |
| Devam başlangıcı | 106/106, 18,203 sn |
| DELETE korumasının ilk tam koşusu | 107 testte bir fixture temizleme hatası, 17,751 sn. Bekleyen ertelenmiş FK olaylarıyla trigger yeniden etkinleştirilemedi. Test transaction’ında önce SET CONSTRAINTS ALL IMMEDIATE uygulanarak düzeltildi. |
| Temizlik düzeltmesi | 107/107, 19,905 sn |
| Müşteri bildiriminde dosya/build paylaşımı tekrar denetlendikten sonra nihai koşu | **107/107, 17,809 sn**, sıfır atlanan test; sistem kontrolü 0 sorun. |

Komut `.\.venv\Scripts\python.exe manage.py test --keepdb --noinput`. Eski 96 yöntem korunmuş, Faz 3’te 11 yöntem eklenmiştir. Üretim yükü, bağımsız tarayıcı erişilebilirlik testi ve tam yedekten kurtarma bu süreye dahil değildir.
