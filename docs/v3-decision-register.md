# V3.0 karar kaydı

## 13 Aralık 2026 · Faz 6A ürün kararları

Aşağıdaki kararlar uygulandı ve doğrulandı. Önceki tarihlerde bu maddeler için sunulan seçenekler karar geçmişidir.

| Madde | Kabul edilen karar |
| --- | --- |
| FR-01 | İlk yönetici güvenilen işletim konsolunda tek seferlik kurulur. Stüdyo yönetici üyeliği ve audit kaydı aynı işlemde oluşur. |
| FR-03 | İlk parola alıcıya aittir. Bir saatlik, tek kullanımlık davet yenilendiğinde önceki bağlantı geçersizleşir. |
| FR-09 | Global profil hesap sahibine, üyeliğin rolü ve etkinliği ilgili stüdyo yöneticisine aittir. Yeni adres doğrulanınca eski Google bağı kaldırılır. |
| FR-23 | Aktif projenin yönetici üyeliği, hesabı veya yönetici rolü etkisini yitirdiyse proje yönetici panelinde sahipsiz sayılır. |
| FR-35, DR-11 | Çalışma gününün tarifesi onayda dondurulur. Saatlik snapshot ile kaydın toplam maliyeti ayrı alanlardır. |
| FR-106, DR-40 | İlk temastan itibaren aktif fırsata aynı stüdyodan etkin sorumlu gerekir. Duraklama kaynak aşamayı, terminal durum tarihsel sorumluyu korur. |
| DR-12, DR-16, DR-37 | Gider türü, gerçekleşme günü ve iptal gerekçesi sözlüğe alındı. Sözleşme sürüm toplamı brüt, faturalama dayanağı net. Lisans denetçisi ve denetim zamanı zorunlu. |

**Açık ürün kararları.** FR-59 için birikimli faturalandırma tavanı bir öneridir. Finans ekibi önce revizyonun eski sürümü hangi koşullarda ikame ettiğini ve farklı dövizlerde birikimi belirlemelidir. Bugünkü tavan onaylı kaynak sürümünün net tutarıdır. NFR-10 için rıza, erişim denetimi ve sınırlı maskeleme kapsamı sürer. Saklama süresi, hukuki dayanak ve yedekler dahil imha politikası yetkili veri sorumlusunun kararını bekler.

[Alan sözlüğü](phase-6a-data-dictionary.md) · [Regresyonlar ve kabul](phase-6a-report.md)

## 12 Aralık 2026 · Müşteri temsilcisinin yazma yetkisi

V2.0 rol açıklaması temsilcinin kendi ek iş talebini açabilmesine izin verir. Faz 4C kabul metni `client_viewer` için salt okuma ister. Çalışan portalda izleyici okuyabilir. İlgili proje için `client_approver` olan temsilci kabul edilmiş sürümü bulunan sözleşmede talep açabilir. Mevcut iç servis sözleşmesinin V2.0 davranışı korunur. Ürün sahibi gelecek API ve arayüzler için tek rol kuralını onaylamalıdır. Sürüm başına net tavan, arşiv sonrası zorunlu mali düzeltme ve harici sağlayıcı iptal politikaları açık kalır. [Yetki sınamaları](frontend-4c-report.md)

8 Aralık 2026. Bu tablo yürürlükteki uygulamayla ekip onayı bekleyen değişikliği ayırır. Kaynak sırası ders teslimi için yönerge, ürün davranışı için V2.0 ve ilgili ER, tarihçe için V1.1/sunumdur. Karar sahibi ürün ekibidir; saklama ve lisans konularında yetkili veri/hak sahibi de katılmalıdır.

