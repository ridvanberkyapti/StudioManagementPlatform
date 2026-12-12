# Gereksinim izlenebilirliği

## Güncel ana matris · Faz 4C

FR-47/48/51/52/53/54/55/57/60/61/63 için kullanıcı işlemleri gerçek PostgreSQL ve Chrome’da sınandı. FR-59 kaynak sürümü tavanını korur, revizyonlar arası toplama ürün kararı bekler. DR-16 alan sözlüğü uyuşmazlığı sürmektedir. FR-119/120 ticari raporda kanıt kazandı, diğer modül ekranları açık. Matris 125 FR, 46 DR ve 17 NFR içerir. [Ana matris](requirements-matrix.md) · [Ekran, servis ve testler](frontend-4c-report.md)

## Güncel ana matris · Faz 4B

FR-05/15/18/25/30/31/38/42/44/45 için kullanıcı işlemi, PostgreSQL sonucu ve tarayıcı kanıtı tamamlandı. Tam doğrulama 106/188’den 116/188’e yükseldi. Backend 158/188. İlk platform hesabının açılması, global profil düzenleme yetkisi, bütün modüller için audit ve rapor ekranları, FR-23/35 kaynak farkları ve NFR-10 politika onayı açık. [Satır bazında eşleme](requirements-matrix.md) · [Her ekranın servis ve testleri](frontend-readiness.md) · [Açıklar](requirements-gap-analysis.md)

## Faz 4A kaydı

10 Aralık 2026. FR-10/11/23/119/121/122 ve NFR-09/11–15 satırlarına panel, üyelik geçişi, rapor, dosya görünürlüğü veya ortak bileşen kanıtı eklendi. FR-121 ile NFR-12–15 için frontend durumu PARTIAL. NFR-11 ortak kabukta altı genişlikte doğrulandı, diğer iş ekranları açık. Kaynak uyuşmazlıkları ve ürün kararları [karar kaydında](v3-decision-register.md) izlenir. 188 satırda backend VERIFIED 158, genel VERIFIED 106. [Testler ve ekran kanıtı](frontend-4a-report.md)

8 Aralık 2026 itibarıyla geçerli envanter V2.0’daki 125 FR, 46 DR ve 17 NFR için 188 tekil kayıt içerir. Her satırın kaynak metni, model/tablo, servis, PostgreSQL veya uygulama denetimi, test, üç katman durumu, açık ve hedef fazı birlikte verilmiştir. Aşağıdaki Faz 2 bölümleri o tarihteki kabul ve kaynak karşılaştırmalarıdır.

[Ana matris (Markdown)](requirements-matrix.md) · [Ana matris (CSV)](requirements-matrix.csv) · [Sayım yöntemi ve açıklar](requirements-gap-analysis.md) · [V3 kararları](v3-decision-register.md)

## Faz 2B eşleştirmesi ve V3.0 karar kaydı

Kaynaklar V2.0 s.13–14, 24, 30 ve Şekil 5.3'tür. Aşağıdaki uygulama kararları V3.0 metnine aktarılacak önerilerdir. FR numaraları V2.0'daki anlamlarıyla kullanılmıştır.

| Kaynak | Kalıcı karşılık | Kabul kanıtı |
| --- | --- | --- |
| FR-30–31, DR-11 | TimeEntry ve proje/görev bileşik FK'si. Taslak açma, gönderme, iade, yeniden gönderme ve onay. | `test_return_resubmit_and_transition_guards`, `test_task_project_and_tenant_fk` |
| FR-32, DR-11 | Yetkili ve gerekçeli dakika düzeltmesi. Orijinal saatlik snapshot ile yeniden hesaplanmış toplam, audit'te önce/sonra. | `test_audited_correction_preserves_snapshot_and_rejects_plain_writes` |
| FR-33 | Üye satırı kilidi, tüm durumlar için üye/gün toplamı en çok 1440. | `test_exact_daily_boundary_and_unchanged_original_on_failed_edit`, üç `test_daily_*` yarışı |
| FR-34, DR-10 | CostRate, tarih kontrolü ve üye/daterange exclusion kısıtı. | `test_rate_bounds_overlap_open_end`, `test_simultaneous_open_ended_rates` |
| FR-35–36 | Prosedür çalışma tarihindeki tarifeyi sabitler. Eksik tarife onayı geri alır, AQ-01 eksikliği sayar. | `test_failed_approval_rolls_back_key_and_audit`, AQ-01 testi |
| FR-37 | Üye zaman projeksiyonunda finans sütunu yok. Tarife ve mali rapor sorguları rol/proje kapsamlı. | `test_authorization_in_service_and_sql_procedure` |
| FR-38–39, DR-12 | Expense yaşam döngüsü, dış gider türü listesi, iptal gerekçesi ve mali değer koruması. | `test_expense_values_lifecycle_and_currency_latch`, `test_draft_expense_edit_and_role_checks` |
| FR-40–41, FR-02 | NUMERIC, PostgreSQL tarafından hesaplanan baz tutar, organizasyonun kalıcı döviz kilidi. | Gider yaşam döngüsü ve `test_currency_stays_locked_after_last_financial_row_deleted` |
| FR-42–44, DR-13/14 | CapacityWeek ve Allocation, pazartesi CHECK'i, negatif olmayan saatler ve iki tekil anahtar. | `test_capacity_bounds_and_excess`, `test_weekly_unique_keys_missing_and_zero_capacity` |
| FR-45–46 | Kilit altında toplam plan, yetkili gerekçe ve AQ-02 aşım sütunu. Görev dakikaları ayrı gösterilir. | `test_parallel_allocations_across_projects`, `test_demo_sql_reports_no_fanout_unknowns_and_idempotency` |
| FR-115–118, 121–122, 125 | Başarılı mali karar, audit ve idempotency aynı transaction'da. Onay/iade bildirimleri commit sonrası. | `test_outer_rollback_discards_audit_idempotency_notification_and_approval`, iade ve tekrar testleri |
 
