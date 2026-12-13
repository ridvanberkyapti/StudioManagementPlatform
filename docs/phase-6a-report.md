# Faz 6A · Teknik kararların kabul kaydı

13 Aralık 2026. Başlangıç `phase-5-complete` (`766f6c35e6b3fbbc44163cfc7cd473a8cc9a03e0`). Bu teslimin yerel commit kimliği `git rev-parse phase-6a-complete^{commit}` ile okunur. [Karar kaydı](v3-decision-register.md) · [Gereksinim matrisi](requirements-matrix.md) · [Veri sözlüğü](phase-6a-data-dictionary.md)

| Karar | Uygulama ve kanıt |
| --- | --- |
| FR-01 | İşletim komutu ilk platform yöneticisini, stüdyo üyeliğini ve audit olayını aynı transaction’da oluşturur. PostgreSQL kurulum kilidi ve ikinci kontrol eşzamanlı kurulumları sıralar. Tek kullanımlık kurulum ve bulunamayan stüdyoda geri alma test edildi. |
| FR-03 | Yöneticinin davet ettiği yeni kullanıcı pasif ve parolasız başlar. Alıcı parolasını kendisi seçer. Bir saatlik bağlantı bir defa tüketilir. Yeniden daveti ilk davetin stüdyosundaki etkin yönetici yapabilir. Süre aşımı, eski bağlantı, yanlış hesap, ikinci kullanım, üyelik iptali ve transaction geri alındığında e-posta çıkmaması sınandı. |
| FR-09 | Ayarlar → Profilimi düzenle işlemi giriş yapmış kullanıcı ve mevcut parolayla çalışır. İsim doğrudan güncellenir. Adres değişikliği yeni adrese giden bağlantı aynı hesapla doğrulandığında yürürlüğe girer. O anda eski Google bağı atomik olarak kaldırılır. İkinci stüdyoda üyelik ekleme veya düzenleme kişinin global hesabını değiştiremez. |
| FR-23 | Yönetici paneli, etkin projede yönetici üyeliği kapalıysa, hesap pasifse veya kişi yönetici rolünü kaybetmişse uyarı gösterir. Zorunlu yönetici FK’si korunur. Yönetici uyarısı ve etkinlik kapsamı HTTP/PostgreSQL testiyle sınandı. |
| FR-35 | Mevcut `costing_approve_time` çalışma gününün tarifesini onay anında sabitler. Farklı tarife dönemleri testinde çalışma günü saatlik 80, onay günü 120, süre 90 dakika. Saklanan saatlik tarife 80 ve gerçekleşen toplam 120. |
| FR-106 / DR-40 | İlk temas öncesi kuyrukta ve ilk temastan önce kayıpta sorumlu isteğe bağlı. İlk temastan itibaren aynı stüdyodan etkin satış veya yönetici üyeliği gerekir. Duraklama önceki aşamayı taşır, kapanış sorumluyu sabitler. Aktif sorumlunun hesabı, rolü veya üyeliği uygunluğunu yitirmeden önce fırsat devredilmelidir. Servis, doğrudan SQL, başka organizasyon ve eşzamanlı ilk temas / üyelik kapatma testleri geçti. |
| DR-11, DR-12, DR-16, DR-37 | Saatlik tarife ve toplam maliyet, gider türü/tarih/iptal gerekçesi, sürümün brüt toplamı ve net tavanı, zorunlu lisans denetçisi ve zamanı alan düzeyinde eşlendi. Mevcut model–katalog ve alan davranış testleri geçti. [Alan karşılıkları](phase-6a-data-dictionary.md) |

## Kontrollü ilk kurulum ve davet teslimi

1. Yetkili işletim sorumlusu, proje ortamının ve hedef veritabanının doğru olduğunu kontrol eder. Uygulama migration’ları uygulanmış olmalıdır. Komutu yalnız güvenilen yerel işletim konsolunda çalıştırın.
2. Boş kurulumda `.\.venv\Scripts\python.exe manage.py bootstrap_platform` komutunu kullanın. Stüdyo zaten varsa `--organization <stüdyo-UUID>` verin. E-posta ve ad istemlerini yanıtlayın. Parolayı gizli istemde iki kez girin. Komut parola doğrulayıcılarını uygular ve güvenli parola girişi sağlayamayan konsolu reddeder.
3. Başarıda seçilen stüdyoda yönetici üyeliği ve `platform.bootstrap` denetim olayı oluşur. Mevcut platform yöneticisi varsa komut durur. Mevcut bir kullanıcı bu komutla yükseltilemez. Kalıcı ortamda kabul doğrulaması için yönetici hesabı açılmadı.
4. Stüdyo yöneticisi **Üyeler** ekranından yeni üyeyi davet eder. İlk parola kuruluşu kullanıcının kendi cihazında yapılır. Süresi geçen davet için üyenin satırından davet yenilenebilir. Mevcut global hesabı ikinci stüdyoya eklemek parola veya etkinlik durumuna dokunmaz. Önceden devre dışı kalmış hesaplar bu yolla canlandırılmaz.
5. `ACCOUNT_PUBLIC_ORIGIN` bağlantının kök adresidir. Üretimde HTTPS gerekir, yerel geliştirmede loopback HTTP desteklenir. `ACCOUNT_EMAIL_BACKEND` varsayılan olarak Django’nun bellek içi posta kutusudur. Bu kabulde test alıcısı bağlantıyı buradan okudu. Gerçek alıcıya teslim ayrı işletim adımıdır. E-postayı commit sonrası gönderme denemesi başarısız olursa davet yeniden düzenlenebilir. Parola ve bağlantı belirtecini destek kayıtlarına veya terminal günlüklerine yazmayın.