| Kaynak / öncelik | Bugünkü davranış | Seçenek, etkisi ve karar kapısı |
| --- | --- | --- |
| FR-15/23, DR-06, Şekil 5.2 · P1 | Yönetici NOT NULL. Gecikmiş blocked ve tarife uyarıları var. | “Sahipsiz” pasif yönetici mi, geçici atamasızlık mı? İlki mevcut şemaya uyar, ikincisi FK/iş akışı değiştirir. Faz 4 öncesi. |
| FR-18/24/32/62 · P1 | Arşiv yeni proje işi ve silmeyi engeller. Gerekçeli yeniden açma completed → active için uygulanır. QA’da dar kişisel veri maskesi istisnası var. | Arşiv sonrası mali zorunlu düzeltmede bağımsız ters kayıt mı, sınırlı yetkili süreç mi? Ürün ve finans onayı olmadan arşivden açma yolu tanımlanmadı. |
| FR-35, DR-11, Şekil 5.3 · P1 | Onay anında çalışma gününün tarifesi sabitlenir. Saatlik rate_snapshot_base, toplam cost_base, iade gerekçesi return_reason. | Onay gününü seçmek ücret değişiminde geçmiş dönem maliyetini değiştirir. Sözlük ve yürürlük tarihini onayla. Onaylı tarihin/projenin düzeltilmesi ayrıca karara bağlı. |
| FR-39, DR-12, Şekil 5.3 · P2 | expense_type, incurred_on ve void_reason mevcut. Üretilen amount_base zorunlu. | Dış gider sınıfları ve yazılı veri sözlüğünü birleştir. İç işçilik dış gider olarak kaydedilemez. |
| FR-49/58/59/119, DR-15/16, Şekil 5.4/5.4a/5.4b · P1 | Net, vergi, brüt ayrı; tavan onaylı kaynak sürümünde. Alacak raporu son kabul edilmiş sözleşme sürümünü ve onaylı teklifleri ayrı gösterir. | Revizyonlar arası kümülatif tavan, teklif tutarının vergi niteliği ve bağımsız teslimat değerlemesi netleşmeli. Bedelsiz/değerlenmemiş teslimat sayısı ayrıca gösterilir. Dövizler birleştirilemez. |
| FR-71/72/91, Şekil 5.5/5.6 · P2 | Hazırlık engelleri, eski kanıt ve örneklem raporu var. Build karşılaştırması soru, yönerge, amaç, platform ve cihaz eşleşmesinde yapılır. | Semantik eşdeğerlik sözlüğü ve örneklem sunumunu QA ekibi onaylasın. Faz 4 ekranı genel başarı tahmini yapmamalı. |
| FR-95/97/98, DR-36/37, Şekil 5.7 · P1 | Lisans varsayılan unknown. İzin belgesi/notu ile yetkili gerekçeli kullanım bağı ayrıdır. Kontrol eden ve zaman zorunlu. | Belge yeterliliği ve lisans istisnasının hukuki etkisi hak sahibine bağlı. DR-37 opsiyonelliğiyle uzlaştır; onaysız otomatik uygunluk verme. |
| FR-106/109/114, DR-40, Şekil 5.8 · P1 | Atanmamış fırsat kuyruğu için owner nullable. Kazanılan fırsat gelir üretmez. | Hangi aşamada sahip zorunlu? Publisher için yeni client_codev dönüşümünde firma statüsü nasıl onaylanacak? Varsayılan firma türünü sessiz değiştirme. |
| FR-115/121/122, Şekil 5.9 · P2 | Append-only audit ve commit sonrası bildirim. CRM takip günü için periyodik çağrılabilir komut var. | Teslim garantisi istenirse kalıcı olay kuyruğu, tekrar deneme ve gözlemleme gerekir. Önce gereken hizmet düzeyini tanımla. |
| NFR-07/09 · P1 | Tenant FK ve servis sınırı, tek DB sahibi rolü, uygulamada dosya paylaşım iptali. | Migration sahibi/çalışma rolü ayrımı, güvenilir tenant bağlamı, sağlayıcıda süreli erişim. Karar sonrası izole deneme. Faz 5/6. |
| NFR-10 · P1 | Tekil harici testçide rızalı katılım ve kapsamlı yerel maskeleme. Ortak kayıt otomatik silinmez. | Sürümlü rıza, çoklu üyelik, ortak kanıt ve harici kopyalarda inceleme; mali/audit ve yedek için ayrı saklama süresi, erişim, kurtarma sonrası silme. Veri sorumlusu onayı beklenir. |
| NFR-04/16/17 · P1/P2 | Sentetik plan ve şifreli arşiv doğrulaması var. | Hedef p95, RPO/RTO, saklama, sahiplik ve felaket halinde DPAPI kurtarma usulü belirlensin. Otomatik günlük yedek ve tam restore Faz 6. |
| Yönerge, ilk sunum, Şekil 5.1 · P2 | 46 tablo, V2.0’da 13 FR başlığı ve 125 FR. V1.1 120 FR/45 DR/16 NFR, sunum 129 FR ve 14 başlık bildirir. | FR-126–129 yayımlanmadı. Yeni metin/nihai ER ve sosyal giriş, e-posta ve veri alışverişi kapsamı ekipçe onaylanmalı. Faz 5/7. |

## Faz 4B · Yönetim politikaları

Yeni stüdyo kurulum ekranı, platform düzeyi kurulum yetkisi olan ve seçili stüdyoda etkin yönetici üyeliği bulunan hesabı kabul eder. İlk üyelik aynı transaction’da açılır. İlk platform hesabının kim tarafından tahsis edileceği ürün/işletim kararıdır. Çalışma alanı yöneticisi kendi stüdyosunun üyelerini yönetir. Son etkin yöneticinin pasifleştirilmesi ve rolünün düşürülmesi, kilitlenen organizasyon satırı altında engellenir. Ortak global kullanıcı profilinin sahibi ve yeni üyeye parola belirletme akışı açık kalır. [Kapsam ve testler](frontend-4b-report.md)

[Kaynak belgeler arasındaki tarihsel karşılaştırma](requirements-traceability.md) · [Kişisel veri incelemesi](security-audit-report.md) · [Açık maddeler](requirements-gap-analysis.md)
