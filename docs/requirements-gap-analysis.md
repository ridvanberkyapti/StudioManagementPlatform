# Gereksinim kapsamı ve açıklar

10 Aralık 2026. Faz 4A sonu. Payda 125 FR + 46 DR + 17 NFR = 188. Ana matrisin [Markdown](requirements-matrix.md) ve [CSV](requirements-matrix.csv) sürümlerinde aynı kayıtlar vardır. Üç katman ayrı değerlendirildi. Alt kümede geçen bir test, o maddenin arayüzünü veya işletim şartını tamamlamaz.

| Aile | Değerlendirilen | Backend VERIFIED / tüm | Bütün uygulanabilir katmanlar VERIFIED / tüm |
| --- | ---: | ---: | ---: |
| FR | 125 | 115/125 (%92,0) | 64/125 (%51,2) |
| DR | 46 | 40/46 (%87,0) | 40/46 (%87,0) |
| NFR | 17 | 3/17 (%17,6) | 2/17 (%11,8) |
| Tümü | 188 | 158/188 (%84,0) | 106/188 (%56,4) |

| Genel sonuç | FR | DR | NFR | Toplam |
| --- | ---: | ---: | ---: | ---: |
| VERIFIED | 64 | 40 | 2 | 106 |
| PARTIAL | 4 | 1 | 6 | 11 |
| MISSING | 0 | 0 | 0 | 0 |
| FAILED | 0 | 0 | 0 | 0 |
| DEFERRED_UI | 52 | 0 | 1 | 53 |
| DEFERRED_INTEGRATION | 0 | 0 | 1 | 1 |
| DEFERRED_OPERATIONS | 1 | 0 | 6 | 7 |
| POLICY_DECISION | 1 | 0 | 1 | 2 |
| SOURCE_CONFLICT | 3 | 5 | 0 | 8 |

**Backend paydasına** arayüz ve işletim odaklı maddeler de dahildir. VERIFIED sayısı 158/188’dir. **Frontend** sütununda 55 madde DEFERRED_UI, 9 madde PARTIAL ve 124 madde ayrı bir ekran kabulü gerektirmiyor. Ortak panel, kutu, form ve çıkış diyaloğunun tarayıcı kanıtı [Faz 4A raporundadır](frontend-4a-report.md). FR-121 ve NFR-12–15 için arayüz kanıtı kısmi düzeye ulaştı. İş modüllerinin işlem ekranları sonraki fazlara aittir. Genel durumda MISSING veya FAILED bulunmaması, açık satırların yerine getirildiği anlamına gelmez.

## Öncelikli bulgular ve kapanış kanıtı

| Öncelik | Madde / gerekçe | Sonuç, kanıt ve sorumlu |
| --- | --- | --- |
| P0 | FR-18/24 · Arşivlenmiş projenin alt kayıtları doğrudan yazılabiliyordu. İlk düzeltme DELETE yolunu açık bıraktı. | Kapandı, Faz 3. core.0006/.0007; scope_archive_and_reopen, archived_history_rejects_delete, archive_serializes_with_new_task. |
| P0 | FR-10/11/13/122, NFR-09 · Eski bildirim güncel atama veya kanıt paylaşımını aşabilirdi. | Kapandı, Faz 3. Zaman detayı own_time_entries üzerinden, gönderim detayı portalın paylaşım filtresinden geçer. Üyelik kaldırılınca 403, build paylaşımı geri alınınca 404 sınandı. |
| P0 | NFR-10 · Aynı videonun asset/lisans veya satış materyalinde kullanımı yerel maskelemeden etkilenebilirdi. | Kapandı, Faz 3. Paylaşılan kaynağı kilitleyip maskeyi reddeden shared_evidence_requires_privacy_review. Diğer silme/saklama senaryoları politika bekler. |
| P1 | FR-18/25 · Durum geçişi, gerekçeli yeniden açma, görev sorumlusunun etkin proje ataması | Kapandı, Faz 3. ProjectWorkflow, arşiv yarışı ve dizin testleri. |
| P1 | FR-119/120 · Ticari bakiye ile CSV/PDF servislerinde eksik kapsam | Kapandı, Faz 3 backend. Kur kırılımı ve finans yetkisi testleri; yedi rapor ailesinde iki format. Seçim ekranı Faz 4. |
| P1 | FR-121/122 · Vadesi gelen satış takibine bildirim ve yetkili hedef | Komut ve hedef kapandı. Düzenli işletim, teslim takibi ve eski panel bağlantılarının kullanıcı deneyimi Faz 4/6. |
| P1 | DR-12/FR-40 · Üretilen baz tutarın katalog nullability farkı | Kapandı, costing.0004 ve 46 modelin katalog testi. DR-12 alan sözlüğü hâlâ kaynak farkı. |
| P1 | FR-23/35/59, DR-37/40, NFR-10 · Finans, sahiplik, izin ve saklama belirsizliği | Ürün sahibi V3 onayı; karar verilene kadar yürürlükteki davranış [karar kaydında](v3-decision-register.md). |
| P1 | NFR-07/09/16/17 · Tablo sahipliği, harici URL iptali, günlük yedek ve tam restore | Faz 5/6. Servis yetkisi, referans bütünlüğü ve okunabilir arşiv sınandı. Üretimde sağlayıcı iptali, sınırlı dağıtım rolü ve kurtarma tatbikatı gerekir. |
| P2 | NFR-01–04 · Sınırlı örneklem, sayfasız okuma ve export bellek maliyeti | Faz 4/6. Liste sayfalaması, temsilî hacim, p95, kilit ve indeks kullanımı ölçülecek. |
| P2 | FR-115, NFR-08, NFR-11–15 · Tarihsel audit içeriği, dağıtım gizliliği ve modül ekranları | Faz 4/6. Yeni ticari olaylar daraltıldı; geçmiş audit değişmedi. Form ve ekran kabulü ayrı. |
| P3 | FR-91/114 · Soru eşdeğerliği sözlüğü, takip ekranında kaydedilmiş kullanıcı filtreleri | V3/Faz 4. Davranışsal eşdeğerlik onaylanırsa eklenebilir. Mevcut rapor açıklığı için zorunlu değil. |

