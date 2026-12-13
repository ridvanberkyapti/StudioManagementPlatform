# Faz 4E · Varlık kütüphanesi ve Publisher CRM

13 Aralık 2026. Faz 4D teslimi `6023cbf` üzerinden geliştirildi. Beş yeni regresyon testiyle tam PostgreSQL paketi **139/139**, gerçek Chrome kabulü **3/3**. Yerel teslim etiketi `phase-4e-complete`.

## Çalıştırma ve inceleme

[İzole demoyu aç](http://127.0.0.1:8005/). Katalogda **Kıyı sesleri 952862c**, satış fırsatlarında **Kıyı ortaklığı 952862c** kaydını arayın. Yönetici ve satış hesapları Git dışında tutulan `.env.demo-4c` dosyasında `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SALES_EMAIL` ve `SALES_PASSWORD` alanlarındadır. 8005 sunucusu önceden hazırlanmış `studio_demo_4c` hedefini denetler ve kendi oturum çerezlerini kullanır.

```powershell
.\.venv\Scripts\python.exe tools/serve_demo_4e.py
```

Sunucu açıkken ayrı terminalde Chrome kabulü tekrar edilebilir. Yerel Node'un Playwright paketini bulabilmesi gerekir. Gerektiğinde `NODE_PATH` mevcut paketin bulunduğu `node_modules` dizinine ayarlanır. Her koşu izole demoda yeni bir sentetik örnek açar ve üç görüntüyü yeniler.

```powershell
.\.venv\Scripts\python.exe tools/library_browser_check.py
.\.venv\Scripts\python.exe manage.py test crm.test_workspace --keepdb
.\.venv\Scripts\python.exe manage.py test --keepdb
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

## Ekranlar ve veri kuralları

| Kapsam | Uygulama ve gözlenen davranış |
| --- | --- |
| FR-92–102, DR-34–39 · Katalog ve lisans | Ortak Piksel listesi kategori, etiket, motor, sürüm, sahip firma, yeniden kullanım durumu, proje ve güncelleme başlangıcını birlikte süzer. Etiket oluşturma normalleştirilmiş PostgreSQL anahtarını kullanır. Varlık arşivlendiğinde sürüm ve proje geçmişi okunabilir. |
| Sürümler ve proje kullanımı | Mevcut dosyayı seçme ve sürüm referansıyla yeni dosya/depo adresi kaydetme aynı sürüm ekranındadır. İşlem yeni sürümü ve tek lisansını birlikte oluşturur. Mükerrer sürümde yeni dosya da geri alınır. Yönetici istisnası projeye özeldir. Lisansın izinli sayılması için müşteri izni ayrıca belgelenir. AQ-05 güncel lisansı ve kullanılan projeleri gösterir. |
| FR-103–107, DR-40 · Satış rehberi | Firma ve kişilerin düzenleme geçmişi mevcut audit kayıtlarından okunur. E-postasız ve aynı adlı kişiler bağımsız kayıtlardır. Fırsatın firması ve konu projesi oluşturulduktan sonra sabittir. Satış ve yönetici yazabilir, finans okuyabilir. Proje yöneticisinin görünümü yönettiği projelerle sınırlıdır ve tahmini bedeli içermez. |
| FR-108–114, DR-40–42 · Satış hattı | Aşama geçmişi, gerekçeli kayıp, duraklatma ve geri dönüş, görüşme ve sonraki aksiyon, dosya/build gönderim sürümü ve dönüşüm mevcut CRM komutlarına bağlıdır. Materyal ekranı daha önce yapılan gönderimi kaydeder. AQ-06 tahmini tutarları dövizine göre ayırır. Aşamaya tıklanınca filtrelenmiş fırsat listesi açılır. |
| Dönüşüm | Uygun mevcut projeyi seçme ve müşteri firması için yeni ortak geliştirme projesi açma desteklenir. Dönüşüm geçmişinde konu projesi ve sonuç projesi ayrı görünür. Yayıncı firmada mevcut uygun oyun seçilebilir. Firma türü dönüşüm komutuyla değiştirilmez. |
| Gezinme ve erişim | Sidebar ve panelden modüllere, proje detayından kullanılan varlıklara ve ilişkili fırsatlara, takip bildiriminden alıcının yetkili olduğu fırsata geçilir. Dosya ve belge seçimleri ile eylemler sunucu tarafında kapsam denetiminden geçer. |

[Ekran envanteri](frontend-readiness.md) · [Varlık servisleri](../assets/services.py) · [CRM servisleri](../crm/services.py) · [AQ-05](../assets/sql/aq05.sql) · [AQ-06](../crm/sql/aq06.sql)

## Kabul kanıtı

| Chrome senaryosu | Sonuç |
| --- | --- |
| Varlık ve lisans | İzin belgesi veya notu olmadan müşteri lisansını izinli yapma reddedildi. Kısıtlı 1.0 sürümü gerekçeyle projeye bağlandı. Yeni kaynak adresinden 2.0 sürümü eklendi. İzin notu kaydedildikten sonra aynı kullanım satırında geçmiş durum **Kısıtlı**, güncel durum **İzinli** göründü. |
| Satış ve dönüşüm | Satış hesabı firma, e-postasız kişi ve fırsat açtı. Görüşme bugünkü kuyruğa girdi, gönderilen sunum `rev-1` olarak göründü. Fırsat kazanıldı ve dönüşüm iki kez gönderildi. PostgreSQL’de bir sonuç projesi ve senaryoda açılan tek firma bulundu. Sözleşme, alacak ve ödeme sayılarında artış olmadı. |
| Erişim | Başka organizasyonun firması satış hesabına 404 verdi. Müşteri ve testçi için iç sürüm, lisans, fırsat ve satış hattı adresleri 403 verdi. Bu yanıtların HTML’inde kontrol edilen lisans adresi ve satış bedeli bulunmadı. |

Chrome denetimi masaüstünde 1440 × 950, mobilde 390 × 844 görünüm kullandı. Üç görüntü alınan sayfada yatay belge taşması görülmedi. Senaryolarda yakalanmamış JavaScript hatası sıfırdı. [Varlık kataloğu](frontend-4e/varlik-katalogu.png) · [Sürüm ve lisans](frontend-4e/surum-lisans.png) · [Mobil satış hattı](frontend-4e/satis-hatti.png)

`test_studio_management` üzerinde beş yeni ekran testi ve önceki 134 test geçti. Tam koşu **52,771 saniye** sürdü. Geliştirme sırasında ilk materyal geçmişi testi başka bir build’in de kullandığı dosyanın sürümünü değiştirmeye çalıştı. PostgreSQL tarihsel build bağlantısını korudu. Test bağımsız sunum dosyasıyla tekrarlandı ve ilk gönderimin sürümünün korunduğu doğrulandı. [Beş regresyon testi](../crm/test_workspace.py) · [Tarayıcı sonrası veri denetimi](../tools/library_browser_check.py)

## Kalıcı veri ve açık kararlar

PostgreSQL 17.12 üzerinde `studio_management` salt okunur, tekrarlanabilir okuma transaction’ı ile incelendi. 46 iş modeli, 54 fiziksel tablo, 25 uygulanmış proje migration’ı, 305 indeks ve sıfır bekleyen migration var. Django sistem kontrolü ve model/migration fark kontrolü temiz. Tabloların adları, satır sayıları ve sıralı satır özetleri üzerinden SHA-256 değeri `0544c409a7702d2718ae529d72a583cd7fc3ca1110b3041a6b15ab00d0e2295a` çıktı. Faz 4D kapanışıyla eşleşiyor.

12 gereksinimin eksik arayüz katmanı kapandı. **152/188 (%80,9)** tüm uygulanabilir katmanlarda doğrulandı. FR-106 ekranı doğrulandı, sorumlunun hangi aşamada zorunlu olacağına ilişkin FR-106/DR-40 kaynak farkı açık kaldı. DR-37’de inceleyen ve zaman damgasının zorunluluğu, yayıncıdan müşteriye geçiş için onay politikası ve NFR-10 saklama kararları da açıktır. Ayrıntılı performans, genel güvenlik ve tüm tema/çözünürlük kombinasyonları Faz 6 kapsamındadır. [Matris](requirements-matrix.md) · [CSV](requirements-matrix.csv) · [36 açık madde](requirements-gap-analysis.md) · [V3 kararları](v3-decision-register.md)
