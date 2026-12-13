# Faz 6B · Sistem denetimi ve yerel kabul

13 Aralık 2026. Başlangıç `phase-6a-complete`, commit `e4a8896008f538e90bd8a011dfe05d1e36821b26`. 15 teknik gereksinim incelendi. **12 kapanış, 179/188 doğrulanmış (%95,2), 9 açık.** Aşağıdaki sonuçlar belirtilen veri, cihaz, rol ve ortamlarla sınırlıdır. [Matris](requirements-matrix.md) · [CSV](requirements-matrix.csv)

| Madde | Sonuç | Kabul kanıtı veya kalan işlem |
| --- | --- | --- |
| FR-13 | Doğrulandı | Yedi rol için sunucu taraflı sayfa, yazma ve export kontrolleri. Başka stüdyo kimliğiyle yazma ve eski oturumla erişim reddedildi. Müşteri proje/firma ve testçi davet sınırları önceki regresyonlarda da geçti. Reddedilen istekler iş, audit ve istek kaydı üretmedi. |
| FR-115 | Doğrulandı | Onay, iade, ticari karar, üyelik, lisans ve CRM olayları mevcut paketle sınandı. Lisans değişikliğinde kaynak URL ve özel notların önce/sonra JSON'a kopyalanması düzeltildi. Beş kalıcı olayda taranan hassas anahtar ve bağlantı sayısı sıfır. Tarihsel veri için rıza ve saklama kararı NFR-10 kapsamında açık. |
| NFR-01 | Kısmi | Dokuz rapor SQL’i, tamponlar, kısıt ve FK indeksleri incelendi. AQ-01 iyileştirildi. Otomatik metin desen indekslerinin tümünü kullanan gerçek sorgular bu ölçüm penceresinde gösterilemedi. |
| NFR-02 | Doğrulandı | Aynı kapsamda 10 bağlantı / 50 yazma, rollback ve veri tutarlılığı doğrulandı. Önceden mevcut yarış testleri geçti. E-posta commit sonrasında, Google ağ çağrısı kimlik güncelleme transaction’ından önce. |
| NFR-03 | Doğrulandı | Ana listeler, kapasite ve alacak raporları sayfalı. Varlığın sürüm geçmişi, sürümün proje kullanımları ve firma/kişi olay geçmişindeki sınırsız satır gösterimi giderildi. Python'da sayfalanan toplu raporların ve tam dışa aktarımın bellek sınırları performans kaydında. |
| NFR-04 | Yerel hedef doğrulandı | 10 eşzamanlı kullanıcı ve 120 gerçek HTTP isteği. Proje listesi / detayı / görev listesi p95 değerleri 543 / 709 / 521 ms. Geçici yerel hedef 1.000 ms. |
| NFR-07 | İzole pilot geçti, kalıcı geçiş açık | Sahip olmayan rol ve 44 RLS tablosu. Aynı bağlantıda tenant değişimi, eksik bağlam, üyelik, yabancı proje, giriş, rapor, bildirim ve takip işi doğrulandı. Kalıcı ortam hâlâ tablo sahibiyle çalışıyor. |
| NFR-08 | Yerel kapsam doğrulandı | Git geçmişi, yerel gizli değerler, fixture/demo alan adları ve proje günlükleri kontrol edildi. Yapılandırma ve HTTP/HTTPS uyarıları ayrıldı. Üretim sır rotasyonu ve TLS işletiminde ayrı doğrulama gerekir. |
| NFR-11 | Doğrulandı | Önceki 4A–4F Chrome kanıtlarına ek olarak güncel profil ekranında 1.440 px açık ve 390 px koyu temada taşma ve ana işlem erişimi kontrol edildi. |
| NFR-12 | Doğrulandı | Sürüm geçmişi sıralı ve filtreli iki sayfada sınandı. CRM geçmişinde boş filtre, proje ve detay gezinmesi ve önceki modül senaryoları doğrulandı. |
| NFR-13 | Doğrulandı | Giriş, etkinleştirme, Google hesap bağı ve firma dosyası alanlarındaki görünür zorunluluk işaretleri tamamlandı. Etkinleştirme alanları Chrome’da, form hata/başarı akışları Django testlerinde sınandı. |
| NFR-14 | Doğrulandı | Para birimi ayrımı, NULL bütçe/kapasitenin gösterimi, metinsel durumlar ve 4B–4F rapor/ekran kanıtları birlikte incelendi. |
| NFR-15 | Doğrulandı | Önceki kritik onay senaryolarına ek olarak Chrome'da proje durum değişikliğinden vazgeçildi. Sunucuya sıfır POST gitti, proje etkin kaldı. |
| NFR-16 | İşletim açık | Günlük yedek komutu, DPAPI, dizin izinleri, şifreli arşiv ve FAILED → OK günlüğü doğrulandı. Günlük görev ve alarm kurulmadı. |
| NFR-17 | Yerel tatbikat doğrulandı | Güncel şifreli yedekten ayrı hedefe tam yükleme ve denetim 6,97 saniye. Kaynak ve kopya içerikleri, migration'lar, sahiplik, izinler ve katalog eşleşti. Hedefte gerçek onay procedure’ü, değişmez mali kayıt, audit ve geri alma doğrulandı. |

