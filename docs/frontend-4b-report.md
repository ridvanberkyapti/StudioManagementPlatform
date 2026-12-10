# Piksel · Faz 4B kabul raporu

10 Aralık 2026. Core ve Costing iş akışları, Faz 4A’nın Piksel kabuğu üzerinden gerçek PostgreSQL servislerine bağlandı. Başlangıç sürümü `phase-4a-complete`, `6afb89b5965d5e719204304af7f1545bc382e79a`. Devam oturumunda önceki çalışma ağacı korundu.

| Kabul | Sonuç |
| --- | --- |
| PostgreSQL otomasyonu | 113 önceki + 9 yeni test, **122/122**, 29,166 saniye. Hedef `test_studio_management`. |
| Google Chrome | 158.0.8127.108. 8002 üzerinde A–E. Stüdyo kurulumuna özgü ek adım da aynı demo veritabanında geri alınan bir işlemde gerçek HTTP üzerinden geçti. |
| Görsel kontrol | 47 ekran veya akış görünümü ve yetkili stüdyo oluşturma formu, iki tema, altı genişlik. 18 ekran görüntüsü. |
| Veritabanı | PostgreSQL 17.12. Sekiz uygulama, 46 iş tablosu, 54 fiziksel tablo, 305 indeks, 25 uygulanmış proje migration’ı. Sistem kontrolü temiz, model farkı ve bekleyen migration sıfır. |
| Gereksinimler | 188 tekil kimlik. Backend 158. Tüm ilgili katmanlarda 106 → 116. Ayrı bir sonraki faz olarak 4C’ye geçilebilir. |

## Uygulamayı inceleme

