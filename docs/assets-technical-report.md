# Faz 2E · Varlık kütüphanesi

V2.0 §2.1.9 ve §3.7, FR-92–102 ve DR-34–39 temel alındı. Görsellerin başlık ve içeriğine göre varlık diyagramı Şekil 5.7, satış diyagramı 5.8, ortak dosyalar 5.9 içindedir. Altı tablo servis katmanından kullanılabilir. Modül ekranları Faz 4 kapsamındadır.

## Veri sözlüğü

Tüm satırlarda UUID birincil anahtar, zorunlu organizasyon FK’si ve oluşturma/güncelleme için timestamptz vardır. İlişkiler Django PROTECT ve PostgreSQL FK ile korunur. Aşağıdaki tüm FK alanları UUID’dir. Boş metin, isteğe bağlı serbest metin alanlarının varsayılanıdır.

| Tablo | İş alanları ve kısıtlar |
| --- | --- |
| assets | name varchar(255), category varchar(16), description text, visibility varchar(16), archived_at timestamptz NULL. Ad anlamlı olmalı. Kategori model, animation, audio, image, code veya other. Görünürlük internal/client, varsayılan internal. Organizasyon, kategori ve updated_at indeksi. |
| asset_versions | asset, version_label varchar(255), file, engine varchar(100), compatibility_note ve notes text, author_member NULL, file_snapshot jsonb. Asset ve etiket tekil. Etiket boş olamaz. Oluşturma sonrası sürüm sabittir. |
| asset_licenses | Tekil asset_version, isteğe bağlı owner_party, license_file, client_permission_file ve reviewed_by. source_url varchar(2048), reuse_status varchar(12), restrictions_text ve client_permission_note text, reviewed_at timestamptz NULL. İnceleyen ve tarih birlikte yazılır. |
| project_assets | project, asset_version, purpose text, checked_by, checked_at timestamptz, exception_reason text, status_at_check varchar(12). Proje/sürüm tekil. Amaç, kontrol eden ve tarih zorunlu. |
| tags | name varchar(100), normalized_name text. Organizasyon ve normalize ad tekil. |
| asset_tags | asset ve tag birlikte tekil. Her iki yönde çoklu kullanım mümkündür. |

Model alanları, taban indeksler ve ileri/geri SQL dosyaları uygulama dizinindedir. Varlık, sürüm ve etiket için (organization_id,id) benzersiz anahtarları, bağlı nesnelerin organizasyon bileşik FK’lerini destekler. [Modeller](../assets/models.py) · [Migration SQL](../assets/migrations/sql/rules.sql) · [Ters SQL](../assets/migrations/sql/rules_reverse.sql)

## Lisans ve sürüm geçmişi

1. `AssetLibrary.add_version` dosyayı ve kullanıcı kapsamını denetler. INSERT trigger’ı etkin varlık ve etkin dosyayı kilitler. Sürüm referansı dolu, adresi kalıcı bir dosyanın adını, adresini ve sürüm referansını JSONB içine kopyalar. Arşivlenen varlığa yeni sürüm eklenemez. Sürüm satırlarının UPDATE/DELETE/TRUNCATE işlemleri kapalıdır. Harici dosyanın baytlarını saklama ve harici deponun sürüm politikasını işletme platformun dışında kalır.
2. Servis sürümle birlikte unknown lisansı aynı transaction içinde oluşturur. OneToOne benzersizliği ikinci lisansı önler. İki ertelenebilir constraint trigger’ı sürüm INSERT ve lisans DELETE/UPDATE sonrasında commit anında lisansın varlığını denetler. Lisans tablosunda TRUNCATE engellenir.
3. Lisans incelemesi satırı kilitler ve değişen alanların önceki/sonraki değerlerini audit’e yazar. Müşteri izni aynı `review_license` komutuyla not veya belge olarak kaydedilir. Müşteri sahipli allowed lisans için en az biri zorunludur. PostgreSQL boşluk, sekme ve satır sonundan ibaret metni reddeder. Firma türünün sonradan client yapılması da kontrol edilir. Kaynak adresi için kimlik bilgisi, sorgu ve fragment içermeyen kalıcı HTTP(S) adresi gerekir.
4. Proje bağlantısı lisansı ve etkin varlığı paylaşımlı kilit altında okur. Veritabanı yöneticinin etkinliğini ve proje kapsamını kontrol eder. Unknown/restricted için anlamlı istisna gerekçesi gerekir. Bağlantı anındaki durum, gerekçe ve kontrol eden sabit kalır. Bağlantı bir iç proje kullanım kararıdır. Hukuki izin belgesi ayrı lisans alanındadır. Yeni sürüm açık bir `link` çağrısıyla eklenir; eski bağlantı tarihsel kullanım olarak kalır.
5. Etiket oluşturma ve doğrudan SQL yazması aynı `asset_tag_key` fonksiyonunu kullanır. Çevresel boşluklar çıkarılır, NFC uygulanır ve ICU und-x-icu ile küçük harfe çevrilir. Unity/UNITY ve ayrışık/birleşik ÖRGÜ aynı anahtara iner. I/i, İ/i + birleşen nokta ve ı ayrı dil kurallarıyla karşılaştırılmadan deterministik Unicode küçük harf dönüşümüne tabidir. Türkçe sözlük sıralaması ve tam Unicode case folding ayrı ürün tercihleridir.

