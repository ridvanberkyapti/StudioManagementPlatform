# Piksel bileşen kitaplığı

## Ticari kayıtlar ve müşteri kararları

Sözleşme sürümü, gönderim geçmişi, teklif kalemleri ve ödeme tahsisleri `work/page.html` üzerinden aynı tabloyu ve sayfalamayı kullanır. Sürüm gönderme formu onay penceresinde kapsam ve dövizli toplamı gösterir. Karar formu teslimat için kabul ölçütünü, gönderim numarasını ve açılabilir kanıtları sunar. Tahsis ekranında ödemenin kullanılabilir tutarı ve alacağın açık bakiyesi ayrı alanlardır. Başarıda yönlendirme, geçersiz tutarda forma dönüş ve klavyeyle onay penceresini kapatma Chrome’da sınandı. [Örnek ekranlar](frontend-4c-report.md)

## Core ve Costing işlem bileşenleri

`templates/work/page.html` ortak kabuğu genişletir. Sayfa yolu, bağlam içi eylemler, detay alanları, liste veya form aynı sayfa modelini kullanır. `work/table.html` satır ve bağlantıları `ui/table.html` içinde sunar. Yatay kayma tablo kapsayıcısındadır. `ListFilter` GET parametrelerini doğrular ve sayfa değişiminde filtreleri korur. `CommandForm` her yeni forma istek UUID’si üretir. Zorunlu alan, açıklama ve hata `ui/field.html` içinde, gruplu seçimlerin başlığı `legend` ile gösterilir. Kritik formlar `data-confirm` ve ortak yerel dialog bileşenini kullanır. Kullanıcı Escape ile vazgeçebilir. [Görsel örnekler](frontend-4b-report.md)

Bir modülün form veya liste ekranı `shell.html` şablonunu genişletir. Çalışan örnekler yönetici profilindeki Bileşen rehberi ve tüm etkin üyeliklerin Bildirimler kutusudur. Rehberde örnek formu doğrulamak iş kaydı oluşturmaz.

| Bileşen | Kullanım / sözleşme |
| --- | --- |
| Birincil / ikincil / kritik düğme | `.btn.primary`, `.btn.secondary`, `.btn.danger`. Form dışı eylemde `type="button"`. Normal gönderimde CSRF ve gerçek form eylemi. |
| İkon düğmesi / avatar | `.icon-button` ile erişilebilir ad ve gerekirse `aria-expanded/controls`. Profil için `.avatar`, mevcut semboller için `icon.html`. |
| Metin, textarea, tarih, select, checkbox, radio | `ui/field.html` bir Django BoundField alır. Radio grubu için fieldset/legend, zorunlu işareti ve ilişkili hata kullanılır. Rehber formu tüm türleri gösterir. |
| Arama ve filtre | `.filter-bar` GET formu. `inbox.html` izinli durum, arama ve sıralama parametrelerini işleyen örnektir. |
| Tablo | `ui/table.html` için label, isteğe bağlı hide_caption, columns ve rows blokları. Caption ve scope zorunludur. `ui/inbox_table.html` gerçek veri örneğidir. |
| Sıralama ve sayfalama | Sıralanan başlık `aria-sort` taşır. `ui/pagination.html` Django Page alır. `querystring` filtreleri saklar. Sıralama değişince ilk sayfaya dönülür. |
| Rozet ve durum | `.pill` ve `state_label`. Etiket ve anlam HTML metninde yer alır. |
| Açılır menü ve sekmeler | Header’da yerel details/summary. `ui/tabs.html` için title, url, active içeren tab listesi. Mevcut sekme `aria-current` taşır. |
| Breadcrumb | `shell/breadcrumb.html`, ana görünüm ve geçerli sayfa. Daha derin detayda shell bloğu özelleştirilebilir. |
| Kritik işlem | Shell’de tek `ui/confirmation.html`. POST formuna `data-confirm` sorusu ve `data-confirm-label` eklenir. Yerel dialog açıkken sayfa odak dışıdır. Onay gerçek form gönderimini sürdürür. |
| Hata, başarı ve boş durum | `ui/feedback.html` level/text, `ui/empty.html` text alır. Alan hatalarını Django üretir. View mesajları shell tarafından gösterilir. |
| KPI ve grafik | `ui/kpi.html` için value/label. `ui/chart.html` için label, sayısal maximum, points (label/value), isteğe bağlı unit. Grafik verinin metinsel değerini de sunar. Rehberde alıcının gerçek okunma sayıları kullanılır. |
| Dosya ve sürüm | `ui/file_link.html` sadece sorguda görünürlüğü doğrulanmış URL, etiket ve sürüm alır. Paylaşım kaldırılınca bağlamdan çıkartılır. |
| Bildirim | `ui/notice.html` güncel yetkiyi kontrol eden bilinen nesne hedefine bağlantı verir. Genel panel hedefi taşıyan eski kayıtlar okunabilir metin olarak kalır. |

### Tablo örneği

```django
{% extends "ui/table.html" %}
{% block columns %}<th scope="col">Proje</th>{% endblock %}
{% block rows %}{% for project in projects %}
<tr><td>{{ project.name }}</td></tr>
{% endfor %}{% endblock %}
```

Tablo yalnız izinli ve sıralı sayfayı alır. Kayıt yoksa üst şablon boş durum bileşenini gösterir. Kullanıcı girdileri ve hata metinleri Django’nun varsayılan HTML kaçışından geçer. Bildirim kutusundaki filtre/sıralama sunucuda çalışır, JavaScript gerektirmez.

[Alanlar ve form](../templates/components.html) · [Bileşen kaynakları](../templates/ui/) · [Görsel kanıt](frontend-4a/after/)

## Faz 7A · Özetler, grafikler ve kayıt satırları

- `core/dashboard.py` proje durumlarını yetkili kümeden sayar. Son güncellenen beş proje ve teslim tarihi yakın beş açık görev görüntülenir. Çalışma kaydı onayları yönetilen projelerden gelir. Maliyet toplamı `costing/reports.py` içindeki AQ-01 özetinde finans erişimiyle, önizleme sınırından önce hesaplanır.
- AQ-02, görünür çalışanlar arasından saat verisi bulunan en fazla altı kişiyi grafikte gösterir. Güncel hafta boşsa son kapasite kaydının haftası tarihiyle gösterilir. Bu haftaya geri dönülebilir. Aşım uyarısı güncel haftaya aittir. Eksik kapasite uzun çizgiyle, kısmi plan metinle belirtilir.
- Yönetici ve finansın son aktiviteleri stüdyo denetim kayıtlarının işlem, aktör ve zaman alanlarından gelir. Diğer roller kişisel bildirim geçmişini görür. Kritik uyarılar ayrı listelenir.
- `work/table.html` ve `workspace.js` satırın boş alanında ilk yerel bağlantıyı açar. Satırdaki bağlantılar ayrı klavye hedefleridir. Proje sekmeleri ve üretim, ekip, finans ve ticari işlem bağlantıları mevcut rol ve proje yetkilerine göre oluşturulur.