**V3.0 alan sözlüğü önerileri**

- DR-11'in `cost_snapshot` alanı saatlik baz tutardır. Fiziksel karşılığı Şekil 5.3'teki `rate_snapshot_base`, Python karşılığı aynı değeri okuyan `cost_snapshot` özelliğidir. `cost_base` onaylanan dakikaların toplamıdır. ER'deki `return_reason` iade sırasında zorunludur, eski gerekçe audit'te kalır.
- DR-12'ye Şekil 5.3'teki `incurred_on` ve `void_reason` ile FR-39'daki `expense_type` eklenir. Gider türlerinin kesin taksonomisi kaynakta verilmemiştir. Uygulamanın başlangıç listesi dış hizmet, lisans, ekipman, seyahat ve diğer dış giderdir. İşçilik türü kabul edilmez.
- `override_by_id` aşımı gerekçelendiren yöneticiyi, `organizations.currency_locked_at` ilk mali kullanımı gösterir. Bunlar izlenebilirlik için eklenen teknik alanlardır. Tarih/proje değişikliği gerektiren onaylı kayıt düzeltmelerinin politikası V3.0'da karara bağlanmalıdır.

Bu aşamadaki model kararlarında ekibin en yeni yazılı analizi V2.0 esas alındı. Yönerge ders teslimlerini tanımlar. Sunum ve ER görselleri tasarımın ek kanıtlarıdır. Açık noktalar ilgili modül geliştirilmeden önce proje ekibiyle karara bağlanmalıdır.

| Kaynak | İncelenen bölüm |
| --- | --- |
| [Proje yönergesi](reference/VTYS_ProjeIsleyis_v1.0_2026.09.21%20%281%29.docx) | Adım 1–4, final sunumu §4.1 ve rapor §4.2 |
| [Analiz V1.1](reference/grp_B_7ReqAnalyV1.1.pdf) | §2–3, FR-01–120, NFR-01–16, DR-01–45 |
| [Analiz V2.0](reference/grp_B_7ReqAnalyV2.0.pdf) | §2–3, FR-01–125, NFR-01–17, DR-01–46, tablolar 3.1–3.3 |
| [İlk sunum](reference/grp_B_7sun1%20%281%29.pdf) | Slayt 1–13, özellikle kapsam, kısıtlar, ER ve özdeğerlendirme |
| [ER çizimleri](reference/ER_Diagrams/) | Şekil 5.1 genel bakış, 5.2–5.9 alan çizimleri, ayrıca 5.4a ve 5.4b |

## Sürüm değişiklikleri ve uyuşmazlıklar

