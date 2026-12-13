# Faz 4 için ekran ve backend envanteri

## 13 Aralık 2026 · Ortak ekranlar

| Giriş | Kapsam | Kullanıcı işlemi |
| --- | --- | --- |
| `/raporlar/` | Yönetici, finans, proje yöneticisi, üye ve satış için yetkili raporlar | Dokuz aile arasından seçim, gerekiyorsa proje seçimi, modül ekranında filtre ve yetkili CSV/PDF. |
| `/bildirimler/` | Seçili organizasyonun alıcısı | Arama, okunma filtresi ve sayısı, sıralama, sayfalama, okundu işlemi, güncel yetkiyle kayda geçiş. |
| `/dosyalar/` | Yedi rol için sahiplik, proje, teslimat paylaşımı veya test katılımından gelen kapsam | Bağlantı ve sürümü inceleme. Yetkili kullanıcıya oluşturma ve arşivleme. Proje detayından dosya filtresine geçiş. |
| `/denetim/` | Yönetici ve finans, seçili stüdyo | İşlem/kullanıcı/kayıt türü/tarihe göre arama, izinli değerlerle olay detayı. |
| `/ayarlar/` | Etkin üyelik | Profil ve stüdyo bilgileri, tema seçimi. Yöneticiye mevcut stüdyo ve üyelik ekranları. |

Yedi rolün yan menü bağlantıları HTTP testinde açıldı. Masaüstünde rapor ve denetim, mobilde bildirim akışı gerçek Chrome ile sınandı. Kapsamlı görsel regresyon ve erişilebilirlik doğrulaması Faz 6'da. [Ekran görüntüleri ve sonuçlar](frontend-4f-report.md)

## 13 Aralık 2026 · Varlık kütüphanesi ve Publisher CRM

| Giriş | Rol ve kapsam | Çalışan işlemler |
| --- | --- | --- |
| `/varliklar/` | Admin, proje kapsamıyla yönetici ve üye | Kategori, etiket, motor, sürüm, sahip, lisans, proje ve tarihle filtreleme. Admin katalog, etiket ve arşivi yönetir. Üye erişebildiği varlığa proje dosyasıyla sürüm ekler. |
| Sürüm detayı ve `/varliklar/lisans-riskleri/` | Kapsamlı sürüm okuması. İnceleme, kullanım ve risk raporunda admin / yetkili proje yöneticisi | Kayıtlı dosya veya yeni sürümlü referans, lisans belgeleri, müşteri izni, gerekçeli kullanım. Bağlantı anındaki ve güncel lisans durumları yan yana. |
| `/firmalar/` ve kişi detayı | Admin, satış | Firma ve kişi oluşturma, düzenleme, kayıt geçmişi, firmaya ait fırsatlara geçiş. E-posta isteğe bağlı. |
| `/firsatlar/` | Admin ve satış yönetir. Finans okur. Proje yöneticisi yönettiği projelerin fırsatlarını tahmini bedel alanı olmadan görür. | Firma, proje, aşama ve başlık filtresi. Aşama geçmişi, görüşme, sürümlü materyal kaydı, duraklatma ve devam, gerekçeli kayıp, tekil dönüşüm. |
| `/satis-hatti/`, `/satis-takipleri/` | Admin, satış | Tıklanabilir aşamalar, AQ-06 döviz kırılımları, bugün, gecikmiş, atanmamış ve sonraki aksiyonu eksik aktif fırsatlar. |

Proje detayı kullanılan sürümlere ve ilgili fırsatlara, satış takip bildirimi güncel yetki kontrolünden sonra fırsata açılır. Müşteri ve testçi rollerinin iç modül URL’lerine erişimi kapalıdır. [Faz 4E doğrulaması ve ekran görüntüleri](frontend-4e-report.md)

## 12 Aralık 2026 · Build, yayın, QA ve testçi ekranları

