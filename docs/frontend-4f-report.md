# Faz 4F · Ortak ekranların kabul kaydı

13 Aralık 2026. Faz 4E etiketinde 139 otomatik test ve 152/188 doğrulanmış gereksinim vardı. Faz 4F sonunda yedi yeni regresyon testiyle PostgreSQL paketi 146/146, gerçek Chrome koşusu 3/3 geçti. Aynı 188 satırın 156'sı bütün uygulanabilir katmanlarda doğrulandı (%83,0).

## Ekranlar ve erişim

| Ekran | İş akışı | Yetki sınırı |
| --- | --- | --- |
| [Rapor merkezi](http://127.0.0.1:8006/raporlar/) | Proje maliyeti, kapasite, bütçe, açık alacak, build hataları, test sonuçları, satış hattı, yayına hazırlık ve lisans riskleri. Projeli raporda önce yetkili proje seçilir. | Rapor aileleri üyelik rolüne, proje listesi ilgili servisin kapsamına bağlıdır. Proje yöneticisinin mali raporu finans erişimi gerektirir. Üye kapasiteyi mevcut yetkisiyle görür. Müşteri ve testçi merkeze giremez. |
| Bildirimler | Metin ve okunma filtresi, tarih sırası, 12 kayıtlık sayfalar, filtreden bağımsız okunmamış sayısı ve hedef kayda geçiş. | Alıcı, seçili stüdyo ve hedef nesne her açılışta yeniden kontrol edilir. Okundu işlemi CSRF korumalı POST'tur. |
| Dosyalar | Ad, tür, sürüm, sahip, görünürlük, kalıcı adres ve isteğe bağlı proje. Detayda erişilebilir ilişkiler. Arşivleme tarihsel referansı korur. | Yönetici, proje yöneticisi, üye ve satış kendi kapsamlarında kayıt oluşturur. Yönetici veya yetkili sahip arşivler. Müşteri güncel paylaşılan teslimat kanıtına, testçi rıza verdiği etkin katılımının erişilebilir build'ine ulaşır. |
| Denetim | İşlem, kullanıcı, kayıt türü ve tarih aralığıyla filtrelenen liste ve salt okunur detay. | Yalnız seçili stüdyonun yönetici ve finans üyeleri. Önceki/sonraki değerler tanımlı alanlar ve değerlerle sınırlı. Serbest gerekçenin varlığı gösterilir, UUID biçimi dışındaki istek kimliği gizlenir. |
| Profil ve ayarlar | Profil, etkin organizasyon, rol, saat dilimi ve mevcut tema seçicisi. Yöneticiler için stüdyo ve üyelik yönetimine geçiş. | Yedi rolde ortak kabuk kullanılır. Global profil yazma, ilk yönetici tahsisi ve hesap etkinleştirmesi ürün kararına bağlıdır. |

Rapor seçimleri `common/center.py`, indirme denetimi `common/exports.py` içindedir. Bütçe ve maliyet aynı AQ-01 sonucunu kullanır. Hata ve test sonuçları ortak QA raporunun ayrı bölümleridir. Lisans durumu ve satış aşaması filtreleri indirme isteğine de taşınır. Açık alacak raporu mevcut döviz kırılımını korur.

Dosya komutları `common/file_library.py` içinde mevcut transaction, audit ve istek tekilleştirme servisini kullanır. Dosyanın kendisi harici sağlayıcıda kalır. Ekran yalnızca kalıcı HTTP(S) adresi kabul eder. Kullanıcı bilgisi, sorgu, fragment ve bilinen gizli değer biçimleri reddedilir. Arşiv işlemi uygulama içindeki erişimi sonlandırır. Sağlayıcıdaki izin ve önceden edinilmiş adresin geçerliliği ayrı bir entegrasyondur.

## Bildirim üretimi ve hedefler

| Olay | Alıcı ve doğrulanan hedef |
| --- | --- |
| Zaman onayı veya iadesi | Çalışanın kendi çalışma kaydı |
| Kanıt gönderimi | İlgili firmanın proje onaycısı ve halen paylaşılan teslimat |
| Teslimat veya teklif kararı | İlgili projenin yöneticisi ve kararın ticari kaydı |
| Hazır yayının build'ine kritik veya engelleyici hata | Hazırlık koşulunu kaybeden yayının proje yöneticisi ve yayın detayı |
| Test daveti | Davetteki testçi üyeliği, bağlı kişi ve kendi katılım ekranı |
| Takip günü gelen fırsat | Mevcut satış sorumlusu ve fırsat detayı |

Bildirim satırı commit sonrasında üretilir. Alıcı ve olay anahtarı tekildir. Yeni ticari ve yayın bildirimleri ortak detay adresine açılır. Eski panel bağlantılarında tanınan olayların hedefi ilgili audit ve güncel nesne kapsamından çözülür. Nesne kimliği taşımayan eski genel duyuru, alıcı tarafından okunabilir. Satış takibini mevcut `notify_followups` komutu üretir. Düzenli çalıştırma ve başarısız teslimin izlenmesi FR-121 altında açıktır.

## Test ve veri kanıtı

| Kontrol | Gerçek sonuç |
| --- | --- |
| `.\.venv\Scripts\python.exe manage.py test --keepdb` | `test_studio_management` üzerinde 146 test, 106,739 saniye, sıfır hata. Django sistem kontrolü temiz. |
| `manage.py makemigrations --check --dry-run` | Model farkı bulunmadı. Kalıcı PostgreSQL 17.12 kataloğunda 46 iş tablosu, toplam 54 tablo, 305 indeks, 25 uygulanmış proje migration'ı ve sıfır bekleyen migration. |
| Kalıcı verinin başlangıç ve bitiş kontrolü | `studio_management` üzerinde salt okunur tekrarlanabilir okuma. Public şemasındaki her tablonun satır sayısı ve sıralı satır özetleri üzerinden SHA-256 her iki okumada da `0544c409a7702d2718ae529d72a583cd7fc3ca1110b3041a6b15ab00d0e2295a`. |
| Gerçek Chrome | `studio_demo_4c`, son koşu kimliği `3daed00c`. Üç senaryo geçti. Yönetici ve satış işlemleri demo veritabanında doğrulandı. |

Yedi yeni testin kaynağı [common/test_center.py](../common/test_center.py). Testler rapor ailelerini ve iki dışa aktarma biçimini, altı olay grubunun hedefini, CSRF ve okunmamış sayısını, dosya ve portal sınırlarını, audit maskelemesini ve ayarları, yedi rolün menülerini, lisans ve satış filtrelerinin CSV ile tutarlılığını kapsar. İlk hedefli koşuda örnek testçinin oturumu tamamladığı görüldü. Regresyon testi, tamamlamış testçinin 404 aldığını ve aynı oturumda halen katılan testçinin build dosyasını açabildiğini ayrı ayrı doğrular.

| Chrome senaryosu | Sonuç | Görüntü |
| --- | --- | --- |
| Yönetici rapor merkezinden alacak raporuna geçti, EUR seçip CSV ve PDF indirdi. | Dokuz rapor girişi. CSV'de EUR bulundu, USD yoktu. PDF imzası ve iki dosyanın adı doğrulandı. | [Masaüstü · açık tema](frontend-4f/rapor-merkezi.png) |
| Satış sorumlusu okunmamış takibi ve fırsatı açıp bildirimi okudu. Yönetici atamayı kaldırdı. | Okunmuş listesinde kayıt bulundu. Aynı bildirim adresi atama kaldırıldıktan sonra 404 döndürdü. | [Mobil · koyu tema](frontend-4f/bildirim-merkezi.png) |
| Yönetici dosya bağlantısı oluşturup arşivledi ve audit detayını açtı. Testçi doğrudan adresleri denedi. | Veritabanında arşiv tarihi ve iki audit olayı doğrulandı. Testçi dosyada 404, denetimde ve rapor merkezinde 403 aldı. | [Masaüstü · koyu tema](frontend-4f/denetim-kaydi.png) |

İzole demo [127.0.0.1:8006](http://127.0.0.1:8006/) üzerinde çalışır. Yeniden başlatmak için proje kökünde `.\.venv\Scripts\python.exe tools\serve_demo_4f.py` çalıştırılır. Yerel giriş bilgileri Git dışında tutulan `.env.demo-4c` dosyasındadır. Yönetici için `ADMIN_EMAIL` ve `ADMIN_PASSWORD` kullanılır. Chrome koşusunu yinelemek için bu sunucu açıkken, mevcut Playwright paketinin bulunduğu Node ortamında `.\.venv\Scripts\python.exe tools\common_browser_check.py` çalıştırılır. Her koşu yalnızca izole demoda yeni bir sentetik takip ve dosya geçmişi bırakır.

## Önceki 36 açık gereksinimin sonucu

Faz 4F'de **dört madde kapandı**. FR-117 stüdyo kapsamlı salt okunur denetim, FR-119 merkezi rapor erişimi, FR-120 yetkili ve filtreli CSV/PDF, FR-122 tekil bildirimden güncel yetkiyle kayda geçiş ve okundu işlemi. FR-121 ve FR-123'ün arayüz katmanları da doğrulandı. Genel sonuçları aşağıdaki bağımlılıklara bağlıdır.

| Sıradaki iş | Sayı | Açık gereksinimler ve kapanış koşulu |
| --- | ---: | --- |
| Ürün kararı ve kaynak uzlaştırması | 13 | FR-01 ilk yönetici, FR-03 hesap etkinleştirme, FR-09 global profil, FR-23 yöneticisiz aktif proje, FR-35 tarife seçim tarihi, FR-59 birikimli tavan, FR-106 atanmamış fırsat. DR-11, DR-12 ve DR-16 mali alan sözlükleri, DR-37 lisans denetleyeninin zorunluluğu, DR-40 fırsat sahipliği. NFR-10 rıza, saklama ve imha. Her biri için yazılı ürün kararı gerekir. |
| Faz 5 entegrasyonu ve işletime aktarım | 4 | FR-123 ve DR-43 onaylı dosya sağlayıcıları ve özel adreslerin ömrü. NFR-09 sağlayıcı tarafında erişim iptali. FR-121 takip komutunun zamanlanması ve Faz 6'da kesinti/teslim doğrulaması. FR-03'ün davet teslimi, ürün kararı sonrası bu çalışmaya bağlanır ve sayımda bir kez yer alır. |
| Faz 6 doğrulaması | 15 | FR-13 tüm rol ve işlem kombinasyonları, FR-115 geçmiş audit yüklerinin minimizasyonu. NFR-01–04 temsilî veri, kilit bekleme, sayfalama/bellek ve p95. NFR-07–08 dağıtım rolü, izleme ve anahtar yönetimi. NFR-11–15 modüller arası responsive görünüm, liste erişimi, form geri bildirimi, değer gösterimi ve kritik işlem onayları. NFR-16–17 yedekleme ve ayrı hedefte geri yükleme tatbikatı. |

Kalan **32 satırın** 14'ü kısmi, 8'i kaynak uyuşmazlığı, 7'si işletim, 2'si ürün kararı, 1'i entegrasyon durumundadır. Tablodaki üç iş grubu her maddeyi bir sonraki adımına göre bir kez sayar. Markdown ve CSV aynı 188 kimliği içerir. Kaynakta metni bulunmayan FR-126–129 paydanın dışındadır. [Satır bazında matris](requirements-matrix.md) · [Açık gereksinimler](requirements-gap-analysis.md)