| Konu | Kaynaklardaki fark | Bu aşamadaki karar veya açık soru |
| --- | --- | --- |
| İşlev sayısı | V1.1 FR-120'de biter. V2.0 §2.1.13 bildirim, dosya ve işlem tekrarı için FR-121–125'i ekler. Sunum slayt 4 ve 13 toplam 129 FR bildirir, slayt 4 ayrıca 14 alt başlık gösterir. V2.0'da 13 alt başlık var. | FR-126–129'un metni ve 14. başlığın içeriği açık. Ek bir CSV içe aktarma akışı çıkarılamaz. |
| Veri modeli sayısı | V1.1 DR-17 kanıtı teslimatta saklar. V2.0 DR-17 güncel gönderim numarasını, yeni DR-18 ayrı ve değişmez gönderim kayıtlarını tanımlar. Şekil 5.4/5.4a ve slayt 10 yeni tabloyu içerir. | 45 → 46 mantıksal tablo. V1.1 DR-18–45, V2.0 DR-19–46 ile tablo adına göre eşleştirilir. |
| Ortak alanlar | V1.1 §3 tüm tablolar için organizasyon FK'si yazar. V2.0 s.22 `organizations` ve `users` için açık istisna tanır. Şekil 5.2'de üyelik FK'si görülür, proje kutusunda ortak FK ve zaman alanları gösterilmez. | Genel kullanıcı ve organizasyon, diğer iş tablolarında zorunlu FK. Alan listeleri V2.0 ortak kurallarıyla birlikte okunur. |
| Kullanıcı | V1.1 DR-02'de `full_name` yok. V2.0 DR-02 ve Şekil 5.2'de var. Her iki analiz de e-postanın harf büyüklüğünden bağımsız tekilliğini ister. | Ad soyad ve PostgreSQL'de harf duyarsız tekillik ilk migration'da. |
| Kalite gereksinimleri | V2.0 NFR-10, dış testçi rızası ve kişisel veriyi ekler. V1.1 NFR-10–16 artık V2.0 NFR-11–17'ye karşılık gelir. V2.0 DR-30 `consent_at?` gösterir, sunum slayt 6 dış testçi rızasını zorunlu sayar. | Rızanın hangi geçişte ve nasıl doğrulanacağı QA aşamasında belirlenmeli. |
| Durum geçişleri | V1.1 FR-54 ek işte onay ve reddi art arda sıralar. V2.0 ana akış ile ret/iptal yollarını ayırır. FR-18, 38, 47, 57, 69, 76, 86 ve 108'de de akışlar netleştirilir. V1.1 FR-116 arşivlemeden söz ederken V2.0 FR-116 güncellemeyi de yasaklar. | İş modülleri V2.0 geçişleriyle tasarlanacak. Denetim izi yalnız eklemeye açık olacak. |
| Tarife ve maliyet | V2.0 DR-11 saatlik `cost_snapshot` yazar. Şekil 5.3 ve slayt 9, `rate_snapshot_base` ile toplam `cost_base` alanlarını gösterir. DR-10 tarih çakışması için kilitli servis veya exclusion kısıtına izin verir, slayt 9 exclusion seçer. | Faz 2B'de fiziksel saatlik snapshot ve toplam ayrı tutuldu. `cost_snapshot` Python okuma adı olarak korundu. PostgreSQL exclusion kısıtı uygulandı. |
| Gider türü | V2.0 FR-39 ve Şekil 5.3 `expense_type` ister. DR-12 sütun listesinde bu alan yoktur. | Faz 2B'de zorunlu sütun ve izinli dış gider türleri CHECK'i eklendi. V3.0 alan sözlüğüne kaydedildi. |
| Müşteri ve sözleşme tutarı | Şekil 5.4/5.4a sözleşmede `client_party_id`, sürümde `net_original`, `tax_original` ve `net_base` gösterir. V2.0 DR-15'in alan listesinde müşteri FK'si yoktur. DR-16 `total_original` ve `total_base` belirtir. | Faz 2C müşteriyi projeden alır ve sözleşmede bileşik FK ile doğrular. Net, vergi ve brüt ayrı tutulur. V3.0 ürün kabulü teknik raporda izlenir. |
| Sayfalama ve dışa aktarım | Sunum slayt 4/6 üst sınırı 100 verir, V2.0 NFR-03 yalnızca sayfalamayı belirtir. Slayt 4 CSV'yi öne çıkarır, V2.0 FR-120 hem CSV hem PDF ister. | 100 sunumdaki tasarım sınırıdır. Yazılı dışa aktarım kapsamı CSV ve PDF'dir. |
| Ders entegrasyonları | Yönerge Adım 3–4 sosyal giriş/bağlantı, e-posta/GSM ve veri alışverişi örneklerinin raporlanmasını ister. V2.0 FR-120 CSV/PDF dışa aktarımı, FR-121 uygulama içi bildirim tanımlar. | Gerçek sağlayıcı, sosyal giriş ve içe aktarma biçimi için onaylı ürün gereksinimi bulunamadı. Ders teslimindeki karşılığı ekiple netleştirilecek. |
| Teslim sürümü | Yönerge Adım 3, V3.x ve final ER ister. Eldeki analiz V2.0'dır. Sunum slayt 8–12 çizimleri taslak v1 olarak sunar. Slayt 13'teki 46/46 ve çift yönlü tamlık, ekibin tasarım özdeğerlendirmesidir. | V3.x, onaylı final ER, değerlendirme çalışma kitabı, bireysel saat ve yüzdeler bu kaynaklarda yoktur. |

## V2.0 gereksiniminden uygulamaya

DR aralıklarında her tablo, aşağıdaki satırda yazılan sırayla bir numaraya karşılık gelir. Şekil 5.4a/b aynı modülün ayrıntılarıdır. Diğer modüllerde tekrar çizilen referans kutuları toplama yeniden eklenmez.

| Uygulama | V2.0 ve ER | Mantıksal tablolar | Güncel karşılık |
| --- | --- | --- | --- |
| core | DR-01–09, Şekil 5.2 | organizations, users, memberships, parties, contacts, projects, project_platforms, project_members, tasks | Dokuz tablo mevcut. Costing için döviz kilidi etkin. İki görev bağlantısı Faz 2C ile proje kapsamında doğrulanıyor. |
| costing | DR-10–14, Şekil 5.3 | cost_rates, time_entries, expenses, capacity_weeks, allocations | Beş model, PostgreSQL kuralları, karar servisleri ve iki rapor uygulandı. |
| contracts | DR-15–25, Şekil 5.4, 5.4a/b | contracts, contract_versions, deliverables, deliverable_submissions, change_requests, change_quotes, quote_items, decisions, billing_items, payments, payment_allocations | 11 tablo ve ticari servisler. DR-18 build bağlantısı Faz 2D ile etkin. |
| releases | DR-26–28, Şekil 5.5 | builds, releases, release_checks | Üç tablo, hazırlık denetimi ve AQ-03 |
| qa | DR-29–33, Şekil 5.6 | test_sessions, test_participants, questions, responses, bugs | Beş tablo, rıza ve AQ-04 |
| assets | DR-34–39, Şekil 5.7 | assets, asset_versions, asset_licenses, project_assets, tags, asset_tags | Altı tablo ve AQ-05, backend doğrulandı |
| crm | DR-40–42, Şekil 5.8 | opportunities, activities, opportunity_materials | Üç tablo ve AQ-06, backend doğrulandı |
| common | DR-43–46, Şekil 5.9 | files, audit_events, notifications, idempotency_records | Dört tablo, denetim trigger'ı ve atomik işlem tekrarı servisi mevcut. |

