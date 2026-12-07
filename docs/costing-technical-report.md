# Faz 2B teknik raporu · Maliyet ve ekip kapasitesi

**ESOGÜ Bilgisayar Mühendisliği · VTYS · Grup B-7 · 6 Aralık 2026**

PostgreSQL 17.12 üzerindeki kalıcı `studio_management` veritabanında beş yeni tablo, bir karar görünümü, bir onay procedure'ü ve dokuz trigger çalışmaktadır. Core ve Common ile birlikte 18 mantıksal iş tablosu vardır. SQL görünümü tablo sayımına dahil edilmez. Bu aşamanın giriş noktaları Django servisleridir. [Gereksinim ve test eşleştirmesi](requirements-traceability.md)

## Veri modeli

| Tablo | Birim ve kapsam | PostgreSQL kuralı |
| --- | --- | --- |
| cost_rates | Bir üyenin baz para birimindeki saatlik tarifesi | `valid_from < valid_to` veya açık bitiş. Aynı üyede çakışmayan dönemler. |
| time_entries | Üye, proje, opsiyonel görev, gün ve dakika | 1–1440 dakika, günlük toplam sınırı, görev için aynı organizasyon ve proje FK'si, kontrollü durum ve snapshot. |
| expenses | Projede oluşan dış gider, özgün döviz ve kur kanıtı | İzinli dış gider türü, negatif olmayan tutar ve pozitif kur. Baz tutar PostgreSQL tarafından saklanan hesaplanmış sütun. |
| capacity_weeks | Üyenin pazartesi başlayan haftadaki kapasitesi | UNIQUE(member,week), negatif olmayan NUMERIC(7,2) saat. |
| allocations | Üyenin bir projeye haftalık ataması | UNIQUE(member,project,week), pazartesi ve saat kontrolleri, aşımda yetkili gerekçe. |

Her tablo UUID anahtar, zaman dilimli `created_at/updated_at` ve zorunlu organizasyon FK'si taşır. Beş tabloda toplam 11 bileşik FK, üye, yönetici, proje ve görev bağlantılarının kapsamını korur. Para NUMERIC(18,2), kur NUMERIC(18,6) olarak saklanır. Gider ve tarifede PostgreSQL'in özel NaN sayısı da reddedilir. [ORM modelleri](../costing/models.py) · [Fiziksel kısıtlar](../costing/migrations/sql/constraints.sql)

### Tarife ve eşzamanlı toplam

```sql
ALTER TABLE cost_rates ADD CONSTRAINT rate_member_period_excl
    EXCLUDE USING gist (member_id WITH =, daterange(valid_from, valid_to, '[)') WITH &&);
```

Bitiş günü sonraki tarifenin ilk günü olabilir. NULL bitiş geleceğe açıktır. `btree_gist` UUID eşitliğini aynı GiST kısıtında tarih aralığı çakışmasıyla birleştirir. Eklenti yönetici tarafından geliştirme ve test veritabanlarına ayrı ayrı kuruldu.

Günlük süre için trigger, INSERT veya UPDATE sırasında önce üye satırına etkisiz bir UPDATE yapar. Bu satır henüz o gün hiç zaman kaydı yokken de bulunur. Sonra aynı üyenin aynı gündeki diğer satırlarının dakikalarını toplar. Mevcut satır kendi eski değeriyle iki kez sayılmaz. Tüm durumlar toplama dahildir. Geri alma kilidi ve satır değişikliğini birlikte serbest bırakır. Aynı üyenin farklı haftalarındaki işlemlerin de sıraya girmesi bu basit tasarımın maliyetidir. Daha yüksek izolasyon veya kilitlenme durumunda PostgreSQL transaction'ı iptal edebilir. Böyle bir sonuçta işlemin tamamı yeniden başlatılmalıdır. [Çalışan trigger SQL'i](../costing/migrations/sql/guards.sql)

### Zaman kaydı, onay ve düzeltme

