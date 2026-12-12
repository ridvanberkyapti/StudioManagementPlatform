# Faz 4D · Build, yayın, QA ve testçi portalı

12 Aralık 2026. Başlangıç `phase-4c-complete` (`5ce89bf`), teslim `phase-4d-complete`. Beş yeni ekran testiyle tam paket 134/134, Chrome kabulü 3/3. İzole demoda **QA-8eb69545** adını aratarak son koşunun yayınını, hatasını ve test oturumunu bulabilirsiniz.

## Ekranlar ve iş kuralları

| Gereksinim | İş akışı ve yetki | Kanıt |
| --- | --- | --- |
| FR-64–65, DR-26 | Projede platforma bağlı build oluşturma, commit, notlar, dosya/URL, müşteri görünürlüğü, tarihsel sürüm ve emekliye ayırma. Mevcut build kimliği korunur. | `build_new`, `build_edit`, `build_retire`; HTTP ile çift gönderimde tek dosya ve tek build. |
| FR-66–74, DR-27–28 | Aday, platform, hedef tarih, kontrol kategorisi, sorumlu, son tarih ve kanıt. Yönetici gerekçeli muafiyet verir. Aday değişince eski teknik kanıt işaretlenir. Yayımlanmış sürümün düzeltmesi gerekçeli yeni kayıttan açılır. | AQ-03, `release_state`, `release_candidate`, `check_edit`; eksik kontrol, eski kanıt ve kritik hata senaryoları. |
| FR-75–79, DR-29–31 | Yöneticinin build için oturum açması, UTC tarihleri, taslakta soru sırası/türü/zorunluluğu düzenlemesi, kişi üzerinden davet ve katılım takibi. Oturum açıldığında soru düzenlemesi kapanır. | `session_new`, `question_edit`, `invite`, `participants`; açık oturumdaki soru yazısına HTTP 403. |
| FR-79–84, DR-30–32 | Testçinin etkin üyeliğine ve bağlı kişi kaydına ait davetler, açık rıza, oyun bağlantısı, cihaz, süre, isteğe bağlı video/yorum, açık pencerede cevap güncelleme ve bitirme. Yöneticide eksik zorunlu cevaplar görünür. | `playtest`, `play_start`, `play_answer`, `play_edit`, `participant_answers`; rızadan önce build bağlantısı kapalı, eksik cevap tamamlamayı engeller. |
| FR-85–88, DR-33 | Hata bildirme, önem ve durum filtresi, sorumlu, kanıt, yeniden üretme bilgisi ve üç build referansı. Üye yetkisi kendi atamasındaki geçişlerle sınırlı. Yönetici tekrar bağlantısı veya geçersizlik gerekçesi girer. | `bug_new`, `play_bug`, `bug_edit`; geçersiz kapanış, bağlantısız tekrar ve gerekçesiz geçersizlik reddedildi. |
| FR-89–91 | AQ-04 ile build/cihaz bazında açık hatalar, kritik ve engelleyici sayıları, soru bazında ortalama, cevap, yorum, eksikler ve örneklem. Eşleşen sorularda cihaz bazlı karşılaştırma. | `qa_report`, `compare_builds`; aynı koşulda bir build için iki cevap ve 4 ortalama, diğerinde sıfır cevap ve boş ortalama. Farklı soru anlamı reddedildi. |

Piksel’in ortak liste, filtre, sayfalama, form ve kritik işlem onayı kullanıldı. Rapor ekranındaki CSV/PDF bağlantıları mevcut yetkili rapor uçlarına gider. Davet ve kritik hata nedeniyle hazırlığa dönen yayın, bildirim detayından açılır. Kaynak girişleri [URL tanımları](../releases/urls.py), [yayın ekranları](../releases/screens.py), [QA ve portal](../qa/screens.py), [rapor ekranları](../qa/report_views.py) ve [regresyon testleridir](../qa/test_screens.py).

## PostgreSQL ve Chrome kabulü

Tam koşu `test_studio_management` üzerinde 29,266 saniyede 134 test geçirdi. Django sistem kontrolü sıfır sorun bildirdi. İlk hedefli koşuda test yardımcısının parametre adı formun `name` alanıyla çakıştı. Düzeltme ve karşılaştırma testinin eklenmesinden sonra hedefli beş test de geçti.