| Giriş | Kim kullanır | Çalışan akış |
| --- | --- | --- |
| `/buildler/`, `/yayinlar/` | Admin, kapsamlı proje yöneticisi ve ekip üyesi | Projeye göre build, geçmiş, aday, kontrol listesi ve kanıt. Yönetici paylaşımı, aday ve yayın durumunu yönetir. Üye yetkisi kapsamında kontrol sonucunu girer. |
| `/test-oturumlari/` | Admin, kapsamlı proje yöneticisi ve ekip üyesi | Oturum ve soru listesi. Yönetici taslağı hazırlar, testçiyi kişi kaydından davet eder, cevapları ve eksikleri izler. |
| `/testci/` | Testçi | Kendi davetleri, açık rıza, build erişimi, cevap ve deneyim güncelleme, hata bildirme, tamamlama ve çekilme. |
| `/hatalar/` | Admin, kapsamlı proje yöneticisi ve ekip üyesi | Proje, önem ve duruma göre liste. Detayda yeniden üretme, kanıt ve build geçmişi. Üye, kendisine atanan kayıtta izinli geçişleri yapar. |
| Proje detayındaki **Yayına hazırlık** ve **QA raporları** | Admin ve kapsamlı proje yöneticisi | Hazırlık engelleri, cihaz/hata dağılımı, katılım, soru sonuçları, örneklem ve build karşılaştırması. Rapor bölümleri CSV/PDF olarak alınır. |

Panel ve sol menü ilgili rolün ekranına açılır. Test daveti ve yayının hazırlığa dönmesi bildirimleri güncel nesne yetkisini kontrol eder. Ekranların üç gerçek Chrome örneği, ayrı test veritabanındaki regresyonlar ve kapsam sınırları [Faz 4D kabul kaydında](frontend-4d-report.md).

## 12 Aralık 2026 · Çalışan ticari ekranlar

Sözleşmeler, sürüm geçmişi, teslimatlar, dosya/build kanıtları, müşteri kararları, ek işler, teklif kalemleri, alacaklar, ödemeler ve tahsisler gerçek servislerle çalışır. Müşteriler paylaşılan teslimatları ve kendi taleplerini izler. Karar verebilen temsilcinin ayrıca güncel karar kuyruğu vardır. Ticari olaylarda HTML bildirim detayı ve okundu işlemi hazırdır. Genel bildirim hedefleri Faz 4F'de tamamlanacaktır. Aşağıdaki eski planın ticari satırlarının güncel URL, rol, işlem ve test karşılıkları [Faz 4C envanterindedir](frontend-4c-report.md).

10 Aralık 2026. Oturum/stüdyo seçimi ve yedi rolün paneli çalışır. Bildirim kutusunun liste, arama, okunma filtresi, tarih sırası ve sayfa geçişleri hazırdır. Nesne detayı mevcut JSON hedefini kullanır. Okundu işaretleme API’sini kapsayan HTML detay akışı sonraki teslimdedir. Panel en çok 12 proje, görev veya rapor satırı ve 6 son bildirim gösterir. Yönetici rehberi 22 iş ekranının dışında bir geliştirici örneğidir. Aşağıdaki tablo her ekranın son hedefini verir. Aşağıdaki 22 satır Faz 4 hedefleridir. Core ve Costing için çalışan yollar ve kabul kanıtları belgenin sonunda yer alır. [Ortak bileşenler](frontend-component-library.md) · [Doğrulanmış ekranlar](frontend-4a-report.md)

**Ortak kabul.** A admin, F finance, P project_manager, M member, S sales, C client, T tester. Her ekran etkin üyelik ve nesne kapsamıyla çalışır. Tablo filtresi ve sıralaması sunucuda uygulanır, kararlı ikinci anahtar UUID’dir. Liste sayfa değiştirince filtre ve projeye dönüş korunur. Eylemin izni view ve serviste sınanır. Formda zorunlu alan, alan düzeyi hata, yükleniyor/çift gönderim, vazgeç ve başarı durumu gerekir. Kritik onay klavyeyle kullanılabilmeli, odağı çağıran düğmeye döndürmelidir. Her satırın son iki hücresi ekran kabul testine dönüştürülür.

