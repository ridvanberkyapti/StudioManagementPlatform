# Gereksinim kapsamı ve açıklar

13 Aralık 2026. Faz 6B sonu. Payda 125 FR + 46 DR + 17 NFR = 188. Ana matrisin [Markdown](requirements-matrix.md) ve [CSV](requirements-matrix.csv) sürümlerinde aynı kayıtlar vardır. Üç katman ayrı değerlendirildi. Alt kümede geçen bir test, o maddenin arayüzünü veya işletim şartını tamamlamaz.

| Aile | Değerlendirilen | Backend VERIFIED / tüm | Bütün uygulanabilir katmanlar VERIFIED / tüm |
| --- | ---: | ---: | ---: |
| FR | 125 | 123/125 (%98,4) | 122/125 (%97,6) |
| DR | 46 | 45/46 (%97,8) | 45/46 (%97,8) |
| NFR | 17 | 9/17 (%52,9) | 12/17 (%70,6) |
| Tümü | 188 | 177/188 (%94,1) | 179/188 (%95,2) |

| Genel sonuç | FR | DR | NFR | Toplam |
| --- | ---: | ---: | ---: | ---: |
| VERIFIED | 122 | 45 | 12 | 179 |
| PARTIAL | 1 | 1 | 1 | 3 |
| MISSING | 0 | 0 | 0 | 0 |
| FAILED | 0 | 0 | 0 | 0 |
| DEFERRED_UI | 0 | 0 | 0 | 0 |
| DEFERRED_INTEGRATION | 0 | 0 | 1 | 1 |
| DEFERRED_OPERATIONS | 1 | 0 | 2 | 3 |
| POLICY_DECISION | 1 | 0 | 1 | 2 |
| SOURCE_CONFLICT | 0 | 0 | 0 | 0 |

**Katman sayımı.** Backend 177/188. Arayüz 63 VERIFIED, 1 PARTIAL, 124 bağımsız ekran gerektirmeyen madde. [Faz 6B kabul kaydı](phase-6b-report.md)

## Öncelikli bulgular ve kapanış kanıtı

| Öncelik | Madde / gerekçe | Sonuç, kanıt ve sorumlu |
| --- | --- | --- |
| P0 | FR-18/24 · Arşivlenmiş projenin alt kayıtları doğrudan yazılabiliyordu. İlk düzeltme DELETE yolunu açık bıraktı. | Kapandı, Faz 3. core.0006/.0007; scope_archive_and_reopen, archived_history_rejects_delete, archive_serializes_with_new_task. |
| P0 | FR-10/11/13/122, NFR-09 · Eski bildirim güncel atama veya kanıt paylaşımını aşabilirdi. | Kapandı, Faz 3. Zaman detayı own_time_entries üzerinden, gönderim detayı portalın paylaşım filtresinden geçer. Üyelik kaldırılınca 403, build paylaşımı geri alınınca 404 sınandı. |
| P0 | NFR-10 · Aynı videonun asset/lisans veya satış materyalinde kullanımı yerel maskelemeden etkilenebilirdi. | Kapandı, Faz 3. Paylaşılan kaynağı kilitleyip maskeyi reddeden shared_evidence_requires_privacy_review. Diğer silme/saklama senaryoları politika bekler. |
| P1 | FR-18/25 · Durum geçişi, gerekçeli yeniden açma, görev sorumlusunun etkin proje ataması | Kapandı, Faz 3. ProjectWorkflow, arşiv yarışı ve dizin testleri. |
| P1 | FR-119/120 · Ticari bakiye ile CSV/PDF servislerinde eksik kapsam | Kapandı, Faz 3 backend. Kur kırılımı ve finans yetkisi testleri; yedi rapor ailesinde iki format. Seçim ekranı Faz 4. |
| P1 | FR-121/122 · Vadesi gelen satış takibine bildirim ve yetkili hedef | Komut ve hedef kapandı. Düzenli işletim, teslim takibi ve eski panel bağlantılarının kullanıcı deneyimi Faz 4/6. |
| P1 | DR-12/FR-40 · Üretilen baz tutarın katalog nullability farkı | Kapandı, costing.0004 ve 46 modelin katalog testi. DR-12 sözlüğü Faz 6A’da uzlaştırıldı. |
| P1 | FR-23/35/59, DR-37/40, NFR-10 · Finans, sahiplik, izin ve saklama belirsizliği | FR-23/35 ve DR-37/40 Faz 6A’da kapandı. FR-59 ve NFR-10 politika kararı bekliyor. [Karar kaydı](v3-decision-register.md) |
| P1 | NFR-07/09/16/17 · Tablo sahipliği, harici URL iptali, günlük yedek ve tam restore | Faz 5/6. Servis yetkisi, referans bütünlüğü ve okunabilir arşiv sınandı. Üretimde sağlayıcı iptali, sınırlı dağıtım rolü ve kurtarma tatbikatı gerekir. |
| P2 | NFR-01–04 · Sınırlı örneklem, sayfasız okuma ve export bellek maliyeti | Faz 4/6. Liste sayfalaması, temsilî hacim, p95, kilit ve indeks kullanımı ölçülecek. |
| P2 | FR-115, NFR-08, NFR-11–15 · Tarihsel audit içeriği, dağıtım gizliliği ve modül ekranları | Faz 4/6. Yeni ticari olaylar daraltıldı; geçmiş audit değişmedi. Form ve ekran kabulü ayrı. |
| P3 | FR-91/114 · Soru eşdeğerliği sözlüğü, takip ekranında kaydedilmiş kullanıcı filtreleri | V3/Faz 4. Davranışsal eşdeğerlik onaylanırsa eklenebilir. Mevcut rapor açıklığı için zorunlu değil. |