## Faz 2A gereksinim, kısıt ve test eşleştirmesi

Test adları [Faz 1 testleri](../core/tests.py), [Core/Common bütünlük testleri](../core/test_phase2a.py) ve [eşzamanlı istek testi](../common/tests.py) içinde aranabilir. Yeni 11 tablonun UUID, zaman, zorunlu organizasyon ve nullable alanları `test_postgres_common_columns_and_nullability` ile PostgreSQL kataloğundan okunur. `test_each_scoped_fk` 13 bileşik organizasyon FK'sini **kısıt adıyla** ayrı ayrı sınar.

| V2.0 | Model | Fiziksel kısıt veya servis | Doğrulayan test |
| --- | --- | --- | --- |
| DR-01, FR-01 | Organization | Global UUID, ad, temel para birimi, saat dilimi, zaman damgaları | test_organization_timestamps_survive_a_round_trip |
| DR-02, FR-03/04, NFR-05 | User | UUID, password_hash, UNIQUE(lower(email)) | test_uuid_user_can_authenticate_with_different_email_case, test_postgres_rejects_duplicate_email_even_on_bulk_insert |
| DR-03, FR-05–08/14 | Membership | UNIQUE(org,user), yedi rol CHECK'i, client için zorunlu firma | test_unique_keys, test_controlled_values_and_conditions, test_each_scoped_fk |
| DR-04 | Party | Firma türü CHECK, aktiflik, organizasyon FK'si | test_controlled_values_and_conditions, test_protected_references |
| DR-05 | Contact | Zorunlu firma, opsiyonel global kullanıcı/e-posta/telefon, firma için bileşik FK | test_each_scoped_fk, test_controlled_values_and_conditions |
| DR-06, FR-15–18/22 | Project | UNIQUE(org,code), yönetici/firma için bileşik FK, tür/durum CHECK, client_codev için müşteri, iki nullable ve negatif olamayan NUMERIC(18,2) | test_unique_keys, test_controlled_values_and_conditions, test_postgres_common_columns_and_nullability |
| DR-07, FR-19 | ProjectPlatform | UNIQUE(project,platform), platform CHECK | test_unique_keys, test_controlled_values_and_conditions |
| DR-08, FR-20/21 | ProjectMember | UNIQUE(project,member), proje rolü CHECK, iki organizasyon FK'si ve iki yönde client rol uyumu | test_unique_keys, test_client_assignment_consistent_in_both_directions, test_scoped_access_matrix |
| DR-09, FR-25–28 | Task | Zorunlu proje, opsiyonel sorumlu, durum/öncelik CHECK, blocked için boş veya yalnız boşluk olamayan gerekçe, negatif olamayan dakika | test_each_scoped_fk, test_controlled_values_and_conditions, test_postgres_common_columns_and_nullability |
| DR-43, FR-123/124 | File | Sahip üyelik FK'si, internal/client CHECK, URL kontrolü, opsiyonel arşiv zamanı | test_each_scoped_fk, test_controlled_values_and_conditions |
| DR-44, FR-115–118 | AuditEvent | Nullable aktör FK'si, JSONB önce/sonra, UUID olay hedefi, append-only trigger, organizasyon/varlık/zaman indeksi | test_audit_is_append_only_even_in_sql, test_scoped_access_matrix |
| DR-45, FR-121/122 | Notification | UNIQUE(recipient_member,event_key), alıcı bileşik FK'si, nullable okunma zamanı | test_unique_keys, test_each_scoped_fk |
| DR-46, FR-125 | IdempotencyRecord | UNIQUE(actor_member,action,request_id), JSONB yanıt, aynı transaction içinde SHA-256 ve sonuç kontrolü | test_unique_keys, test_idempotency_replay_conflict_and_rollback, test_concurrent_requests_commit_one_operation |
| NFR-06/07, FR-09–14/20 | Erişim servisleri | Aktif kullanıcı/üyelik, proje ataması, firma, finans ve müşteri onay kapsamları | test_scoped_access_matrix, test_client_and_inactive_memberships |

### Kaynak ayrımları ve ertelenen bağımlılıklar