`save_time` çalışanın kendi projesinde taslak açar. `submit_time` taslak veya iade edilmiş kaydı gönderir. Yönetici, gönderilmiş kaydı onaylar veya gerekçeyle iade eder. Tarife **çalışmanın ait olduğu tarihe göre, onay sırasında** seçilir. Saatlik tutar ve hesaplanan toplam yazıldıktan sonra tarifenin değişmesi geçmiş maliyeti etkilemez.

```sql
CREATE PROCEDURE costing_approve_time(p_org uuid, p_actor uuid, p_entry uuid, p_request text)
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO costing_decisions(org,actor,target,action,request_key)
      VALUES(p_org,p_actor,p_entry,'time.approve',p_request);
END
$$;
```

Django'nun kullandığı parametreli çağrı:

```python
cursor.execute("CALL costing_approve_time(%s,%s,%s,%s)", [org, actor.pk, target_id, request_id])
```

Karar görünümündeki INSTEAD OF INSERT trigger'ı hem procedure hem diğer mali kararlar için aynı doğrulamaları çalıştırır. Aktif kullanıcı/üyelik ve rol sorgulanır. Zaman kararında admin veya projenin sorumlu yöneticisi, gider kararında admin veya finance gerekir. Hedef satır `FOR UPDATE` ile alınır. Geçerli tarife yoksa kayıt gönderilmiş durumda kalır. Snapshot hesabı:

```sql
cost_base = round(minutes * rate / 60, 2)
```

