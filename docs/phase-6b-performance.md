# Yerel yük, sorgu ve transaction ölçümü

PostgreSQL 17.12, Windows, Core i5-12500H, 16 mantıksal işlemci, 16.891.633.664 bayt RAM. Django geliştirme sunucusu ve istemciler aynı makinede. `studio_load_6b_16d2f5a8` içindeki ölçüm stüdyosunda 100 proje, 100 çalışan, 5.000 görev ve 20.000 taslak zaman kaydı var. Çalışmalar 200 güne dağıtıldı. Üretim verisi kullanılmadı.

## HTTP ve bellek

On ayrı sentetik yönetici oturumu, üç uç için birer ısınma isteğinden sonra ortak bir bariyerden başladı. Her kullanıcı 12 istek yaptı. Her uçta 40 yanıtın tamamı HTTP 200 ve doğru organizasyon içeriğiyle doğrulandı. p95 en yakın üst sıradır. Süreler ağ üzerinden tam HTML yanıtını almayı kapsar.

| Ekran | Önceki p95 (ms) | Son p50 (ms) | Son p95 (ms) | Son en yüksek (ms) |
| --- | ---: | ---: | ---: | ---: |
| Proje listesi | 991,6 | 393,6 | 542,8 | 668,3 |
| Proje detayı | 1.235,3 | 502,9 | 709,3 | 800,7 |
| Görev listesi | 962,1 | 400,0 | 521,2 | 643,8 |
| 120 istek birlikte | 1.126,1 | 427,5 | 643,8 | 800,7 |

Aynı makinede farklı zamanlarda yapılan bu iki koşu, HTTP farkının tamamını tek SQL değişikliğine bağlamak için yeterli değildir. Üç ekranın son p95 değeri geçici yerel 1.000 ms hedefini karşıladı. İzole veritabanıyla yapılan dört dönüşümlü A/B plan ölçümünde sonuç satırları eşleşti. AQ-01’de tek proje için ortanca süre 1,412 → 0,517 ms, 100 projede 124,597 → 38,712 ms oldu. Tarife exclusion kısıtı üye/gün başına en fazla bir tarife sağlayınca eksik tarife sayımı tek `LEFT JOIN` içinde yapılabildi. Gider ve işçilik toplamları kendi ayrıntı seviyelerinde kalır.

Ayrı tek kullanıcı denemesinde Django istemcisiyle ölçülen süre, yanıt boyutu ve Python `tracemalloc` tepe belleği aşağıdadır. Bellek rakamları süreç RSS'i veya PostgreSQL belleği değildir.

| İşlem | Süre | Yanıt | Python tepe belleği |
| --- | ---: | ---: | ---: |
| Haftalık kapasite ekranı | 232,6 ms | 16.715 B | 942 KiB |
| Kapasite XLSX dışa aktarımı | 136,5 ms | 9.584 B | 755 KiB |
| Proje görev formu ve seçimleri | 83,2 ms | 13.970 B | 288 KiB |

Liste sorguları ortak `listing` ile varsayılan 25, en çok 100 satır sunar. Varlık sürümleri, sürümün kullanıldığı projeler ve firma/kişi olay geçmişi de sayfa boyutuyla sınırlı SQL sorgusundan beslenir. QA ve CRM özetlerinin bir kısmı toplulaştırılmış sonucu Python’da sayfalar. Bazı seçim listeleri yetkili seçenekleri, dışa aktarma ise seçilen raporun tamamını belleğe alır. Ölçüm, çok daha büyük dışa aktarımların bellek üst sınırını belirlemez.

## Gelişmiş sorgular ve indeksler

`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` son koşusundan plan kökleri. Tüm satırlarda diskten okunan ortak blok sıfırdı. Yük özellikle Core ve Costing üzerindedir. QA, CRM ve lisans raporlarının bu stüdyodaki küçük veya boş sonuçlarından yüksek hacim performansı çıkarılamaz.

| Sorgu | Süre (ms) | Çıktı satırı | Önbellekte bulunan blok |
| --- | ---: | ---: | ---: |
| AQ-01 maliyet | 29,221 | 100 | 339 |
| AQ-02 kapasite | 3,338 | 100 | 340 |
| AQ-03 yayına hazırlık | 0,215 | 0 | 0 |
| AQ-04 hata / soru / oturum | 0,105 / 0,238 / 0,060 | 0 / 0 / 0 | 0 / 0 / 3 |
| AQ-05 lisans | 0,619 | 2 | 9 |
| AQ-06 satış hattı | 0,222 | 0 | 1 |
| Ticari alacak | 0,283 | 1 | 3 |

`time_member_day_idx` belirli üye/gün toplamını 3 tampon isabetiyle buldu. Projenin 50 görevinde PostgreSQL `tasks_project_id_288f49d9` üzerinden bitmap indeks taraması kullandı. 316 indeksin 141'i UNIQUE veya constraint desteği, 246'sı FK'nin ilk sütunuyla başlıyor. Kümeler örtüşür. Bu kategorilerin dışında beş otomatik metin desen indeksi ve Django oturum sonlanma tarihi indeksi var. Kısa pencerede 24 indeksin tarama sayacı pozitifti. **NFR-01 kısmi**. Özellikle entegrasyon alanlarının otomatik desen indeksleri için gerçek kullanım kanıtı eksik. Hiçbir indeks silinmedi.

## Eşzamanlılık ve tekrar koşusu

10 bağımsız PostgreSQL bağlantısı aynı çalışanın aynı gündeki süre kaydını beşer kez yazdı. Her transaction geri alındı. 50 işlemin rollback dahil p50 / p95 / en yüksek süresi 49,4 / 257,0 / 303,5 ms. Satır sayısı korundu. Bunlar uçtan uca transaction süreleridir. Eşzamanlı kesinleşen kayıtların doğruluğu ayrıca günlük toplam, tarife çakışması, kapasite, tahsilat dağıtımı, yayın ve CRM yarış testlerinde sınandı. E-posta teslimi commit sonrasındadır. Google belirteç değişimi bağ veya giriş için açılan transaction’dan önce yapılır.

Yeni bir ölçüm için ayrı bir `studio_load_6b_<8 hex>` hedefi hazırlayın. O süreçte `POSTGRES_DB` değerini bu hedefe ayarlayın, migrate edin. Boş hedefte bir kez `python tools/phase6_load.py seed`, aynı ortamla `python manage.py runserver 127.0.0.1:8016 --noreload`, sonra `python tools/phase6_load.py measure` ve `python tools/phase6_load.py locks` çalıştırın. Python komutları proje sanal ortamındandır. Üretim SLA’sı, veri dağılımı, eşzamanlı rol karışımı ve bildirim/harici ağ gecikmeleri ayrı işletim profilleri gerektirir.