| Chrome senaryosu | Gözlenen sonuç |
| --- | --- |
| 1 · Yayına hazırlık | Yeni build ve zorunlu teknik kontrol oluşturuldu. Kontrol tamamlandıktan sonra yayın hazırlandı. Aynı build’e açık kritik hata girilince yayın hazırlığa döndü. Yeniden hazır yapma girişimi form hatası verdi. |
| 2 · Katılım | Yönetici soru ve davet oluşturdu. Testçi ayrı tarayıcı oturumunda rıza verdi, build bağlantısını gördü, puanı 3’ten 4’e güncelledi, 15 dakika ve cihaz bilgisini kaydedip testi bitirdi. Yönetici oturumu kapattı. |
| 3 · Erişim ve durum | Testçinin başka katılımcıyı okuması 404, iç maliyet ekranı 403, yöneticinin başka organizasyonun QA raporu 404 ve kapanmış cevap formu 403 verdi. |

Tarayıcı sonrası ORM denetimi yayını `preparing`, teknik kontrolü `done`, kritik hatayı `open`, oturumu `closed`, katılımı `completed` ve cevabı 4/5 buldu. Chrome masaüstünde açık/koyu, mobilde koyu tema kullanıldı. Görüntü alınan sayfalarda yatay belge taşması ve senaryolarda yakalanmamış JavaScript hatası görülmedi.

[Yayın kontrol listesi · koyu, 1440 × 950](frontend-4d/yayin-kontrol-listesi.png) · [Hata listesi · açık, 1440 × 950](frontend-4d/hata-yonetimi.png) · [Testçi portalı · koyu, 390 × 844](frontend-4d/testci-portali.png)

## Yerel erişim ve tekrar çalıştırma

[İzole demo](http://127.0.0.1:8004/) önceden hazırlanmış `studio_demo_4c` veritabanını kullanır. Giriş bilgileri yalnız yerel `.env.demo-4c` dosyasındadır. Yönetici için `ADMIN_EMAIL` ve `ADMIN_PASSWORD`, testçi için `TESTER_EMAIL` ve `TESTER_PASSWORD` anahtarlarını kullanın. Sunucu hedefi bağlantıdan doğrular ve 8003’teki ticari demodan ayrı oturum ve CSRF çerezleri verir.

```powershell
.\.venv\Scripts\python.exe manage.py test qa.test_screens --keepdb
.\.venv\Scripts\python.exe manage.py test --keepdb
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe tools/serve_demo_4d.py
```

Sunucu açıkken ikinci terminalde `.\.venv\Scripts\python.exe tools/qa_browser_check.py` komutu üç senaryoyu çalıştırır. Yerel Chrome ve Node’un mevcut Playwright paketine erişmesi gerekir. Paket Node arama yolunun dışındaysa `NODE_PATH` değerini mevcut `node_modules` dizinine ayarlayın. Her koşu izole demoya farklı isimli bir sentetik iş akışı ekler ve aynı üç PNG dosyasını günceller.

## Kalıcı veri ve kalan kapsam

`studio_management` üzerinde PostgreSQL 17.12, 46 iş modeli, 54 fiziksel tablo, 25 uygulanmış proje migration’ı, sıfır bekleyen migration ve 305 indeks doğrulandı. Model/migration farkı yok. 54 tablonun ad, satır sayısı ve sıralı satır özeti üzerinden salt okunur transaction’da hesaplanan SHA-256, Faz 4C kapanışıyla aynı çıktı: `0544c409a7702d2718ae529d72a583cd7fc3ca1110b3041a6b15ab00d0e2295a`.

Matrisin 188 satırından 140’ı tüm uygulanabilir katmanlarda doğrulandı (%74,5). FR 98/125, DR 40/46, NFR 2/17. Backend 158/188. Bu fazda 13 arayüz maddesi kapandı. 48 satır açık. [Markdown matris](requirements-matrix.md) · [CSV](requirements-matrix.csv) · [Açık maddeler](requirements-gap-analysis.md)

NFR-10 için rıza metninin sürümü, kişisel verinin saklama süresi, paylaşılan kanıt ve yedekten imha politikası ürün kararı bekliyor. Önceden kopyalanmış harici dosya bağlantılarının sağlayıcı tarafında iptali ayrı entegrasyon konusudur. Temsilî yük, kapsamlı güvenlik denetimi ve tüm tema/çözünürlük kombinasyonları Faz 6 kapsamındadır.