| Ekran / amaç | Rol ve kaynak | Alanlar ve eylemler | Kullanılacak servis / endpoint | Filtre / sayfa | Boş / hata / başarı | Kritik onay ve erişim testi |
| --- | --- | --- | --- | --- | --- | --- |
| Oturum açma ve stüdyo seçimi | Tümü · FR-03–14 | E-posta, seçili stüdyo, rol; giriş/çıkış, organizasyon değiştirme | StudioLogin, switch_org, require_membership | Üyelik listesi; arama gerekmiyor | Üyelik yok / geçersiz giriş / yetkili panele geçiş | Çıkış; URL ile başka üyeliğe geçilememeli |
| Genel bakış | Tümü · FR-10–14/23/45/119/121 | Atanan projeler, açık görev, gecikme, eksik tarife, aşım; ayrıntıya git | dashboard, accessible_tasks, project_costs, weekly_capacity | Seçili organizasyon ve yerel hafta; özetten tam listeye | Kayıt yok / üyelik kapalı / güncel sayılar | Finans bölümü üye ve müşterinin HTML’ine girmemeli |
| Üye ve roller | A · FR-05–09 | Kullanıcı, rol, firma, etkinlik; ekle ve pasifleştir | StudioDirectory.enroll/change_membership | Rol, firma, etkinlik; sunucu sayfası | Üye yok / yinelenen kayıt / rol güncellendi | Pasifleştirme veya rol değişimi; açık oturumda yeniden kontrol |
| Proje ve yaşam döngüsü | A/P, özet F/M/S · FR-15–24 | Kod, tür, yönetici, tarih, platform, durum; oluştur, duraklat, tamamla, arşivle | ProjectWorkflow, project_summaries, financial_projects | Tür, yönetici, durum ve arşiv; sayfa | Proje yok / geçersiz geçiş / audit geçmişi | Arşiv onayı, completed açılış gerekçesi; arşivde salt okuma |
| Görev listesi ve formu | A/P/M · FR-25–29 | Sorumlu, öncelik, tahmin, tarih, engel, teslimat; görev ve durum değişimi | accessible_tasks, ProjectWorkflow.save_task | Proje, bana atanan, durum, gecikme; sayfa | Atama yok / engel gerekçesi gerekli / görev güncel | İptal onayı; üye yalnız kendi görev durumu |
| Tarife ve çalışma defteri | A/P/M/F işleme göre · FR-30–37 | Gün, dakika, görev, durum; taslak, gönder, iade, onay, gerekçeli düzeltme | set_rate, rates_for_member, save_time, submit_time, decide | Kişi, proje, tarih aralığı ve durum; sayfa | Kayıt yok / tarife eksik veya süre dolu / onay snapshot’ı | Mali düzeltme ve onay; üyeye kendi ücreti dahi gönderilmez |
| Gider ve bütçe | A/F/P kapsamlı · FR-38–41/119 | Tür, tarih, özgün/döviz/baz tutar, bütçe, gerçekleşen; gider gir ve onayla | save_expense, decide, project_costs | Dönem, proje, gider durumu; sayfa | Gider yok / negatif veya kur hatası / bütçe güncel | İptal gerekçesi; belirsiz bütçe “Belirtilmedi” |
| Haftalık kapasite | A/F/P/M · FR-42–46 | Kişi, hafta, kullanılabilir, planlanan, boş, aşım; kapasite ve atama | weekly_capacity, set_capacity, set_allocation | Pazartesi ve ekip; üye kendi satırı; sayfa | Plan yok / aşım gerekçesi eksik / atama kaydedildi | Aşım onayı; 12 plan + 90 görev dakikası ayrı |
| Sözleşme ve sürüm | A/F/P, C paylaşım · FR-47–50 | Kapsam, hariçler, döviz, sürüm no, net/vergi/brüt; taslak, gönder, karar | CommercialProject, commercial_summary | Proje, sürüm, durum; sayfa ve ayrıntı | Sürüm yok / donmuş sürüm / yeni sürüm görünür | Gönderim ve kabul onayı; müşteri taslak göremez |
| Teslimat ve müşteri portalı | A/P/M/C · FR-51–53/63 | Kabul ölçütü, son gönderim, kanıt, karar; paylaş, gönder, kabul/ret/revizyon | CommercialProject.submit/decide, commercial_summary | Firma, proje, durum, sürüm; sayfa | Teslimat yok / paylaşım geri alınmış / karar kaydedildi | Onaycı ve güncel kanıt; eski doğrudan bağlantı kapalı |
| Ek iş, teklif ve kalem | A/F/P/C · FR-54–56 | Talep, kapsam sınıfı, efor, fiyat, tarih etkisi; teklif oluştur, gönder, değerlendir | CommercialProject.new_request/new_quote/quote_item/send_quote/decide | Proje, durum, kendi taleplerim; sayfa | Talep yok / onaylanmış sürüm kilitli / yeni durum | Karar ve sıfır fiyat gerekçesi; firma ayrımı |
| Alacak ve tahsilat | A/F; P yetkili rapor · FR-57–62/119 | Fatura kaynağı, net/vergi/brüt, özgün döviz, tahsis ve açık; kaydet ve ters işlem | receivables, CustomerPayments, CommercialProject.allocate/reverse_allocation | Proje, müşteri, döviz, durum; sayfa | Veri yok / fazla tahsis / güncel bakiye | İptal ve ters tahsis gerekçesi; 240 − 140 = 100 EUR |
| Build ve yayın kontrolü | A/P/M · FR-64–74 | Build, platform, aday, zorunlu kontrol, eski kanıt, engel; aday seç, kontrolü bitir, hazırla | ReleaseProject, readiness | Proje, platform, sürüm, eksik kontrol; sayfa | Aday yok / kritik hata / ready durumu | Muafiyet ve yayınlama onayı; kritik hata aynı işlemde hazırlığa döndürür |
| Oturum, davet ve anket tasarımı | A/P · FR-75–79 | Build, pencere, sıra, tip, katılımcı; soru ekle, davet et, aç/kapat | PlaytestProject.new_session/question/invite/session_status | Proje, build, durum ve tarih; sayfa | Oturum yok / pencere yanlış / davet gönderildi | Açılınca soru kilidi; müşteri/testçi yönetim listesini göremez |
| Testçi katılımı ve rıza | T · FR-76/79–84, NFR-10 | Kendi daveti, cihaz, dakika, isteğe bağlı video, kendi cevapları; rıza, başla, çekil | my_playtest, start, participation, answer, anonymize_external_tester | Kendi davetleri ve durum; sayfa | Davet yok / pencere kapalı / yanıt kaydedildi | Geri çekilme ve maskeleme onayı; ortak kanıt insan incelemesine gider |
| Hata ve test analizi | A/P/M/T işleme göre · FR-85–91 | Build, cihaz, önem, ana hata, düzeltme/doğrulama; bildir, triage, karşılaştır | new_bug, change_bug, playtest_analysis, compare_ratings | Build, cihaz, önem, durum, soru; sayfa | Örneklem yok / karşılaştırma uygunsuz / kırılım görünür | Terminal durum onayı; testçiye diğer yanıtlar kapalı |
| Varlık kataloğu, sürüm ve lisans | A/P/M · FR-92–102 | Tür, etiket, motor, dosya sürümü, sahip, izin ve bağlı projeler; arşiv, lisans incele, projeye bağla | AssetLibrary, license_risks | Arama, etiket, motor, sahip, lisans, proje, sayfa 1–100 satır | Sonuç yok / izin yok / sürüm bağlantısı oluştu | Unknown veya restricted için gerekçe, kapsam dışı dosya bağlantısı yok |
| Firma, fırsat ve materyal | A/S; F/P sınırlı okuma · FR-103–113 | Firma, contact, fırsat, aşama, görüşme, dosya/build sürümü; kaydet ve dönüştür | PublisherCRM.create_party/create_contact/material/history/convert | Firma, proje, aşama; sayfa | Fırsat yok / uygunsuz aşama / dönüşen proje | Won dönüşümünde proje seçimi ve onay; gelir otomatik oluşmaz |
| Satış takip kuyruğu | A/S · FR-110/114/119/121 | Bugün, gecikmiş, atanmamış, sonraki aksiyon ve para birimine göre pipeline | PublisherCRM.followups, pipeline, notify_followups | Yerel gün, aşama ve sahip; sayfa | Takip yok / sahip pasif / yeni tarih görünür | Duraklatma/kayıp gerekçesi; terminal fırsat takip dışı |
| Bildirim kutusu ve hedef | Tümü, alıcı · FR-121/122 | Mesaj, tarih, okunma durumu ve güncel hedef. HTML okundu aksiyonu sonraki teslimde. | core.views.inbox, common.inbox.detail/mark_read | Mesaj arama, okunma filtresi, tarih sırası, 12 satırlık sayfa | Bildirim yok / erişim kaldırıldı / okundu | Okundu API’si POST + CSRF kullanır. Eski bağlantı üyelik ve nesneyi yeniden denetler. |
| Rapor merkezi ve export | A/F/P/S rapora göre · FR-119/120 | Rapor ailesi, kapsam, döviz, örneklem, dosya biçimi; CSV/PDF al | common.exports.report_rows/export_report | Proje/hafta/QA bölümü; ekran/çıktı kapsamını belirt | Veri yok / eksik parametre / dosya hazır | Hassas export öncesi kapsam göster; reddedilen rapor dosya döndürmez |
| Denetim geçmişi | A/F · FR-115–118 | Nesne, işlem, aktör, zaman, önce/sonra, gerekçe; yalnız oku | audit_history | Nesne, zaman ve işlem; kararlı sayfa | Olay yok / yetkisiz / zaman çizelgesi | Düzenleme yok; serbest kişisel içerik ve ham payload açılmamalı |

