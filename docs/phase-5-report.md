# Faz 5 · Harici entegrasyonlar ve otomasyon

13 Aralık 2026. Başlangıç `phase-4f-complete` (`aa2468f9de0f9bfc3ff0f47cd67a593b05dca6a9`). Faz 5’in yerel kabulünde **157/157 PostgreSQL testi** geçti. Gerçek Chrome’da firma dosyası önizlendi, maliyet raporu Excel ve JSON olarak indirildi. Yerel teslim commit'i `git rev-parse phase-5-complete` ile bulunur.

## Ders yönergesinin ayrı kabulü

Yerel proje yönergesinin “Diğer Entegrasyonlar” bölümü ve Özdeğerlendirme 6, sosyal giriş/bağlantı, e-mail/GSM ve JSON/XLS/XML vb. alışverişini değerlendirir. Aşağıdaki kanıtlar bu üç başlık içindir. V2.0 gereksinimlerinin paydası 188’dir.

| Başlık | Yerel kabul | Harici doğrulama ve kullanıcıdan gereken |
| --- | --- | --- |
| Sosyal giriş | Authlib ile Google OpenID Connect. Mevcut kullanıcının Piksel parolası, imzalı kimlik ve aynı doğrulanmış e-posta ile açık bağlama. Sonraki giriş Google subject üzerinden. | Gerçek Google oturumu açık. Web istemcisi, client ID, secret, tam callback adresi ve onay ekranı gerekiyor. Yerel kurulumda giriş seçeneği bu değerler eksikken kapalı. |
| E-mail/GSM | Django bellek backend'inde test daveti, kanıt gönderimi, müşteri kararı ve CRM hatırlatması. Güncel alıcı ve yetki denetlendi. Tekrar, başarısız gönderim ve rollback sınandı. | Gerçek SMTP teslimi açık. Onaylı gönderen, SMTP ayarları ve gerçek gönderimden önce kullanıcı onayı gerekiyor. Dersin mesajlaşma başlığı için e-posta seçildi. |
| Veri alışverişi | Excel (.xlsx) ve JSON rapor indirme. Her iki biçimde firma içe aktarma, satır kontrolü, önizleme, kullanıcı onayı ve transaction. | Yerel PostgreSQL ve gerçek tarayıcıda çalıştı. Bu akışta harici sağlayıcı gerekmiyor. |
| CRM takibinin işletimi | Mevcut komut Windows sarmalayıcısıyla izole demoda ardışık iki kez çalıştı. Aylık günlükte iki START/OK çifti görüldü. Yerel gün sınırı ve bildirimin tekilliği PostgreSQL testinde doğrulandı. | Kalıcı görev kaydı sistem sahibi onayına bağlı. İş hesabı, sıklık, hata gözetimi ve kesinti tatbikatı açık. |

## Uygulama kararları ve sınırlar