- V2.0 §3'teki ortak alanlar Şekil 5.2 ve 5.9'da her kutuda tekrarlanmıyor. Örneğin Şekil 5.9 dosyada sahip üyeliği gösterirken zorunlu organizasyon ve iki zaman damgasını göstermiyor. Fiziksel tablolar V2.0 ortak alanlarını taşır. Audit olayının `happened_at` alanı ayrıca korunur.
- V2.0 FR-23 sahipsiz aktif proje uyarısı isterken FR-15, DR-06 ve Tablo 3.2 sorumlu yöneticiyi zorunlu tutar. Şemada `manager_member_id NOT NULL` uygulandı. Uyarının hangi veri durumunu ifade ettiği açık. FR-18 geçiş akışı, arşiv sonrası yazma ve gerekçeyle yeniden açma, iş akışlarıyla ele alınacak.
- Şekil 5.2 ve DR-09 için tasks.deliverable_id ve tasks.change_request_id Faz 2C ile eklendi. İki bileşik FK organizasyon ve proje eşleşmesini zorunlu kılar.
- FR-02/DR-01 temel döviz kilidi Faz 2B'de tarife, zaman ve gider kayıtlarına bağlandı. DR-43/FR-124 dosyaya referans verecek modüllerde PROTECT/FK eklenecek. Audit aktörünün opsiyonelliği sistem olaylarına, `entity_type/entity_id` ise yalnız olay geçmişine aittir.
- FR-118/121 için iş olayı üreticileri sonraki modüllerde ana transaction'da audit yazacak, commit sonrasında bildirim üretecek. Müşteri görünürlüğü ve testçi davetleri ilgili teslimat/QA akışında tamamlanacak. DR-43'te `kind` için kontrollü liste ve FR-125'te istek kimliğinin UUID olması belirtilmediğinden bu alanlar metindir. FR-126–129 için doğrulanmış madde metni yoktur.

## Faz 2C · Sözleşme, teslimat ve tahsilat

Test sütununda yöntem adlarının `test_` öneki çıkarılmıştır. Sözleşme ve tahsilat için PostgreSQL kısıtları, demo sayıları ve V3.0 kararları teknik raporda yer alır. [İş testleri](../contracts/tests.py) · [Eşzamanlılık testleri](../contracts/test_concurrency.py) · [Teknik rapor](contracts-technical-report.md)

| Madde | Model veya servis | Veri tabanı veya erişim kuralı | Test | Durum |
| --- | --- | --- | --- | --- |
| FR-47 | Contract | Başlangıç, geçiş, gerekçeli iptal ve terminal koruması | `invalid_states_and_immutable_closed_contract` | Tamamlandı ve test edildi |
| FR-48 | ContractVersion | Sıralı sürüm, tek sent, atomik supersede | `parallel_version_numbers_and_send`, `demo_replay_and_arithmetic` | Tamamlandı ve test edildi |
| FR-49 | ContractVersion / AuditEvent | Gönderim zamanı, kapsam ve kur kilidi, idempotent audit | `parallel_version_numbers_and_send`, `frozen_history_and_rate`, `audit_idempotency_and_commit` | Tamamlandı ve test edildi |
| FR-50 | ContractVersion | Kabul edilmiş sürümde içerik koruması | `frozen_history_and_rate` | Tamamlandı ve test edildi |
| FR-51 | Deliverable | Aynı sözleşme/proje, kabul kriteri ve hedef tarih | `task_project_and_contract_scope`, `pending_delivery_cannot_bill_or_decide` | Tamamlandı ve test edildi |
| FR-52 | DeliverableSubmission | Artan gönderim numarası, dosya kanıtı ve değişmez geçmiş | `revision_and_decision_target`, `frozen_history_and_rate` | Tamamlandı ve test edildi |
| FR-53 | Decision | Son paylaşılan gönderim, üç karar seçeneği, tek onaycı kararı | `revision_and_decision_target`, `pending_version_target_and_customer_identity` | Tamamlandı ve test edildi |
| FR-54 | ChangeRequest | Talep geçişleri, gerekçeli iptal, teklif kararıyla atomik sonuç | `free_quote_and_rejected_request`, `shared_approver_and_internal_request` | Tamamlandı ve test edildi |
| FR-55 | ChangeQuote / QuoteItem | Teklif sürümü, kur ve etki, kalem toplamı, gönderim kilidi | `parallel_quote_creation_and_send`, `free_quote_and_rejected_request` | Tamamlandı ve test edildi |
| FR-56 | ChangeQuote | Onaylanmış talebe yeni teklif yasağı | `free_quote_and_rejected_request` | Tamamlandı ve test edildi |
| FR-57 | BillingItem | Teslimat kabulü, kayıtlı alacağı iptalden önce ters tahsis | `pending_delivery_cannot_bill_or_decide`, `allocations_both_limits_and_void_reversal` | Tamamlandı ve test edildi |
| FR-58 | BillingItem | Net/vergi ≥ 0, brüt toplam CHECK, baz dönüşümü | `demo_replay_and_arithmetic`, `foreign_currency_and_budget` | Tamamlandı ve test edildi |
| FR-59 | BillingItem | Onaylı ticari kaynağa karşı toplam net sınırı | `foreign_currency_and_budget` | Tamamlandı ve test edildi |
| FR-60 | Payment | Pozitif ödeme, kur snapshot'ı, tahsisliyken void yasağı | `demo_replay_and_arithmetic`, `allocations_both_limits_and_void_reversal` | Tamamlandı ve test edildi |
| FR-61 | PaymentAllocation | Aktif tahsislerin ödeme ve alacak tavanları, çoktan çoğa dağıtım | `parallel_payment_distribution`, `partial_payments_many_to_many` | Tamamlandı ve test edildi |
| FR-62 | PaymentAllocation / AuditEvent | Gerekçeli ters işlem, tarihsel kaydı saklama ve iptal | `allocations_both_limits_and_void_reversal`, `audit_idempotency_and_commit` | Tamamlandı ve test edildi |
| FR-63 | CommercialProject / commercial_summary | Firma, üyelik, paylaşım, kendi talebi ve onaycı kapsamı. Portal ekranı arayüz fazında | `roles_and_other_organization`, `shared_approver_and_internal_request`, `sharing_can_be_revoked_after_acceptance` | Kısmen tamamlandı |
| DR-15 | Contract | Proje + müşteri kapsamı, sözleşme durumları | `invalid_states_and_immutable_closed_contract`, `roles_and_other_organization` | Tamamlandı ve test edildi |
| DR-16 | ContractVersion | Sözleşme + sürüm tekilliği, gönderilmiş tutarın korunması | `wrong_current_quote_and_duplicate_versions`, `frozen_history_and_rate` | Tamamlandı ve test edildi |
| DR-17 | Deliverable | Proje/sözleşme eşleşmesi, görünürlük, son gönderim | `task_project_and_contract_scope`, `revision_and_decision_target` | Tamamlandı ve test edildi |
| DR-18 | DeliverableSubmission | Faz 2C sonunda dosya kanıtı ve sıra uygulandı. Güncel build kanıtı ve nihai durum aşağıdaki Faz 2D tablosunda | `revision_and_decision_target`, `frozen_history_and_rate` | Kısmen tamamlandı |
| DR-19 | ChangeRequest | Proje + sözleşme + teslimat, aynı talebe ait güncel teklif | `wrong_current_quote_and_duplicate_versions` | Tamamlandı ve test edildi |
| DR-20 | ChangeQuote | Talep + sürüm tekilliği, kur, efor ve fiyat gerekçesi | `parallel_quote_creation_and_send`, `free_quote_and_rejected_request` | Tamamlandı ve test edildi |
| DR-21 | QuoteItem | Pozitif miktar, negatif olmayan birim fiyat, kalemden türetilen toplam | `demo_replay_and_arithmetic`, `frozen_history_and_rate` | Tamamlandı ve test edildi |
| DR-22 | Decision | Tek hedef, kısmi tekillik, aktör yetkisi, mevcut gönderime FK, değişmezlik | `revision_and_decision_target`, `pending_version_target_and_customer_identity` | Tamamlandı ve test edildi |
| DR-23 | BillingItem | Tek ticari kaynak, net/vergi/brüt, durum ve teslimat kontrolü | `foreign_currency_and_budget`, `pending_delivery_cannot_bill_or_decide` | Tamamlandı ve test edildi |
| DR-24 | Payment | Müşteri avansı, özgün döviz, pozitif tutar, baz karşılık, void koruması | `customer_advance_before_project_and_wrong_payer`, `foreign_currency_and_budget`, `allocations_both_limits_and_void_reversal` | Tamamlandı ve test edildi |
| DR-25 | PaymentAllocation | Aynı müşteri ve döviz, recorded alacak, çift tavan, ters işlem | `parallel_payment_distribution`, `partial_payments_many_to_many`, `allocations_both_limits_and_void_reversal` | Tamamlandı ve test edildi |

