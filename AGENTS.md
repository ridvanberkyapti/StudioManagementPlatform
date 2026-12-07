# StudioManagementPlatform · geliştirme rehberi

Bu rehber depo kökü ve tüm Django uygulamaları için geçerlidir. İlk oturumda [devir kaydını](docs/HANDOVER.md) okuyun. Orada kabul edilen son fazı, çalıştırma komutlarını, eksikleri ve sonraki fazın kabul ölçütlerini bulacaksınız.

## Amaç ve kaynaklar

ESOGÜ Bilgisayar Mühendisliği VTYS dersi için oyun stüdyosunun proje, ekip, maliyet, sözleşme, yayın, kalite, varlık ve satış süreçlerini tek sistemde modelleyin. Dersin gözlemlenebilir çıktıları gerçek PostgreSQL kısıtları, transaction'lar, PL/pgSQL ve ileri sorgulardır.

1. Kullanıcının güncel faz talebini ve kapsam sınırlarını esas alın. Ders yönergesi akademik teslimleri belirler.
2. Ürün davranışını V2.0 analizindeki FR/DR/NFR, rol matrisi ve ortak veri kurallarıyla eşleyin. İlgili ER şeklini alanlar ve kardinaliteler için okuyun. Belgeler [reference](docs/reference/) altında.
3. V1.1 ve ilk sunumu tarihsel karşılaştırma için kullanın. Uyuşmazlığı, geçerli uygulama tercihini ve ekip onayı bekleyen noktayı [izlenebilirlik tablosuna](docs/requirements-traceability.md) yazın. FR-126–129 için yayımlanmış madde metni bulunmuyor.
4. Mevcut davranışı model, servis, migration, PostgreSQL kataloğu ve testten doğrulayın. Eski faz raporlarını tarihleriyle okuyun. Kabul edilmemiş bir V3.0 önerisini ürün gereksinimi gibi aktarmayın.

## Kodun yeri ve biçimi

Tek Django dağıtımı ve kalıcı PostgreSQL üzerinde modüler monolith kullanın. Python, Django ORM ve parametreli native SQL/PL/pgSQL arka ucu; Django Templates, Bootstrap 5, CSS ve vanilla JavaScript arayüzü oluşturur. Sekiz uygulama core, common, costing, contracts, releases, qa, assets ve crm'dir.

- Modeli ve migration'ı tablonun sahibi olan uygulamada tutun. Servisler kimliği doğrulanmış kullanıcıyla çalışır. View katmanını istek işleme, yetkili servis çağrısı ve sunumla sınırlayın.
- Var olan erişim, audit, idempotency ve para hesaplarını yeniden kullanın. Açık adlar, küçük ve test edilebilir iş adımları, doğal Türkçe kullanıcı hataları tercih edin. Gereksiz bağımlılık ve kapsam dışı modül eklemeyin.
- Rapor SQL'ini ilgili uygulamanın sql dizininde tutun. Kullanıcı değerlerini sorguya parametre olarak bağlayın. Çoklu detay tablolarını kendi düzeylerinde toplayın; eksik bütçe, kapasite ve örneklemde NULL anlamını koruyun.

## Veri ve erişim sınırları

