# Organizasyon izolasyonu ve güvenlik denetimi

## Faz 6B · Yerel yetki ve mahremiyet doğrulaması

Yedi rol için HTTP üzerinden kritik yazma, okuma, satış raporu ve JSON dışa aktarımı denendi. Başka stüdyo kimliğiyle yazma ve etkin üyeliği kaldırıldıktan sonra aynı oturumla okuma/dışa aktarma reddedildi. Reddedilen isteklerde firma, audit ve idempotency kayıt sayıları değişmedi. Önceki proje, müşteri onaycısı, testçi daveti ve artık paylaşılmayan bildirim hedefi regresyonları da tam pakette geçti. Yeni lisans denetimlerinde kaynak adresi, müşteri izin notu ve kısıtlama metni iş kaydında kalır. Audit, değişen alan adlarıyla izinli kimlik ve durum değerlerini tutar. Beş kalıcı audit olayının önce/sonra JSON alanlarında incelenen hassas anahtarlar ve URL adayları sıfırdı. Tarihsel olaylara yazılmadı. [Tam kabul ve testler](phase-6b-report.md)

**PostgreSQL rolleri.** Kalıcı veritabanında `studio_app` tablo sahibidir. Superuser, CREATEDB, CREATEROLE ve BYPASSRLS yetkileri yoktur. Kalıcı tablolarda RLS etkin değildir. Yük veritabanında ayrı NOLOGIN çalışma rolü, tablo sahibi/migration rolü ve küme bakım rolü kullanıldı. 44 organizasyon sütunlu iş tablosunun tamamında SELECT/USING ve yazma/WITH CHECK politikaları kuruldu. Kullanıcı ve organizasyon global tablolardır. Üyelik seçiminde yalnız kendi üyeliklerini okuyabilme istisnası bulunur. Audit üzerinde çalışma rolünün UPDATE ve DELETE yetkisi yoktur. Katalog ve kısıt değişiklikleri tablo sahibine aittir. Yedek geri yükleme sahiplikleri bakım rolüyle kurar.

Pilot, Django bağlantısında sahibi olmayan rolü üstlenir. Güvenilen uygulama kimlik doğrulaması sonrasında aktör ve stüdyo bağlamını transaction ömrüyle sınırlar. Politikalar etkin hesabı ve ilgili stüdyodaki etkin üyeliği de doğrular. Aynı bağlantıda iki stüdyoya sırayla erişim, boş bağlam, başka stüdyoda üyeliği olmayan aktör ve yabancı proje okumaları denendi. İki stüdyolu kullanıcının gerçek Django girişi, organizasyon değiştirmesi, yetkili proje okuması, rapor/CSV, bildirim kutusu ve stüdyoya bağlı takip işi çalıştı. Aynı takip iki kez işletildiğinde tek bildirim oluştu. [Tekrarlanabilir izole pilot](../tools/phase6_isolation.py)

**NFR-07 kalıcı dağıtım için açık.** Pilot yalnız adı ayrılmış yük veritabanında çalışır. Çalışma rolünün kendi başına girişi yoktur. Gerçek dağıtımda bakım hesabını uygulamaya vermeyin. Ayrı LOGIN hesabına dar çalışma yetkileri verilmeli, migration ve bakım kimlikleri ayrı tutulmalıdır. GUC bağlamını ayarlayan uygulama güven sınırındadır. Pilot, ele geçirilmiş SQL hesabının istediği aktör kimliğini seçmesine karşı kanıt sunmaz. Anonim davet etkinleştirme, global profil yazma, teknik entegrasyon tabloları, bağlantı havuzu ve transaction sonrası geri çağrıların sınırlı rol altında ayrıca doğrulanması gerekir. Pilotun istek transaction’ı harici sağlayıcı çağrılarını kapsayacak şekilde üretime taşınmamalıdır. Kalıcı yetki geçişi bu kontroller ve işletim sorumlusunun açık onayı sonrasındadır.