## Açık satırların iş listesi

Öncelik açık katmanın etkisine göredir. Ekran eksikliği için hedef Faz 4; finans ve mahremiyet kararı önceliklidir. Ayrı test gerektiren durumları ürün sahibi onayı kapatmaz.

| Kimlik | Genel durum | Öncelik | Gerekçe | Sonraki işlem | Faz |
| --- | --- | --- | --- | --- | --- |
| FR-01 | DEFERRED_UI | P2 | Model oluşturma sınandı; yeni organizasyon için oturum açmış kullanıcıya sunulan kayıt akışı tanımlı değil. | İlk yönetici ve organizasyon oluşturma yetkisini tanımla. | 4 |
| FR-03 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-05 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-09 | DEFERRED_UI | P2 | Üyelik düzenleniyor; global kullanıcı profilini başka stüdyo adına değiştirme yetkisi belirsiz. | Global profil ile üyelik yönetimini ayrı tut. | 4 |
| FR-13 | PARTIAL | P1 | Güncel servislerde negatif kapsam testleri var. Her rol ve komut birleşimi bağımsız sınanmadı. | Yeni endpoint eklenirken rol ve işlem testlerini genişlet. | 4/6 |
| FR-15 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-18 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-23 | SOURCE_CONFLICT | P1 | Sahipsiz aktif proje mevcut NOT NULL yöneticisiyle temsil edilemiyor. | Etkisiz yöneticinin uyarı anlamını ürün sahibiyle belirle. | V3 |
| FR-25 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-30 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-31 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-35 | SOURCE_CONFLICT | P1 | Onay saatinde snapshot alınırken çalışma gününün tarifesi seçiliyor. | Tarife seçim tarihini yazılı karara bağla. | V3 |
| FR-38 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-42 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-44 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-45 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-47 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-48 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-51 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-52 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-53 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-54 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-55 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-57 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-59 | POLICY_DECISION | P1 | Tavan onaylı kaynak sürümü bazında; revizyonlar arası birikimli sınır belirsiz. | Sürüm ve sözleşme tavanları arasından ürün kuralı seç. | V3 |
| FR-60 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-61 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-63 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-64 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-66 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-67 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-68 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-71 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-75 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-76 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-77 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-80 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-83 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-85 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-89 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-90 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-92 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-94 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-95 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-98 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-102 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-103 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-104 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-106 | SOURCE_CONFLICT | P1 | Atanmamış fırsat kuyruğu için owner nullable. | DR-40 ve FR-114 ile sahiplik sözlüğünü uzlaştır. | V3 |
| FR-108 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-109 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-111 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-112 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-114 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-115 | PARTIAL | P2 | Kritik akışlarda audit var; bütün eski olay yüklerinin alan minimizasyonu kanıtlanmadı. | Politika ile geçmiş alan erişimini ve saklamayı gözden geçir. | 6 |
| FR-117 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-119 | PARTIAL | P2 | Panel özeti var; ayrıntılı modül ekranı eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-120 | DEFERRED_UI | P2 | Modülün tam kullanıcı akışı ekranda eksik. | Ekran envanterindeki izin, form ve durum kabulünü uygula. | 4 |
| FR-121 | DEFERRED_OPERATIONS | P1 | Komut vadesi gelen fırsatı tekilleştiriyor; sürekli zamanlayıcı ve teslim izleme yok. | Gözetimli periyodik işi kur ve kesinti sonrası teslimi doğrula. | 4/6 |
| FR-122 | PARTIAL | P2 | Zorunlu olayların yetkili hedefi var. Bazı diğer ticari ve yayın bildirimleri genel panele gider. | Modül ekranlarıyla birlikte kalan hedefleri nesne yetkisine bağla. | 4 |
| FR-123 | DEFERRED_UI | P2 | URL alanı ve bilinen sır biçimleri denetleniyor; sağlayıcıya özgü her hassas yol tanınamaz. | Onaylı sağlayıcı ve özel belge erişim modelini kararlaştır. | 5 |
| DR-11 | SOURCE_CONFLICT | P1 | cost_snapshot mantıksal adı; PostgreSQL rate_snapshot_base ve cost_base kullanır. | Sözlüğü tekilleştir. | V3 |
| DR-12 | SOURCE_CONFLICT | P1 | ER ve FR ek gider türü/tarih/iptal gerekçesi ister. | Zorunlu alanları birleştirilmiş sözlükte onayla. | V3 |
| DR-16 | SOURCE_CONFLICT | P1 | Sözleşme toplamı net, vergi ve brüt alanlarına ayrılıyor. | Sürüm sözlüğünde tutarların anlamını onayla. | V3 |
| DR-37 | SOURCE_CONFLICT | P1 | Denetleyen ve denetim zamanı uygulamada zorunlu. | Daha sıkı zorunluluğu üründe onayla. | V3 |
| DR-40 | SOURCE_CONFLICT | P1 | owner_member_id boş olabilir; FR-114 atanmamış fırsat ister. | Atanmadan önce ve sonra izin verilen aşamaları netleştir. | V3 |
| DR-43 | PARTIAL | P2 | Harici adres ve sağlayıcı gizliliği için bütün adres biçimleri kanıtlı değil. | Sağlayıcı ve erişim ömrü politikası belirle. | 5 |
| NFR-01 | DEFERRED_OPERATIONS | P2 | Küçük sentetik veri, indeks kullanım penceresi eksik. | Temsili hacimde plan ve pg_stat_user_indexes topla. | 6 |
| NFR-02 | DEFERRED_OPERATIONS | P2 | Kilitte bekleme dağılımı ölçülmedi. | Yoğun karma işlemde kilit sırası ve süreleri ölç. | 6 |
| NFR-03 | DEFERRED_UI | P2 | Bazı sorgular ve dışa aktarım sonuç listesini belleğe alıyor. | Kararlı sıralama ve sunucu sayfalaması ekle. | 4 |
| NFR-04 | DEFERRED_OPERATIONS | P2 | Yük profili, p95 ve eşik kararlaştırılmadı. | Veri hacmi, eşzamanlılık ve hedefleri belirleyip yük koşusu yap. | 6 |
| NFR-07 | PARTIAL | P1 | Tenant FK hatalı ilişkileri engeller. Tablo sahibi rolünün SQL okumaları için RLS yoktur. | Ayrı işletim rolü ve RLS kararını izole ortamda sına. | 6 |
| NFR-08 | DEFERRED_OPERATIONS | P2 | İzleme ve anahtar rotasyonu işletime bağlı. | CI taraması ve dağıtımda gizli değer yönetimini doğrula. | 6 |
| NFR-09 | DEFERRED_INTEGRATION | P1 | Daha önce açılmış harici URL sağlayıcıda yaşamaya devam edebilir. | Sağlayıcı yetkisi ve kısa ömürlü erişim doğrulaması. | 5 |
| NFR-10 | POLICY_DECISION | P1 | Rıza sürümü, ortak kimlik, saklama ve yedek imhası açık. | Kişisel veri kararlarını onaylayıp sağlayıcı sürecini tanımla. | 4–6 |
| NFR-11 | PARTIAL | P2 | Altı genişlikte ortak kabuk ve kutu sınandı. Gelecek modül ekranlarının mobil kabulü açık. | Telefon ve masaüstü genişliğinde klavye ve tablo testi. | 4 |
| NFR-12 | PARTIAL | P2 | Bildirim listesi doğrulandı. Modül listeleri ve proje detayına geri dönüş açık. | Filtre, sıralama, sayfa ve geri dönüş testi. | 4 |
| NFR-13 | PARTIAL | P2 | Ortak formda zorunluluk, hata ve başarı doğrulandı. İş modülü formları açık. | Her form için boş, geçersiz ve başarılı durum. | 4 |
| NFR-14 | PARTIAL | P2 | Panelde baz para, döviz kırılımları, eksik değer ve metin rozetleri var. İş ekranlarının kabulü açık. | Bilinmeyen tutar, döviz ve durum etiketlerini test et. | 4 |
| NFR-15 | PARTIAL | P2 | Çıkış onayı klavyeyle sınandı. Mali onay ve pasifleştirme gibi iş akışlarının arayüzü açık. | Erişilebilir onay, vazgeçme ve çift tıklama testi. | 4 |
| NFR-16 | DEFERRED_OPERATIONS | P1 | Günlük otomatik iş ve alarm kurulmadı. | Günlük job, saklama ve başarısızlık alarmı kur. | 6 |
| NFR-17 | DEFERRED_OPERATIONS | P1 | Ayrı hedefte tam restore ve süre ölçümü yok. | Ayrı hedefte şema, parmak izi, rol ve uygulama kontrolü yap. | 6 |

V2.0’da FR-126–129 metni bulunmadığı için sunumdaki 129 sayısı bir ürün maddesine dönüştürülmedi.
