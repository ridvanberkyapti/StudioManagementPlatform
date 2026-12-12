# Django arayüz mimarisi

## Faz 4C · Ticari projeksiyonlar

`contracts/urls.py` dört iş akışını ve müşteri alanını ortak kabuğa bağlar. `contracts/workspace.py` liste ve nesne kapsamını üretir. HTML tablolarına projeksiyonlar, seçme alanlarına kapsam içindeki kimlik ve etiket çiftleri verilir. Aynı alacak raporu sorgusu HTML sayfalamasını, CSV ve PDF çıktısını besler. Müşteri alanı üç geçerli karar hedefini UNION sorgusunda birleştirir. Bildirim detayında tarayıcı HTML alır, API istemcisi JSON alabilir. Her girişte güncel nesne erişimi denetlenir. [URL ve test eşlemesi](frontend-4c-report.md)

## Faz 4B · Okuma, form ve rapor

`core/work_urls.py` Core ve Costing yollarını tek Django URL alanına bağlar. Alan sorguları `core/work_queries.py` ve `costing/work_queries.py` içinde yetkili proje ve etkin üyelikten türetilir. `screen` oturumu ve rolü denetler. `posted` çalışma alanı ve UUID istek anahtarı taşıyan doğrulanmış formu alır. Başarılı işlem gerçek hedefe yönlenir. Bilinen kısıt hataları formda gösterilir. Kritik onay ve iade mevcut Costing servisinin audit ve idempotency transaction’ını kullanır. Taslak ve planlama için `save_once` aynı isteğin iş etkisini tekilleştirir. Bildirim tesliminin sınırları backend belgesindedir.

Liste filtreleri sıralama anahtarlarını izin listesinden alır, ORM veya parametreli SQL ile sunucuda uygular. Sayfa nesnesinden şablona yalnız gezinme bilgileri geçer. Yetkisiz finans alanları satır verisine dahil edilmez. AQ-01 seçili projeyi denetler. AQ-02 seçili haftayı ve üye/yönetici kapsamını korur. Dışa aktarım ilgili rapor servisini yeniden çağırır. [Ekran başına yol, servis ve kabul](frontend-readiness.md)

## İstek ve kapsam

Django oturumu kimliği sağlar. `core/shell.py` her istekte etkin kullanıcı üyeliklerini organizasyonla birlikte getirir. Seçili kimliği yeniden listeyle eşleştirir. Seçim geçersizleşmişse kalan ilk etkin üyeliğe geçer. Etkin üyelik yoksa panel bilgi mesajı gösterir ve veri sorgulamaz. Organizasyon değişimi CSRF korumalı POST ve `require_membership` ile çalışır.

`core/views.py` panel için `workspace_summary`, bildirim kutusu için etkin üyeye ve organizasyona bağlı sorgu, bileşen rehberi için admin kontrolü kullanır. Navigasyon, izin verilen çalışan özetleri ve gelecek ekranları ayırır. Core ve Costing menüleri adlandırılmış Django yollarını açar. Gelecek ekran adı tıklanamaz. Profil menüsünden yönetici bileşen rehberine erişir.

| Katman | Giriş noktası | Sorumluluk |
| --- | --- | --- |
| Belge | `templates/base.html` | İlk boyamadan önce tema, yerel Bootstrap yardımcıları, simgeler, ortak CSS/JS |
| Giriş | `templates/home.html` | Ayrı giriş düzeni, CSRF, Canvas, parola görünürlüğü |
| Çalışma alanı | `templates/shell.html`, `templates/shell/` | Header, sidebar, profil, organizasyon menüsü, mesajlar, odak hedefi |
| Roller | `core/dashboard.py`, `templates/dashboard.html`, `templates/dashboard/role_sections.html` | İzinli ve sınırlı veri, yerel hafta, rolün ihtiyaçlarına göre okunabilir özet |
| Bileşenler | `templates/ui/`, `core/forms.py`, `core/static/workspace.css` | Django alanları, liste, metrik, gezinme ve geri bildirim |
| Etkileşim | `core/static/studio.js`, `core/static/workspace.js` | Mevcut tema ve menü tercihi, üst çubuk ölçümü, onay ve klavye davranışı |

## Yeni bir sayfanın bağlanması

View içinde oturumu ve üyeliği doğrula. Nesneleri modülün yetkili servisiyle getir. `shell_context(request, page)` ile dönen bilgileri sayfa bağlamında tut. Şablonda `shell.html` genişletilir. `heading`, `actions`, `breadcrumb` ve `workspace` blokları sayfaya aittir. Şablona tam rapor veya kapsam dışı satır yüklemek yerine servis tarafında sıralama ve sayfalama uygula. Menüye ancak çalışan URL veya gerçek panel bölümü ekle.

## Raporlar ve tarih

AQ-01’in mevcut SQL’i yetkili proje alt sorgusu ile çalıştırılır. Bekleyen ve tarifesiz kayıtların toplamı PostgreSQL pencere toplamıyla satır sınırından önce alınır. AQ-02 aynı hafta/kişi kapsamını korur. Kapasite aşımı sayısı tüm izinli satırları kapsar. İki detay listesi en fazla 12 satırdır. Tarih organizasyonun saat diliminde, hafta pazartesiden hesaplanır.

Açık alacak her kayıtlı fatura kaleminin brüt özgün tutarından aktif ve kaydedilmiş tahsilat tahsislerinin çıkarılmasıyla hesaplanır. Önce tahsisler kalem düzeyinde toplanır. Dövizler ayrı satırdır. CRM aynı yerel gün ve mevcut takip hizmetinin etkin aşama filtresini kullanır. Üye kendi çalışma kayıtlarının sınırlı alanlarını alır. Müşteri kapsamı firma, proje, onaycı ataması ve güncel paylaşım filtresini içerir. Testçinin daveti hem üyeye hem bağlantılı kullanıcıya aittir. Davet başına yanıt sayısı tek sorguda hesaplanır.

## Çalıştırma sınırı

`tools/serve_readonly.py` mevcut geliştirme veritabanını yalnız localhost üzerinde sunar. PostgreSQL bağlantısı salt okunurdur. Oturumlar işlem belleğinde tutulur ve giriş zaman damgası yazımı bu süreçte devre dışıdır. Standart Django çalıştırmasında normal oturum davranışı geçerlidir.

`tools/ui_browser_check.py` test veritabanının adını doğrular, tek işlem içinde sentetik üyelikleri kurar ve yerel WSGI ile gerçek Chrome’u bağlar. Parolalar tek kullanımlıktır, alt sürece standart girdiden iletilir. Çıkışta işlem geri alınır. Bu iki çalışma biçimi ayrı amaçlara hizmet eder.

[Ölçümler ve kabul](frontend-4a-report.md) · [Ekran envanteri](frontend-readiness.md)
