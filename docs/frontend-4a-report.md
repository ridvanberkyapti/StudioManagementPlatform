# Faz 4A · Piksel arayüzü kabul raporu

10 Aralık 2026. İnceleme tabanı `phase-3-complete` (`87425cc8c39746e174650ccb0a0524135a966d83`). Teslim etiketi `phase-4a-complete`. Yerel inceleme adresi [127.0.0.1:8001](http://127.0.0.1:8001/). Mevcut yönetici hesabıyla giriş, panel, bildirim listesi ve bileşen rehberi bu adreste HTTP 200 verdi. Kayıtlı demo giriş bilgileri yerel `.env.demo` dosyasındadır.

## Tasarım ve ekranlar

Kaynak olarak V2.0 analizi, Faz 3 matrisi ve ekran envanteri, mevcut Django şablonları, erişim ve rapor servisleri ile 10 Aralık tarihli önceki tarayıcı incelemesi kullanıldı. Çalışmaya başlamadan önce aynı Git sürümünün dört gerçek başlangıç görüntüsü saklandı. Girişin açık ve koyu PNG dosyaları faz sonunda karşılıklarıyla bayt düzeyinde aynıdır. Panelde marka, ekran başlığı, sütun düzeni, renkler, tipografi ve simgeler korunurken yeni rol bölümleri eklendi. Başlangıç paneli kalıcı demoyu, sonuç paneli daha geniş izole test senaryosunu gösterir. Proje ve bildirim sayılarındaki farkın kaynağı bu veri kümeleridir.

Girişte mevcut Canvas, parola göster/gizle ve temalar kullanılıyor. Panel, bildirim kutusu ve yönetici rehberi aynı Django kabuğunda açılıyor. Header, menü, breadcrumb, başlık, sayfa aksiyonları ve mesajlar paylaşılır. Planlanan modüller “Geliştirme aşamasında” alanındadır. Çalışan özet bağlantıları ilgili bölüme gider. [Tasarım sistemi](design-system.md) · [Şablon ve servis sınırları](frontend-architecture.md) · [Bileşen kitaplığı](frontend-component-library.md)

## Yedi rol ve sorgu maliyeti

Aşağıdaki sayılar aynı sentetik veri kümesinde Django view ve şablon render’ı boyunca yakalanan SQL ifadeleridir. HTTP middleware ve oturum açma maliyeti bu ölçümün dışındadır. Ayrı regresyon testi tam Django istemcisiyle finans rolünü ölçtü. 15 proje eklendiğinde SQL sorgu sayısı sabit kaldı, görünen proje ve maliyet satırları 12’de kaldı.

| Rol | Doğrulanan panel kapsamı | Sorgu | Ekran |
| --- | --- | ---: | --- |
| Yönetici | Projeler, görevler, gecikmeler, AQ-01/02, kritik hata, yayın hazırlığı, alacak, satış ve takip | 28 | [Açık](frontend-4a/after/03-yonetici-acik.png) · [Koyu](frontend-4a/after/04-yonetici-koyu.png) |
| Finans | Baz maliyet ve bütçe, onay bekleyen süre, eksik tarife, döviz bazında alacak | 15 | [Finans](frontend-4a/after/08-finance.png) |
| Proje yöneticisi | Yönettiği projeler, görev, ekip, teslimat, gecikme, kritik hata ve yayın. İç finans için ek proje izni aranır. | 22 | [Proje yöneticisi](frontend-4a/after/09-project_manager.png) |
| Ekip üyesi | Yetkili projeler, kendi görevleri, süreleri ve iadeleri, kendi kapasitesi | 16 | [Ekip üyesi](frontend-4a/after/10-member.png) |
| Satış | Fırsatlar, bugün ve gecikmiş takipler, sonraki aksiyon ve döviz bazında satış hattı | 14 | [Satış](frontend-4a/after/11-sales.png) |
| Müşteri | Paylaşılan teslimatlar, onaycı kapsamındaki karar sayısı, kendi ek iş talepleri, görünür dosya/build | 14 | [Müşteri](frontend-4a/after/12-client.png) |
| Testçi | Bağlantılı kullanıcı ve üyeliğin daveti, kendi yanıt sayısı ve katılım durumu | 7 | [Testçi](frontend-4a/after/13-tester.png) |

Panelde sentetik test kaydının onaylı maliyeti 300,00 TRY, açık alacak 140,00 EUR olarak okundu. Satıştaki iki fırsatın 1.000’er TRY ve USD tahminleri ayrı satırlardadır. Planı sıfır olan kişinin kapasitesi tanımsızsa “0 / — sa” gösterilir. Karşılaştırma testi panel işçiliği ve gider toplamını tam AQ-01 ile, açık alacağı mevcut ticari raporla karşılaştırır.

## Organizasyon, erişim ve güvenlik

Chrome’da yönetici ikinci stüdyoya testçi olarak geçti. Önceki proje kodu, finans menüsü ve yönetici kartları kayboldu. İlk stüdyoya dönünce yetkili görünüm yeniden açıldı. Django testinde aynı oturumda ikinci üyelik pasifleştirilince doğrudan seçim POST’u 403 döndü. Müşteri kanıtından build paylaşımı kaldırıldığında bağlantı HTML’den kalktı. Testçi başka davetin veya yanıt metninin içeriğini görmedi. Bildirim araması alıcı ve organizasyon filtresiyle çalıştı ve işaretleme içeren mesaj düz metin olarak göründü.

CSRF’siz giriş, çıkış ve organizasyon değişikliği reddedildi. Profildeki çıkış düğmesi POST onayını kullanır. Modal telefonda ekrana sığdı. İlk odak Vazgeç düğmesindeydi. Esc ile kapatıldığında odak çıkış düğmesine döndü. Gerçek gönderim oturumu kapattı. Etiketler, alan hataları, metinsel rozetler, odak halkaları, atlama bağlantısı ve azaltılmış hareket kuralları ortak bileşenlerde yer alır. Ekran okuyucu, Safari, Firefox ve fiziksel cihaz kabulü yapılmadı.

## Gerçek Chrome ve görsel kanıt

Tek tarayıcı motorunda altı CSS viewport genişliği kullanıldı. Her genişlikte panel ve bildirim listesi sayfa düzeyinde yatay taşma üretmedi.

| Genişlik (px) | Üst çubuk (px) | Ek kontrol |
| ---: | ---: | --- |
| 360 | 100,5 | Menü çubuğun altında, kuruluş ve profil açılır menüleri ekranda, tablo kendi alanında kayıyor. Kritik modal sığıyor. |
| 390 | 100,5 | İki satırlı üst çubuk, gerçek yüksekliğe hizalı menü, Esc ile kapanış ve yatay tablo. |
| 768 | 62 | Masaüstü kabuğu ve liste bölgesi. |
| 1024 | 62 | Panel ve kutunun yatay sınırı. |
| 1440 | 62 | Açık/koyu panel, masaüstü menü tercihi ve rol ekranları. |
| 1920 | 62 | Geniş ekranda içerik sınırı ve bildirim listesi. |

Tema testi koyu işletim sistemi tercihinde ilk ziyaretin açık başladığını, koyu seçimin yenilemede kaldığını ve sistem modunun ortam değişimine uyduğunu doğruladı. Menü 220 ve 64 px ölçüldü. Daraltılmış tercih yenilemede korundu. Tablo filtresi, başlık sırası, ikinci sayfa, boş sonuç, örnek formun alan hataları ve başarı mesajı gerçek tarayıcıda sınandı.

- Başlangıç arşivi: [açık giriş](frontend-4a/before/01-giris-acik.png), [koyu giriş](frontend-4a/before/02-giris-koyu.png), [açık panel](frontend-4a/before/03-panel-acik.png), [koyu panel](frontend-4a/before/04-panel-koyu.png).
- Son giriş ve gezinme: [açık giriş](frontend-4a/after/01-giris-acik.png), [koyu giriş](frontend-4a/after/02-giris-koyu.png), [dar sidebar](frontend-4a/after/05-dar-menu.png), [mobil panel](frontend-4a/after/06-mobil-panel.png), [açılmış mobil menü](frontend-4a/after/07-mobil-menu.png).
- Ortak kontroller: [tablo](frontend-4a/after/14-tablo.png), [form](frontend-4a/after/15-form.png), [kritik işlem](frontend-4a/after/16-onay.png), [koyu form ve başarı](frontend-4a/after/17-form-koyu.png).
- Yedi rolün sekiz panel görüntüsü yukarıdaki rol tablosundadır. Toplam **4 önce + 17 sonra = 21 PNG**. Görüntülerde kullanılan hesap ve iş kayıtları sentetiktir.

## Testler, şema ve tekrarlama

| Kontrol | Hedef ve sonuç |
| --- | --- |
| Django testleri | `test_studio_management`, `test --keepdb --noinput`. **113/113, 21,532 saniye**. Önceki 107 ve altı yeni test yöntemi. |
| Yeni test kapsamı | Yedi rol, kabuk, etkin üyelik, iki stüdyo, erişim kaldırma, müşteri/testçi izolasyonu, rapor eşitliği, sorgu sınırı, alıcıya özel kutu, CSRF, form ve çıkış. |
| Chrome | `tools/ui_browser_check.py` + `tools/ui_browser_check.cjs`. İki organizasyonlu fixture test veritabanındaki tek işlemde oluşturuldu ve geri alındı. |
| Django yapılandırması | Normal `check` temiz. `makemigrations --check --dry-run` fark bulmadı. `migrate --check` ve migration planı bekleyen işlem göstermedi. |
| PostgreSQL | 46 mantıksal iş tablosu, public şemasında 54 fiziksel tablo, 25 uygulanmış proje migration’ı. |
| Kalıcı veri | Başlangıçta ve salt okunur gerçek demo girişinden sonra 54 tablonun satır sayıları ve sıra bağımsız satır içeriklerinden oluşturulan SHA-256 eşleşti: `d920551787dfc85fd67eeb0f4ba300580cadafcbc8e9b0b832e55c2c677ba5b0`. |
| Dağıtım | `check --deploy` yerel HTTP ayarlarında W004 (HSTS), W008 (HTTPS yönlendirme), W012 ve W016 (güvenli oturum/CSRF çerezleri) verdi. Üretim yapılandırması ileri fazdadır. |

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput
.\.venv\Scripts\python.exe -X utf8 tools\ui_browser_check.py
.\.venv\Scripts\python.exe tools\serve_readonly.py
```

Tarayıcı adımı için Chrome, Node ve Playwright erişilebilir olmalıdır. Buradaki çalıştırmada mevcut paket dizini `NODE_PATH` üzerinden sağlandı. Django uygulamasının çalışma bağımlılıkları değişmedi. Tarayıcı adımı test şeması hazırlanıp tam test süreci bittikten sonra ayrı çalıştırılır ve ekran kanıtlarını yeniden üretir. 8000 portunda önceki inceleme çalıştığından güncel salt okunur uygulama için 8001 seçildi.

## Gereksinimler ve sonraki faz

Git’e girecek metinler ve görüntüler yerel ayarlardaki gizli değerlerle karşılaştırıldı. Özel anahtar başlığı, PNG metin/EXIF eki veya gizli değer eşleşmesi bulunmadı. `.env`, `.env.demo` ve sanal ortam ignore kapsamındadır. Tarayıcı parolaları test sürecinde üretilir. Git kapanışı yalnız yerel depodadır.

188 tekil satırın CSV ve Markdown karşılığı eşleşir. 158 backend doğrulaması ve bütün katmanlarda 106 VERIFIED vardır. FR-121 ve NFR-12–15 arayüz katmanında PARTIAL oldu. NFR-11 altı genişlikte ortak kabuk için sınandı. Genel dağılım 106 VERIFIED, 11 PARTIAL, 53 DEFERRED_UI, 7 DEFERRED_OPERATIONS, 1 DEFERRED_INTEGRATION, 2 POLICY_DECISION ve 8 SOURCE_CONFLICT. FR-126–129 için yayımlanmış metin yoktur.

Faz 4B’ye giriş için kabuk, tablo, doğrulanabilir form, kritik işlem onayı, oturum ve rapor kapsamları hazır. Core ve Costing’in işlem ekranları, diğer modül portalları ve rapor merkezi ekran envanterinde açık. Bildirim detayı bugün yetkili JSON hedefine gider. Üretim HTTPS, harici dosya iptali, NFR-10 saklama ve işletim kararları kendi fazlarına aittir. [Ekran envanteri](frontend-readiness.md) · [Matris](requirements-matrix.md) · [Açıklar](requirements-gap-analysis.md) · [V3 kararları](v3-decision-register.md)
