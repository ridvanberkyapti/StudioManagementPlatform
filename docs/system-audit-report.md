# Faz 3 · Sistem denetimi ve backend kabulü

**8 Aralık 2026.** Taban main üzerindeki phase-2e-complete, da0d27e398c72700a7d886eaef1ad1ebbee0a90f. Başlangıçta çalışma ağacı temizdi. Devam oturumundaki teslim edilmemiş kod/migration/test değişiklikleri korundu. Denetim 8 Django uygulaması, 46 iş tablosu, 54 fiziksel tablo, V2.0’daki 188 gereksinim ve dört gerçek servis senaryosunu kapsadı.

| Kabul | Başlangıç | Faz 3 kapanışı |
| --- | --- | --- |
| PostgreSQL ve tablolar | 17.12, 46 iş / 54 fiziksel | 17.12, 46 / 54; satır içeriği korunmuş |
| Uygulanan migration | 22 proje + 15 Django | 25 proje + 15 Django, bekleyen 0 |
| Otomatik test | 96/96 | **107/107**, 17,809 saniye, ayrı test_studio_management |
| Django ve ORM | check temiz, migration farkı yok | check temiz, makemigrations --check --dry-run değişiklik bulmadı |
| SQL | AQ-01–06, btree_gist, costing_approve_time | Aynı mekanizmalar ve FR-119 ticari alacak sorgusu; 186 etkin kullanıcı trigger’ı |
| Gereksinim kabulü | Faz raporlarında dağınık | 188/188 değerlendirildi, 106/188 bütün ilgili katmanlarda doğrulandı |
| Operasyon | Yerel geliştirme kurulumu | Şifreli yedek okunabilir; tam kurtarma, yük kabulü ve deployment denetimi açık |

## Kaynak ve yöntem

AGENTS.md, devir kaydı, README, mimari, ilerleme, eski izlenebilirlik ve altı modülün teknik raporları; V1.1/V2.0, ilk sunum, ders yönergesi, 11 ER görseli, model ve SQL/migration kaynakları, view/şablonlar ve otomatik testler birlikte incelendi. Şekil 5.1 modül ilişkileri; 5.2 Core; 5.3 Costing; 5.4/5.4a/5.4b Contracts; 5.5 Releases; 5.6 QA; 5.7 Assets; 5.8 CRM; 5.9 Common. Kaynaklar arasındaki farklar devir kayıtlarından ayrılarak ilgili FR/DR satırlarında gösterilir. Önceki rapor sayılarını tekrarlamak yerine model alanları, PostgreSQL sistemi, yeni test koşusu ve bağımsız örnek hesaplar kullanıldı.

## Kapanan backend işleri

- **Proje ve ekip.** ProjectWorkflow.create_project, transition ve save_task ile StudioDirectory giriş noktaları eklendi. Admin ve atanmış yönetici kapsamı, sorumlunun etkin proje üyeliği ve gerekçeli yeniden açma denetlenir. Durum yolu idea → planned → active → completed → archived, active ↔ paused ve gerekçeyle completed → active. Arşivden yeni işe geçilemez. Projenin kendisi dahil geçmişi silme ve doğrudan/üst kayda bağlı yeni iş yazma engelleri PostgreSQL’dedir.
- **Finans.** expenses.amount_base saklanan hesaplanan sütunun katalog zorunluluğu modelle eşitlendi. İş gününe göre seçilen tarife, dakika/60 hesabı, 1440 sınırı, iki tavanlı ödeme tahsisi ve kur snapshot’ı korundu. Finansal rapora erişimde financial_projects kullanılır. Satır çoğalmasını önlemek için sözleşme, teklif, teslim değeri, kayıtlı borç ve tahsis akışları ayrı toplanır.
- **Rapor ve bildirim.** FR-119 alacak raporu, yedi rapor ailesinin parametreli CSV/PDF çıktısı, organizasyon günüyle vadesi gelen CRM fırsatının tekil bildirimi ve okundu POST’u eklendi. Bildirim hedefi her açılışta yeniden yetkilendirilir. Eski build paylaşımının ve kaldırılmış ekip atamasının bildirimden erişimi test edildi.
- **Mahremiyet.** İstek gövdesi ve serbest not ticari audit’e taşınmaz. Ortak video, lisans ve materyal bağı anonimleştirmeden önce kontrol edilir. Yerel maskeleme ile sağlayıcıdaki kopyanın kaldırılması farklı işlemlerdir.
- **Hata düzeltme zinciri.** İlk katalog karşılaştırmasında numeric tip yazımındaki boşluklar normalize edildi. Gerçek amount_base farkı migration ile giderildi. Bilinmeyen durum değerlerinin mevcut adlandırılmış CHECK’e ulaşması korundu. Arşiv yarışında test fixture temizliği ertelenmiş FK olaylarına takıldı; yalnız test temizliğinde kısıtlar önce denetlendi. Başarısız koşu ve sonraki başarılı koşular [test raporunda](integration-test-report.md).

## Performans

8 Aralık’ta nihai SQL sürümleri yalnız test_studio_management üzerinde çalıştırıldı. Bir atomic blok içinde seed_demo (costing ve playtest) ve demo_phase2e verisi kullanıldı. Hedef DB adı doğrulandı. Yalnız SELECT raporlarında EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) çalıştırıldı, sonunda transaction geri alındı. Ölçüler plan kökündeki satır sayısı ve paylaşılan bloklarla tek koşudan gelir.