Faz 5 sonunda açık satır sayısı 32. Yerel kabul, işletim ve ürün kararları [Faz 5 raporunda](phase-5-report.md) yer alır.

## Açık satırların iş listesi

Faz 6B sonunda dokuz satır açık. İki ürün politikası, dört sağlayıcı/işletim maddesi ve üç teknik/işletim maddesinin kapanış koşulları aşağıdadır.

| Kimlik | Genel durum | Öncelik | Gerekçe | Sonraki işlem | Faz |
| --- | --- | --- | --- | --- | --- |
| FR-59 | POLICY_DECISION | P1 | Onaylı kaynak sürümünün net tavanı uygulanır. Revizyonların birikimli tavanı açık. | Finans ekibiyle revizyonun ikamesini ve farklı dövizlerin davranışını kararlaştır. | V3 |
| FR-121 | DEFERRED_OPERATIONS | P1 | Windows sarmalayıcısı izole demoda iki kez geçti. Düzenli görev kaydı, teslim gözetimi ve kesinti tatbikatı açık. | Gözetimli periyodik işi kur ve kesinti sonrası teslimi doğrula. | 5/6 |
| FR-123 | PARTIAL | P2 | Uygulama kalıcı URL ve görünürlüğü denetler. Onaylı sağlayıcı ve sağlayıcıya özgü gizli adres kuralları açık. | Onaylı sağlayıcı ve özel belge erişim modelini kararlaştır. | 5 |
| DR-43 | PARTIAL | P2 | Metadata modeli korundu. Harici adres ömrü ve sağlayıcıya özgü kimlik bilgisi politikası onay bekliyor. | Sağlayıcı ve erişim ömrü politikası belirle. | 5 |
| NFR-01 | DEFERRED_OPERATIONS | P2 | Beş otomatik metin desen indeksinin gerçek sorgu kullanımı bu pencerede kanıtlanmadı. | Temsilî işletim penceresinde sorgu ve indeks sayaçlarını eşleştir. | 6B |
| NFR-07 | PARTIAL | P1 | İzole RLS pilotu geçti; kalıcı veritabanı tablo sahibiyle çalışıyor. | Teknik hesap/entegrasyon ve havuz uyumunu doğrulayıp kalıcı rol geçişine onay al. | 6B |
| NFR-09 | DEFERRED_INTEGRATION | P1 | Piksel içinde güncel paylaşım denetleniyor. Önceden alınmış URL için sağlayıcı tarafında iptal doğrulaması açık. | Sağlayıcı yetkisi ve kısa ömürlü erişim doğrulaması. | 5 |
| NFR-10 | POLICY_DECISION | P1 | Açık rıza, erişim ve sınırlı maskeleme mevcut. Saklama, hukuki dayanak ve imha kararı açık. | Yetkili politika sahipleri süre, dayanak ve yedekler dahil imha sürecini belirlemeli. | 4–6 |
| NFR-16 | DEFERRED_OPERATIONS | P1 | Günlük yedek ve hata günlüğü doğrulandı; kalıcı görev ve alarm kurulmadı. | İşletim onayıyla günlük görevi ve gözetimi devreye al. | 6B |

V2.0’da FR-126–129 metni bulunmadığı için sunumdaki 129 sayısı bir ürün maddesine dönüştürülmedi.
