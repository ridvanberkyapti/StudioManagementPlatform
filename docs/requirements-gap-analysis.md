# Gereksinim kapsamı ve açıklar

13 Aralık 2026. Faz 6A sonu. Payda 125 FR + 46 DR + 17 NFR = 188. Ana matrisin [Markdown](requirements-matrix.md) ve [CSV](requirements-matrix.csv) sürümlerinde aynı kayıtlar vardır. Üç katman ayrı değerlendirildi. Alt kümede geçen bir test, o maddenin arayüzünü veya işletim şartını tamamlamaz.

| Aile | Değerlendirilen | Backend VERIFIED / tüm | Bütün uygulanabilir katmanlar VERIFIED / tüm |
| --- | ---: | ---: | ---: |
| FR | 125 | 121/125 (%96,8) | 120/125 (%96,0) |
| DR | 46 | 45/46 (%97,8) | 45/46 (%97,8) |
| NFR | 17 | 3/17 (%17,6) | 2/17 (%11,8) |
| Tümü | 188 | 169/188 (%89,9) | 167/188 (%88,8) |

| Genel sonuç | FR | DR | NFR | Toplam |
| --- | ---: | ---: | ---: | ---: |
| VERIFIED | 120 | 45 | 2 | 167 |
| PARTIAL | 3 | 1 | 7 | 11 |
| MISSING | 0 | 0 | 0 | 0 |
| FAILED | 0 | 0 | 0 | 0 |
| DEFERRED_UI | 0 | 0 | 0 | 0 |
| DEFERRED_INTEGRATION | 0 | 0 | 1 | 1 |
| DEFERRED_OPERATIONS | 1 | 0 | 6 | 7 |
| POLICY_DECISION | 1 | 0 | 1 | 2 |
| SOURCE_CONFLICT | 0 | 0 | 0 | 0 |

**Katman sayımı.** Backend 169/188. Arayüz sütununda 57 VERIFIED, 7 PARTIAL ve 124 bağımsız ekran gerektirmeyen satır var. [Faz 6A kabul kaydı](phase-6a-report.md)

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

Faz 6A sonunda 21 satır açık. İki ürün politikası, dört sağlayıcı/işletim gereksinimi ve 15 nihai doğrulama aşağıda listelenir. Tarihsel faz hedefleri çalışmanın başladığı dönemi gösterir.