DR-09'un ertelenen iki FK'si tamamlandı ve `test_task_project_and_contract_scope` ile doğrulandı. FR-18 için ticari yazma yollarında arşiv kontrolü uygulandı. Modüller arası genel proje durum makinesi Core yaşam döngüsü çalışmasını bekler. DR-18'in Faz 2C'de ertelenen build bölümü Faz 2D'de tamamlandı. Sürüm bazlı net sınırın sözleşmenin tüm revizyonlarına yayılması ve teklif toplamının vergisel anlamının ürün kabulü V3.0 için tasarım kararı bekliyor.

## Faz 2D · Build, yayın ve QA

Aşağıdaki yöntemler son PostgreSQL tam paketinde çalıştırıldı. FR ve DR satırları aynı iş akışını farklı yönlerden izler. [QA ve entegrasyon testleri](../qa/tests.py) · [Eşzamanlılık testleri](../releases/test_concurrency.py)

| Gereksinim | Model veya denetim | Otomatik test | Durum |
| --- | --- | --- | --- |
| FR-64 | Build, dosya ve proje platformu | `test_build_platform_and_scope` | Tamamlandı ve test edildi |
| FR-65 | Emekli build ve geçmiş bağlantıları | `test_retire_archive_and_history` | Tamamlandı ve test edildi |
| FR-66 | Proje ve platformla eşleşen yayın adayı | `test_build_platform_and_scope` | Tamamlandı ve test edildi |
| FR-67 | Kategorili kontrol listesi | `test_demo_reports_and_replay` | Tamamlandı ve test edildi |
| FR-68 | Zorunlu ve opsiyonel kontroller; sorumlu, tarih ve kanıt | `test_gate_reasons_and_stale_history` | Tamamlandı ve test edildi |
| FR-69 | Yetkili ve gerekçeli muafiyet | `test_waiver_and_released_correction` | Tamamlandı ve test edildi |
| FR-70 | Aday, kontrol ve açık hata koşulları | `test_ready_races_critical_insert` | Tamamlandı ve test edildi |
| FR-71 | Engelleyen koşulların listesi | `test_gate_reasons_and_stale_history` | Tamamlandı ve test edildi |
| FR-72 | Aday değişince eski kanıt ve yeniden açma | `test_gate_reasons_and_stale_history` | Tamamlandı ve test edildi |
| FR-73 | Yayımlanmış kaydı koruma ve düzeltme yayını | `test_waiver_and_released_correction` | Tamamlandı ve test edildi |
| FR-74 | Kritik hata ile atomik preparing geçişi | `test_ready_invalidated_on_escalation_and_reopen` | Tamamlandı ve test edildi |
| FR-75 | Build temelli oturum ve tarih aralığı | `test_session_dates_and_frozen_questions` | Tamamlandı ve test edildi |
| FR-76 | Contact daveti, rızalı başlama ve geri çekilme | `test_tester_privacy_consent_and_invites` | Tamamlandı ve test edildi |
| FR-77 | Metin ve 1–5 puan soruları | `test_qa_db_response_and_session_keys` | Tamamlandı ve test edildi |
| FR-78 | Açılmış oturumda soru ekleme, güncelleme ve silme kilidi | `test_session_dates_and_frozen_questions` | Tamamlandı ve test edildi |
| FR-79 | Tek cevap, tür ve puan aralığı | `test_qa_db_response_and_session_keys` | Tamamlandı ve test edildi |
| FR-80 | Eksik yanıt ve tamamlanmayan katılımcı sayımı | `test_demo_reports_and_replay` | Tamamlandı ve test edildi |
| FR-81 | Kendi yanıtını düzenleme ve kapanış kilidi | `test_response_type_limits_and_closed_window` | Tamamlandı ve test edildi |
| FR-82 | Başka testçinin kaydına erişim reddi | `test_tester_privacy_consent_and_invites` | Tamamlandı ve test edildi |
| FR-83 | Cihaz, süre, özel video ve yorum | `test_personal_data_masking_preserves_history` | Tamamlandı ve test edildi |
| FR-84 | Katılımcı ve sorunun aynı oturumda olması | `test_qa_db_response_and_session_keys` | Tamamlandı ve test edildi |
| FR-85 | Build ve katılımcı kaynaklı hata bildirimi | `test_demo_reports_and_replay` | Tamamlandı ve test edildi |
| FR-86 | Hata durumları, yeniden açma ve son durum koruması | `test_ready_invalidated_on_escalation_and_reopen`, `test_duplicate_and_terminal_bug` | Tamamlandı ve test edildi |
| FR-87 | Kendine referans ve eşzamanlı duplicate döngüsü | `test_concurrent_duplicate_cycle`, `test_duplicate_and_terminal_bug` | Tamamlandı ve test edildi |
| FR-88 | Bildirilen, düzeltilen ve doğrulanan build geçmişi | `test_ready_invalidated_on_escalation_and_reopen` | Tamamlandı ve test edildi |
| FR-89 | Build/cihaz ve severity kırılımı | `test_demo_reports_and_replay` | Tamamlandı ve test edildi |
| FR-90 | Soru bazında ortalama, yorum ve örneklem | `test_demo_reports_and_replay` | Tamamlandı ve test edildi |
| FR-91 | Aynı soru ve benzer koşullarda build karşılaştırması | `test_comparison_requires_matching_conditions` | Tamamlandı ve test edildi |
| DR-26 | Build · proje/platform/numara UNIQUE ve dosya kapsamı | `test_build_platform_and_scope` | Tamamlandı ve test edildi |
| DR-27 | Release · adayın proje/platform FK’si ve geçmiş koruması | `test_waiver_and_released_correction` | Tamamlandı ve test edildi |
| DR-28 | ReleaseCheck · muafiyet, kanıt ve stale durumu | `test_gate_reasons_and_stale_history`, `test_waiver_and_released_correction` | Tamamlandı ve test edildi |
| DR-29 | TestSession · build, tarihler ve durum | `test_session_dates_and_frozen_questions` | Tamamlandı ve test edildi |
| DR-30 | TestParticipant · contact tekilliği, kullanıcı eşleşmesi, rıza | `test_tester_privacy_consent_and_invites` | Tamamlandı ve test edildi |
| DR-31 | Question · oturum içinde sıra tekilliği ve yapı kilidi | `test_qa_db_response_and_session_keys`, `test_session_dates_and_frozen_questions` | Tamamlandı ve test edildi |
| DR-32 | Response · tür, değer ve aynı oturumdaki iki FK | `test_qa_db_response_and_session_keys` | Tamamlandı ve test edildi |
| DR-33 | Bug · proje kapsamı, son durum ve döngü denetimi | `test_duplicate_and_terminal_bug`, `test_concurrent_duplicate_cycle` | Tamamlandı ve test edildi |
| DR-18 | DeliverableSubmission · dosya, build veya ikisi; proje ve paylaşım denetimi | `test_build_only_dual_evidence_and_visibility`, `test_elapsed_session_and_cross_project_build_evidence` | Tamamlandı ve test edildi |
| NFR-10 | Rızalı başlangıç ve tek organizasyondaki testçi kimliğinin yerel olarak maskelenmesi | `test_tester_privacy_consent_and_invites`, `test_personal_data_masking_preserves_history` | Kısmen tamamlandı |