## Servis, erişim ve arama

| Rol | Yetki |
| --- | --- |
| Admin | Varlık ekleme/düzenleme/arşivleme, sürüm ve lisans yönetimi, etiket ekleme/bağlama/kaldırma, proje kullanım ve istisna kararı, AQ-05. |
| Proje yöneticisi | Yönetilen proje veya o projede kullanılan sürüm üzerinde okuma. Yönettiği projeye sürüm bağlama ve gerekçeli istisna. Lisans güncellemesinde kaynak dosya yönetilen projede olmalı; başka bir yönetim kapsamına bağlanmış sürümün ortak lisansı admin’e kalır. |
| Ekip üyesi | Atanmış projeleri üzerinden görünen varlıkları okur ve gördüğü varlığa kendi proje kapsamındaki dosyadan sürüm ekler. |
| Finance, sales, client, tester | Genel katalog, sürüm ve lisans raporuna erişim kapalıdır. |

`catalog` arama metni, kategori, etiket kimliği, motor, sürüm, sahip, yeniden kullanım durumu, proje, varlık kartının updated_at alt sınırı ve arşiv durumunu alır. Tüm sürüm filtreleri aynı sürüm üzerinde uygulanır. Varsayılan 50, en yüksek 100 satırdır. Sayfa sırası ad ve UUID ile belirlenir. Sürüm ve proje kapsamı SQL alt sorgularında çözülür. `history`, `version_detail` ve `projects_using` tarihsel kullanımı sağlar. Sürüm dosyasının adresi için ayrıca kaynak proje kapsamı gerekir. Dosyalara erişim iç sistem politikası ile harici dosya servisinin erişim politikasına bağlıdır. [Servisler](../assets/services.py)

## AQ-05 ve doğrulama

AQ-05 kullanım CTE’sinde erişilebilir projeleri sürüm başına bir kez toplar. Proje kodu, gerekçe, kontrol eden ve karar anındaki durum JSON listesinde kalır. Dış sorgu lisansı, sahibi, müşteri izni, güncel risk ve arşiv tarihini getirir. Parametreler doğrulanmış üye ve organizasyondan çözülür. [SQL](../assets/sql/aq05.sql) · [Rapor servisi](../assets/reports.py)

| Test demosundaki sürüm | Bağlantı anında | Güncel lisans | Proje sayısı | Güncel risk |
| --- | --- | --- | ---: | --- |
| 1 | unknown | allowed, müşteri izni kayıtlı | 1 | Hayır |
| 2 | unknown | unknown, inceleme bekleniyor | 1 | Evet |

V3.0 karar kaydında FR-94 genel notu, DR-35 ve diyagramda bulunan motor uyumluluğundan ayrı `notes` alanıdır. Dosya snapshot’ı ve bağlantı anı durumu geçmişi koruyan teknik eklerdir. DR-37’de isteğe bağlı gösterilen kontrol eden ve tarih, FR-98/99 denetimi için her bağlantıda zorunludur. Unknown ve restricted güncel risk sayılır. Varlık görünürlüğü müşteri portalını kendiliğinden açmaz.

Beş iş akışı testi ve ortak yarış paketinin üç Assets senaryosu SQL, erişim ve geçmişi doğrular. Eşzamanlı farklı yazımlı etiket ve aynı proje/sürüm eklemelerinde benzersizlik ihlali 23505’tir. İzin geri alınırken kullanım eklemesi ya önceki allowed değerini sabitler ya da yeni durum için gerekçesiz isteği 23514 ile reddeder. Testler iki ayrı backend PID’sini doğrular. [İş akışı testleri](../assets/tests.py) · [Eşzamanlılık testleri](../assets/test_concurrency.py) · [Tam koşu ve migration sonucu](progress.md)
