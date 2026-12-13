# Piksel · Entegrasyon kurulumu

## Ortam ve demo

Proje kökünde `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` çalıştırın. PostgreSQL bağlantısının hedefini doğrulayın. `manage.py showmigrations integrations` teknik migration durumunu gösterir. Yeni bir ortamda projenin normal `manage.py migrate` komutunu kullanın. Mevcut Faz 4F kurulumunda yalnızca `manage.py migrate integrations` gerekir. Geri dönüş bu iki teknik tablodaki hesap bağlarını ve e-posta deneme geçmişini siler. Dolu bir ortamda geri dönüşten önce bu kayıtları yedekleyin.

İzole demo [127.0.0.1:8007](http://127.0.0.1:8007/) adresinde çalışır. `.\.venv\Scripts\python.exe tools\serve_demo_5.py` önce gerçek hedefin `studio_demo_4c` olduğunu denetler ve harici e-postayı kapatır. Yerel yönetici hesabı için Git dışında kalan `.env.demo-4c` dosyasındaki `ADMIN_EMAIL` ve `ADMIN_PASSWORD` kullanılır.

## Google hesabını bağlama

1. Google Cloud Console’da **Web application** tipinde istemci oluşturun. İzin ekranını ve gerekiyorsa test kullanıcılarını tanımlayın. Kayıtlı dönüş adresi, Piksel'in aynı tarayıcıda açıldığı köken ile `/giris/google/donus/` yolundan oluşur. Yerel örnek `http://127.0.0.1:8007/giris/google/donus/`. Dağıtımda HTTPS kullanın. Adresi birebir kaydedin. [Google OpenID Connect kurulum kılavuzu](https://developers.google.com/identity/openid-connect/openid-connect)
2. Git dışındaki ortamda `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` ve `GOOGLE_CALLBACK_URL` değerlerini tanımlayıp süreci yeniden başlatın. HTTPS yapılandırmasında oturum ve CSRF çerezleri Secure olur. Dağıtımda DEBUG kapalı olmalı, uygulama ve ters vekil erişim günlükleri callback sorgusunu ve gizli başlıkları dışarıda bırakmalıdır.
3. Mevcut Piksel hesabına girin. **Profil ve ayarlar → Google hesabımı bağla** üzerinden Piksel parolasını doğrulayın. Google'da aynı doğrulanmış e-posta adresine sahip hesabı seçin. Sonraki girişte **Google ile giriş yap** seçeneğini kullanabilirsiniz. Yapılandırma eksikken giriş ve bağlama seçenekleri gizlenir.
4. Authlib, authorization code akışını PKCE S256 ile yürütür. Oturumdaki tek kullanımlık state, nonce, sağlayıcının anahtarları, imza, issuer, audience ve süre denetlenir. Bağlama niyeti başlatan oturuma ve kullanıcıya bağlıdır, beş dakika geçerlidir. Saklanan kimlik verisi kullanıcı anahtarı, Google `sub` ve bağlanma zamanıdır. Yeni yerel hesap, üyelik ve rol tahsisi ayrı ürün kararlarıdır.

## Bildirim e-postası

Varsayılan ayar `NOTICE_EMAIL_ENABLED=False`. Yerel kabul için `django.core.mail.backends.locmem.EmailBackend` kullanılır. Gönderim sonrası gövde ve alıcı test sürecinin belleğinden doğrulanır. Konsol backend'i yalnız sentetik adresler içeren geliştirme ortamında kullanılabilir.

Gerçek gönderim için kullanıcının önceden onayı, yetkili gönderen adresi ve SMTP hesabı gerekir. Ancak bu koşullar sağlandığında `NOTICE_EMAIL_ENABLED=True`, `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` ve `DEFAULT_FROM_EMAIL` tanımlanır. Uygulama STARTTLS ve 10 saniyelik zaman aşımı kullanır. SMTP parolasını gizli değer yöneticisinde veya Git dışındaki ortamda tutun.

Test daveti, paylaşılan teslimat kanıtı, müşteri kararı ve CRM vade hatırlatması desteklenir. Bildirim yazımı commit edildikten sonra alıcının güncel hesabı, üyeliği ve nesne yetkisi denetlenir. Mesaj yalnızca Piksel'deki Bildirimler ekranına yönlendirir. Bildirim başına tek deneme kaydı vardır. `claimed` gönderim öncesi, `sent` seçili backend'in kabulü, `failed` başarısız denemedir. İşlem kesildiyse veya sunucu sonucu belirsizse kaydı ve sağlayıcı günlüğünü birlikte inceleyin. Otomatik yeniden gönderim çift teslim üretebileceğinden bu fazda uygulanmadı. Bildirimin uygulama içi kopyası durur.

## Veri alışverişi

Rapor merkezinde yetkili raporun filtrelerini seçin. İndirme yetkiniz varsa CSV, PDF, XLSX ve JSON seçenekleri görünür. JSON'da kesin ondalık değerler metin, eksik değer `null` olarak kalır. Excel çıktısı kullanıcı metnini düz hücre olarak yazar. Türkçe başlıklar ve tarih filtresi gibi girişler ilgili modül ekranından seçilir.

**Firmalar → İçe aktar** ekranı yalnız stüdyo yöneticisi ve satış rolüne açıktır. Örnek JSON dosyası:

```json
[
  {"name": "Örnek Çizim Stüdyosu", "kind": "studio"},
  {"name": "Örnek Yayıncı", "kind": "publisher"}
]
```

XLSX için tek çalışma sayfasının ilk satırına `name` ve `kind` yazın. Türler `client`, `publisher`, `supplier`, `studio`, `other`. Boyut üst sınırı 512 KiB, kayıt üst sınırı 200. Formüller, harici Excel ilişkileri, ek alanlar ve tekrarlanan firma adları reddedilir. Dosyayı seçin, **Önizle** ile satırları inceleyin, varsa hataları düzeltip yeniden yükleyin. Onay on dakika içinde aynı üye ve stüdyo üzerinden verilmelidir. Kayıtlar onay sırasında yeniden kontrol edilir. Bir satır kaydedilemezse bütün dosya işlemi geri alınır. Her yeni firma mevcut CRM servisiyle audit ve tekilleştirme kaydı alır.

## Windows Görev Zamanlayıcı

El ile kabul için proje kökünde `.\tools\run_followups.ps1 -Database studio_demo_4c` çalıştırın. Komut kullanılacak veritabanını hem bağlantı ayarında hem PostgreSQL üzerinden denetler. Mevcut `notify_followups` her organizasyonun saat dilimindeki günü kullanır. Günlük dosyası `%LOCALAPPDATA%\StudioManagementPlatform\logs\followups-YYYY-MM.log`. Her koşu başlangıç, hedef ve sonuç yazar. Hata durumunda çıkış kodu 1’dir.

Kalıcı görevi yalnızca sistem sahibi onayladığında kaydedin. Görev Zamanlayıcı'da **Görev oluştur** ile `Piksel-CRM-Takip` adını verin. Proje, sanal ortam, .env ve PostgreSQL'e erişimi olan sınırlı bir Windows hesabını kullanın. En yüksek ayrıcalık seçeneğini kapalı tutun.

- Tetikleyici olarak günlük bir başlangıç ve gün boyunca her saat tekrar seçilebilir. Farklı organizasyon saat dilimlerinde çalışma sıklığını ürün sahibi belirler.
- Program olarak `powershell.exe`, bağımsız değişkenler olarak `-NoProfile -NonInteractive -File "C:\Users\pc\Desktop\StudioManagementPlatform\tools\run_followups.ps1" -Database studio_management` girin. Bilgisayarın PowerShell imza politikasına uygun bir betik kullanın. Görev tanımına parola eklemeyin.
- Çakışan koşular için **Yeni örnek başlatma**, kaçırılan tetikleme için **mümkün olan en kısa sürede çalıştır** seçeneklerini kullanın. Görev geçmişini, son çıkış kodunu ve aylık kaydı denetleyin.
- Kaldırmak için aynı isimli görevin eylem yolunu doğrulayın, devre dışı bırakın ve yalnız o görevi silin. Uygulama kurulumu görev kaydetmez.

## Harici dosya erişimi

Piksel, arşiv veya paylaşım iptalinden sonra dosyayı yeniden açma isteğinde üyelik ve nesne görünürlüğünü denetler. Önceden elde edilmiş bir harici URL'nin erişim ömrünü dosya sağlayıcısı belirler. Ürün sahibi sağlayıcıyı, izin modelini ve geçerlilik süresini onayladığında sağlayıcı tarafındaki iptal ayrıca sınanmalıdır. FR-123, DR-43 ve NFR-09 bu karara bağlıdır.