- İş tablolarında UUID ve zaman damgalarını koruyun. organizations ile users globaldir. Diğer iş tablolarında zorunlu organization FK'si ve ortak soyut model kullanılır. Organizasyona bağlı bir kaydın başvurduğu hedef için tenant eşleşmesini bileşik FK ile doğrulayın. İş ilişkisi gerektiriyorsa proje, müşteri, platform, build veya oturumu anahtara dahil edin.
- NOT NULL, UNIQUE, CHECK, uygun kısmi indeks, FK ve gerektiğinde exclusion kullanın. Para için NUMERIC(18,2), kur için NUMERIC(18,6) kullanın. Tarihsel snapshot, onaylanmış mali değerler, değişmez kararlar, gönderimler ve audit kayıtlarını koruyun. İptal, arşiv, yeni sürüm ve gerekçeli ters işlem akışlarını takip edin.
- Her okumada, yazmada, raporda ve dışa aktarmada sunucuda kullanıcı, etkin üyelik, organizasyon rolü ve nesne kapsamını doğrulayın. [core/access.py](core/access.py) başlangıç noktasıdır. İstemciden gelen organization_id, UUID veya gizlenmiş buton erişim kanıtı olamaz.
- Yedi rol admin, finance, project_manager, member, sales, client, tester'dır. Müşteri firma ve proje atamasıyla sınırlıdır. Karar için client_approver, paylaşım için nesnenin ve dosyanın güncel görünürlüğü gerekir. Proje yöneticisinin iç finans erişimini financial_projects ile denetleyin. Testçiyi contact ve üyelik üzerinden kendi davetine bağlayın.
- Gerçek parola, token, gizli anahtar, kişisel veri veya imzalı harici URL'yi kaynağa, terminal çıktısına, teste ve rapora koymayın. Ayar anahtarları için .env.example kullanın. Çalışan hesabın yetkilerini yükseltmeyin. Veri veya demo yüklemesini hedef veritabanı ve kullanıcı kapsamıyla sınırlandırın.

## Migration ve transaction

Uygulanmış migration'ı değiştirmek yerine yeni migration ekleyin. Başka uygulamanın tablosuna FK eklerken hedef tabloyu önce oluşturun, bağımlılığı açık yazın. Mevcut satırlarla uyumu değerlendirin. SQL gerektiren kuralı ileri ve geri yollarıyla sürümleyin. Veri kaybettirecek geri dönüşün önkoşullarını belgeleyin. Kalıcı geliştirme verisini silmeyin. SQLite veya geçici sunucu PostgreSQL doğrulamasının yerini tutmaz.

Kritik komutlarda yetkiyi tekrar isteklerinde de kontrol edin. İş etkisi, audit olayı ve istek kaydı aynı transaction'da olmalıdır. [common/services.py](common/services.py) aktör + işlem + istek kimliğine göre tekilleştirir. Aynı içerik ilk sonucu döndürür; farklı içerik çakışmadır. Mevcut isteklerin yük biçimiyle uyumluluğu koruyun. Bildirimi commit sonrasına bırakın; alıcı + olay anahtarı tekildir. Süreç kesintisine karşı kalıcı teslim garantisi mevcut değildir.

Birden fazla satırın toplamı veya durumuna bağlı kuralda ilk kaydı ve eşzamanlı güncellemeyi hesaba katın. Ortak üst satırı tutarlı sırada kilitleyin. Doğrudan SQL yazmasının da bütünlüğü bozamadığını sınayın. SQLSTATE'i anlamlı servis hatasına dönüştürün. Başarısız komut iş kaydı, finans etkisi veya audit artığı bırakmamalıdır.

## Kabul ve teknik kayıt

1. İlgili kaynak ve mevcut testi okuyun. Gereksinimi model → kısıt/servis → pozitif ve negatif test zincirine bağlayın. Roller, başka organizasyon/proje, rollback ve eşzamanlılık için uygun senaryoları ekleyin.
2. Django sistem kontrolünü ve model/migration farkını denetleyin. Kalıcı şema değişikliği kapsamdaysa önce ayrılmış test veritabanında deneyin; katalogdan kısıt, indeks, trigger ve procedure'ü doğrulayın. Yarış testlerinde bağımsız PostgreSQL bağlantıları kullanın.
3. Gerçek PostgreSQL paketini test_studio_management üzerinde --keepdb ile çalıştırın. Sentetik demo tekrarında satır ve iş etkisinin çoğalmadığını kontrol edin. Testler veritabanına yazar; salt okunur devir veya incelemede önceki koşu ile güncel kaynak sayımını ayrı raporlayın.
4. [İlerleme kaydını](docs/progress.md), izlenebilirliği ve değişen çalıştırma/mimari bilgilerini güncelleyin. Teknik rapora kaynak bölümü, SQL yolu, kararın gerekçesi, gerçek sorgu sonucu, test komutu, hedef veritabanı, hata/çözüm ve kalan bağımlılığı ekleyin. Çalıştırılmamış kontrolü açıkça işaretleyin.
