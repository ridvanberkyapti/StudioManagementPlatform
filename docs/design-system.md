# Piksel tasarım sistemi

Piksel’in giriş ekranı stüdyonun görsel kimliğini, çalışma alanı ise günlük işlerin okunabilirliğini taşır. Girişteki Canvas, sabit tohumla çizilen oyun adaları ve Segoe UI tipografisi Faz 2D etiketinden gelen arayüzle aynı çizgiyi sürdürür. Faz 4A panel görüntülerinde yeni içerik aynı başlık, yüzey ve satır düzenine yerleşir.

## Renk ve tipografi

| Token | Açık | Koyu | Kullanım |
| --- | --- | --- | --- |
| `--bg` | #F7F8FA | #151619 | Çalışma alanı |
| `--surface` | #FFFFFF | #202126 | Menü, form, tablo, kart |
| `--ink` | #20232B | #F1F2F4 | İçerik ve başlık |
| `--muted` | #737784 | #A1A1AA | Özgün ikincil metin |
| `--line` | #E4E5EA | #303139 | Kontrol ve satır sınırı |
| `--accent` | #6953C4 | #A99AF5 | Odak, seçili durum, bağlantı |
| `--soft` | #EFECFA | #302B41 | Rozet ve aktif menü yüzeyi |
| `--danger` | #A83743 | #FFABB2 | Kritik işlem |
| `--success` | #256641 | #8FD8AB | İşlem sonucu |

Çalışma alanında açık temanın küçük ikincil metni #6C707B kullanır. Sayfa zemininde kontrastı yaklaşık 4,66:1’dir. Açık ve koyu tema rozetlerinin metin/yüzey oranı sırasıyla 4,97:1 ve 5,58:1’dir. Bu ölçümler seçili renk çiftlerine aittir. Tüm sistem için erişilebilirlik sertifikasyonu yapılmadı.

Girişte taban yazı 15 px, çalışma alanında 14 px, sayfa başlığı 27 px ve panel başlığı 16 px’tir. Dar aralık 8 px, standart düğme yüksekliği en az 36 px, yüzey köşeleri 9 px’tir. İkonlar mevcut yerel sembol listesinden seçilir. Yalnız ikonla çalışan düğmelere işlem adı verilir.

## Davranış

- Girişte kayıtlı tercih yoksa açık tema uygulanır. `piksel-theme` için light, dark veya system saklanır. İlk satır içi script stil dosyasından önce kök temayı seçer. Sistem modunda işletim sistemi değişiklikleri izlenir.
- Masaüstü menüsü 248/68 px arasında geçer ve tercihi `piksel-nav` anahtarında tutar. En çok 730 px genişlikte aynı düğme mobil menüyü açar. Üst çubuk ölçümü değişince menü başlangıcı güncellenir.
- Veri yokken kısa bir cümle, eksik ölçümde uzun çizgi, hesaplanmış sıfırda sayı gösterilir. Finans ekranlarında tutar ve birim aynı satırda veya açıkça belirtilen sütun/kart kapsamında okunur. Durum rozetleri metin taşır.
- Form hatası alanla ilişkilendirilir. Başarı mesajı durum alanında, hata uyarı alanında okunur. Onayda ilk odak Vazgeç düğmesine gider. Esc ile kapanır ve odak kaynağına döner.
- Ana içeriğe geçiş, görünür klavye odağı, doğal HTML kontrolleri ve azaltılmış hareket tercihi tasarımın parçasıdır. Dar ekranda geniş tablo kendi bölgesinde kaydırılır.

[Çalışan bileşenler](frontend-component-library.md) · [Gerçek ekranlar](frontend-4a-report.md)

## Faz 7A · Çalışma alanı

Aktif stüdyo adı üst menüde seçili üyelikten gelir. Yan menüde rol süzgecinden geçen bağlantılar gruplandırılır. Aktif ekranın grubu açık başlar. Daraltılmış görünümde grup simgesini seçmek menüyü genişletir. Proje minyatürleri kimliğe göre çizilir ve aynı proje için sabit kalır. Bunlar dekoratiftir. Proje ilerlemesi veya performansı ifade etmez.

Dashboard’da halka dilimlerinin yanındaki sayı ve durum metni, proje listesini aynı duruma göre açar. Haftalık grafikte plan ve kapasite saatleri sayıyla da okunur. Uyarılar öncelik sırasıyla listelenir. Bildirimlerin ayrı bir giriş noktası vardır. Geniş tablolar kendi alanında, dar ekranlardaki proje sekmeleri yatay kaydırılır.

[Genel bakış · açık tema](frontend-7a/genel-bakis.png) · [Proje detayı · koyu tema](frontend-7a/proje-detayi.png) · [Mobil genel bakış](frontend-7a/mobil.png)