| Kimlik | Genel durum | Öncelik | Gerekçe | Sonraki işlem | Faz |
| --- | --- | --- | --- | --- | --- |
| FR-13 | PARTIAL | P1 | Güncel servislerde negatif kapsam testleri var. Her rol ve komut birleşimi bağımsız sınanmadı. | Yeni endpoint eklenirken rol ve işlem testlerini genişlet. | 4/6 |
| FR-59 | POLICY_DECISION | P1 | Onaylı kaynak sürümünün net tavanı uygulanır. Revizyonların birikimli tavanı açık. | Finans ekibiyle revizyonun ikamesini ve farklı dövizlerin davranışını kararlaştır. | V3 |
| FR-115 | PARTIAL | P2 | Kritik akışlarda audit var; bütün eski olay yüklerinin alan minimizasyonu kanıtlanmadı. | Politika ile geçmiş alan erişimini ve saklamayı gözden geçir. | 6 |
| FR-121 | DEFERRED_OPERATIONS | P1 | Windows sarmalayıcısı izole demoda iki kez geçti. Düzenli görev kaydı, teslim gözetimi ve kesinti tatbikatı açık. | Gözetimli periyodik işi kur ve kesinti sonrası teslimi doğrula. | 5/6 |
| FR-123 | PARTIAL | P2 | Uygulama kalıcı URL ve görünürlüğü denetler. Onaylı sağlayıcı ve sağlayıcıya özgü gizli adres kuralları açık. | Onaylı sağlayıcı ve özel belge erişim modelini kararlaştır. | 5 |
| DR-43 | PARTIAL | P2 | Metadata modeli korundu. Harici adres ömrü ve sağlayıcıya özgü kimlik bilgisi politikası onay bekliyor. | Sağlayıcı ve erişim ömrü politikası belirle. | 5 |
| NFR-01 | DEFERRED_OPERATIONS | P2 | Küçük sentetik veri, indeks kullanım penceresi eksik. | Temsili hacimde plan ve pg_stat_user_indexes topla. | 6 |
| NFR-02 | DEFERRED_OPERATIONS | P2 | Kilitte bekleme dağılımı ölçülmedi. | Yoğun karma işlemde kilit sırası ve süreleri ölç. | 6 |
| NFR-03 | PARTIAL | P2 | Core ve Costing ekranları sayfalı. Seçim kutuları ve mevcut tam dışa aktarımlar büyük sonuçları belleğe alabilir. | Kalan modülleri sayfala ve temsilî veriyle bellek tüketimini ölç. | 4 |
| NFR-04 | DEFERRED_OPERATIONS | P2 | Yük profili, p95 ve eşik kararlaştırılmadı. | Veri hacmi, eşzamanlılık ve hedefleri belirleyip yük koşusu yap. | 6 |
| NFR-07 | PARTIAL | P1 | Tenant FK hatalı ilişkileri engeller. Tablo sahibi rolünün SQL okumaları için RLS yoktur. | Ayrı işletim rolü ve RLS kararını izole ortamda sına. | 6 |
| NFR-08 | DEFERRED_OPERATIONS | P2 | İzleme ve anahtar rotasyonu işletime bağlı. | CI taraması ve dağıtımda gizli değer yönetimini doğrula. | 6 |
| NFR-09 | DEFERRED_INTEGRATION | P1 | Piksel içinde güncel paylaşım denetleniyor. Önceden alınmış URL için sağlayıcı tarafında iptal doğrulaması açık. | Sağlayıcı yetkisi ve kısa ömürlü erişim doğrulaması. | 5 |
| NFR-10 | POLICY_DECISION | P1 | Açık rıza, erişim ve sınırlı maskeleme mevcut. Saklama, hukuki dayanak ve imha kararı açık. | Yetkili politika sahipleri süre, dayanak ve yedekler dahil imha sürecini belirlemeli. | 4–6 |
| NFR-11 | PARTIAL | P2 | Core, Costing ve ticari ekranlar iki temada altı genişlikte sınandı. Sonraki modüllerin mobil kabulü açık. | Yeni ekranları aynı genişlik ve temalarda denetle. | 4 |
| NFR-12 | PARTIAL | P2 | Core, Costing ve ticari listelerde filtreler, sıralama, sayfalama ve boş durum sınandı. Diğer modüller açık. | Kalan modül ekranlarını aynı ölçütlerle doğrula. | 4 |
| NFR-13 | PARTIAL | P2 | Core, Costing ve ticari formlarda zorunluluk, alan hatası, PRG ve başarı akışı sınandı. Diğer modüller açık. | Yeni formlarda hata ve başarı akışlarını doğrula. | 4 |
| NFR-14 | PARTIAL | P2 | Maliyet ve ticari kayıtlarda para birimi gösteriliyor. Ticari rapor dövizleri ayrı tutuyor. Diğer modüllerin ekran kabulü açık. | Kalan finans ekranlarının para, durum ve boş değer sunumunu sınayın. | 4 |
| NFR-15 | PARTIAL | P2 | Ticari gönderim, karar, iptal ve tahsis formları ortak onay penceresini kullanıyor. Sonraki modüller açık. | Diğer modüllerin kritik POST adımlarını aynı diyalogla doğrula. | 4 |
| NFR-16 | DEFERRED_OPERATIONS | P1 | Günlük otomatik iş ve alarm kurulmadı. | Günlük job, saklama ve başarısızlık alarmı kur. | 6 |
| NFR-17 | DEFERRED_OPERATIONS | P1 | Ayrı hedefte tam restore ve süre ölçümü yok. | Ayrı hedefte şema, parmak izi, rol ve uygulama kontrolü yap. | 6 |

V2.0’da FR-126–129 metni bulunmadığı için sunumdaki 129 sayısı bir ürün maddesine dönüştürülmedi.
