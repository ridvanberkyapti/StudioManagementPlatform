# Piksel · Faz 4C kabul raporu

12 Aralık 2026. Başlangıç `phase-4b-complete` / `67b0773f8ffe91a9221abf0a50373c2d5c60aa01`. Temiz çalışma ağacında 122 PostgreSQL testi geçti. Faz 4C, önceki Django kabuğuna sözleşme, teslimat, müşteri kararı ve tahsilat akışlarını ekledi. Sekiz uygulama ve 46 iş tablosu korundu.

## Demoyu inceleme ve tekrar çalıştırma

[Yerel demo](http://127.0.0.1:8003/). Proje kökündeki Git dışı `.env.demo-4c` içinde yöneticinin `ADMIN_EMAIL` ve `ADMIN_PASSWORD`, müşteri onaycısının `APPROVER_EMAIL` ve `APPROVER_PASSWORD` alanları bulunur. İzleyici için `CLIENT_*`, ikinci firma için `OTHER_CLIENT_*` kullanılır. Finans hesabıyla **Örnek Piksel Stüdyosu** seçilir. Tarayıcı adresi, çerez adları ve gerçek veritabanı adı ayrı tutulur. Demo başlatıcısı hedef `studio_demo_4c` ve bağlantının yazılabilir olduğunu denetler. Önceki 8000–8002 girişleri önceki oturumda çalışıyordu. 12 Aralık devam koşusunda üç portta dinleyici bulunmadı. Yeni demo 8003'te HTTP 200 verdi.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput
.\.venv\Scripts\python.exe tools/serve_demo_4c.py --prepare
.\.venv\Scripts\python.exe tools/serve_demo_4c.py
# İkinci terminalde; yerel Chrome ve Node tarafından çözülebilen Playwright ile
.\.venv\Scripts\python.exe tools/commercial_browser_check.py
```

Hazırlık aynı çekirdek örnek ve hesapları yeniden kullanır. Chrome sürücüsü her koşu için ayrı bir sentetik müşteri projesi, proje üyelikleri ve kanıt dosyası oluşturur. E-posta ve parola yalnız yerel yapılandırmadan okunur. Sonuç kontrolü gerçek HTTP komutları sonrasında PostgreSQL kayıtlarını ayrı bağlantıdan okur.

## Çalışan ekranlar ve rol kapsamı

A yönetici, F finans, P proje yöneticisi, M ekip üyesi, S satış ve C müşteridir. P yalnız yönettiği projeleri, M yalnız atandığı projeleri görür. **P+** proje üyeliğinde finans izni bulunan yöneticidir. **C+** aynı firma ve proje için etkin onaycıdır. C yalnız paylaşılmış sürüm, teslimat ve kendi talebini okuyabilir. Onaycı ayrıca bekleyen yetkili teklifleri ve kendi karar verdiği teklifleri görebilir. Satış için iç mali değerler sunumdan çıkarılır. Testçinin ticari ekran yetkisi yoktur.

Aşağıdaki yollar `contracts/urls.py` içindedir. Değişkenler ilgili nesnenin UUID’sidir. Okuma işlemlerinde `contracts.workspace` alanı daraltır. Yazmalarda `CommercialProject`, ödeme kaydı ve iptalinde `CustomerPayments` kullanılır. Tablo son sütunundaki A–E aşağıdaki HTTP test grubunu ve Chrome senaryosunu belirtir. HTTP grupları aynı iş kuralını kapsar. Chrome’da bazı formlar açılarak, diğerleri sonuca kadar gönderilerek doğrulandı.

| URL | Rol | Görünüm, yetkili işlem veya servis | Gereksinim | Kanıt |
| --- | --- | --- | --- | --- |
| `/sozlesmeler/` | A/F/P/S/C | Filtreli sözleşme listesi ve son sürüm | FR-47–50 | A |
| `/sozlesmeler/yeni/` | A/F/P | Proje seçimi ve create_contract | FR-47 | A |
| `/sozlesmeler/{pk}/` | A/F/P/S/C | Sözleşme ve sayfalı sürüm geçmişi | FR-47–50 | A |
| `/sozlesmeler/{pk}/duzenle/` | A/F/P | Başlığı düzenle, edit_contract | FR-47 | A |
| `/sozlesmeler/{pk}/durum/` | A/F/P | Etkinleştir, kapat veya gerekçeli iptal, contract_status | FR-47 | A |
| `/sozlesmeler/{pk}/surum/yeni/` | A/F/P+ | Kapsam ve kurla new_version | FR-48–49 | A |
| `/surumler/{pk}/` | A/F/P/S/C | Sürüm, gönderim ve karar | FR-48–50 | A |
| `/surumler/{pk}/duzenle/` | A/F/P+ | Taslakta edit_version | FR-49–50 | A |
| `/surumler/{pk}/gonder/` | A/F/P+ | Kapsam ve toplamın onayından sonra send_version | FR-48–49 | A |
| `/teslimatlar/` | A/F/P/M/C | Proje, durum, gecikme, başlık ve uygun roller için sözleşme filtresi | FR-51–53 | B/E |
| `/sozlesmeler/{pk}/teslimat/yeni/` | A/P | Kabul ölçütleriyle new_delivery | FR-51 | B |
| `/teslimatlar/{pk}/` | A/F/P/M/C | Teslimat ve numaralı gönderim geçmişi | FR-51–53 | B/E |
| `/teslimatlar/{pk}/duzenle/` | A/P | Planlanan veya süren teslimatta edit_delivery | FR-51 | B |
| `/teslimatlar/{pk}/durum/` | A/P | delivery_status ile başlatma veya iptal | FR-51 | B |
| `/teslimatlar/{pk}/paylasim/` | A/P | share_delivery ile paylaşma veya geri alma | FR-11/63 | B/E |
| `/teslimatlar/{pk}/gonder/` | A/P/M | Dosya, build veya ikisiyle submit | FR-52 | B |
| `/teslimatlar/{pk}/kanit/{submission}/{kind}/` | A/F/P/M/C | Güncel kapsamdan geçen kanıta yönlendirme | FR-52/63 | B/E · hedef HTTP testinde |
| `/ek-is/` | A/F/P/C | Filtreli talepler, müşteride yalnız kendi talepleri | FR-54/63 | C/E |
| `/sozlesmeler/{pk}/talep/yeni/` | A/F/P/C+ | Sözleşme ve isteğe bağlı teslimatla new_request | FR-54 | C |
| `/ek-is/{pk}/` | A/F/P/C | Talep, sınıf, durum, güncel teklif ve geçmiş | FR-54–56 | C |
| `/ek-is/{pk}/durum/` | A/F/P | İnceleme, tamamlanma, gerekçeli iptal, request_status | FR-54 | C |
| `/teklifler/` | A/F/P/S/C | Teklif listesi | FR-55–56 | C |
| `/ek-is/{pk}/teklif/yeni/` | A/F/P+ | Kur, takvim etkisi ve bedelsiz gerekçesiyle new_quote | FR-55 | C |
| `/teklifler/{pk}/` | A/F/P/S/C | Kalemler, efor, durum, izinli tutarlar ve karar | FR-55–56 | C |
| `/teklifler/{pk}/gonder/` | A/F/P+ | send_quote ve teklif kilidi | FR-55–56 | C |
| `/teklifler/{pk}/kalem/yeni/` | A/F/P+ | Taslakta quote_item | FR-55 | C |
| `/teklif-kalemleri/{pk}/duzenle/` | A/F/P+ | Taslakta edit_quote_item | FR-55–56 | C |
| `/musteri/` | C | Paylaşılmış nesneler, kendi talepleri ve karar kuyruğu | FR-11/53/63 | A/B/C/E |
| `/musteri/karar/{kind}/{pk}/` | C+ | version, delivery veya quote için decide | FR-48/53/55 | A/B/C/E |
| `/alacaklar/` | A/F/P+ | Proje bazında alacak, tahsilat, açık bakiye | FR-57–59 | D |
| `/alacaklar/{pk}/` | A/F/P+ | Ticari kaynak, para, vergi, kur ve tahsis geçmişi | FR-57–62 | D |
| `/teslimatlar/{pk}/alacak/yeni/` | A/F | Onaylı tek kaynakla new_bill | FR-57–59 | D |
| `/alacaklar/{pk}/durum/` | A/F | billing_status ile hazır, kayıtlı veya iptal | FR-57 | D |
| `/odemeler/` | A/F | Ödenen, tahsis edilen ve kullanılabilir tutarlar | FR-60–62 | D |
| `/odemeler/yeni/` | A/F | Müşteri firma için post_payment | FR-60 | D |
| `/odemeler/{pk}/` | A/F | Ödeme, kur, avans ve tahsis geçmişi | FR-60–62 | D |
| `/odemeler/{pk}/iptal/` | A/F | Gerekçeli void_payment | FR-60/62 | D · Chrome form, PostgreSQL kayıt |
| `/alacaklar/{bill_id}/odeme-sec/` | A/F | Alacağa uygun ödeme seçimi | FR-61 | D |
| `/odemeler/{pk}/alacak-sec/` | A/F | Ödemeye uygun açık alacak seçimi | FR-61 | D |
| `/odemeler/{pk}/tahsis/{bill_id}/` | A/F | İki kullanılabilir bakiye ve allocate | FR-61 | D |
| `/tahsisler/{pk}/ters-islem/` | A/F | Gerekçe, aktör ve zamanla reverse_allocation | FR-62 | D |
| `/ticari-rapor/` | A/F/P+ | Ticari rapor için proje seçimi | FR-119–120 | D |
| `/ticari-rapor/{pk}/` | A/F/P+ | receivables_page, döviz filtresi, CSV/PDF | FR-119–120 | D/E |

Ek giriş noktaları

| URL | Rol ve işlem | Kaynak ve doğrulama |
| --- | --- | --- |
| `/panel/` ve `/projeler/{id}/` | Panelde rol bazlı uyarılar, proje detayında izinli ticari bağlantılar | FR-11/13/21/119, A–E |
| `/bildirimler/`, `/bildirim/{org}/{id}/`, `…/okundu/` | Alıcı, etkin üyelik ve HTML detayında seçili stüdyo. Kaydı açarken güncel nesne yetkisi tekrar denetlenir. Okundu işlemi CSRF korumalı POST kullanır. | FR-121/122, B/E |
| `/rapor/{org}/receivables.csv` ve `.pdf` | A/F/P+ için proje, döviz ve sıra parametreleriyle aynı rapor. Dışa aktarma filtrelenmiş bütün satırları içerir. | FR-119/120, D/E |

## İş kuralları ve gerçek tarayıcı sonuçları

| Chrome | Kullanıcı işlemi | PostgreSQL ve erişim sonucu |
| --- | --- | --- |
| A | Yönetici proje seçti, sözleşme oluşturup etkinleştirdi. İki sürüm gönderdi. Müşteri ikinciyi kabul etti. | İlk sürüm `superseded`, ikinci sürüm `accepted`. Kabul edilen sürümün düzenleme formu 403 verdi. |
| B | Üye dosya gönderdi, yönetici paylaştı. Onaycı revizyon istedi. Üye yeni kanıt gönderdi. | 1 numaralı gönderim için revizyon, 2 için kabul kararı saklandı. Eski gönderime karar denemesi reddedildi. Build ve birleşik kanıt ayrıca PostgreSQL HTTP testinde sınandı. |
| C | Onaycı ek iş açtı, stüdyo talebi inceleyip iki kalemli teklifi gönderdi. | 2 × 75 + 1 × 50 = **200 EUR**, 180 dakika, 3 gün takvim etkisi. Onay sonrası kalem düzenleme 403 verdi. Ret ve terminal talep durumları HTTP testinde sınandı. |
| D | Finans kabul edilmiş teslimat için 200 EUR net + 40 EUR vergi kaydetti. 100 EUR tahsis etti. İkinci ödemeden 141 EUR denedi, ardından 40 EUR tahsis edip gerekçeyle geri aldı. | 240 EUR kayıtlı brüt, 100 EUR aktif tahsis, **140 EUR açık**. 141 EUR reddedildi. 40 EUR geçmişte ters işlem zamanı, aktörü ve sebebiyle duruyor. Yetkili CSV ve PDF indirildi. |
| E | İzleyici, onaycı, farklı firma ve farklı stüdyo kayıtları ayrı oturum ve kapsamlarla sınandı. Paylaşım kaldırıldı. | İzleyici karar ve finans ekranına giremedi. Başka firmanın teslimatı, sahibine özel talep ve kapatılmış bildirim 404 verdi. Müşteri CSV/PDF talepleri reddedildi. |

Son Chrome projesi **T4C-7D49F3A3**. Son raporda kabul edilmiş sözleşme neti 200 EUR, onaylı ek iş 200 EUR, değerlenmiş teslimat neti 200 EUR, değerlenmemiş kabul edilmiş teslimat sayısı 0. Bu kalemler ayrı ölçülerdir. `contracts/sql/receivables.sql` projedeki kayıtlı brüt ve aktif tahsisleri ayrı gruplar halinde toplar. Firma genelinde kullanılabilir avans **800,00 EUR**. Bu değer aynı firmanın diğer demo projelerini de içerir. Finansın kayıtları ticari takip içindir. Resmî fatura düzenleme ve banka transferi harici işlemlerdir.

## PostgreSQL testleri ve performans

Başlangıçta 122/122 test geçti. Son koşu **129/129**, **35,937 saniye**. Yedi yeni HTTP testinin tamamı `contracts/test_screens.py` içindedir. Başarısız komutun kayıt, idempotency veya audit artığı bırakmaması, aynı isteğin tek sonuç üretmesi, kapalı proje geçmişi, izin ve CSRF kontrolleri veritabanı sonuçlarıyla sınandı.

| Grup | Test yöntemi |
| --- | --- |
| A | `test_contract_versions_and_lifecycle` |
| B | `test_evidence_decisions_and_notification_revocation` |
| C | `test_request_quote_items_and_customer_scope` |
| D | `test_billing_allocation_and_failed_commands_are_atomic`, `test_reports_exports_and_finance_grants` |
| E | `test_isolation_csrf_archives_and_sensitive_fields`, B ve C gruplarındaki müşteri sınırları |
| Sayfalama ve SQL | `test_query_counts_with_additional_rows` |

13 ekran için aynı kullanıcıyla önce çekirdek örnekler, sonra 12 ek sözleşme, sürüm, teslimat, talep, teklif, kalem, ödeme, tahsis ve alacak ile ölçüm yapıldı. HTTP isteği başına sorgu sayısı iki hacimde de aşağıdaki değerlerde kaldı. Sayfa boyutu 1–100, varsayılan 25. Bunlar geliştirme verisinde SQL çağrı sayılarıdır. Üretim p95, kilit süresi ve dışa aktarma bellek profili Faz 6’da ölçülecektir.

| Sözleşme liste / detay | Teslimat liste / detay | Talep liste / detay | Teklif liste / detay | Alacak liste / detay | Ödeme liste / detay | Ticari rapor |
| --- | --- | --- | --- | --- | --- | --- |
| 9 / 8 | 10 / 7 | 8 / 8 | 8 / 8 | 8 / 8 | 5 / 6 | 10 |

İlk arşiv testi planlı projeden doğrudan arşive geçmeye çalıştı. PostgreSQL geçişi reddetti. Test normal aktif → tamamlandı → arşiv geçişleriyle düzeltildi. Hata şablonunun tema denetimi eksikti. Chrome JavaScript hatasını yakaladı, iki hata sayfasına ortak tema seçicisi eklendi. Nihai koşuda 49 görünüm × 2 tema × 6 genişlik (360, 390, 768, 1024, 1440, 1920 px) geçti. Belge gövdesinde taşma ve yakalanmamış JavaScript hatası sayısı sıfır. Karar penceresinde Escape ve düğmeye odak dönüşü sınandı. Ekran okuyucu ve üretim erişilebilirlik denetimi ayrı çalışmadır.

[21 gerçek PNG](frontend-4c/). [Sözleşme listesi](frontend-4c/sozlesme-listesi.png) · [Gönderim geçmişi](frontend-4c/gonderim-gecmisi.png) · [Karar penceresi](frontend-4c/musteri-onay-penceresi.png) · [Koyu ticari rapor](frontend-4c/ticari-rapor-dark.png) · [Mobil müşteri alanı](frontend-4c/mobil-portal-koyu.png).

## Kalıcı veri, izlenebilirlik ve açık kararlar

PostgreSQL 17.12, 46 iş tablosu, 54 fiziksel tablo, 25 uygulanmış proje migration’ı ve 305 indeks doğrulandı. Django sistem kontrolü temiz, bekleyen migration ve model farkı sıfır. Tarayıcı yazıları `studio_demo_4c` içinde kaldı. 12 Aralık devam koşusunda `studio_management` için önce ve sonra `REPEATABLE READ, READ ONLY` ile 54 tablonun içerik ve satır sayısı karşılaştırıldı. Tablo başına sıralı satır JSONB MD5 değerleri birleştirildi, tablo adı/sayı/özet üçlülerinin kompakt JSON dizisi SHA-256 ile özetlendi. İki ölçümde de `0544c409a7702d2718ae529d72a583cd7fc3ca1110b3041a6b15ab00d0e2295a` elde edildi.

| Aile | Faz 4B tam | Faz 4C tam | Backend doğrulanmış |
| --- | ---: | ---: | ---: |
| FR | 74/125 | 85/125 | 115/125 |
| DR | 40/46 | 40/46 | 40/46 |
| NFR | 2/17 | 2/17 | 3/17 |
| Toplam | 116/188 (%61,7) | **127/188 (%67,6)** | 158/188 (%84,0) |

V2.0 FR-47–63 ve DR-15–25, Şekil 5.4a/5.4b ve önceki ticari teknik rapor kullanıldı. Kararların tek hedefi, sürüm ve gönderim kimlikleri, kalemden hesaplanan teklif toplamı ve çoktan çoğa tahsis geçmişi korundu. DR-16 için analizdeki toplam alanları ile şekildeki net/vergi ayrımı önceki şemada birlikte temsil edilir. Faz 4C bunu görünür kılar. FR-59 için PostgreSQL net tavanı onaylı kaynak sürümü üzerinden uygular. Revizyonlar arasında birikimli tavan ürün kararı bekler.

- V2.0 rol notuyla bu fazın salt okunur izleyici kabulü farklıdır. Portal talep açmayı proje onaycısına verir. Mevcut V2.0 servis sözleşmesi ve sonraki API politikası karar kaydında açıklanır.
- Arşiv sonrası zorunlu mali düzeltme, ilk platform yöneticisi, yeni kullanıcı parola belirleme ve global profil güncelleme yetkisi ürün kararı bekler.
- NFR-10 kişisel veri/saklama, üretim rolleri ve RLS, sağlayıcı tarafında dosya erişiminin iptali ve teslim garantisi açık kalır. Uygulama bağlantıyı yeni istekte kapatır. Daha önce kopyalanmış harici URL sağlayıcının yetkilerine tabidir.
- Genel bildirim merkezindeki eski panel bağlantıları ve diğer modüllerin nesne detayları Faz 4F’ye kalır. FR-126–129 için yayımlanmış kaynak metni yoktur.

Faz 4D için temel hazırdır. Release ve QA iş ekranları ayrı teslimdir. Yerel teslim kimliği `git rev-parse phase-4c-complete` ile alınır. [Ana matris](requirements-matrix.md) · [Tüm açık maddeler](requirements-gap-analysis.md) · [Karar kaydı](v3-decision-register.md) · [Devir kaydı](HANDOVER.md).