NFR-10'un paylaşılan hesap ve ortak video kanıtı bölümü organizasyonlar arası erişim ve saklama politikası kararına bağlıdır. Harici kopyaların imhası sağlayıcı entegrasyonu gerektirir. Rıza metni sürümü, saklama süresi ve eşdeğer soru tanımları V3.0 ürün değerlendirmesinde ele alınacaktır. Arayüz fazında oturum, rıza ve yayın ekranları servislerle birleştirilecektir. [QA kararları](qa-technical-report.md) · [Yayın ve kanıt kararları](releases-technical-report.md)

## Faz 2E · Gereksinim → uygulama → kanıt

Aşağıdaki satırlar backend ve PostgreSQL kabulüdür. Kullanıcı ekranları Faz 4 teslimidir. [Assets testleri](../assets/tests.py) · [CRM testleri](../crm/tests.py) · [İki bağlantılı yarışlar](../assets/test_concurrency.py)

| V2.0 gereksinimi | Model ve kural/servis | Doğrulama |
| --- | --- | --- |
| FR-92, DR-34/39 | Asset ve AssetTag, kategori/erişim ve çift tekilliği, arşiv | test_scoped_catalog_archive_and_history |
| FR-93, DR-38 | Tag, asset_tag_key, DB trigger ve organizasyon/normalize ad UNIQUE | test_unicode_and_normalized_unique_in_sql, test_normalized_tag |
| FR-94/100, DR-35 | AssetVersion, değişmez sürüm/dosya snapshot’ı, yeni kayıt eski bağlantıyı korur | test_version_license_cardinality_and_immutable_snapshot, test_scoped_catalog_archive_and_history |
| FR-95/96, DR-36 | Sürüm başına tek lisans ve commit’te zorunlu lisans, başlangıç unknown | test_version_license_cardinality_and_immutable_snapshot |
| FR-97, DR-36 | Müşteri izni notu veya belge, sahip firma kontrolü, önce/sonra audit | test_permission_audit_and_idempotency |
| FR-98/99, DR-37 | ProjectAsset, yetkili kontrol, istisna gerekçesi, proje/sürüm UNIQUE, güncel ve tarihsel risk | test_access_scopes, test_unique_project_link, test_permission_withdrawn_during_link |
| FR-101/102 | Kapsamlı katalog, sekiz filtre, alt sorgular ve sayfalama, AQ-05 | test_access_scopes, test_scoped_catalog_archive_and_history |
| FR-103/104, DR-04/05 | Core Party/Contact, CRM yetkili oluşturma; NULL e-posta, otomatik birleştirme yok | test_party_and_contact_commands, test_contact_and_access |
| FR-105/109, DR-40 | Mevcut firma ile tek dönüşüm, FOR UPDATE, proje ve audit tek işlemde, gelir kaydı yok | test_conversion_existing_new_replay_atomicity, test_conversion_rolls_back_project_if_link_fails, test_conversion |
| FR-106/107, DR-40/41 | Firma/kişi ve organizasyon bileşik FK; aynı firmada bağımsız fırsatlar ve görüşmeler | test_contact_and_access, test_followups_currency_and_activity_scope |
| FR-108, DR-40 | crm_opportunity_guard, previous_stage ve zorunlu kayıp gerekçesi | test_all_stage_pairs_at_database_boundary, test_state_machine_history_owner_and_lost |
| FR-110/114 | Organizasyon günü, aktif fırsat kuyrukları ve ayrı döviz grupları, AQ-06 | test_followups_currency_and_activity_scope |
| FR-111, DR-41 | Activity, aynı firma ve fırsat, son görüşme tarihinden takip | test_followups_currency_and_activity_scope, test_contact_and_access |
| FR-112/113, DR-42 | OpportunityMaterial, en az bir kaynak, build/proje FK, sürüm snapshot’ı | test_synthetic_demo_and_evidence_snapshots |
| FR-115/116/125, NFR-05–09 | Aktör üyeliği, nesne kapsamı, Common audit/execute_once, eşzamanlılık ve rollback | test_permission_audit_and_idempotency, test_access_scopes, test_conversion_rolls_back_project_if_link_fails |

V3.0 karar adayları: Şekil 5.7–5.8 ve DR ile aynı tablolara FR-94 genel sürüm notu, bağlantı anındaki lisans durumu, önceki satış aşaması ve sürüm snapshot’ları eklendi. FR-114 için sorumlu NULL olabilir. DR-37’de isteğe bağlı görünen kontrol eden/tarih denetlenebilir kullanım için zorunlu. Yayıncı için yeni müşteri projesi oluşturmadan önce firma statüsü için ürün kararı gerekiyor. Müşteri izni, yönetici istisnasından ayrı tutuluyor. [Assets kararları](assets-technical-report.md) · [CRM kararları](crm-technical-report.md)

NFR-10 saklama süresi, rıza ve harici kopyalar açık. Bu fazın ayrı veritabanı testleri performans yük testi, tam geri yükleme tatbikatı veya genel NFR kabulü sağlamaz. FR-126–129 için yeni madde tanımlanmadı.