Bir hesaba ait en fazla bir bekleyen doğrulama bulunur. Veritabanı belirtecin SHA-256 özetini, amacı, hedef adresi, üyeliği, son zamanı ve mevcut kimliğe bağlı damgayı tutar. E-posta bağlantısının gizli kısmı URL fragment’ında taşınır. GET işlemi bağlantıyı tüketmez. Kullanıcının CSRF korumalı POST işlemi satır kilidi altında doğrulamayı tamamlar.

## PostgreSQL ve test sonuçları

| Kontrol | Sonuç |
| --- | --- |
| Tam paket | `.\.venv\Scripts\python.exe manage.py test --keepdb`, `test_studio_management`, bellek içi posta, bildirim SMTP kapalı. **168/168**, 65,120 saniye. Önceki 157 teste 11 regresyon eklendi. Django sistem kontrolü 0 sorun. |
| Regresyon dağılımı | Kontrollü kurulum 2, davet ve profil 4, yönetici uyarısı 1, tarife dönemleri 1, CRM servis/kısıt 2, iki PostgreSQL bağlantısıyla CRM yarışı 1. Ara koşularda sorumlu atamadan ilk temasa geçen eski test verileri görüldü. Örnek akışlar ve demo hazırlığı yeni önkoşula uyarlandı. |
| Migration ön kontrolü | Kalıcı `studio_management` üzerinde 0 fırsat, 0 uyumsuz satır. Migration, eski uyumsuz aktif kayıt bulursa durur ve sorumlu ataması ister. |
| Uygulanan migration | `crm.0003_owner_lifecycle` ve `integrations.0002_account_confirmation`. Üç yeni CRM trigger’ı etkin. Tek yeni teknik tablo `integrations_accountconfirmation` boş. 26 iş uygulaması migration’ı + 2 entegrasyon migration’ı, bekleyen 0. Model–migration farkı 0. |
| Veri koruma | 46 iş tablosu, 57 fiziksel tablo. Aynı transaction içinde, tablo başına satır sayısı ve PK sıralı satır özetlerinden üretilen SHA-256 işlem öncesi ve sonrası aynı: `20ab9307d27d4f950cb9d97c8e099cf3bf40b479bed3fd9398179c5cd4e1378f`. |
| Geri dönüş koşulu | CRM migration’ının ters SQL’i yalnızca yeni sahiplik kontrollerini kaldırır. Hesap migration’ının geri dönüşü teknik tabloyu ve bekleyen bağlantıları siler. Gerekirse bekleyen doğrulamaların etkisini işletim sorumlusu önceden değerlendirmelidir. |

## Gereksinim sonucu ve devir

**167/188 (%88,8)** doğrulandı. Kapanan 11 satır FR-01, FR-03, FR-09, FR-23, FR-35, FR-106, DR-11, DR-12, DR-16, DR-37 ve DR-40. 21 açık madde üç gruptadır.

| Grup | Açık gereksinimler ve gereken karar veya kanıt |
| --- | --- |
| Ürün politikası · 2 | **FR-59** için birikimli faturalama, ikame revizyonu ve farklı dövizli sürüm politikası finans onayı bekler. **NFR-10** için açık rıza, erişim ve sınırlı maskeleme yürürlüktedir. Saklama süresi, hukuki dayanak ve imha politikası yetkili sahiplerde açıktır. |
| Sağlayıcı ve işletim · 4 | FR-121 düzenli takip görevi ve kesinti kanıtı. FR-123, DR-43 ve NFR-09 harici dosya sağlayıcısı, adres ömrü ve erişim iptali. |
| Nihai doğrulama · 15 | FR-13 rol/işlem kapsamı, FR-115 audit alan minimizasyonu, NFR-01–04 performans ve hacim, NFR-07–08 dağıtım rolü ve gizli değer işletimi, NFR-11–15 modüller arası arayüz kabulü, NFR-16–17 yedekleme ve kurtarma. [Ayrıntılı iş listesi](requirements-gap-analysis.md) |