**Görsel kabul.** Açık varsayılan, koyu ve sistem tercihi ilk boyamadan önce uygulanmalı, yenilemede korunmalı. Doğal Türkçe, kompakt bileşenler, tutarlı çizgi ikonları, klavye odağı ve yüksek okunabilirlik hedeflenir. Mobilde tablo kendi alanında kaymalı, birincil işlem görünür kalmalıdır. Durum renk ve metinle birlikte, tutar para birimiyle, bilinmeyen değer ayrı gösterilir. Uygun olmayan rollere finans verisi HTML/JSON içinde gönderilmez.

**Bağımlılıklar.** Faz 4B’nin proje/görev, maliyet ve kapasite ekranları ortak sayfalama, form ve onayı kullanabilir. Portal detayları güncel paylaşım filtresini kullanmalıdır. Kalan bildirim hedefleri, okundu işleminin HTML akışı ve rapor merkezi ileriki ekran teslimlerindedir. Sosyal oturum, e-posta ve sağlayıcı iptali Faz 5, üretim yükü ve geri yükleme Faz 6 kapsamındadır.

## Faz 4B · Çalışan sayfalar

A yönetici, P proje yöneticisi, F finans, M üye, S satış. P kapsamı sorumlu olduğu projeler, M kapsamı etkin atamalarıdır. Aşağıdaki yollar 8002 köküne göredir. `p` proje, `u` üyelik, `g` görev, `t` süre, `e` gider, `r` tarife, `a` proje üyeliği UUID’sidir. Gösterim ve form GET’i, işlem POST’u olarak ayrılır. Her satırın son sütununda test yöntemi ve gerçek tarayıcı senaryosunun harfi vardır. Testler [WorkflowScreenTests](../core/test_work_screens.py) içinde `test_` önekiyle tanımlıdır. Yol tanımları [work_urls.py](../core/work_urls.py) içindedir.