**Depo ve dağıtım.** Başlangıç Git geçmişindeki 573 benzersiz blob ve üç yerel proje günlüğü, bilinen yerel gizli değerler ve anahtar imzalarıyla tarandı. Eşleşme çıkmadı. Test/demo Python dosyalarında bulunan 45 e-posta alan adı örneği sentetik alan adları kapsamındaydı. Denetim yalnız aday sayılarını yazdırır. Gerçek kişisel veri, özel .env ve şifreli yedek dosyaları teslime dahil edilmez. [Tarama aracı](../tools/check_repository_privacy.py)

Yerel HTTP profilinde Django W004, W008, W012 ve W016 uyarıları alındı. HTTPS dağıtımı için `DJANGO_HTTPS_ONLY=True`, `DJANGO_DEBUG=False`, doğru host listesi ve doğrulanmış TLS sonlandırması gerekir. Güvenli oturum ve CSRF çerezleri Google yapılandırmasından bağımsız etkinleştirilebilir. Ayrı süreçte HSTS 3600 saniye ile yapılan `check --deploy` denemesinde yalnız alt alan adları ve preload ile ilgili W005/W021 kaldı. Bu iki seçenek alan adı sahibinin TLS kapsamı kararıdır. Üretimde TLS sonlandırma ve proxy güveni ayrıca doğrulanmalıdır. [Django dağıtım kılavuzu](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) · [PostgreSQL 17 satır güvenliği](https://www.postgresql.org/docs/17/ddl-rowsecurity.html)

8 Aralık 2026. Sekiz uygulama, yedi rol, servis çağrıları, raporlar, bildirim ve dışa aktarma uçları incelendi. Kimlik Django oturumundan gelir. Servis her çağrıda kullanıcı ve üyelik aktifliğini, rolü ve nesne kapsamını denetler. Proje/organizasyon UUID’si bir kaydı tanımlar. Erişimi üyelik, proje ataması, firma, onaycı veya davet ilişkisi belirler.

## İşlem ve rol matrisi

A admin, F finance, P project_manager, M member, S sales, C client, T tester. Hücre bir modülde **en az bir** izinli işlem olduğunu gösterir. Alt nesne ve işlem sınırları aşağıdaki rol açıklamalarında ve servis dekoratörlerindedir. Çizgi ilgili servis yüzeyinde izin tanımlanmadığını gösterir. Proje yöneticisi kendi yönettiği projelerle, üyeler atamalarıyla sınırlıdır.

| Yüzey | Liste | Detay | Oluştur | Güncelle | Arşiv / iptal | Onay | Durum | Rapor | CSV/PDF | Dosya / build |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Core · proje/görev/üyelik | A F P M S | A P M; F S özet | A; P görev | A P; M kendi görev durumu | A P proje; A üyelik | — | A P M (görev) | — | — | — |
| Costing | A F P M | A F P; M kendi zaman/saat | A F P M işleme göre | A F P; M kendi taslağı | A F gider | A P zaman; A F gider | A F P M | A F P; M kendi kapasitesi | A F P | — |
| Contracts | A F P M S C | A F P M S C | A F P; M kanıt; C talep | A F P | A F P işleme göre | C atanan onaycı | A F P, C karar | A F P finans kapsamı | A F P finans kapsamı | A F P M C kapsamlı |
| Releases | A P M | A P M | A P; M build; T kendi dosyası | A P; M kontrol | A P | A P muafiyet | A P; M kendi kontrolü | A P | A P | A P M; C teslimat; T kendi kanıtı |
| QA | A P M; T kendi daveti | A P M; T kendi katılımı | A P; M hata; T yanıt/hata | A P M; T kendi yanıtı | A P oturum | — | A P M; T kendi katılımı | A P | A P | A P M T kapsamlı |
| Assets | A P M | A P M | A; M yetkili sürüm; P proje bağı | A; P lisans | A | A P lisans/istisna | A P | A P | A P | A P M kapsamlı |
| CRM | A S F P | A S F P | A S | A S | A S paused/lost | — | A S | A S | A S | A tam; S paylaşılabilir materyal |
| Common | A F audit; tüm roller kendi bildirimleri | A F audit; hedefe yetkili alıcı | İş servisi audit/bildirim; yetkili dosya servisi | Alıcı okundu | Dosyada iş bağlamı | — | — | Kaynak rapor yetkisi | Kaynak rapor yetkisi | Üst nesne ve dosya görünürlüğü |

- **Admin.** Aynı stüdyoda üyelik oluşturma, rol/pasiflik, proje ve katalog yönetimi. Müşteri kararını müşteri onaycısı verir. Bir testçinin kendi rıza beyanı onun katılım akışına aittir.
- **Finance.** Maliyet ve ticari kayıtlar, tahsilat ve audit; müşteri avansı firma düzeyindedir. Hazırlık/QA/lisans ve satış pipeline export’ları kendi rapor servislerinde daha dar role tabidir.
- **Project manager.** İş akışı yönettiği projededir. financial_projects iç maliyet/bakiye için ayrıca manager ataması ve finance_access ister. Zaman onayı proje yöneticisi iş akışıdır. Gider onayı ve tahsilat A/F içindir.
- **Member.** Kendi görev/dakika/kapasitesini görür. Projesinde build/kanıt, izinli sürüm ve hata kaydı ekleyebilir. Ücret tarifesini, ödeme ve açık alacağı okuyamaz. Zaman bildirimi atama kaldırıldıktan sonra da yeniden kontrol edilir.
- **Sales.** Proje özetine ve ticari teklif/fırsat kapsamına erişir. İç emek maliyeti, ücret ve tahsilat dökümü verilmez. Materyal servisi yalnız kendi veya paylaşılabilir dosyasını ve paylaşılmış build’i kabul eder. Tarihçede satış kullanıcısına sürüm projeksiyonu verilir.
- **Client.** Aynı firma, paylaşılmış proje, client_viewer/approver ve güncel deliverable/build/file görünürlüğü birlikte değerlendirilir. Teklif veya son gönderim kararında approver zorunludur. Kendi talepleri ayrı filtrelenir. Portalın veri servisi hazır, tam ekranı Faz 4’tedir.
- **Tester.** Kişi–kullanıcı bağı ve kendi daveti zorunludur. Başka katılımcı cevapları veya finans kayıtları verilmez. Açık oturum ve rıza koşulları cevap yazmayı ayrıca sınırlar.

## Denetim kanıtları ve sınırlar

| İnceleme | Uygulama ve sonuç |
| --- | --- |
| İki organizasyon ve nesne kapsamı | test_each_scoped_fk, test_roles_and_other_organization, test_scope_archive_and_reopen, test_project_finance_export_and_tenant_isolation. Başka organizasyondaki geçerli PK ve atanmamış proje reddedilir. Üyelikten sonra yeni izin her istek ve kritik tekrar için denetlenir. |
| Eski bağlantılar | test_client_delivery_from_won_opportunity ve test_due_notice_after_commit_and_revocation. Atama kalkınca 403, paylaşım kalkınca 404. Detay ve okundu uçları alıcıya bağlıdır. Eski bildirimlerin genel panel bağlantıları geriye dönük veri göçü görmedi. |
| İstemci girdisi ve SQL | View request.user kullanır. Rapor adı/format ve QA bölümü izin listelidir. Değerler bağlanır. PL/pgSQL kararı DB çağrısında aktör üyeliğini ayrıca kontrol eder. Ortak DB rolünü bilen bir istemciye hizmet hesabı dağıtılamaz. |
| Parola, oturum ve CSRF | Yerel etkin hasher pbkdf2_sha256. Testler case-insensitive giriş ve tekrarlı e-postayı doğrular. Django session/auth/CSRF middleware’leri etkin. Okundu POST, rapor GET, çıkış POST. Yeni üye için girişe uygun parola oluşturmak ayrı kimlik akışıdır. |
| XSS ve dosya | Template kaçışı, PDF metin kaçışı ve metin CSV hücrelerinin formül ön eki kontrolü var. Paylaşılmış dosya, firma ve nesne ayrıca kontrol edilir. Harici URL daha önce kullanıcıya ulaştıysa sunucudaki filtre sağlayıcıdaki kopyayı kaldırmaz. |
| Hata ve sızma yüzeyi | Yetkisiz istek 403, görünmeyen nesne 404, geçersiz rapor parametresi 400. Üretimde DEBUG kapalı ve hata çıktıları kişisel veri içermeyen biçimde sunulmalı. Sınırsız veriyle export, brute force ve trafik yükü için üretim kabulü yapılmadı. |
| Veritabanı yetkisi | Uygulama rolü superuser, createdb, createrole, replication veya bypassrls yetkisine sahip değil. 54 public tablosunun sahibi; 0 RLS politikası uygulanan tablo. FK yanlış bağı reddeder. Veriyi okuyan kişinin kimliğini veritabanı tek başına sınırlamaz. Ayrı migration sahibi + dar çalışma rolü ve tenant bağlamı için Faz 6 deneyi gerekir. |
| Dağıtım ayarları | Normal check başarılı. Yerel HTTP ayarlarında check --deploy dört uyarı verdi: W004 HSTS, W008 HTTPS yönlendirmesi, W012 oturum ve W016 CSRF çerezinde Secure. TLS/proxy ayarlarıyla birlikte Faz 6–7 kabulüdür. |

## NFR-10 · Kişisel veri ve saklama

| Veri / olay | Mevcut teknik davranış | Açık teslim ve sorumlu |
| --- | --- | --- |
| Çalışan adı/e-posta, müşteri contact ve ücret | Kullanıcı global, üyelik ve firma tenant kapsamında. Ücret projeksiyonu finansla sınırlı. | Ürün/veri sorumlusu erişim amaçlarını, saklama ve veri sahibi taleplerini belirlemeli. |
| Rıza vermeyen veya ayrılan testçi | Açık rıza olmadan started reddedilir. Katılımın geri çekilmesi ve yerel maskeleme yolu vardır. | Sürümlü rıza metni, geri alma ekranı ve denetim kanıtı Faz 4 ve V3. |
| Silinme / anonimleştirme | Tek stüdyodaki dış testçinin açık talebinde yerel kimlik, kişisel cihaz/metin/özel video maskelenebilir. Açık talep ve satır kilidi gerekir. | Finans ve audit sürekliliğiyle uyumlu süreç, kimlik doğrulama ve taleplerin kaydı için yazılı politika gerekir. |
| Birden fazla üyelik veya paylaşılan kanıt | Başka üyelik, başka contact veya ortak video varsa otomatik global maskeleme reddedilir. Assets ve satış materyali referansları da denetlenir. | Yetkili insan incelemesi, yerel takma ad ve ortak kanıtın ayrıştırılması V3 kararı. |
| Harici video/dosya ve yedek | Uygulama metadata saklar. Yedek yerel kullanıcı hesabına bağlı DPAPI arşividir. | Sağlayıcıdan kaldırma, yedek süresi, restore sonrası taleplerin tekrarı ve erişim kaydı Faz 5/6. |
| Audit ve finans kayıtları | Tarihsel olaylar append-only. Yeni ticari audit’te serbest not ve ham istek gövdesi çıkarıldı; önceki olaylar korunur. | Geçmiş kişisel içerik için ayrı erişim/saklama kararı gerekir. Kesin süre ve hukuki uyumluluk sonucu belirlenmedi. |

Maskeleme ve paylaşım testleri sentetik verilerle ayrılmış veritabanında çalıştı. [Karar kaydı](v3-decision-register.md) · [İzlenebilirlik](requirements-matrix.md) · [Katalog](database-integrity-report.md)
