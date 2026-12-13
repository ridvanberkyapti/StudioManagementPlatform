# PostgreSQL günlük yedeği ve kurtarma tatbikatı

## Günlük çalıştırma

Windows'ta proje sahibinin hesabıyla proje kökünden `.\tools\backup_database.ps1` çalıştırılır. Komut loopback üzerindeki `studio_management` veritabanını, uygulama hesabıyla `pg_dump -Fc` kullanarak okur. Hedef `%LOCALAPPDATA%\StudioManagementPlatform\backups\daily` dizinidir. Dizin kalıtsal izinleri kapatır ve geçerli Windows kullanıcısına erişim verir. DPAPI CurrentUser şifreleme yapar. Açık arşiv bellekte işlenir. Şifrelenip çözülen baytların SHA-256 özeti karşılaştırılır ve `pg_restore -f NUL` arşivi okur. Şifreli geçici dosya son adını yazma tamamlandıktan sonra alır.

Geçersiz yerel porta yapılan deneme başarısız çıkış ve `backup.log` içinde `FAILED` üretti. Sonraki geçerli deneme `OK` ve yeni bir şifreli arşiv üretti. Önceki çalışmada DACL güncellemesi mevcut dizinde Windows ayrıcalık hatası veriyordu. Düzeltme yalnızca erişim bölümünü düzenler. Disk veya dizin tamamen erişilemezse aynı yerdeki günlük de yazılamayabilir. Görev sonucunu ve son başarılı arşivin yaşını ayrıca izleyin.

## Windows Görev Zamanlayıcı

Aşağıdaki kurulum ve kaldırma adımları işletim sorumlusu içindir. Bu fazda zamanlanmış görev kaydedilmedi.

1. Görev Zamanlayıcı → Görev Oluştur. Adı **Piksel PostgreSQL günlük yedek**. DPAPI anahtarına, proje dosyalarına ve yedek dizinine erişen Windows hesabını seçin. Oturum kapalıyken de çalışacaksa bu seçeneği ayarlayıp kimlik bilgilerini Windows'un isteminde girin.
2. Tetikleyici olarak **Günlük**, örneğin yerel saat 02.00 seçin. Eylem programı `powershell.exe`, bağımsız değişkenleri `-NoProfile -NonInteractive -File "C:\Users\pc\Desktop\StudioManagementPlatform\tools\backup_database.ps1"`, başlangıç dizini proje köküdür. Kurumsal imza/çalıştırma ilkesi bu betiğe izin vermelidir.
3. Kaçırılan başlangıcı ilk fırsatta çalıştırın, ikinci eşzamanlı örneği engelleyin. PostgreSQL'in çalıştığını ve iş hesabının Windows profiline eriştiğini doğrulayın. Elle tetikleyip görev çıkış kodunu, `OK` satırını ve yeni arşivi kontrol edin. `FAILED`, başarısız çıkış veya son başarılı yedeğin 24 saati aşması işletim alarmına bağlanmalıdır.
4. Kaldırmak için aynı adlı görevi seçip devre dışı bırakın, ardından Görev Zamanlayıcı'dan silin. Geçmiş yedeklerin saklama ve imha kararı ayrıca verilmelidir.

## Tam geri yükleme

1. Yetkili bakım hesabı kaynakla aynı PostgreSQL ana sürümünde, yeni ve boş `studio_recovery_6b_<8 küçük hex karakter>` hedefini oluşturur. Örnekteki tatbikat ayrı veritabanında, aynı yerel kümede yapıldı. Hedefi başlangıçta bağlantıya kapalı oluşturun, `PUBLIC` için CONNECT'i kaldırın ve sonra bağlantıyı açın. Hedefin sahibi `studio_app`, `btree_gist` eklentisinin sahibi bakım rolüdür. Küme rolleri veritabanı arşivinin dışında kalır ve yeni kümede önceden hazırlanmalıdır.
2. Arşivi üreten Windows hesabıyla, korumalı yedek dizininden bir arşiv seçin. `$env:PGUSER` ve `$env:PGPASSWORD` değerlerini işletim oturumunda korumalı kimlik deposundan sağlayın. Projedeki yerel DPAPI kimlik bilgisi yöntemi [README](../README.md) içinde anlatılır. Yalnız güvenilir kaynaktan alınan arşivi bakım rolüyle yükleyin.
3. `.\.venv\Scripts\python.exe tools/database_archive.py restore <arşiv-dosyası> <boş-kurtarma-hedefi> --maintenance` çalıştırın. Uygulama rolü eklenti sahipliğini ve yorumlarını geri yükleyemediği için tatbikatta bakım rolü kullanıldı. Yükleme tek transaction'dadır. Komut dolu veya adı ayrılmış desene uymayan hedefi reddeder.
4. `POSTGRES_DB` değişkenini bu kurtarma hedefiyle sınırlandırıp `.\.venv\Scripts\python.exe tools/verify_recovery.py` çalıştırın. Kaynak yalnız okunur, uygulama yazma denemesi hedefte geri alınır. Yükleme ve karşılaştırma arasında kaynakta gerçek yazma varsa veri farkını dump'ın tutarlı snapshot zamanına göre değerlendirin.
5. Tatbikatta hedefler `studio_recovery_6b_16d2f5a8` ve `studio_recovery_6b_b483ae12` idi. İkinci denemede boş hedef hazırlığından katalog, içerik ve iş akışı doğrulamasına kadar **6,97 saniye** geçti. 57 tablonun adet ve içerik özetleri, 43 migration kaydı, tablo/rutin sahiplik ve izinleri, 586 sütun, 504 kısıt, 189 kullanıcı trigger’ı, 266 fonksiyon/procedure, 316 indeks, 2 eklenti ve 10 sequence karşılaştırıldı. `CHECK` çıktısındaki sabit dizi dönüşümleri ve puan aralığındaki eşdeğer `AND` parantezleri dışında tanımlarda fark bulunmadı. 30 dakikaya saatlik 120 birimden 60 birim maliyet yazıldı, olağan UPDATE reddedildi, audit doğrulandı. Rollback sonrasında hedefin satır özetleri yeniden eşleşti.

Yerel tatbikatın geçici RTO hedefi 1 saattir. Günlük 24 saatlik RPO için düzenli çalıştırma, bağımsız kopya ve hata gözetimi gerekir. Aynı makine ve Windows profiliyle yapılan bu deneme makine veya DPAPI profilinin tümden kaybını kapsamaz. Başka makinede anahtar erişimi, arşiv saklama ve şifreli bağımsız kopya işletim kararı bekler.