| Sorgu | Satır | Planlama ms | Yürütme ms | Paylaşılan tampon isabeti | Okunan blok |
| --- | ---: | ---: | ---: | ---: | ---: |
| aq05 | 2 | 0.47 | 0.132 | 9 | 0 |
| receivables | 1 | 0.961 | 0.231 | 14 | 0 |
| aq01 | 3 | 0.362 | 0.121 | 6 | 0 |
| aq02 | 5 | 0.621 | 0.178 | 15 | 0 |
| aq06 | 3 | 0.271 | 0.1 | 8 | 0 |
| aq04_bugs | 2 | 0.183 | 0.05 | 2 | 0 |
| aq04_questions | 2 | 0.371 | 0.1 | 9 | 0 |
| aq04_sessions | 1 | 0.355 | 0.075 | 9 | 0 |
| aq03 | 1 | 0.461 | 0.605 | 12 | 0 |

- AQ-01 proje kapsamından başlar ve işçilik/gideri ayrı toplar. AQ-02 haftalık tahsis ile görev dakikasını ayrı tutar. Açık alacak aynı döviz içinde hesaplanır. AQ-03 engel sorgusu bu örnekte 0,605 ms ile en uzun yürütmeydi. Küçük veri ve sıcak tamponlarla sıralı tarama görülebilir. Bu ölçümden gerçek kullanıcı p95’i veya azami eşzamanlılık çıkarılamaz.
- Yöneticiyle tek sayfalık asset kataloğu (1 satır) ve CRM vade listesi (2 satır) ayrı ayrı **2 SQL sorgusu** üretti. Kullanıcı nesnesi önceden yüklü, CRM gün parametresi verilmişti. Dinamik alt sorgular satır başına Python çağrısını önler. Dashboard ayrı count ve kesilmiş listeler okur. QA export tek bölüm istendiğinde üç bölümün raporunu hesaplıyor. Büyük CRM geçmişi ve CSV/PDF çıktısı bellekte toplanıyor. Faz 4’te sayfalama, Faz 6’da streaming ve rapor bölümünü tek sorguya düşürme ölçülmeli.
- 305 indeks içinde indeks adını kaldırıp tam CREATE INDEX tanımını karşılaştırınca birebir aynı çift bulunmadı. FK tek sütun indeksleri ile sol ön eki aynı olan bileşik indeksler farklı sorgulara hizmet edebilir. Örneğin activity fırsat FK’si ve (fırsat, zaman, id) geçmiş taraması. UNIQUE/FK/constraint destek indeksleri dahil. Kullanım sayacı ve temsilî yazma maliyeti görülmeden indeks kaldırılmadı.
- Üye/gün ve tahsis toplamında üst satır, arşiv yarışında eski/yeni proje UUID sırası, yayın kapısında aday/build bağlamı kullanılır. Kilitler içinde uzak sağlayıcı çağrısı görülmedi. Dar eşzamanlı testler geçti. Yoğun karma işlemlerde bekleme, deadlock, p95/p99 ve transaction süre dağılımı ölçülmeyi bekliyor. NFR-01–04 için rol/işlem karışımı, veri hacmi ve kabul eşiğini belirleyip aynı planları yeniden karşılaştırın.

## Tekrar doğrulama ve kurtarma

Proje kökünde yerel .env kullanılır. Normal test komutu Django’nun test_studio_management hedefini seçer. Kalıcı veriyi korumak için demo veya ters migration komutlarını geliştirme DB’si seçiliyken çalıştırmayın.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py showmigrations
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py test --keepdb --noinput
git status --short --branch
git rev-parse HEAD phase-3-complete
```

Kurtarma tatbikatı için DBA ayrı hedef ve roller hazırlamalı. DPAPI arşivini aynı kullanıcı güvenlik bağlamında çözerek hedefte pg_restore --exit-on-error ile yüklemeli. Eklenti, migration grafiği, ilişki/kısıt envanteri, satır parmak izleri ve salt okunur rapor/giriş denetimleri karşılaştırılmalı. Geri yükleme süresi ve kurtarma noktasını kaydedip günlük yedek ve hata alarmını ayrı doğrulayın. Bu fazdaki arşiv okuma denemesi tam restore kabulü sağlamaz.

## Faz 4’e geçiş

Proje, görev, maliyet, kapasite, ticari, yayın, QA, varlık ve satış ekranları için servis temeli hazır. Açık ürün kararlarına bağlı akışlarda karar alınana kadar mevcut davranış görünür kılınmalı. Tam üretim hazırlığı için TLS/çerezler, gizlilik ve lisans politikası, harici erişim iptali, izlenebilir bildirim teslimi, yük ve kurtarma tatbikatları açık.

[188 satırlık matris](requirements-matrix.md) · [Açıklar ve oranlar](requirements-gap-analysis.md) · [Rol ve güvenlik](security-audit-report.md) · [PostgreSQL](database-integrity-report.md) · [Entegrasyon](integration-test-report.md) · [V3 kararları](v3-decision-register.md) · [22 ekranlık envanter](frontend-readiness.md)