Onaylı satırdaki normal UPDATE ve DELETE reddedilir. FR-32 için desteklenen düzeltme, gerekçeli dakika değişikliğidir. Aynı günün 1440 sınırı tekrar uygulanır. Toplam **eski saatlik snapshot** üzerinden hesaplanır. Eski ve yeni satır, aktör, gerekçe ve istek anahtarı append-only audit tablosunda kalır. Tarih, üye veya proje değişikliğinin tarihsel maliyet ve erişim üzerindeki etkisi ayrıca tasarlanmalıdır. [Tam karar ve audit SQL'i](../costing/migrations/sql/workflow.sql)

### Transaction, yetki ve bildirim

1. `decide`, kullanıcıdan üyeliği çözüp hedef projenin kapsamını doğrular. İşlem metni kontrollü listedendir. SQL komutları kullanıcı girdilerini parametre olarak alır.
2. PostgreSQL mevcut `idempotency_records` tablosunun aktör + işlem + istek anahtarını kullanır. Kararın hedefi, gerekçesi ve düzeltme dakikalarından hesaplanan SHA-256 ile içerik karşılaştırılır. Tamamlanmış aynı istekte kaydedilmiş yanıt döner. Farklı içerik reddedilir.
3. İş satırı, JSON önce/sonra içeren audit olayı ve tekrar yanıtı tek transaction'da yazılır. İşlem başarısızsa üçünün de etkisi geri alınır.
4. Django `on_commit`, başarılı onay veya iade için olay UUID'si ile tekil bildirim açar. Aynı isteğin tekrarı eksik bildirimi tamamlayabilir. Commit sonrası süreç kapanırsa teslimin kendiliğinden tekrarlanması için ayrı bir outbox çalışanı gerekir. Bu sürümde otomatik teslim garantisi yoktur.

Normal SQL güncellemeleri için durum koruması tablo trigger'larındadır. Mali kararın yetki ve audit denetimi görünüm trigger'ında da bulunur. Uygulama kullanıcıları Django üzerinden kimlik doğrular. Aynı PostgreSQL şema sahibi hesabını elinde tutan bir istemci son kullanıcı kimliğini temsil eden güvenilir bir sınır oluşturmaz. Salt SQL procedure çağrısı veriyi ve audit'i commit edebilir, Django'nun bildirim callback'ini çalıştırmaz. [Servis kodu](../costing/services.py)

| SQLSTATE | Anlam ve kullanıcıya yansıması |
| --- | --- |
| 23P01 | Tarife dönemleri çakışıyor. |
| 23514 | Durum, günlük dakika, zorunlu gerekçe, kilitli döviz veya haftalık plan kuralı ihlal edildi. |
| 23503 / 23505 | İlişki kapsamı yanlış veya benzersiz anahtar tekrarlandı. |
| 42501 | Aktif üyelik ve proje/rol yetkisi işlemi kapsamıyor. |
| 22023 | Farklı içerikle yeniden kullanılan istek anahtarı veya geçersiz karar girdisi. |

### Dış gider ve kalıcı döviz kilidi

Giderin oluşma tarihi ve manuel kurun tarihi/kaynağı ayrı alanlardır. Baz tutar `amount_original * fx_rate` çarpımının NUMERIC(18,2) karşılığıdır. Taslak gider düzenlenebilir. Taslak veya onaylı gider gerekçeyle void yapılabilir. Void son durumdur. Onaylı giderin mali alanları korunur. İşçilik için maliyet kaynağı onaylı zaman kayıtlarıdır. Gider türü kontrollü listeden seçilir. Bir kullanıcının yanlış sınıflandırdığı gerçek dünya harcamasının içeriği veritabanından bağımsız olarak doğrulanamaz.

İlk tarife, zaman kaydı veya gider, organizasyon satırındaki `currency_locked_at` işaretini aynı transaction'da yazar. İlk satırın sonradan silinmesi kilidi kaldırmaz. Gelecekte sözleşme ve ödeme tabloları bağımsız ilk mali kayıt oluşturduklarında bu mekanizmaya bağlanmalıdır.

### Haftalık kapasite

Atamanın toplamı tüm projeler üzerinden kontrol edilir. Kapasite biliniyor ve aşılacaksa yeni/değişen atamada gerekçe ve yetkili yönetici aranır. Aynı üyeye eşzamanlı plan yazan işlemler üye satırında sıralanır. Kapasitesi bulunmayan hafta planlanabilir ve raporda bilinmeyen kapasite olarak görünür. Sonradan mevcut planın altına kapasite tanımlanacaksa önce plan düzenlenir. Kurum genelindeki kapasiteyi admin, proje atamasını admin veya o projenin yöneticisi yönetir.

## Raporların SQL yapısı ve gerçek sonuçları

**AQ-01** yetkili projeleri seçer, işçiliği ve dış gideri iki ayrı CTE'de proje bazında toplar, sonra bu sonuçları birleştirir. İki onaylı çalışma ve iki onaylı giderin birleşiminden dört maliyet satırı türemez. Bekleyen toplamı onaylı olmayan satırları, onay kuyruğu yalnız submitted satırlarını sayar. Eksik tarife çalışma gününe göre hesaplanır. Kalan tahmini maliyet proje kaydındaki ayrı tahmindir. [Tam ve çalıştırılan AQ-01 SQL'i](../costing/sql/aq01.sql)

```sql
SELECT *, labor+expenses AS actual, budget_base-labor-expenses AS remaining_budget
FROM amounts ORDER BY code, id
```

`test_studio_management` üzerinde demo iki kez çalıştırıldı. Aşağıdaki sonuçlar servislerden SQL ile okundu. Bu ölçüm sonunda demo transaction'ı geri alındı. Tutarlar TRY cinsindendir.

| Proje | Onaylı işçilik | Onaylı gider | Gerçekleşen | Bütçe | Kalan bütçe | Kalan tahmini maliyet | Bekleyen / onay kuyruğu / eksik tarifeli |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| DEMO-COST | 240,00 | 60,00 | 300,00 | 1.000,00 | 700,00 | 210,00 | 1 / 1 / 1 |
| DEMO-2A | 0 | 0 | 0 | NULL | NULL | NULL | 0 / 0 / 0 |

Elle kontrol: 90 ve 30 dakika, saatlik 120 TRY ile 180 + 60 TRY yapar. 10 ve 5 EUR dış gider, 4,000000 kurla 40 + 20 TRY yapar. 1.000 − 240 − 60 = 700 TRY. Tarifeden önceki güne ait 20 dakika gönderilmiş durumdadır.