- **Kimlik.** Authlib, state, PKCE, nonce ve imza kontrolünü yapar. Piksel ayrıca tek aktif giriş/bağlama niyetini, başlatan kullanıcıyı, süreyi, issuer, audience ve doğrulanmış adresi kontrol eder. Eşleşen e-posta tek başına hesap bağı oluşturmaz. Google erişim ve yenileme belirteçleri veritabanına yazılmaz. [Uygulama](../integrations/google.py) · [Google protokolü](https://developers.google.com/identity/openid-connect/openid-connect)
- **E-posta.** Kaynak bildirim kaydedildikten sonra `on_commit` çalışır. Hesap, üyelik, alıcı rolü ve güncel bildirim hedefi kontrol edilir. Bir bildirim için bir gönderim denemesi ayrılır. Ağ hatası iş kaydını geri almaz. Gönderim ile durum kaydı arasında süreç kesilirse deneme inceleme bekler. SMTP'de uçtan uca teslim veya otomatik yeniden deneme garantisi verilmez. [Bildirim köprüsü](../integrations/email_delivery.py)
- **Veri alışverişi.** İçe aktarım yalnız firma adı ve türünü kabul eder. Stüdyo, oturumdaki yetkili üyelikten gelir. Önizleme onay anında yeniden doğrulanır. Aynı stüdyonun eşzamanlı içe aktarımları organizasyon satırı üzerinden sıralanır. Onay, mevcut CRM servisi üzerinden topluca işler. Hata halinde o dosyanın önceki satırları ve audit etkileri de geri alınır. Çıkış biçimleri mevcut rapor servislerinden aynı yetkili ve filtreli satırları kullanır. [Dosya sınırları ve Excel](../integrations/exchange.py) · [Onay işlemi](../integrations/import_views.py)
- **Harici dosyalar.** Piksel arşiv ve paylaşım kararını içeride uygular. Önceden açılmış harici bağlantının ömrü sağlayıcıya bağlıdır. Sağlayıcı seçimi, erişim iptal API’si ve izin ömrü açık ürün kararlarıdır. Herhangi bir gerçek dosyanın harici paylaşımı değiştirilmedi.

## Testler, ekranlar ve PostgreSQL

| Kontrol | Çalıştırılan işlem ve sonuç |
| --- | --- |
| Google akışı · 3 yeni test | Geçici RSA anahtarı ve yerel OIDC yanıtıyla gerçek Authlib doğrulaması kullanıldı. Yanlış nonce, issuer, audience, imza, süre, doğrulanmamış adres, geçersiz state, CSRF, pasif hesap ve pasif üyelik sınandı. Rol otomatik yükselmedi. [Test kaynağı](../integrations/test_google.py) |
| Mesaj ve otomasyon · 4 yeni test | Uygun alıcı, içeriğin sınırı, tekrar, commit sonrası çalışma, yerel gün, sahiplik iptali, pasif alıcı ve gönderim hatası. [Test kaynağı](../integrations/test_exchange_mail.py) |
| Veri alışverişi · 4 yeni test | JSON/XLSX onayı, audit, dosya ve satır sınırları, ekstra alan, tekrar, geçersiz formül, kapsam ve kısmi yazmanın geri alınması. Excel hücresinin düz metin olduğu ve rapor yetkisinin iki biçimde de korunduğu doğrulandı. [Test kaynağı](../integrations/test_exchange_mail.py) |
| Nihai paket | `.\.venv\Scripts\python.exe manage.py test --keepdb` ile `test_studio_management` üzerinde **157/157**, **34,743 saniye**. Önceki 146 teste 11 yeni test eklendi. Sistem kontrolü temiz. `makemigrations --check --dry-run` fark bulmadı. `pip check` geçti. |
| Chrome | Yazılabilir `studio_demo_4c` üzerinde gerçek kullanıcı oturumu, firma JSON dosyası önizlemesi ve maliyet raporu indirmeleri. Tarayıcı koşusu önizlemedeki firmayı kaydetmeden sonlanır. [Firma önizlemesi](phase-5/firma-onizleme.png) · [Maliyet raporu ve indirme seçenekleri](phase-5/maliyet-aktarimi.png) |
| Kalıcı şema | PostgreSQL 17.12 üzerinde 46 iş tablosu, **56 fiziksel tablo**. İş uygulamalarına ait 25 migration ve `integrations.0001_initial` uygulandı. Bekleyen migration sıfır. Yeni iki tablo `integrations_googleidentity` ve `integrations_mailattempt`. Birincisi doğrulanmış hesap bağını, ikincisi bildirim başına tekil gönderim denemesini tutar. Kalıcı ortamda ikisi de boş. |
| Kalıcı veri | Migration işleminde, 46 iş tablosunun her birinin satır sayısı ve sıralı satır özetleri karşılaştırıldı. Her iki okumada hesaplanan SHA-256 `f8cae20e1d415b94a3590a7578595ea0790732fd697392ef457390edea43c84c`. Sentetik girdiler test ve demo ortamındaydı. |

## Açık gereksinimler

**156/188 (%83,0)** bütün uygulanabilir katmanlarda doğrulanmış durumda. Bu fazda kapanan V2.0 satırı yok. Mevcut 32 açık satır, başlangıç matrisiyle aynı durum dağılımını koruyor. 14 kısmi, 8 kaynak uyuşmazlığı, 7 işletim, 2 ürün kararı ve 1 entegrasyon. Aşağıdaki gruplar bir sonraki adıma göre sayılır.

| Sonraki adım | Sayı | Maddeler |
| --- | ---: | --- |
| Ürün kararı ve kaynak uzlaştırması | 13 | FR-01, FR-03, FR-09 hesap açılışı, parola/davet ve global profil. FR-23, FR-35, FR-59, FR-106 proje sorumluluğu, tarife, sözleşme tavanı ve fırsat sahibi. DR-11, DR-12, DR-16, DR-37, DR-40 alan sözlükleri. NFR-10 rıza, saklama ve imha. |
| Sağlayıcı veya işletim | 4 | FR-123, DR-43 ve NFR-09 için onaylı harici sağlayıcı ve erişim ömrü. FR-121 için Windows görevinin işletime alınması, teslim gözetimi ve kesinti kanıtı. |
| Faz 6 doğrulaması | 15 | FR-13 rol ve komut kapsamı, FR-115 geçmiş audit minimizasyonu. NFR-01–04 yük, kilit, bellek ve performans. NFR-07–08 dağıtım rolü ve sır yönetimi. NFR-11–15 arayüz, erişim, geri bildirim, gösterim ve kritik işlem onayları. NFR-16–17 yedek ve kurtarma. |

[Satır bazında matris](requirements-matrix.md) · [CSV](requirements-matrix.csv) · [Kurulum, örnek veri ve Windows görevini kaldırma](integration-setup.md) · [İzole demo](http://127.0.0.1:8007/)