### Test, migration ve demo

Yerel denetimin sürüm noktası `phase-6b-complete` etiketidir. Kesin commit kimliği `git rev-parse "phase-6b-complete^{commit}"` ile okunur. Etiketin kabul kapsamı aşağıdaki testler, pilot ve tatbikattır. Üç teknik maddenin kalıcı işletim koşulları matriste açıktır.

- İzole `test_studio_management` üzerinde `.\.venv\Scripts\python.exe manage.py test --keepdb` ile **171/171 test, 71,595 saniye**. Önceki 168'e üç regresyon eklendi. Bunlar lisans audit verisinin sınırlandırılması, yedi rolün yetki kaybı ve varlık sürümlerinin filtrelenip sayfalanmasıdır. İlk hedefli koşu 17/17 geçti. Ekran görüntüsü alınmadı.
- Kalıcı `studio_management` üzerinde 46 iş ve 57 fiziksel tablo, 28 proje/entegrasyon ve 15 Django migration kaydı, bekleyen sıfır. Bu fazda yeni migration yok. Kalıcı veritabanı yalnız okundu. 57 tablo için adet ve satır özetlerinin birleşik SHA-256 değeri her iki kurtarma kopyasıyla aynı: `bc51da943056134a7358f5b7e12bf4d06c43886343e7310305bb1ad18fda6d7c`.
- Eski demo süreci 8007'de etkinleştirme ekranına 404 veriyordu. Ayrı `studio_demo_4c` üzerinde dört fırsat ve sıfır uyumsuz kayıt doğrulandı, önceki fazın bekleyen iki migration’ı uygulandı. Güncel demo 8008'de çalışıyor. Sentetik yöneticiyle panel, üyeler, profil ve rapor merkezi HTTP 200 döndürdü. Yeniden başlatmak için PowerShell oturumunda `$env:PIKSEL_DEMO_PORT='8008'` ayarlayıp `.\.venv\Scripts\python.exe tools/serve_demo_5.py` çalıştırın. [Güncel demo](http://127.0.0.1:8008/)

### Açık kalanlar ve işletime geçiş

Dokuz açık madde **NFR-01, NFR-07, NFR-16**, finans ve kişisel veri politikaları **FR-59, NFR-10**, takip görevi ve harici dosya sağlayıcısı maddeleri **FR-121, FR-123, DR-43, NFR-09**. Gerçek Google OAuth ve SMTP sağlayıcı teslimi ayrıca bekliyor. Yerel testlerde sentetik hesap ve bellek içi e-posta kullanıldı.

İşletim öncesinde temsilî uzun dönem indeks kullanımı toplanmalı. Kalıcı rol geçişi öncesi sınırlı rolle teknik hesap/entegrasyon akışları ve bağlantı havuzu doğrulanmalı, bakım sorumlusunun onayı alınmalı. Yedek görevi ve ayrı depolama, hata alarmı, anahtar kurtarma, HTTPS sonlandırma ve gerçek sağlayıcı kimlik bilgileri yetkili işletim ortamında değerlendirilmelidir. [Güvenlik ve rol pilotu](security-audit-report.md) · [Ölçümler](phase-6b-performance.md) · [Yedek, görev kurulumu ve kurtarma](phase-6b-recovery.md)