**AQ-02** çalışanları, haftalık atama toplamını ve o hafta vadesi gelen iptal edilmemiş görevlerin tahmini dakikalarını ayrı kümelerde hesaplar. Görev dakikaları bilgi sütunudur. Aşım ve doluluk yalnız atama saatlerine dayanır. Kapasite bilinmiyorsa boş saat, aşım ve yüzde NULL olur. Sıfır kapasitede yüzde NULL olur. Üye kendi satırını görür. Proje yöneticisine kapsamındaki atamalar gösterilir. Görünmeyen projelerde atama varsa kısmi toplam işaretlenir ve bundan kuruluş geneli doluluk türetilmez. [Tam ve çalıştırılan AQ-02 SQL'i](../costing/sql/aq02.sql)

| Çalışan | Hafta | Kapasite | Plan | Boş | Aşım | Doluluk | Yönetici gerekçesi |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Demo Member | 02.11.2026 | 30,00 sa | 35,00 sa | 0 sa | 5,00 sa | %116,67 | Sentetik teslim haftasında yönetici onayı |

Elle kontrol: iki projeye verilen 20 + 15 saat, kapasiteyi 5 saat aşar. Demo ölçümünde o haftaya ait görev tahmini NULL idi. Otomatik test ayrıca 120 dakikalık bir görev verdi ve planın yine 35 saat kaldığını doğruladı.

## Kabul ve tekrar üretme

- Kalıcı şema ve procedure kimliği `pg_tables`, `pg_constraint`, `pg_trigger`, `pg_proc` ve `pg_language` ile incelendi. `costing_approve_time` için `prokind='p'` ve `lanname='plpgsql'` döndü. Django fark veya bekleyen migration bildirmedi.
- PostgreSQL test komutu `python manage.py test --keepdb --noinput`: **35/35 başarılı**. Önceki 16 test korundu. [14 servis ve veri bütünlüğü testi](../costing/tests.py) · [5 eşzamanlılık testi](../costing/test_concurrency.py)
- Yarış testlerinde iki farklı backend PID'si doğrulandı. Çakışan açık uçlu tarifelerde bir commit ve bir 23P01 gözlendi. Günlük INSERT/INSERT, UPDATE/UPDATE, INSERT/UPDATE ve iki projeye eşzamanlı atama senaryolarının her birinde bir commit ve bir 23514 gözlendi.
- Tarife yokluğu, farklı payload ile tekrar, yetkisiz doğrudan CALL, mevcut onaylı satırı düzenleme/silme, eksik iade/iptal gerekçesi, negatif tutar, hatalı pazartesi ve tekrar eden hafta anahtarları için hata yolları sınandı. Dış transaction'ın geri alınması durumunda audit, idempotency yanıtı, onay ve bildirim kalmadı.
- Gerçek çalışma gününün hangi saat diliminde oluştuğunu istemci belirleyip servise bir tarih verir. Düzeltme kapsamı, gider sınıfları ve gelecekteki döviz kilidi bağlantıları V3.0 karar kaydındadır. [Kurulum ve demo adımları](../README.md) · [V3.0 alan sözlüğü](requirements-traceability.md)

## Ek A · AQ-01 sorgusunun tamamı

```sql
WITH scope AS (
    SELECT id, code, budget_base, remaining_estimate_base FROM projects
    WHERE organization_id = %(org)s AND id = ANY(%(projects)s::uuid[])
), work AS (
    SELECT t.project_id,
        sum(t.cost_base) FILTER (WHERE t.status = 'approved') AS labor,
        count(*) FILTER (WHERE t.status <> 'approved') AS pending_entries,
        count(*) FILTER (WHERE t.status = 'submitted') AS awaiting_approval,
        count(*) FILTER (WHERE t.status <> 'approved' AND NOT EXISTS (
            SELECT 1 FROM cost_rates r WHERE r.member_id=t.member_id
            AND daterange(r.valid_from,r.valid_to,'[)') @> t.work_date
        )) AS missing_rate_entries
    FROM time_entries t JOIN scope s ON s.id=t.project_id
    GROUP BY t.project_id
), external AS (
    SELECT e.project_id, sum(e.amount_base) AS expenses
    FROM expenses e JOIN scope s ON s.id=e.project_id
    WHERE e.status='approved' GROUP BY e.project_id
), amounts AS (
    SELECT s.*, coalesce(w.labor,0) AS labor, coalesce(e.expenses,0) AS expenses,
           coalesce(w.pending_entries,0) AS pending_entries, coalesce(w.awaiting_approval,0) AS awaiting_approval,
           coalesce(w.missing_rate_entries,0) AS missing_rate_entries
    FROM scope s LEFT JOIN work w ON s.id=w.project_id LEFT JOIN external e ON s.id=e.project_id
)
SELECT *, labor+expenses AS actual, budget_base-labor-expenses AS remaining_budget
FROM amounts ORDER BY code, id
```

## Ek B · AQ-02 sorgusunun tamamı

```sql
WITH staff AS (
    SELECT m.id, u.full_name FROM memberships m JOIN users u ON u.id=m.user_id
    WHERE m.organization_id=%(org)s AND m.role NOT IN ('tester','client')
      AND (%(self)s::uuid IS NULL OR m.id=%(self)s)
      AND (%(manager)s::uuid IS NULL OR EXISTS (
          SELECT 1 FROM projects p WHERE p.manager_member_id=%(manager)s AND
            (m.id=p.manager_member_id OR EXISTS (
                SELECT 1 FROM project_members pm WHERE pm.member_id=m.id AND pm.project_id=p.id
            ))
      ))
), plan AS (
    SELECT a.member_id, sum(a.planned_hours) FILTER (
               WHERE %(manager)s::uuid IS NULL OR p.manager_member_id=%(manager)s
           ) AS planned,
           bool_or(%(manager)s::uuid IS NOT NULL AND p.manager_member_id<>%(manager)s) AS partial_scope,
           string_agg(a.override_reason, ' | ' ORDER BY p.code) FILTER (
               WHERE %(manager)s::uuid IS NULL OR p.manager_member_id=%(manager)s
           ) AS override_reasons
    FROM allocations a JOIN staff s ON s.id=a.member_id JOIN projects p ON p.id=a.project_id
    WHERE a.week_start=%(week)s GROUP BY a.member_id
), estimates AS (
    SELECT t.owner_member_id, sum(t.estimate_minutes) AS task_minutes
    FROM tasks t JOIN staff s ON s.id=t.owner_member_id JOIN projects p ON p.id=t.project_id
    WHERE t.due_date >= %(week)s::date AND t.due_date < %(week)s::date+7 AND t.status<>'cancelled'
      AND (%(manager)s::uuid IS NULL OR p.manager_member_id=%(manager)s)
    GROUP BY t.owner_member_id
), totals AS (
    SELECT s.id AS member_id, s.full_name, %(week)s::date AS week_start, c.available_hours,
           coalesce(p.planned,0) AS planned_hours, coalesce(p.partial_scope,false) AS partial_scope,
           p.override_reasons, e.task_minutes
    FROM staff s LEFT JOIN capacity_weeks c ON c.member_id=s.id AND c.week_start=%(week)s
    LEFT JOIN plan p ON p.member_id=s.id LEFT JOIN estimates e ON e.owner_member_id=s.id
)
SELECT *,
    CASE WHEN available_hours IS NOT NULL AND NOT partial_scope THEN greatest(available_hours-planned_hours,0) END AS free_hours,
    CASE WHEN available_hours IS NOT NULL AND NOT partial_scope THEN greatest(planned_hours-available_hours,0) END AS excess_hours,
    CASE WHEN NOT partial_scope THEN round(100*planned_hours/nullif(available_hours,0),2) END AS utilization_pct
FROM totals ORDER BY full_name, member_id
```