[Yazılabilir demo](http://127.0.0.1:8002/) için yedi sentetik rolün e-posta ve parolası yerelde `.env.demo-4b` içindedir. Yönetici için `ADMIN_EMAIL` ve `ADMIN_PASSWORD`, diğer roller için aynı adlı rol önekleri kullanılır. Kullanıcı seçiminden sonra *Örnek Piksel Stüdyosu* açılır. Son Chrome örneği `P4B-1ACC98` projesidir. Senaryo sonunda proje arşivlendiği için geçmişi ve gerçekleşen maliyeti okunabilir. Yönetici **Proje oluştur** ile yeni bir örnekte yazma akışını deneyebilir. Örnek proje oluşturulduğunda durum *Fikir* olur.

[Projeler](http://127.0.0.1:8002/projeler/) · [Görevler](http://127.0.0.1:8002/gorevler/) · [Üyeler](http://127.0.0.1:8002/uyeler/) · [Süre onayı](http://127.0.0.1:8002/sureler/onay/) · [Giderler](http://127.0.0.1:8002/giderler/) · [Maliyet raporları](http://127.0.0.1:8002/maliyet/) · [Örnek plan haftası](http://127.0.0.1:8002/kapasite/?week=2027-01-18)

## Ekranlar, yetki ve kayıt etkisi

Her gerçek yolun izinleri, işlemi, kullandığı servis, kaynak maddesi, Django testi ve tarayıcı senaryosu [Core ve Costing ekran envanterinde](frontend-readiness.md#faz-4b--çalışan-sayfalar) birlikte listelenir.

Paneldeki açık ve gecikmiş görevler, engelli görevler, onay kuyruğu, eksik tarifeler, maliyetler ve hafta özeti ilgili yetkili ekrana gider. M kendi süre detayına ve iade filtresine geçebilir. Client ve tester iç yönetim ekranlarına giremez. Satışa proje özetleri açılır. Organizasyonda etkinlik için ayrı bir durum alanı bulunmuyor. Stüdyo görünümünde ad, döviz, kilit, saat dilimi ve etkin üye sayısı gösterilir.

## İş kuralları ve senaryo sonuçları

| Chrome akışı | Gözlenen sonuç |
| --- | --- |
| A · Yönetici | Sentetik yönetici giriş yaptı ve organizasyonu seçti. Üye oluşturdu, rolünü güncelledi. Müşteri projesi firmasız kaydedilemedi. Firma seçimi sonrasında proje, ekip ataması, Web/Steam platformları ve sorumlusu olan görev kaydedildi. |
| B · Ekip üyesi | Kendi görevini *Sürüyor* durumuna aldı. Göreve bağlı 60 dakikalık çalışma kaydını gönderdi. Kayıt detayının HTML’inde tarife ve snapshot yoktu. |
| C · Proje yöneticisi | Önceliği değiştirdi, süreyi gerekçeyle iade etti. Üye süreyi 90 dk’ya düzelterek tekrar gönderdi. Onay ile değer 180 TRY oldu. 8 saat kapasiteye 10 saat atama gerekçesiz reddedildi. Gerekçeli kayıt sonrasında 2 saatlik aşım görüldü. |
| D · Finans | Çalışana tarife tanımladı. 12,50 USD gider × 2,000000 kur = 25,00 TRY. Onay sonrası AQ-01 180,00 TRY işçilik + 25,00 TRY gider = 205,00 TRY ve 500,00 TRY bütçeden 295,00 TRY kalan verdi. CSV’de 205,00, PDF’te geçerli belge imzası denetlendi. Gerekçeli iptal sonrasında giderin durumu PostgreSQL’de `void` oldu. |
| E · Erişim | Diğer organizasyonun proje detayı 404. Üyenin tarife sayfası, finans yazma isteği ve mali rapor çıktısı 403. Arşivden sonra proje düzenleme 403. Pasifleştirilen üyenin açık oturumu 403 aldı. Deneme sonunda demodaki üyelik yeniden etkinleştirildi. Satış, müşteri ve testçi de giriş yaptı. |
| Yetkili kurulum | Ayrı loopback HTTP dinleyicisinde kurulum yetkili sentetik kullanıcı yeni stüdyo ve ilk üyeliği oluşturdu. Chrome sonucu ve PostgreSQL kaydı denetlendi. Dış transaction geri alındı. Kurulum kullanıcısının ve stüdyonun kalmadığı sorguyla doğrulandı. |

Django testleri ayrıca son etkin yöneticiyi korumayı, tekrar üyelik ve proje kodunu, döviz kilidini, arşive yazmayı, başka projeye bağlı teslimatı, yanlış görev sorumlusunu, tarife çakışmasını, 1440 dakika sınırını, eksik tarifede onayın geri alınmasını, idempotent tekrarları, tek audit olayını ve eski süreyi gerekçeli düzeltmeyle izlemeyi denetler. Bütçe ve kapasitede tanımsız değer `—` olarak kalır. AQ-02’de görev tahmini dakika cinsindedir ve planlanan atama saatlerine eklenmez.

## Görsel kanıt ve erişilebilirlik

Açık ve koyu tema 360, 390, 768, 1024, 1440 ve 1920 px’de ayrı ayrı uygulandı. Chrome belgenin yatay genişliğini ölçtü. Mobil proje tablosunda kapsayıcı yatay kaydırıldı. Kritik karar diyaloğu 360 px içine sığdı, Escape ile kapanınca odak gönderen düğmeye döndü. Sistem tercihi, açılış teması, tipografi ve ortak kabuk Faz 4A temeli üzerinde çalışır. Gözle inceleme [masaüstü proje listesi](frontend-4b/projeler-light.png) ve [mobil koyu görünümü](frontend-4b/mobil-projeler-koyu.png) de kapsadı. Bu kontroller ekran okuyucu ve tam WCAG denetimini kapsamaz.

| Bölüm | Çalışan uygulamadan görüntüler |
| --- | --- |
| Core | [Üyeler](frontend-4b/uyeler-light.png) · [Proje listesi](frontend-4b/projeler-light.png) · [Proje](frontend-4b/proje-detayi-light.png) · [Form](frontend-4b/proje-formu-light.png) · [Ekip](frontend-4b/proje-ekibi-light.png) |
| Görev ve süre | [Görevler](frontend-4b/gorevler-light.png) · [Detay](frontend-4b/gorev-detayi-light.png) · [Düzenleme](frontend-4b/gorev-duzenle-light.png) · [Süreler](frontend-4b/sureler-light.png) · [Onay merkezi](frontend-4b/onay-merkezi-light.png) |
| Maliyet ve kapasite | [Tarifeler](frontend-4b/tarifeler-light.png) · [Giderler](frontend-4b/giderler-light.png) · [Haftalık plan](frontend-4b/haftalik-kapasite-light.png) · [Bütçe, açık](frontend-4b/butce-light.png) · [Bütçe, koyu](frontend-4b/butce-dark.png) |
| Geri bildirim ve mobil | [Onay diyaloğu](frontend-4b/kritik-islem.png) · [Form hatası](frontend-4b/form-hatasi.png) · [Mobil](frontend-4b/mobil-projeler-koyu.png) |

## Sorgu sayıları

Yönetici oturumu, tam Django test istemcisi, middleware ve şablon render’ı dahil. Aynı senaryo önce demo verisiyle, sonra 12 ek çalışan, proje, görev, süre, tarife, gider, kapasite ve atama ile çalıştı. Her ölçülen ekranın iki sorgu sayısı eşitti. Proje listesi için ayrıca 32 proje eklenerek ikinci sayfanın 10 kayıt döndürdüğü sınandı.

| Ekran | SQL sayısı | Ekran | SQL sayısı |
| --- | ---: | --- | ---: |
| Stüdyo | 4 | Üyeler | 5 |
| Proje listesi | 10 | Proje özeti | 15 |
| Proje ekibi | 9 | Görev listesi / detay | 9 / 5 |
| Süreler / onay merkezi | 11 / 11 | Tarifeler / giderler | 6 / 7 |
| Bütçe raporu | 9 | Kapasite / atamalar | 6 / 7 |
| Proje / görev oluşturma | 5 / 8 | Tarife / gider oluşturma | 4 / 5 |
| Kapasite formu | 4 | | |

V2.0 s. 21 NFR-03 sayfalama ister, sayısal boyut belirtmez. Mevcut katalog servisinin 100 kayıt üst sınırı korundu. Yeni listelerin varsayılanı 25, kabul edilen kullanıcı değeri 1–100. Liste sorguları ve AQ-02 sayfaları PostgreSQL’de sınırlandırılır. Filtre seçim listeleri uygun seçeneklerin tamamını yükler. Sorgu sayısının sabit kalması büyük veri hacminde süre veya bellek garantisi vermez.

## Şema, veri koruma ve tekrarlama

İlk hedefli koşuda yedi yeni testten dördü geçti. İki testte yardımcı işlev parametresi formun `name` alanıyla çakıştı. Bir ilişkisel test, zorunlu sözleşme olmadan teslimat yaratıyordu. Parametre adı düzeltildi ve gerçek sentetik sözleşmenin teslimatıyla çapraz proje testi yapıldı. Yedi test tekrar geçti. İki ek yöntemle yetkili kurulum, proje finans izni ve sorgu büyümesi sınandı. Nihai pakette 122/122 başarılı.

Kalıcı `studio_management` üzerinde Chrome’dan önce ve sonra `REPEATABLE READ, READ ONLY` işleminde 54 tablonun satır sayıları ve içerik özetleri alındı. Satır JSON özetleri tablo içinde sıralandı, tablo adı, satır sayısı ve içerik özetinden ortak SHA-256 hesaplandı. Her iki sonuç **8e8b1ad61783f6febc566b78b568060fc3e34c9abc9a97443bb8deab693ae0e6**. 8000, 8001 ve 8002 girişleri HTTP 200 döndü. 8002 kendi oturum ve CSRF çerezlerini kullanır. Bu faza ait şema değişikliği yok.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput
.\.venv\Scripts\python.exe tools\serve_demo_4b.py --prepare
.\.venv\Scripts\python.exe tools\serve_demo_4b.py
# Ayrı bir terminalde, Node için Playwright erişilebilirken
.\.venv\Scripts\python.exe tools\work_browser_check.py
```

Demo hazırlığı ve sunucu, başlangıçta gerçek bağlantının adını ve yazılabilirliğini denetler. `studio_demo_4b` önceden oluşturulmuş ve migrate edilmiş olmalıdır. Chrome her tam koşuda yalnız demoya yeni sentetik proje ve sınama kayıtları ekler. Yeni hesap parolaları yalnız Git dışında tutulan yerel dosyada üretilir. Django parolayı hash olarak saklar.

## Gereksinimler ve kalan kararlar

| Aile | Backend | Önce tam | Şimdi tam |
| --- | ---: | ---: | ---: |
| FR | 115/125 | 64/125 | 74/125 |
| DR | 40/46 | 40/46 | 40/46 |
| NFR | 3/17 | 2/17 | 2/17 |
| Toplam | 158/188 (%84,0) | 106/188 (%56,4) | 116/188 (%61,7) |

FR-05/15/18/25/30/31/38/42/44/45 ekran, servis ve PostgreSQL kanıtıyla kapandı. Geriye 17 kısmi, 37 ekran bekleyen, 7 işletim bekleyen, 1 entegrasyon bekleyen, 2 politika kararı ve 8 kaynak uyuşmazlığı kalır. FR-01 ilk platform hesabının işletimini, FR-03 davet ve parola belirlemeyi, FR-09 global profil güncelleme yetkisini açık tutar. Son etkin stüdyo yöneticisinin pasifleştirilmesi veya rolünün düşürülmesi engellenir. Pazartesi kapasitesi, müşteri finans görünürlüğü, FR-23 sorumlu yönetici zorunluluğu, FR-35 çalışma gününün tarifesiyle onay snapshot’ı ve arşiv sonrası mali düzeltme mevcut kararları izler. Genel audit ekranı, sonraki modüllerin rapor ve dışa aktarma ekranları ile NFR-10 saklama ve silme politikası açık. FR-126–129 için V2.0 madde metni bulunmuyor. [188 satırlık matris](requirements-matrix.md) · [Açık satırlar](requirements-gap-analysis.md) · [Ürün kararları](v3-decision-register.md)

## Teslim dosyaları ve Git doğrulaması

Ekranlar, formlar ve testler `core/`, `costing/` ve `templates/` altında. İzole demo sunucusu ve yenilenebilir Chrome senaryoları `tools/` içinde. README, devir ve ilerleme kayıtları, mimari, frontend mimarisi ve bileşen kitaplığı, ekran envanteri, matrisin Markdown/CSV sürümleri, izlenebilirlik, açıklar ve V3 karar kaydı güncellendi. Görüntüler `docs/frontend-4b/` içindedir.

Teslimi `git show --stat phase-4b-complete` ile, kesin commit kimliğini `git rev-parse phase-4b-complete` ile okuyun. Git dışında tutulan yerel parola ve anahtar değerleri aday dosyalarda aranarak ve PNG ek veri blokları incelenerek gizlilik kontrolü yapıldı. Kaydedilen görüntülerde yalnız sentetik demo verileri kullanıldı.