| URL | Rol ve işlem | Servis veya sorgu | Kaynak | PostgreSQL testi · Chrome |
| --- | --- | --- | --- | --- |
| `/studyo/`, `/studyo/duzenle/` | A, etkin üye sayısı, döviz kilidi, saat dilimi ve ad | OrganizationSettings.save, üyelik sayımı | FR-01/02, DR-01 | directory_and_settings · A |
| `/studyo/yeni/` | Kurulum yetkili platform hesabı ve etkin A üyeliği, stüdyo ile ilk yönetici üyeliğini birlikte oluşturur | OrganizationSettings.save | FR-01/14 | provisioning_and_current_project_permissions · ek kurulum |
| `/uyeler/`, `/uyeler/yeni/`, `/uyeler/u/` | A, rol ve etkinlik filtresi, hesap bağlama, üyelik ve müşteri firması, rol değişimi ve pasifleştirme | StudioDirectory.enroll / change_membership | FR-03–09/14, DR-02–04 | directory_and_settings · A/E |
| `/projeler/`, `/projeler/p/` | A/F/P/M/S, yetkili arama, tür, durum, sorumlu, müşteri, platform, tarihler ve proje özeti | project_summaries, accessible_tasks, financial_projects, AQ-01 | FR-10/15–23, DR-06–08 | project_team_task_lifecycle, paging_and_csrf · A/B/C/E |
| `/projeler/yeni/`, `/projeler/p/duzenle/` | A oluşturur ve düzenler. P kendi projesinin adını ve takvimini düzenler | ProjectWorkflow.create_project, ProjectSetup.edit / edit_schedule | FR-15–17/22 | project_team_task_lifecycle · A/C |
| `/projeler/p/durum/` | A/P, geçerli geçişler, gerekçeli yeniden açma ve onaylı arşivleme | ProjectWorkflow.transition ve PostgreSQL yaşam döngüsü | FR-18/24 | project_team_task_lifecycle · E |
| `/projeler/p/platformlar/` | A/P, platform kümesini güncelleme | ProjectSetup.platforms | FR-19, DR-07 | project_team_task_lifecycle · A |
| `/projeler/p/ekip/`, `…/ekip/yeni/`, `…/ekip/a/` | A/P liste. A ekleme, proje rolü ve finans erişimi değişimi | ProjectSetup.assign, financial_projects | FR-20/21, DR-08 | project_team_task_lifecycle, provisioning_and_current_project_permissions · A/C |
| `/gorevler/`, `/gorevler/g/` | A/P/M, yetkili liste, sorumlu, durum, öncelik, hedef ve gecikme filtreleri, detay | accessible_tasks | FR-10/25–29, DR-09 | task_scope_and_revocation · A/B |
| `/gorevler/yeni/`, `/projeler/p/gorev/yeni/`, `/gorevler/g/duzenle/` | A/P görev ve ilişkileri, M kendi görevinde durum ve engel | ProjectWorkflow.save_task | FR-25–29 | project_team_task_lifecycle, task_scope_and_revocation · A/B/C |
| `/sureler/`, `/sureler/t/` | A/F/P yetki kapsamı, M kendi kayıtları. Toplam filtrelenen tüm kayıtların dakikası. A/F için en son 25 gerekçeli düzeltme | time_rows, audit_history | FR-10/30–37/117 | time_decision_replay_and_visibility · B/C |
| `/sureler/yeni/`, `/projeler/p/sure/yeni/`, `/sureler/t/duzenle/`, `/sureler/t/submit/` | A/P/M kendi çalışma kaydını açar, taslak veya iadeyi düzenler ve gönderir | save_time, submit_time | FR-30/31/33 | time_decision_replay_and_visibility · B/C |
| `/sureler/onay/`, `/sureler/t/approve/`, `…/return/`, `…/correct/` | A/P karar, gerekçe ve düzeltme. F onay merkezini okuyabilir | decide, costing_approve_time, audit_history | FR-31/32/35/36/115/118/125 | time_decision_replay_and_visibility · B/C/E |
| `/tarifeler/`, `/tarifeler/yeni/`, `/tarifeler/r/` | A/F geçerlilik, geçmiş ve düzenleme | set_rate, cost_rates exclusion | FR-34–37, DR-10 | rate_expense_and_exports · D/E |
| `/projeler/p/tarife/u/` | A/F ve projesinde finans izni olan P, proje personelinin tarifesi | financial_projects, rates_for_member | FR-10/20/34/37 | provisioning_and_current_project_permissions · D/E |
| `/giderler/`, `/giderler/e/`, `/giderler/yeni/`, `/projeler/p/gider/yeni/`, `/giderler/e/duzenle/` | A/F ve proje finans izni olan P, dış gideri inceleme ve taslak yazma | finance_scope, save_expense | FR-38–41, DR-12 | rate_expense_and_exports · D |
| `/giderler/e/approve/`, `…/void/` | A/F onay ve gerekçeli iptal | decide ve PostgreSQL mali kayıt koruması | FR-38/115/118/125 | rate_expense_and_exports · D |
| `/kapasite/`, `/kapasite/duzenle/` | A/F/P/M haftalık görünüm, M kendi satırı, A kapasite tanımı ve güncelleme | capacity_page (AQ-02), set_capacity | FR-42/43/45/46, DR-13 | weekly_planning_and_overage · C |
| `/atamalar/`, `/atamalar/yeni/`, `/projeler/p/atama/` | A/F/P/M yetkili liste. A/P ekleme, güncelleme ve aşım gerekçesi | set_allocation | FR-44–46, DR-14 | weekly_planning_and_overage · C |
| `/maliyet/`, `/projeler/p/maliyet/` | A/F ve finans izni olan P, bütçe ve maliyet | financial_projects, project_costs (AQ-01) | FR-22/35–41/119 | rate_expense_and_exports · D/E |
| `/rapor/<org>/costs.csv` veya `.pdf`, `…/capacity.csv` veya `.pdf` | A/F/P, proje ya da seçili hafta filtresi. Her istekte rapor servisi yetkiyi denetler | export_report, project_costs / weekly_capacity | FR-13/119/120 | rate_expense_and_exports, önceki export testleri · D/E (Chrome’da proje CSV/PDF) |

[Chrome kanıtı, örnek rapor değerleri ve görseller](frontend-4b-report.md)
