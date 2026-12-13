# PostgreSQL bütünlük denetimi

Faz 6A sonundaki alan karşılıkları ve kalıcı şemaya eklenen üç CRM trigger’ı ayrıca belgelenmiştir. [Onaylı veri sözlüğü](phase-6a-data-dictionary.md) · [Faz 6A şema doğrulaması](phase-6a-report.md)

8 Aralık 2026 · PostgreSQL 17.12 · public · studio_management. Katalog, çalışma rolüyle salt okunur oturumda okunmuştur. İş tablolarına ait içerik bu envanterde yer almaz.

| Ölçü | Faz 2E | Faz 3 |
| --- | ---: | ---: |
| İş / fiziksel tablo | 46 / 54 | 46 / 54 |
| Proje / Django migration | 22 / 15 | 25 / 15 |
| Kullanıcı tanımlı trigger (iç FK trigger’ları hariç) | 132 | 186 |
| Eklenti dışı rutin (fonksiyon ve procedure) | 63 | 75 |
| İndeks | 305 | 305 |
| Bekleyen migration | 0 | 0 |

**Kısıtlar.** public şemasında 492 pg_constraint satırı. İş tablolarında 471 satır vardır. Aşağıda FOREIGN KEY (f), PRIMARY KEY (p), CHECK (c), UNIQUE (u), exclusion (x) ve ertelenebilir constraint trigger (t) tipleri sayılmıştır.

| Tür | Tüm şema | İş tabloları |
| --- | ---: | ---: |
| f | 289 | 282 |
| p | 54 | 46 |
| c | 74 | 74 |
| u | 72 | 66 |
| x | 1 | 1 |
| t | 2 | 2 |

Kısmi ve ifade bazlı benzersiz indeksler pg_index envanterindedir. RLS etkin tablo sayısı 0. Uygulama rolü public içindeki 54 tablonun sahibidir. Eklentiler plpgsql ve btree_gist. Tüm kullanıcı trigger’ları etkin. ORM karşılaştırması tüm somut alanların tipini, NULL durumunu, UUID PK ve her ORM FK hedefini sınadı. SQL'in ek kapsam anahtarları ve trigger’ları bu testin dışında katalogdan ayrıca alındı. SQL ile tutulan activities.party_id ve opportunity_materials.build_project_id çapraz firma/proje FK’lerine hizmet eder.

**Kardinalite ve tarihçe.** Organizasyon ve kullanıcı globaldir. Diğer 44 tabloda organizasyon zorunludur. Üye–proje ve ödeme–alacak çoktan çoğa ilişkileri ayrı bağlantı tablolarındadır. Lisans/sürüm eşleşmesi tekil ve commit anında zorunludur. Karar üç hedefin tam birine bağlıdır. Referanslar UUID ve FK ile tutulur. JSONB; olay öncesi/sonrası, tekrar yanıtı ve değişmez gönderim/lisans bağlamı içindir. İş günü/hafta date, olay zamanları timestamptz. Django tarafındaki callable/default değerlerinin çoğu kalıcı DB DEFAULT değildir. Alt envanter DB varsayılanını ayrıca gösterir. Silmede FK ve PROTECT, durum korumaları, gerekçeli ters tahsis ve arşiv kullanılır.

**Finans.** Parasal kolonlarda numeric(18,2), kurda numeric(18,6), haftalık saatlerde kendi ölçeği kullanılır. Model taramasında FloatField yoktur. expenses.amount_base saklanan üretilmiş sütundur. Modelin zorunlu tanımıyla katalogdaki NULL kabulü arasındaki fark costing.0004 ile kapandı. Şema düzeltmesi formülü değiştirmedi. Tarihi maliyet ve kur snapshot’ları onaydan sonra korunur. Aynı üye ve [başlangıç,bitiş) aralığı için GiST exclusion vardır. CALL costing_approve_time yetki, geçiş, çalışma günündeki tarife, geri alma ve audit ile test edildi. 42501 yetki, 23514 kural, 22023 geçersiz parametre/istek çakışması ve 23P01 tarife çakışması ilgili akışlarda kullanılan kodlardır.

**Arşiv.** core.0006 geçişi ve proje anahtarını doğrudan veya üst kayıttan alan 26 tabloda INSERT/UPDATE korumasını ekler. Eski ve yeni projeler UUID sırasıyla FOR SHARE kilitlenir. core.0007, proje ile aynı 26 tabloda DELETE için geçmiş koruması ekler. Projeye bağlı olmayan dosyanın NULL project_id değeri genel arşiv anlamına gelmez. Paylaşılan kullanıcı ve firma tarihçesi, sırf projelerden biri arşivlendiği için tüm organizasyonda kilitlenmez. Dar kapsamlı QA veri maskeleme ve finans düzeltme kararları [karar kaydında](v3-decision-register.md).

**Geri dönüş ve veri koruması.** core.0006 ve costing.0004 ters/ileri denendi. Devam koşusunda core.0007 de 0006 hedefi üzerinden ters/ileri denendi. Bu denemelerin hedefi test_studio_management idi. Kalıcı ortam her iki uygulamada önce DPAPI CurrentUser ile şifreli custom-format yedeklendi. İlk arşiv pre-phase-3-20261207-211417.dump.dpapi, son arşiv pre-archive-guard-20261208-072723.dump.dpapi. İkisi de yerel kullanıcı profilinin StudioManagementPlatform/backups dizininde. Son arşiv çözülerek kaynak baytlarıyla karşılaştırıldı ve pg_restore ile tamamen okundu. Migration öncesi ve sonrasında UUID sıralı satır içerik özeti ile adetler 46/46 tabloda eşitti. Kalıcı ortamda geri dönüş ve izole tam restore yapılmadı.

## Uygulanan proje migration’ları

- **assets** · `0001_initial`, `0002_rules`
- **common** · `0001_phase_2a`, `0002_scoped_relations_and_audit`, `0003_release_qa_schema`
- **contracts** · `0001_commercial_schema`, `0002_commercial_rules`, `0003_release_qa_schema`
- **core** · `0001_initial`, `0002_phase_2a`, `0003_scoped_relations`, `0004_costing_foundation`, `0005_commercial_schema`, `0006_project_lifecycle`, `0007_archived_history`
- **costing** · `0001_costing_foundation`, `0002_costing_rules`, `0003_decision_fields`, `0004_generated_amount_required`
- **crm** · `0001_initial`, `0002_rules`
- **qa** · `0001_release_qa_schema`, `0002_release_qa_schema`, `0003_release_qa_rules`
- **releases** · `0001_release_qa_schema`

## Katalog sözlüğü

Her başlıkta fiziksel sütun, kısıt, trigger ve indeksler birlikte verilmiştir. Teknik Django tabloları özet sayımlara dahildir.

### organizations · core.Organization

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
name character varying(255) NOT NULL
base_currency character varying(3) NOT NULL
timezone character varying(64) NOT NULL
currency_locked_at timestamp with time zone NULL
```

- `organizations_pkey` · PRIMARY KEY (id)

**Trigger** · `protect_currency → costing_guard_currency`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX organizations_pkey ON public.organizations USING btree (id);
```

### users · core.User

```sql
last_login timestamp with time zone NULL
is_superuser boolean NOT NULL
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
full_name character varying(255) NOT NULL
email character varying(254) NOT NULL
password_hash character varying(128) NOT NULL
is_active boolean NOT NULL
```

- `users_email_key` · UNIQUE (email)
- `users_pkey` · PRIMARY KEY (id)

**Trigger** · Yok.

**İndeks tanımları**

```sql
CREATE INDEX users_email_0ea73cca_like ON public.users USING btree (email varchar_pattern_ops);
CREATE UNIQUE INDEX users_email_key ON public.users USING btree (email);
CREATE UNIQUE INDEX users_email_lower_unique ON public.users USING btree (lower((email)::text));
CREATE UNIQUE INDEX users_pkey ON public.users USING btree (id);
```

### parties · core.Party

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
name character varying(255) NOT NULL
kind character varying(16) NOT NULL
website character varying(200) NULL
tax_ref character varying(128) NULL
active boolean NOT NULL
organization_id uuid NOT NULL
```

- `parties_organization_id_c0557b8d_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `parties_pkey` · PRIMARY KEY (id)
- `party_kind_ck` · CHECK (((kind)::text = ANY ((ARRAY['client'::character varying, 'publisher'::character varying, 'supplier'::character varying, 'studio'::character varying, 'other'::character varying])::text[])))
- `party_org_id_uq` · UNIQUE (organization_id, id)

**Trigger** · `asset_owner_kind_check → asset_owner_kind_check`.

**İndeks tanımları**

```sql
CREATE INDEX parties_organization_id_c0557b8d ON public.parties USING btree (organization_id);
CREATE UNIQUE INDEX parties_pkey ON public.parties USING btree (id);
CREATE UNIQUE INDEX party_org_id_uq ON public.parties USING btree (organization_id, id);
```

### memberships · core.Membership

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
role character varying(20) NOT NULL
active boolean NOT NULL
organization_id uuid NOT NULL
user_id uuid NOT NULL
client_party_id uuid NULL
```

- `membership_client_party_ck` · CHECK (((NOT ((role)::text = 'client'::text)) OR (client_party_id IS NOT NULL)))
- `membership_id_role_uq` · UNIQUE (id, role)
- `membership_org_id_uq` · UNIQUE (organization_id, id)
- `membership_org_user_uq` · UNIQUE (organization_id, user_id)
- `membership_role_ck` · CHECK (((role)::text = ANY ((ARRAY['admin'::character varying, 'finance'::character varying, 'project_manager'::character varying, 'member'::character varying, 'sales'::character varying, 'client'::character varying, 'tester'::character varying])::text[])))
- `memberships_client_party_id_0892ef8c_fk_parties_id` · FOREIGN KEY (client_party_id) REFERENCES parties(id) DEFERRABLE INITIALLY DEFERRED
- `memberships_client_party_org_fk` · FOREIGN KEY (organization_id, client_party_id) REFERENCES parties(organization_id, id)
- `memberships_organization_id_87960889_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `memberships_pkey` · PRIMARY KEY (id)
- `memberships_user_id_5a99f855_fk_users_id` · FOREIGN KEY (user_id) REFERENCES users(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · Yok.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX membership_id_role_uq ON public.memberships USING btree (id, role);
CREATE UNIQUE INDEX membership_org_id_uq ON public.memberships USING btree (organization_id, id);
CREATE UNIQUE INDEX membership_org_user_uq ON public.memberships USING btree (organization_id, user_id);
CREATE INDEX memberships_client_party_id_0892ef8c ON public.memberships USING btree (client_party_id);
CREATE INDEX memberships_organization_id_87960889 ON public.memberships USING btree (organization_id);
CREATE UNIQUE INDEX memberships_pkey ON public.memberships USING btree (id);
CREATE INDEX memberships_user_id_5a99f855 ON public.memberships USING btree (user_id);
```

### contacts · core.Contact

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
name character varying(255) NOT NULL
email character varying(254) NULL
phone character varying(64) NULL
linked_user_id uuid NULL
organization_id uuid NOT NULL
party_id uuid NOT NULL
```

- `contacts_linked_user_id_353ac41b_fk_users_id` · FOREIGN KEY (linked_user_id) REFERENCES users(id) DEFERRABLE INITIALLY DEFERRED
- `contacts_organization_id_1ed22b20_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `contacts_party_id_ba26b37d_fk_parties_id` · FOREIGN KEY (party_id) REFERENCES parties(id) DEFERRABLE INITIALLY DEFERRED
- `contacts_party_org_fk` · FOREIGN KEY (organization_id, party_id) REFERENCES parties(organization_id, id)
- `contacts_pkey` · PRIMARY KEY (id)
- `crm_contact_party_key` · UNIQUE (party_id, id)
- `rd_contacts_scope` · UNIQUE (organization_id, id)

**Trigger** · Yok.

**İndeks tanımları**

```sql
CREATE INDEX contacts_linked_user_id_353ac41b ON public.contacts USING btree (linked_user_id);
CREATE INDEX contacts_organization_id_1ed22b20 ON public.contacts USING btree (organization_id);
CREATE INDEX contacts_party_id_ba26b37d ON public.contacts USING btree (party_id);
CREATE UNIQUE INDEX contacts_pkey ON public.contacts USING btree (id);
CREATE UNIQUE INDEX crm_contact_party_key ON public.contacts USING btree (party_id, id);
CREATE UNIQUE INDEX rd_contacts_scope ON public.contacts USING btree (organization_id, id);
```

### projects · core.Project

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
code character varying(64) NOT NULL
name character varying(255) NOT NULL
kind character varying(20) NOT NULL
state character varying(16) NOT NULL
start_date date NULL
target_date date NULL
budget_base numeric(18,2) NULL
remaining_estimate_base numeric(18,2) NULL
client_party_id uuid NULL
manager_member_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `cc_projects_client_party_id_uq` · UNIQUE (organization_id, client_party_id, id)
- `project_budget_ck` · CHECK ((budget_base >= (0)::numeric))
- `project_client_party_ck` · CHECK (((NOT ((kind)::text = 'client_codev'::text)) OR (client_party_id IS NOT NULL)))
- `project_estimate_ck` · CHECK ((remaining_estimate_base >= (0)::numeric))
- `project_kind_ck` · CHECK (((kind)::text = ANY ((ARRAY['owned_mobile'::character varying, 'owned_steam'::character varying, 'client_codev'::character varying])::text[])))
- `project_org_code_uq` · UNIQUE (organization_id, code)
- `project_org_id_uq` · UNIQUE (organization_id, id)
- `project_state_ck` · CHECK (((state)::text = ANY ((ARRAY['idea'::character varying, 'planned'::character varying, 'active'::character varying, 'paused'::character varying, 'completed'::character varying, 'archived'::character varying])::text[])))
- `projects_client_party_id_a23f1940_fk_parties_id` · FOREIGN KEY (client_party_id) REFERENCES parties(id) DEFERRABLE INITIALLY DEFERRED
- `projects_client_party_org_fk` · FOREIGN KEY (organization_id, client_party_id) REFERENCES parties(organization_id, id)
- `projects_manager_member_id_33616e4e_fk_memberships_id` · FOREIGN KEY (manager_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `projects_manager_member_org_fk` · FOREIGN KEY (organization_id, manager_member_id) REFERENCES memberships(organization_id, id)
- `projects_organization_id_47aa5be7_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `projects_pkey` · PRIMARY KEY (id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_project_state → core_project_state`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_projects_client_party_id_uq ON public.projects USING btree (organization_id, client_party_id, id);
CREATE UNIQUE INDEX project_org_code_uq ON public.projects USING btree (organization_id, code);
CREATE UNIQUE INDEX project_org_id_uq ON public.projects USING btree (organization_id, id);
CREATE INDEX projects_client_party_id_a23f1940 ON public.projects USING btree (client_party_id);
CREATE INDEX projects_manager_member_id_33616e4e ON public.projects USING btree (manager_member_id);
CREATE INDEX projects_organization_id_47aa5be7 ON public.projects USING btree (organization_id);
CREATE UNIQUE INDEX projects_pkey ON public.projects USING btree (id);
```

### project_platforms · core.ProjectPlatform

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
platform character varying(16) NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `project_platform_ck` · CHECK (((platform)::text = ANY ((ARRAY['android'::character varying, 'ios'::character varying, 'steam'::character varying, 'web'::character varying, 'other'::character varying])::text[])))
- `project_platform_uq` · UNIQUE (project_id, platform)
- `project_platforms_organization_id_a945e1a8_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `project_platforms_pkey` · PRIMARY KEY (id)
- `project_platforms_project_id_edb01b59_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `project_platforms_project_org_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX project_platform_uq ON public.project_platforms USING btree (project_id, platform);
CREATE INDEX project_platforms_organization_id_a945e1a8 ON public.project_platforms USING btree (organization_id);
CREATE UNIQUE INDEX project_platforms_pkey ON public.project_platforms USING btree (id);
CREATE INDEX project_platforms_project_id_edb01b59 ON public.project_platforms USING btree (project_id);
```

### project_members · core.ProjectMember

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
project_role character varying(20) NOT NULL
finance_access boolean NOT NULL
required_org_role character varying(20) NULL GENERATED  CASE WHEN ((project_role)::text = ANY ((ARRAY['client_viewer'::character varying, 'client_approver'::character varying])::text[])) THEN 'client'::text ELSE NULL::text END
member_id uuid NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `project_member_client_role_fk` · FOREIGN KEY (member_id, required_org_role) REFERENCES memberships(id, role)
- `project_member_uq` · UNIQUE (project_id, member_id)
- `project_members_member_id_ec3b0fa5_fk_memberships_id` · FOREIGN KEY (member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `project_members_member_org_fk` · FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id)
- `project_members_organization_id_3840713c_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `project_members_pkey` · PRIMARY KEY (id)
- `project_members_project_id_bf2e42ec_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `project_members_project_org_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `project_role_ck` · CHECK (((project_role)::text = ANY ((ARRAY['member'::character varying, 'manager'::character varying, 'client_viewer'::character varying, 'client_approver'::character varying])::text[])))

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX project_member_uq ON public.project_members USING btree (project_id, member_id);
CREATE INDEX project_members_member_id_ec3b0fa5 ON public.project_members USING btree (member_id);
CREATE INDEX project_members_organization_id_3840713c ON public.project_members USING btree (organization_id);
CREATE UNIQUE INDEX project_members_pkey ON public.project_members USING btree (id);
CREATE INDEX project_members_project_id_bf2e42ec ON public.project_members USING btree (project_id);
```

### tasks · core.Task

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
title character varying(255) NOT NULL
status character varying(16) NOT NULL
priority character varying(16) NOT NULL
estimate_minutes integer NULL
due_date date NULL
blocked_reason text NULL
organization_id uuid NOT NULL
owner_member_id uuid NULL
project_id uuid NOT NULL
change_request_id uuid NULL
deliverable_id uuid NULL
```

- `cc_tasks_change_request_id_project_id` · FOREIGN KEY (organization_id, project_id, change_request_id) REFERENCES change_requests(organization_id, project_id, id)
- `cc_tasks_deliverable_id_project_id` · FOREIGN KEY (organization_id, project_id, deliverable_id) REFERENCES deliverables(organization_id, project_id, id)
- `task_blocked_reason_ck` · CHECK (((NOT ((status)::text = 'blocked'::text)) OR ((blocked_reason IS NOT NULL) AND (blocked_reason ~ '\S'::text))))
- `task_costing_scope_uq` · UNIQUE (organization_id, project_id, id)
- `task_priority_ck` · CHECK (((priority)::text = ANY ((ARRAY['low'::character varying, 'normal'::character varying, 'high'::character varying, 'urgent'::character varying])::text[])))
- `task_status_ck` · CHECK (((status)::text = ANY ((ARRAY['todo'::character varying, 'in_progress'::character varying, 'blocked'::character varying, 'done'::character varying, 'cancelled'::character varying])::text[])))
- `tasks_change_request_id_bce10e5a_fk_change_requests_id` · FOREIGN KEY (change_request_id) REFERENCES change_requests(id) DEFERRABLE INITIALLY DEFERRED
- `tasks_deliverable_id_653ed692_fk_deliverables_id` · FOREIGN KEY (deliverable_id) REFERENCES deliverables(id) DEFERRABLE INITIALLY DEFERRED
- `tasks_estimate_minutes_check` · CHECK ((estimate_minutes >= 0))
- `tasks_organization_id_fff22746_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `tasks_owner_member_id_548919d6_fk_memberships_id` · FOREIGN KEY (owner_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `tasks_owner_member_org_fk` · FOREIGN KEY (organization_id, owner_member_id) REFERENCES memberships(organization_id, id)
- `tasks_pkey` · PRIMARY KEY (id)
- `tasks_project_id_288f49d9_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `tasks_project_org_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX task_costing_scope_uq ON public.tasks USING btree (organization_id, project_id, id);
CREATE INDEX tasks_change_request_id_bce10e5a ON public.tasks USING btree (change_request_id);
CREATE INDEX tasks_deliverable_id_653ed692 ON public.tasks USING btree (deliverable_id);
CREATE INDEX tasks_organization_id_fff22746 ON public.tasks USING btree (organization_id);
CREATE INDEX tasks_owner_member_id_548919d6 ON public.tasks USING btree (owner_member_id);
CREATE UNIQUE INDEX tasks_pkey ON public.tasks USING btree (id);
CREATE INDEX tasks_project_id_288f49d9 ON public.tasks USING btree (project_id);
```

### files · common.File

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
name character varying(255) NOT NULL
kind character varying(64) NOT NULL
external_url character varying(2048) NOT NULL
version_ref character varying(255) NULL
visibility character varying(16) NOT NULL
archived_at timestamp with time zone NULL
organization_id uuid NOT NULL
owner_member_id uuid NOT NULL
project_id uuid NULL
```

- `cc_files_scope` · UNIQUE (organization_id, id)
- `file_public_url_ck` · CHECK ((((external_url)::text ~* '^https?://[^/@?#[:space:]]+([/?#]|$)'::text) AND (NOT ((external_url)::text ~* '[?&#](access_token|token|password|api_key|signature|x-amz-signature|sig)='::text))))
- `file_visibility_ck` · CHECK (((visibility)::text = ANY ((ARRAY['internal'::character varying, 'client'::character varying])::text[])))
- `files_organization_id_27c4ec9c_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `files_owner_member_id_a31c55d1_fk_memberships_id` · FOREIGN KEY (owner_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `files_owner_member_org_fk` · FOREIGN KEY (organization_id, owner_member_id) REFERENCES memberships(organization_id, id)
- `files_pkey` · PRIMARY KEY (id)
- `files_project_id_bf58d8be_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `rd_file_project` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)

**Trigger** · `cc_evidence → cc_protect_file`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`, `rd_file → rd_file`, `rd_gate → rd_recheck`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_files_scope ON public.files USING btree (organization_id, id);
CREATE INDEX files_organization_id_27c4ec9c ON public.files USING btree (organization_id);
CREATE INDEX files_owner_member_id_a31c55d1 ON public.files USING btree (owner_member_id);
CREATE UNIQUE INDEX files_pkey ON public.files USING btree (id);
CREATE INDEX files_project_id_bf58d8be ON public.files USING btree (project_id);
```

### audit_events · common.AuditEvent

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
action character varying(128) NOT NULL
entity_type character varying(128) NOT NULL
entity_id uuid NOT NULL
before_json jsonb NULL
after_json jsonb NULL
reason text NULL
request_id character varying(255) NOT NULL
happened_at timestamp with time zone NOT NULL
actor_member_id uuid NULL
organization_id uuid NOT NULL
```

- `audit_events_actor_member_id_9e8e0368_fk_memberships_id` · FOREIGN KEY (actor_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `audit_events_actor_member_org_fk` · FOREIGN KEY (organization_id, actor_member_id) REFERENCES memberships(organization_id, id)
- `audit_events_organization_id_71a03473_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `audit_events_pkey` · PRIMARY KEY (id)

**Trigger** · `audit_events_append_only → reject_audit_mutation`.

**İndeks tanımları**

```sql
CREATE INDEX audit_entity_history_idx ON public.audit_events USING btree (organization_id, entity_type, entity_id, happened_at);
CREATE INDEX audit_events_actor_member_id_9e8e0368 ON public.audit_events USING btree (actor_member_id);
CREATE INDEX audit_events_organization_id_71a03473 ON public.audit_events USING btree (organization_id);
CREATE UNIQUE INDEX audit_events_pkey ON public.audit_events USING btree (id);
```

### notifications · common.Notification

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
event_key character varying(255) NOT NULL
message text NOT NULL
target_path character varying(2048) NOT NULL
read_at timestamp with time zone NULL
organization_id uuid NOT NULL
recipient_member_id uuid NOT NULL
```

- `notification_recipient_event_uq` · UNIQUE (recipient_member_id, event_key)
- `notifications_organization_id_bf0d0e52_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `notifications_pkey` · PRIMARY KEY (id)
- `notifications_recipient_member_id_12901f97_fk_memberships_id` · FOREIGN KEY (recipient_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `notifications_recipient_member_org_fk` · FOREIGN KEY (organization_id, recipient_member_id) REFERENCES memberships(organization_id, id)

**Trigger** · Yok.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX notification_recipient_event_uq ON public.notifications USING btree (recipient_member_id, event_key);
CREATE INDEX notifications_organization_id_bf0d0e52 ON public.notifications USING btree (organization_id);
CREATE UNIQUE INDEX notifications_pkey ON public.notifications USING btree (id);
CREATE INDEX notifications_recipient_member_id_12901f97 ON public.notifications USING btree (recipient_member_id);
```

### idempotency_records · common.IdempotencyRecord

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
action character varying(128) NOT NULL
request_id character varying(255) NOT NULL
payload_hash character varying(64) NOT NULL
response_json jsonb NOT NULL
actor_member_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `idempotency_records_actor_member_id_c0baf454_fk_memberships_id` · FOREIGN KEY (actor_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `idempotency_records_actor_member_org_fk` · FOREIGN KEY (organization_id, actor_member_id) REFERENCES memberships(organization_id, id)
- `idempotency_records_organization_id_a70bca15_fk_organizat` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `idempotency_records_pkey` · PRIMARY KEY (id)
- `idempotency_request_uq` · UNIQUE (actor_member_id, action, request_id)

**Trigger** · Yok.

**İndeks tanımları**

```sql
CREATE INDEX idempotency_records_actor_member_id_c0baf454 ON public.idempotency_records USING btree (actor_member_id);
CREATE INDEX idempotency_records_organization_id_a70bca15 ON public.idempotency_records USING btree (organization_id);
CREATE UNIQUE INDEX idempotency_records_pkey ON public.idempotency_records USING btree (id);
CREATE UNIQUE INDEX idempotency_request_uq ON public.idempotency_records USING btree (actor_member_id, action, request_id);
```

### cost_rates · costing.CostRate

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
valid_from date NOT NULL
valid_to date NULL
hourly_base numeric(18,2) NOT NULL
member_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `cost_rates_finite` · CHECK ((hourly_base <> 'NaN'::numeric))
- `cost_rates_member_id_0f197d4c_fk_memberships_id` · FOREIGN KEY (member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `cost_rates_member_id_scope` · FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id)
- `cost_rates_organization_id_fee4fc8e_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `cost_rates_pkey` · PRIMARY KEY (id)
- `rate_member_period_excl` · EXCLUDE USING gist (member_id WITH =, daterange(valid_from, valid_to, '[)'::text) WITH &&)
- `rate_nonempty_period` · CHECK ((valid_to > valid_from))
- `rate_nonnegative` · CHECK ((hourly_base >= (0)::numeric))

**Trigger** · `rate_currency → costing_mark_currency`.

**İndeks tanımları**

```sql
CREATE INDEX cost_rates_member_id_0f197d4c ON public.cost_rates USING btree (member_id);
CREATE INDEX cost_rates_organization_id_fee4fc8e ON public.cost_rates USING btree (organization_id);
CREATE UNIQUE INDEX cost_rates_pkey ON public.cost_rates USING btree (id);
CREATE INDEX rate_member_period_excl ON public.cost_rates USING gist (member_id, daterange(valid_from, valid_to, '[)'::text));
```

### time_entries · costing.TimeEntry

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
work_date date NOT NULL
minutes integer NOT NULL
note text NULL
status character varying(12) NOT NULL
return_reason text NULL
approved_at timestamp with time zone NULL
rate_snapshot_base numeric(18,2) NULL
cost_base numeric(18,2) NULL
request_id character varying(255) NULL
approved_by uuid NULL
member_id uuid NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
task_id uuid NULL
```

- `time_entries_approved_by_d8ef31de_fk_memberships_id` · FOREIGN KEY (approved_by) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `time_entries_approved_by_scope` · FOREIGN KEY (organization_id, approved_by) REFERENCES memberships(organization_id, id)
- `time_entries_member_id_20ad37d8_fk_memberships_id` · FOREIGN KEY (member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `time_entries_member_id_scope` · FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id)
- `time_entries_organization_id_e6dc5dac_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `time_entries_pkey` · PRIMARY KEY (id)
- `time_entries_project_id_8ac8a55e_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `time_entries_project_id_scope` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `time_entries_task_id_9120f577_fk_tasks_id` · FOREIGN KEY (task_id) REFERENCES tasks(id) DEFERRABLE INITIALLY DEFERRED
- `time_minutes_range` · CHECK (((minutes >= 1) AND (minutes <= 1440)))
- `time_return_reason_required` · CHECK (((NOT ((status)::text = 'returned'::text)) OR ((return_reason IS NOT NULL) AND (return_reason ~ '\S'::text))))
- `time_status_valid` · CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'submitted'::character varying, 'approved'::character varying, 'returned'::character varying])::text[])))
- `time_task_project_fk` · FOREIGN KEY (organization_id, project_id, task_id) REFERENCES tasks(organization_id, project_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`, `protect_time → costing_guard_time`, `time_currency → costing_mark_currency`.

**İndeks tanımları**

```sql
CREATE INDEX time_entries_approved_by_d8ef31de ON public.time_entries USING btree (approved_by);
CREATE INDEX time_entries_member_id_20ad37d8 ON public.time_entries USING btree (member_id);
CREATE INDEX time_entries_organization_id_e6dc5dac ON public.time_entries USING btree (organization_id);
CREATE UNIQUE INDEX time_entries_pkey ON public.time_entries USING btree (id);
CREATE INDEX time_entries_project_id_8ac8a55e ON public.time_entries USING btree (project_id);
CREATE INDEX time_entries_task_id_9120f577 ON public.time_entries USING btree (task_id);
CREATE INDEX time_member_day_idx ON public.time_entries USING btree (member_id, work_date);
CREATE INDEX time_project_cost_idx ON public.time_entries USING btree (organization_id, project_id, status, work_date);
```

### expenses · costing.Expense

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
description text NOT NULL
incurred_on date NOT NULL
expense_type character varying(24) NOT NULL
currency character varying(3) NOT NULL
amount_original numeric(18,2) NOT NULL
fx_rate numeric(18,6) NOT NULL
fx_date date NOT NULL
fx_source character varying(255) NOT NULL
amount_base numeric(18,2) NOT NULL GENERATED (amount_original * fx_rate)
document_ref character varying(255) NULL
status character varying(12) NOT NULL
void_reason text NULL
approved_by uuid NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `expense_amount_rate` · CHECK (((amount_original >= (0)::numeric) AND (fx_rate > (0)::numeric)))
- `expense_approver_required` · CHECK (((NOT ((status)::text = 'approved'::text)) OR (approved_by IS NOT NULL)))
- `expense_currency_format` · CHECK (((currency)::text ~ '^[A-Z]{3}$'::text))
- `expense_external_type` · CHECK (((expense_type)::text = ANY ((ARRAY['external_service'::character varying, 'license'::character varying, 'equipment'::character varying, 'travel'::character varying, 'other_external'::character varying])::text[])))
- `expense_status_valid` · CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'approved'::character varying, 'void'::character varying])::text[])))
- `expenses_approved_by_554ebadc_fk_memberships_id` · FOREIGN KEY (approved_by) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `expenses_approved_by_scope` · FOREIGN KEY (organization_id, approved_by) REFERENCES memberships(organization_id, id)
- `expenses_finite` · CHECK (((amount_original <> 'NaN'::numeric) AND (fx_rate <> 'NaN'::numeric)))
- `expenses_organization_id_859187d8_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `expenses_pkey` · PRIMARY KEY (id)
- `expenses_project_id_2bce80f6_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `expenses_project_id_scope` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`, `expense_currency → costing_mark_currency`, `protect_expense → costing_guard_expense`.

**İndeks tanımları**

```sql
CREATE INDEX expenses_approved_by_554ebadc ON public.expenses USING btree (approved_by);
CREATE INDEX expenses_organization_id_859187d8 ON public.expenses USING btree (organization_id);
CREATE UNIQUE INDEX expenses_pkey ON public.expenses USING btree (id);
CREATE INDEX expenses_project_id_2bce80f6 ON public.expenses USING btree (project_id);
```

### capacity_weeks · costing.CapacityWeek

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
week_start date NOT NULL
available_hours numeric(7,2) NOT NULL
member_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `capacity_member_week` · UNIQUE (member_id, week_start)
- `capacity_week_hours` · CHECK (((available_hours >= (0)::numeric) AND (EXTRACT(isodow FROM week_start) = (1)::numeric)))
- `capacity_weeks_finite` · CHECK ((available_hours <> 'NaN'::numeric))
- `capacity_weeks_member_id_8b60862e_fk_memberships_id` · FOREIGN KEY (member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `capacity_weeks_member_id_scope` · FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id)
- `capacity_weeks_organization_id_1434c80e_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `capacity_weeks_pkey` · PRIMARY KEY (id)

**Trigger** · `guard_capacity → costing_guard_plan`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX capacity_member_week ON public.capacity_weeks USING btree (member_id, week_start);
CREATE INDEX capacity_weeks_member_id_8b60862e ON public.capacity_weeks USING btree (member_id);
CREATE INDEX capacity_weeks_organization_id_1434c80e ON public.capacity_weeks USING btree (organization_id);
CREATE UNIQUE INDEX capacity_weeks_pkey ON public.capacity_weeks USING btree (id);
```

### allocations · costing.Allocation

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
week_start date NOT NULL
planned_hours numeric(7,2) NOT NULL
override_reason text NULL
member_id uuid NOT NULL
organization_id uuid NOT NULL
override_by_id uuid NULL
project_id uuid NOT NULL
```

- `allocation_member_project_week` · UNIQUE (member_id, project_id, week_start)
- `allocation_week_hours` · CHECK (((planned_hours >= (0)::numeric) AND (EXTRACT(isodow FROM week_start) = (1)::numeric)))
- `allocations_finite` · CHECK ((planned_hours <> 'NaN'::numeric))
- `allocations_member_id_42d297e4_fk_memberships_id` · FOREIGN KEY (member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `allocations_member_id_scope` · FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id)
- `allocations_organization_id_fb10b551_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `allocations_override_by_id_5506c45d_fk_memberships_id` · FOREIGN KEY (override_by_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `allocations_override_by_id_scope` · FOREIGN KEY (organization_id, override_by_id) REFERENCES memberships(organization_id, id)
- `allocations_pkey` · PRIMARY KEY (id)
- `allocations_project_id_60a5ae46_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `allocations_project_id_scope` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`, `guard_allocation → costing_guard_plan`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX allocation_member_project_week ON public.allocations USING btree (member_id, project_id, week_start);
CREATE INDEX allocation_week_idx ON public.allocations USING btree (organization_id, member_id, week_start);
CREATE INDEX allocations_member_id_42d297e4 ON public.allocations USING btree (member_id);
CREATE INDEX allocations_organization_id_fb10b551 ON public.allocations USING btree (organization_id);
CREATE INDEX allocations_override_by_id_5506c45d ON public.allocations USING btree (override_by_id);
CREATE UNIQUE INDEX allocations_pkey ON public.allocations USING btree (id);
CREATE INDEX allocations_project_id_60a5ae46 ON public.allocations USING btree (project_id);
```

### contracts · contracts.Contract

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
title character varying(255) NOT NULL
status character varying(24) NOT NULL
cancellation_reason text NOT NULL
client_party_id uuid NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `cc_contracts_client_party_id_fk` · FOREIGN KEY (organization_id, client_party_id) REFERENCES parties(organization_id, id)
- `cc_contracts_fields` · CHECK ((((status)::text <> 'cancelled'::text) OR (btrim(cancellation_reason) <> ''::text)))
- `cc_contracts_project_id_client_party_id` · FOREIGN KEY (organization_id, client_party_id, project_id) REFERENCES projects(organization_id, client_party_id, id)
- `cc_contracts_project_id_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `cc_contracts_project_id_uq` · UNIQUE (organization_id, project_id, id)
- `cc_contracts_scope` · UNIQUE (organization_id, id)
- `contracts_client_party_id_fe9e9ccf_fk_parties_id` · FOREIGN KEY (client_party_id) REFERENCES parties(id) DEFERRABLE INITIALLY DEFERRED
- `contracts_organization_id_107b3aca_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `contracts_pkey` · PRIMARY KEY (id)
- `contracts_project_id_1aa5d0d4_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_check_project → cc_project_open`, `cc_contract_history → cc_preserve_contract`, `cc_history → cc_reject_truncate`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_contracts_project_id_uq ON public.contracts USING btree (organization_id, project_id, id);
CREATE UNIQUE INDEX cc_contracts_scope ON public.contracts USING btree (organization_id, id);
CREATE INDEX contracts_client_party_id_fe9e9ccf ON public.contracts USING btree (client_party_id);
CREATE INDEX contracts_organization_id_107b3aca ON public.contracts USING btree (organization_id);
CREATE UNIQUE INDEX contracts_pkey ON public.contracts USING btree (id);
CREATE INDEX contracts_project_id_1aa5d0d4 ON public.contracts USING btree (project_id);
```

### contract_versions · contracts.ContractVersion

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
currency character varying(3) NOT NULL
fx_rate numeric(18,6) NOT NULL
fx_date date NOT NULL
fx_source character varying(255) NOT NULL
version_no integer NOT NULL
scope_text text NOT NULL
exclusions_text text NOT NULL
net_original numeric(18,2) NOT NULL
tax_original numeric(18,2) NOT NULL
net_base numeric(18,2) NOT NULL
total_original numeric(18,2) NOT NULL
total_base numeric(18,2) NOT NULL
sent_at timestamp with time zone NULL
status character varying(24) NOT NULL
contract_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `cc_contract_versions_contract_id_fk` · FOREIGN KEY (organization_id, contract_id) REFERENCES contracts(organization_id, id)
- `cc_contract_versions_fields` · CHECK (((version_no > 0) AND (net_original >= (0)::numeric) AND (tax_original >= (0)::numeric) AND (total_original = (net_original + tax_original)) AND (btrim(scope_text) <> ''::text)))
- `cc_contract_versions_fx` · CHECK ((((currency)::text ~ '^[A-Z]{3}$'::text) AND (fx_rate > (0)::numeric) AND (fx_rate < 'NaN'::numeric) AND (btrim((fx_source)::text) <> ''::text) AND (net_original < 'NaN'::numeric) AND (tax_original < 'NaN'::numeric)))
- `cc_contract_versions_scope` · UNIQUE (organization_id, id)
- `contract_versions_contract_id_caec307a_fk_contracts_id` · FOREIGN KEY (contract_id) REFERENCES contracts(id) DEFERRABLE INITIALLY DEFERRED
- `contract_versions_number_uq` · UNIQUE (contract_id, version_no)
- `contract_versions_organization_id_c6b6468a_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `contract_versions_pkey` · PRIMARY KEY (id)
- `contract_versions_version_no_check` · CHECK ((version_no >= 0))

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_business → cc_contract_versions`, `cc_check_project → cc_project_open`, `cc_currency → costing_mark_currency`, `cc_history → cc_reject_truncate`, `cc_validate_fx → cc_currency`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_contract`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_contract_versions_scope ON public.contract_versions USING btree (organization_id, id);
CREATE INDEX contract_versions_contract_id_caec307a ON public.contract_versions USING btree (contract_id);
CREATE UNIQUE INDEX contract_versions_number_uq ON public.contract_versions USING btree (contract_id, version_no);
CREATE INDEX contract_versions_organization_id_c6b6468a ON public.contract_versions USING btree (organization_id);
CREATE UNIQUE INDEX contract_versions_pkey ON public.contract_versions USING btree (id);
CREATE UNIQUE INDEX contract_versions_sent_uq ON public.contract_versions USING btree (contract_id) WHERE ((status)::text = 'sent'::text);
```

### deliverables · contracts.Deliverable

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
title character varying(255) NOT NULL
description text NOT NULL
acceptance_criteria text NOT NULL
due_date date NULL
status character varying(24) NOT NULL
client_visible boolean NOT NULL
current_submission_no integer NOT NULL
contract_id uuid NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `cc_deliverables_contract_id_fk` · FOREIGN KEY (organization_id, contract_id) REFERENCES contracts(organization_id, id)
- `cc_deliverables_contract_id_project_id` · FOREIGN KEY (organization_id, project_id, contract_id) REFERENCES contracts(organization_id, project_id, id)
- `cc_deliverables_contract_id_uq` · UNIQUE (organization_id, contract_id, id)
- `cc_deliverables_fields` · CHECK ((btrim(acceptance_criteria) <> ''::text))
- `cc_deliverables_project_id_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `cc_deliverables_project_id_uq` · UNIQUE (organization_id, project_id, id)
- `cc_deliverables_scope` · UNIQUE (organization_id, id)
- `deliverables_contract_id_e58d8bfe_fk_contracts_id` · FOREIGN KEY (contract_id) REFERENCES contracts(id) DEFERRABLE INITIALLY DEFERRED
- `deliverables_current_submission_no_check` · CHECK ((current_submission_no >= 0))
- `deliverables_organization_id_0b3d2287_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `deliverables_pkey` · PRIMARY KEY (id)
- `deliverables_project_id_141ac235_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_business → cc_deliverable`, `cc_check_project → cc_project_open`, `cc_history → cc_reject_truncate`, `cc_parent_open → cc_contract_open`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_deliverables_contract_id_uq ON public.deliverables USING btree (organization_id, contract_id, id);
CREATE UNIQUE INDEX cc_deliverables_project_id_uq ON public.deliverables USING btree (organization_id, project_id, id);
CREATE UNIQUE INDEX cc_deliverables_scope ON public.deliverables USING btree (organization_id, id);
CREATE INDEX deliverables_contract_id_e58d8bfe ON public.deliverables USING btree (contract_id);
CREATE INDEX deliverables_organization_id_0b3d2287 ON public.deliverables USING btree (organization_id);
CREATE UNIQUE INDEX deliverables_pkey ON public.deliverables USING btree (id);
CREATE INDEX deliverables_project_id_141ac235 ON public.deliverables USING btree (project_id);
```

### deliverable_submissions · contracts.DeliverableSubmission

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
submission_no integer NOT NULL
submitted_at timestamp with time zone NOT NULL
note text NOT NULL
deliverable_id uuid NOT NULL
evidence_file_id uuid NULL
organization_id uuid NOT NULL
submitted_by_member_id uuid NOT NULL
evidence_build_id uuid NULL
```

- `cc_deliverable_submissions_deliverable_id_fk` · FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables(organization_id, id)
- `cc_deliverable_submissions_evidence_file_id_fk` · FOREIGN KEY (organization_id, evidence_file_id) REFERENCES files(organization_id, id)
- `cc_deliverable_submissions_fields` · CHECK ((submission_no > 0))
- `cc_deliverable_submissions_scope` · UNIQUE (organization_id, id)
- `cc_deliverable_submissions_submitted_by_member_id_fk` · FOREIGN KEY (organization_id, submitted_by_member_id) REFERENCES memberships(organization_id, id)
- `deliverable_submissi_deliverable_id_e9098910_fk_deliverab` · FOREIGN KEY (deliverable_id) REFERENCES deliverables(id) DEFERRABLE INITIALLY DEFERRED
- `deliverable_submissi_organization_id_9b145ea8_fk_organizat` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `deliverable_submissi_submitted_by_member__e7794417_fk_membershi` · FOREIGN KEY (submitted_by_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `deliverable_submissions_evidence_build_id_5f172c4c_fk_builds_id` · FOREIGN KEY (evidence_build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `deliverable_submissions_evidence_file_id_0391bfd3_fk_files_id` · FOREIGN KEY (evidence_file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `deliverable_submissions_number_uq` · UNIQUE (deliverable_id, submission_no)
- `deliverable_submissions_pkey` · PRIMARY KEY (id)
- `deliverable_submissions_submission_no_check` · CHECK ((submission_no >= 0))
- `rd_deliverable_submissions_fields` · CHECK ((num_nonnulls(evidence_file_id, evidence_build_id) > 0))
- `rd_submission_build` · FOREIGN KEY (organization_id, evidence_build_id) REFERENCES builds(organization_id, id)

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_business → cc_submission`, `cc_check_project → cc_project_open`, `cc_history → cc_reject_truncate`, `cc_parent_open → cc_contract_open`, `cc_set_current → cc_submission_status`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_delivery`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_deliverable_submissions_scope ON public.deliverable_submissions USING btree (organization_id, id);
CREATE INDEX deliverable_submissions_deliverable_id_e9098910 ON public.deliverable_submissions USING btree (deliverable_id);
CREATE INDEX deliverable_submissions_evidence_build_id_5f172c4c ON public.deliverable_submissions USING btree (evidence_build_id);
CREATE INDEX deliverable_submissions_evidence_file_id_0391bfd3 ON public.deliverable_submissions USING btree (evidence_file_id);
CREATE UNIQUE INDEX deliverable_submissions_number_uq ON public.deliverable_submissions USING btree (deliverable_id, submission_no);
CREATE INDEX deliverable_submissions_organization_id_9b145ea8 ON public.deliverable_submissions USING btree (organization_id);
CREATE UNIQUE INDEX deliverable_submissions_pkey ON public.deliverable_submissions USING btree (id);
CREATE INDEX deliverable_submissions_submitted_by_member_id_e7794417 ON public.deliverable_submissions USING btree (submitted_by_member_id);
```

### change_requests · contracts.ChangeRequest

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
title character varying(255) NOT NULL
description text NOT NULL
classification character varying(24) NOT NULL
status character varying(24) NOT NULL
cancellation_reason text NOT NULL
current_quote_id uuid NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
requester_member_id uuid NOT NULL
contract_id uuid NOT NULL
deliverable_id uuid NULL
```

- `cc_change_requests_contract_id_fk` · FOREIGN KEY (organization_id, contract_id) REFERENCES contracts(organization_id, id)
- `cc_change_requests_contract_id_project_id` · FOREIGN KEY (organization_id, project_id, contract_id) REFERENCES contracts(organization_id, project_id, id)
- `cc_change_requests_current_quote_id_fk` · FOREIGN KEY (organization_id, current_quote_id) REFERENCES change_quotes(organization_id, id)
- `cc_change_requests_deliverable_id_contract_id` · FOREIGN KEY (organization_id, contract_id, deliverable_id) REFERENCES deliverables(organization_id, contract_id, id)
- `cc_change_requests_deliverable_id_fk` · FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables(organization_id, id)
- `cc_change_requests_fields` · CHECK ((((classification)::text = ANY ((ARRAY['extra'::character varying, 'in_scope'::character varying])::text[])) AND (((status)::text <> 'cancelled'::text) OR (btrim(cancellation_reason) <> ''::text))))
- `cc_change_requests_project_id_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `cc_change_requests_project_id_uq` · UNIQUE (organization_id, project_id, id)
- `cc_change_requests_requester_member_id_fk` · FOREIGN KEY (organization_id, requester_member_id) REFERENCES memberships(organization_id, id)
- `cc_change_requests_scope` · UNIQUE (organization_id, id)
- `cc_current_quote_owner` · FOREIGN KEY (organization_id, id, current_quote_id) REFERENCES change_quotes(organization_id, change_request_id, id)
- `change_requests_contract_id_8097777c_fk_contracts_id` · FOREIGN KEY (contract_id) REFERENCES contracts(id) DEFERRABLE INITIALLY DEFERRED
- `change_requests_current_quote_id_0afddf95_fk_change_quotes_id` · FOREIGN KEY (current_quote_id) REFERENCES change_quotes(id) DEFERRABLE INITIALLY DEFERRED
- `change_requests_deliverable_id_b5bea956_fk_deliverables_id` · FOREIGN KEY (deliverable_id) REFERENCES deliverables(id) DEFERRABLE INITIALLY DEFERRED
- `change_requests_organization_id_d692c9fe_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `change_requests_pkey` · PRIMARY KEY (id)
- `change_requests_project_id_bfeb6c85_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `change_requests_requester_member_id_3cc0ee09_fk_memberships_id` · FOREIGN KEY (requester_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_business → cc_request`, `cc_check_project → cc_project_open`, `cc_history → cc_reject_truncate`, `cc_parent_open → cc_contract_open`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_change_requests_project_id_uq ON public.change_requests USING btree (organization_id, project_id, id);
CREATE UNIQUE INDEX cc_change_requests_scope ON public.change_requests USING btree (organization_id, id);
CREATE INDEX change_requests_contract_id_8097777c ON public.change_requests USING btree (contract_id);
CREATE INDEX change_requests_current_quote_id_0afddf95 ON public.change_requests USING btree (current_quote_id);
CREATE INDEX change_requests_deliverable_id_b5bea956 ON public.change_requests USING btree (deliverable_id);
CREATE INDEX change_requests_organization_id_d692c9fe ON public.change_requests USING btree (organization_id);
CREATE UNIQUE INDEX change_requests_pkey ON public.change_requests USING btree (id);
CREATE INDEX change_requests_project_id_bfeb6c85 ON public.change_requests USING btree (project_id);
CREATE INDEX change_requests_requester_member_id_3cc0ee09 ON public.change_requests USING btree (requester_member_id);
```

### change_quotes · contracts.ChangeQuote

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
currency character varying(3) NOT NULL
fx_rate numeric(18,6) NOT NULL
fx_date date NOT NULL
fx_source character varying(255) NOT NULL
version_no integer NOT NULL
total_original numeric(18,2) NOT NULL
total_base numeric(18,2) NOT NULL
effort_minutes integer NOT NULL
delivery_effect_days integer NOT NULL
zero_price_reason text NOT NULL
status character varying(24) NOT NULL
sent_at timestamp with time zone NULL
organization_id uuid NOT NULL
change_request_id uuid NOT NULL
```

- `cc_change_quotes_change_request_id_fk` · FOREIGN KEY (organization_id, change_request_id) REFERENCES change_requests(organization_id, id)
- `cc_change_quotes_change_request_id_uq` · UNIQUE (organization_id, change_request_id, id)
- `cc_change_quotes_fields` · CHECK (((version_no > 0) AND (((status)::text = 'draft'::text) OR (total_original > (0)::numeric) OR (btrim(zero_price_reason) <> ''::text))))
- `cc_change_quotes_fx` · CHECK ((((currency)::text ~ '^[A-Z]{3}$'::text) AND (fx_rate > (0)::numeric) AND (fx_rate < 'NaN'::numeric) AND (btrim((fx_source)::text) <> ''::text)))
- `cc_change_quotes_scope` · UNIQUE (organization_id, id)
- `change_quotes_change_request_id_380e0812_fk_change_requests_id` · FOREIGN KEY (change_request_id) REFERENCES change_requests(id) DEFERRABLE INITIALLY DEFERRED
- `change_quotes_effort_minutes_check` · CHECK ((effort_minutes >= 0))
- `change_quotes_number_uq` · UNIQUE (change_request_id, version_no)
- `change_quotes_organization_id_7751cf5b_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `change_quotes_pkey` · PRIMARY KEY (id)
- `change_quotes_version_no_check` · CHECK ((version_no >= 0))

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_business → cc_change_quotes`, `cc_check_project → cc_project_open`, `cc_currency → costing_mark_currency`, `cc_history → cc_reject_truncate`, `cc_parent_open → cc_contract_open`, `cc_sync_request → cc_quote_status`, `cc_validate_fx → cc_currency`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_request`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_change_quotes_change_request_id_uq ON public.change_quotes USING btree (organization_id, change_request_id, id);
CREATE UNIQUE INDEX cc_change_quotes_scope ON public.change_quotes USING btree (organization_id, id);
CREATE INDEX change_quotes_change_request_id_380e0812 ON public.change_quotes USING btree (change_request_id);
CREATE UNIQUE INDEX change_quotes_number_uq ON public.change_quotes USING btree (change_request_id, version_no);
CREATE INDEX change_quotes_organization_id_7751cf5b ON public.change_quotes USING btree (organization_id);
CREATE UNIQUE INDEX change_quotes_pkey ON public.change_quotes USING btree (id);
CREATE UNIQUE INDEX change_quotes_sent_uq ON public.change_quotes USING btree (change_request_id) WHERE ((status)::text = 'sent'::text);
```

### quote_items · contracts.QuoteItem

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
description text NOT NULL
quantity numeric(18,2) NOT NULL
unit_price numeric(18,2) NOT NULL
effort_minutes integer NOT NULL
organization_id uuid NOT NULL
quote_id uuid NOT NULL
```

- `cc_quote_items_fields` · CHECK (((quantity > (0)::numeric) AND (quantity < 'NaN'::numeric) AND (unit_price >= (0)::numeric) AND (unit_price < 'NaN'::numeric)))
- `cc_quote_items_quote_id_fk` · FOREIGN KEY (organization_id, quote_id) REFERENCES change_quotes(organization_id, id)
- `cc_quote_items_scope` · UNIQUE (organization_id, id)
- `quote_items_effort_minutes_check` · CHECK ((effort_minutes >= 0))
- `quote_items_organization_id_06292198_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `quote_items_pkey` · PRIMARY KEY (id)
- `quote_items_quote_id_7f336f92_fk_change_quotes_id` · FOREIGN KEY (quote_id) REFERENCES change_quotes(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_business → cc_item`, `cc_check_project → cc_project_open`, `cc_history → cc_reject_truncate`, `cc_parent_open → cc_contract_open`, `cc_totals → cc_refresh_quote`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_quote`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_quote_items_scope ON public.quote_items USING btree (organization_id, id);
CREATE INDEX quote_items_organization_id_06292198 ON public.quote_items USING btree (organization_id);
CREATE UNIQUE INDEX quote_items_pkey ON public.quote_items USING btree (id);
CREATE INDEX quote_items_quote_id_7f336f92 ON public.quote_items USING btree (quote_id);
```

### decisions · contracts.Decision

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
submission_no integer NULL
choice character varying(24) NOT NULL
comment text NOT NULL
decided_at timestamp with time zone NOT NULL
actor_member_id uuid NOT NULL
change_quote_id uuid NULL
contract_version_id uuid NULL
organization_id uuid NOT NULL
deliverable_id uuid NULL
```

- `cc_decisions_actor_member_id_fk` · FOREIGN KEY (organization_id, actor_member_id) REFERENCES memberships(organization_id, id)
- `cc_decisions_change_quote_id_fk` · FOREIGN KEY (organization_id, change_quote_id) REFERENCES change_quotes(organization_id, id)
- `cc_decisions_contract_version_id_fk` · FOREIGN KEY (organization_id, contract_version_id) REFERENCES contract_versions(organization_id, id)
- `cc_decisions_deliverable_id_fk` · FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables(organization_id, id)
- `cc_decisions_fields` · CHECK (((num_nonnulls(contract_version_id, change_quote_id, deliverable_id) = 1) AND ((deliverable_id IS NULL) = (submission_no IS NULL)) AND (((choice)::text = ANY ((ARRAY['accept'::character varying, 'reject'::character varying])::text[])) OR ((deliverable_id IS NOT NULL) AND ((choice)::text = 'revision_required'::text)))))
- `cc_decisions_scope` · UNIQUE (organization_id, id)
- `cc_submission_exists` · FOREIGN KEY (deliverable_id, submission_no) REFERENCES deliverable_submissions(deliverable_id, submission_no)
- `decisions_actor_member_id_00b44b72_fk_memberships_id` · FOREIGN KEY (actor_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `decisions_change_quote_id_1aec36e8_fk_change_quotes_id` · FOREIGN KEY (change_quote_id) REFERENCES change_quotes(id) DEFERRABLE INITIALLY DEFERRED
- `decisions_contract_version_id_32398b81_fk_contract_versions_id` · FOREIGN KEY (contract_version_id) REFERENCES contract_versions(id) DEFERRABLE INITIALLY DEFERRED
- `decisions_deliverable_id_9f803f39_fk_deliverables_id` · FOREIGN KEY (deliverable_id) REFERENCES deliverables(id) DEFERRABLE INITIALLY DEFERRED
- `decisions_organization_id_64299a47_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `decisions_pkey` · PRIMARY KEY (id)
- `decisions_submission_no_check` · CHECK ((submission_no >= 0))

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_apply → cc_apply_decision`, `cc_business → cc_decision`, `cc_history → cc_reject_truncate`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_decision`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_decisions_scope ON public.decisions USING btree (organization_id, id);
CREATE UNIQUE INDEX decision_change_quote_uq ON public.decisions USING btree (change_quote_id) WHERE (change_quote_id IS NOT NULL);
CREATE UNIQUE INDEX decision_contract_version_uq ON public.decisions USING btree (contract_version_id) WHERE (contract_version_id IS NOT NULL);
CREATE UNIQUE INDEX decision_deliverable_uq ON public.decisions USING btree (deliverable_id, submission_no) WHERE (deliverable_id IS NOT NULL);
CREATE INDEX decisions_actor_member_id_00b44b72 ON public.decisions USING btree (actor_member_id);
CREATE INDEX decisions_change_quote_id_1aec36e8 ON public.decisions USING btree (change_quote_id);
CREATE INDEX decisions_contract_version_id_32398b81 ON public.decisions USING btree (contract_version_id);
CREATE INDEX decisions_deliverable_id_9f803f39 ON public.decisions USING btree (deliverable_id);
CREATE INDEX decisions_organization_id_64299a47 ON public.decisions USING btree (organization_id);
CREATE UNIQUE INDEX decisions_pkey ON public.decisions USING btree (id);
```

### billing_items · contracts.BillingItem

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
currency character varying(3) NOT NULL
fx_rate numeric(18,6) NOT NULL
fx_date date NOT NULL
fx_source character varying(255) NOT NULL
description text NOT NULL
net_original numeric(18,2) NOT NULL
tax_original numeric(18,2) NOT NULL
gross_original numeric(18,2) NOT NULL
net_base numeric(18,2) NOT NULL
tax_base numeric(18,2) NOT NULL
status character varying(24) NOT NULL
external_ref text NOT NULL
due_date date NULL
void_reason text NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
change_quote_id uuid NULL
contract_version_id uuid NULL
deliverable_id uuid NOT NULL
```

- `billing_items_change_quote_id_2e0cad15_fk_change_quotes_id` · FOREIGN KEY (change_quote_id) REFERENCES change_quotes(id) DEFERRABLE INITIALLY DEFERRED
- `billing_items_contract_version_id_6bb2cdbc_fk_contract_` · FOREIGN KEY (contract_version_id) REFERENCES contract_versions(id) DEFERRABLE INITIALLY DEFERRED
- `billing_items_deliverable_id_72750810_fk_deliverables_id` · FOREIGN KEY (deliverable_id) REFERENCES deliverables(id) DEFERRABLE INITIALLY DEFERRED
- `billing_items_organization_id_3cf34ef1_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `billing_items_pkey` · PRIMARY KEY (id)
- `billing_items_project_id_984d853a_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `cc_billing_items_change_quote_id_fk` · FOREIGN KEY (organization_id, change_quote_id) REFERENCES change_quotes(organization_id, id)
- `cc_billing_items_contract_version_id_fk` · FOREIGN KEY (organization_id, contract_version_id) REFERENCES contract_versions(organization_id, id)
- `cc_billing_items_deliverable_id_fk` · FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables(organization_id, id)
- `cc_billing_items_deliverable_id_project_id` · FOREIGN KEY (organization_id, project_id, deliverable_id) REFERENCES deliverables(organization_id, project_id, id)
- `cc_billing_items_fields` · CHECK (((num_nonnulls(contract_version_id, change_quote_id) = 1) AND (gross_original = (net_original + tax_original)) AND (net_original >= (0)::numeric) AND (tax_original >= (0)::numeric)))
- `cc_billing_items_fx` · CHECK ((((currency)::text ~ '^[A-Z]{3}$'::text) AND (fx_rate > (0)::numeric) AND (fx_rate < 'NaN'::numeric) AND (btrim((fx_source)::text) <> ''::text) AND (net_original < 'NaN'::numeric) AND (tax_original < 'NaN'::numeric)))
- `cc_billing_items_project_id_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `cc_billing_items_scope` · UNIQUE (organization_id, id)

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_business → cc_billing`, `cc_check_project → cc_project_open`, `cc_currency → costing_mark_currency`, `cc_history → cc_reject_truncate`, `cc_validate_fx → cc_currency`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE INDEX billing_items_change_quote_id_2e0cad15 ON public.billing_items USING btree (change_quote_id);
CREATE INDEX billing_items_contract_version_id_6bb2cdbc ON public.billing_items USING btree (contract_version_id);
CREATE INDEX billing_items_deliverable_id_72750810 ON public.billing_items USING btree (deliverable_id);
CREATE INDEX billing_items_organization_id_3cf34ef1 ON public.billing_items USING btree (organization_id);
CREATE UNIQUE INDEX billing_items_pkey ON public.billing_items USING btree (id);
CREATE INDEX billing_items_project_id_984d853a ON public.billing_items USING btree (project_id);
CREATE UNIQUE INDEX cc_billing_items_scope ON public.billing_items USING btree (organization_id, id);
```

### payments · contracts.Payment

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
currency character varying(3) NOT NULL
fx_rate numeric(18,6) NOT NULL
fx_date date NOT NULL
fx_source character varying(255) NOT NULL
paid_on date NOT NULL
amount_original numeric(18,2) NOT NULL
amount_base numeric(18,2) NOT NULL
external_ref text NOT NULL
status character varying(24) NOT NULL
void_reason text NOT NULL
client_party_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `cc_payments_client_party_id_fk` · FOREIGN KEY (organization_id, client_party_id) REFERENCES parties(organization_id, id)
- `cc_payments_fields` · CHECK (((amount_original > (0)::numeric) AND (amount_original < 'NaN'::numeric)))
- `cc_payments_fx` · CHECK ((((currency)::text ~ '^[A-Z]{3}$'::text) AND (fx_rate > (0)::numeric) AND (fx_rate < 'NaN'::numeric) AND (btrim((fx_source)::text) <> ''::text)))
- `cc_payments_scope` · UNIQUE (organization_id, id)
- `payments_client_party_id_60adbee3_fk_parties_id` · FOREIGN KEY (client_party_id) REFERENCES parties(id) DEFERRABLE INITIALLY DEFERRED
- `payments_organization_id_17b8e419_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `payments_pkey` · PRIMARY KEY (id)

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_business → cc_payment`, `cc_currency → costing_mark_currency`, `cc_history → cc_reject_truncate`, `cc_validate_fx → cc_currency`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_payments_scope ON public.payments USING btree (organization_id, id);
CREATE INDEX payments_client_party_id_60adbee3 ON public.payments USING btree (client_party_id);
CREATE INDEX payments_organization_id_17b8e419 ON public.payments USING btree (organization_id);
CREATE UNIQUE INDEX payments_pkey ON public.payments USING btree (id);
```

### payment_allocations · contracts.PaymentAllocation

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
allocated_original numeric(18,2) NOT NULL
status character varying(24) NOT NULL
reversed_at timestamp with time zone NULL
reversal_reason text NOT NULL
billing_item_id uuid NOT NULL
organization_id uuid NOT NULL
payment_id uuid NOT NULL
reversed_by_id uuid NULL
```

- `cc_payment_allocations_billing_item_id_fk` · FOREIGN KEY (organization_id, billing_item_id) REFERENCES billing_items(organization_id, id)
- `cc_payment_allocations_fields` · CHECK (((allocated_original > (0)::numeric) AND (allocated_original < 'NaN'::numeric) AND ((((status)::text = 'active'::text) AND (reversed_at IS NULL) AND (reversed_by_id IS NULL) AND (reversal_reason = ''::text)) OR (((status)::text = 'reversed'::text) AND (reversed_at IS NOT NULL) AND (reversed_by_id IS NOT NULL) AND (btrim(reversal_reason) <> ''::text)))))
- `cc_payment_allocations_payment_id_fk` · FOREIGN KEY (organization_id, payment_id) REFERENCES payments(organization_id, id)
- `cc_payment_allocations_reversed_by_id_fk` · FOREIGN KEY (organization_id, reversed_by_id) REFERENCES memberships(organization_id, id)
- `cc_payment_allocations_scope` · UNIQUE (organization_id, id)
- `payment_allocations_billing_item_id_bc79b0f3_fk_billing_i` · FOREIGN KEY (billing_item_id) REFERENCES billing_items(id) DEFERRABLE INITIALLY DEFERRED
- `payment_allocations_organization_id_4e7a2b92_fk_organizat` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `payment_allocations_payment_id_d5a7c926_fk_payments_id` · FOREIGN KEY (payment_id) REFERENCES payments(id) DEFERRABLE INITIALLY DEFERRED
- `payment_allocations_pkey` · PRIMARY KEY (id)
- `payment_allocations_reversed_by_id_45c6f305_fk_memberships_id` · FOREIGN KEY (reversed_by_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `cc_a_scope → cc_write_guard`, `cc_b_transition → cc_transition`, `cc_business → cc_allocation`, `cc_check_project → cc_project_open`, `cc_history → cc_reject_truncate`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_bill`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX cc_payment_allocations_scope ON public.payment_allocations USING btree (organization_id, id);
CREATE INDEX payment_allocations_billing_item_id_bc79b0f3 ON public.payment_allocations USING btree (billing_item_id);
CREATE INDEX payment_allocations_organization_id_4e7a2b92 ON public.payment_allocations USING btree (organization_id);
CREATE INDEX payment_allocations_payment_id_d5a7c926 ON public.payment_allocations USING btree (payment_id);
CREATE UNIQUE INDEX payment_allocations_pkey ON public.payment_allocations USING btree (id);
CREATE INDEX payment_allocations_reversed_by_id_45c6f305 ON public.payment_allocations USING btree (reversed_by_id);
```

### builds · releases.Build

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
platform character varying(32) NOT NULL
version_label character varying(255) NOT NULL
build_number integer NOT NULL
built_at timestamp with time zone NOT NULL
commit_ref text NOT NULL
notes text NOT NULL
client_visible boolean NOT NULL
status character varying(24) NOT NULL
file_id uuid NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `builds_build_number_check` · CHECK ((build_number >= 0))
- `builds_file_id_e33e026d_fk_files_id` · FOREIGN KEY (file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `builds_organization_id_65f6307d_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `builds_pkey` · PRIMARY KEY (id)
- `builds_project_id_6734e488_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `rd_build_platform` · FOREIGN KEY (project_id, platform) REFERENCES project_platforms(project_id, platform)
- `rd_builds_fields` · CHECK ((((status)::text = ANY ((ARRAY['available'::character varying, 'retired'::character varying])::text[])) AND (btrim((version_label)::text) <> ''::text)))
- `rd_builds_file` · FOREIGN KEY (organization_id, file_id) REFERENCES files(organization_id, id)
- `rd_builds_key` · UNIQUE (project_id, platform, build_number)
- `rd_builds_platform_uq` · UNIQUE (project_id, platform, id)
- `rd_builds_project` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `rd_builds_project_uq` · UNIQUE (project_id, id)
- `rd_builds_scope` · UNIQUE (organization_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`, `rd_a_scope → rd_lock_scope`, `rd_build → rd_build`, `rd_gate → rd_recheck`, `rd_keep_history → cc_reject_truncate`.

**İndeks tanımları**

```sql
CREATE INDEX builds_file_id_e33e026d ON public.builds USING btree (file_id);
CREATE INDEX builds_organization_id_65f6307d ON public.builds USING btree (organization_id);
CREATE UNIQUE INDEX builds_pkey ON public.builds USING btree (id);
CREATE INDEX builds_project_id_6734e488 ON public.builds USING btree (project_id);
CREATE UNIQUE INDEX rd_builds_key ON public.builds USING btree (project_id, platform, build_number);
CREATE UNIQUE INDEX rd_builds_platform_uq ON public.builds USING btree (project_id, platform, id);
CREATE UNIQUE INDEX rd_builds_project_uq ON public.builds USING btree (project_id, id);
CREATE UNIQUE INDEX rd_builds_scope ON public.builds USING btree (organization_id, id);
```

### releases · releases.Release

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
platform character varying(32) NOT NULL
name character varying(255) NOT NULL
target_date date NULL
state character varying(24) NOT NULL
released_at timestamp with time zone NULL
store_url character varying(2048) NOT NULL
correction_reason text NOT NULL
candidate_build_id uuid NULL
correction_of_id uuid NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `rd_candidate` · FOREIGN KEY (project_id, platform, candidate_build_id) REFERENCES builds(project_id, platform, id)
- `rd_correction` · FOREIGN KEY (project_id, platform, correction_of_id) REFERENCES releases(project_id, platform, id)
- `rd_release_platform` · FOREIGN KEY (project_id, platform) REFERENCES project_platforms(project_id, platform)
- `rd_releases_candidate_build` · FOREIGN KEY (organization_id, candidate_build_id) REFERENCES builds(organization_id, id)
- `rd_releases_correction_of` · FOREIGN KEY (organization_id, correction_of_id) REFERENCES releases(organization_id, id)
- `rd_releases_fields` · CHECK ((((state)::text = ANY ((ARRAY['preparing'::character varying, 'ready'::character varying, 'released'::character varying, 'cancelled'::character varying])::text[])) AND ((correction_of_id IS NULL) OR ((correction_of_id <> id) AND (correction_reason ~ '\S'::text)))))
- `rd_releases_platform_uq` · UNIQUE (project_id, platform, id)
- `rd_releases_project` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `rd_releases_scope` · UNIQUE (organization_id, id)
- `releases_candidate_build_id_2f842cc1_fk_builds_id` · FOREIGN KEY (candidate_build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `releases_correction_of_id_bc7b56f4_fk_releases_id` · FOREIGN KEY (correction_of_id) REFERENCES releases(id) DEFERRABLE INITIALLY DEFERRED
- `releases_organization_id_d8e84cb2_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `releases_pkey` · PRIMARY KEY (id)
- `releases_project_id_1ccec0a7_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`, `rd_a_scope → rd_lock_scope`, `rd_candidate → rd_candidate_changed`, `rd_history → rd_derived_audit`, `rd_keep_history → cc_reject_truncate`, `rd_release → rd_release`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX rd_releases_platform_uq ON public.releases USING btree (project_id, platform, id);
CREATE UNIQUE INDEX rd_releases_scope ON public.releases USING btree (organization_id, id);
CREATE INDEX releases_candidate_build_id_2f842cc1 ON public.releases USING btree (candidate_build_id);
CREATE INDEX releases_correction_of_id_bc7b56f4 ON public.releases USING btree (correction_of_id);
CREATE INDEX releases_organization_id_d8e84cb2 ON public.releases USING btree (organization_id);
CREATE UNIQUE INDEX releases_pkey ON public.releases USING btree (id);
CREATE INDEX releases_project_id_1ccec0a7 ON public.releases USING btree (project_id);
```

### release_checks · releases.ReleaseCheck

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
title character varying(255) NOT NULL
category character varying(32) NOT NULL
required boolean NOT NULL
due_date date NULL
state character varying(24) NOT NULL
waiver_reason text NOT NULL
stale boolean NOT NULL
evidence_build_id uuid NULL
evidence_file_id uuid NULL
organization_id uuid NOT NULL
owner_member_id uuid NULL
release_id uuid NOT NULL
waived_by_id uuid NULL
```

- `rd_release_checks_evidence_build` · FOREIGN KEY (organization_id, evidence_build_id) REFERENCES builds(organization_id, id)
- `rd_release_checks_evidence_file` · FOREIGN KEY (organization_id, evidence_file_id) REFERENCES files(organization_id, id)
- `rd_release_checks_fields` · CHECK ((((category)::text = ANY ((ARRAY['technical'::character varying, 'functional'::character varying, 'visual_audio'::character varying, 'language'::character varying, 'monetization'::character varying, 'operations'::character varying, 'platform'::character varying])::text[])) AND ((state)::text = ANY ((ARRAY['todo'::character varying, 'done'::character varying, 'waived'::character varying])::text[])) AND (((state)::text <> 'waived'::text) OR ((waived_by_id IS NOT NULL) AND (waiver_reason ~ '\S'::text)))))
- `rd_release_checks_owner_member` · FOREIGN KEY (organization_id, owner_member_id) REFERENCES memberships(organization_id, id)
- `rd_release_checks_release` · FOREIGN KEY (organization_id, release_id) REFERENCES releases(organization_id, id)
- `rd_release_checks_scope` · UNIQUE (organization_id, id)
- `rd_release_checks_waived_by` · FOREIGN KEY (organization_id, waived_by_id) REFERENCES memberships(organization_id, id)
- `release_checks_evidence_build_id_3cd08ba4_fk_builds_id` · FOREIGN KEY (evidence_build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `release_checks_evidence_file_id_33c374b3_fk_files_id` · FOREIGN KEY (evidence_file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `release_checks_organization_id_3882b8a8_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `release_checks_owner_member_id_0b9e8f2c_fk_memberships_id` · FOREIGN KEY (owner_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `release_checks_pkey` · PRIMARY KEY (id)
- `release_checks_release_id_1904292d_fk_releases_id` · FOREIGN KEY (release_id) REFERENCES releases(id) DEFERRABLE INITIALLY DEFERRED
- `release_checks_waived_by_id_b1d3025d_fk_memberships_id` · FOREIGN KEY (waived_by_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_release`, `rd_a_scope → rd_lock_scope`, `rd_check → rd_check`, `rd_gate → rd_recheck`, `rd_history → rd_derived_audit`, `rd_keep_history → cc_reject_truncate`, `rd_owner → rd_owner`.

**İndeks tanımları**

```sql
CREATE INDEX rd_gate_check_idx ON public.release_checks USING btree (release_id, required, state);
CREATE UNIQUE INDEX rd_release_checks_scope ON public.release_checks USING btree (organization_id, id);
CREATE INDEX release_checks_evidence_build_id_3cd08ba4 ON public.release_checks USING btree (evidence_build_id);
CREATE INDEX release_checks_evidence_file_id_33c374b3 ON public.release_checks USING btree (evidence_file_id);
CREATE INDEX release_checks_organization_id_3882b8a8 ON public.release_checks USING btree (organization_id);
CREATE INDEX release_checks_owner_member_id_0b9e8f2c ON public.release_checks USING btree (owner_member_id);
CREATE UNIQUE INDEX release_checks_pkey ON public.release_checks USING btree (id);
CREATE INDEX release_checks_release_id_1904292d ON public.release_checks USING btree (release_id);
CREATE INDEX release_checks_waived_by_id_b1d3025d ON public.release_checks USING btree (waived_by_id);
```

### test_sessions · qa.TestSession

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
name character varying(255) NOT NULL
objective text NOT NULL
instructions text NOT NULL
opens_at timestamp with time zone NOT NULL
closes_at timestamp with time zone NOT NULL
status character varying(24) NOT NULL
build_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `rd_test_sessions_build` · FOREIGN KEY (organization_id, build_id) REFERENCES builds(organization_id, id)
- `rd_test_sessions_build_uq` · UNIQUE (build_id, id)
- `rd_test_sessions_fields` · CHECK (((opens_at < closes_at) AND ((status)::text = ANY ((ARRAY['draft'::character varying, 'open'::character varying, 'closed'::character varying, 'cancelled'::character varying])::text[]))))
- `rd_test_sessions_scope` · UNIQUE (organization_id, id)
- `test_sessions_build_id_b0c85622_fk_builds_id` · FOREIGN KEY (build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `test_sessions_organization_id_5e36db3d_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `test_sessions_pkey` · PRIMARY KEY (id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_build`, `rd_a_scope → rd_lock_scope`, `rd_keep_history → cc_reject_truncate`, `rd_session → rd_session`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX rd_test_sessions_build_uq ON public.test_sessions USING btree (build_id, id);
CREATE UNIQUE INDEX rd_test_sessions_scope ON public.test_sessions USING btree (organization_id, id);
CREATE INDEX test_sessions_build_id_b0c85622 ON public.test_sessions USING btree (build_id);
CREATE INDEX test_sessions_organization_id_5e36db3d ON public.test_sessions USING btree (organization_id);
CREATE UNIQUE INDEX test_sessions_pkey ON public.test_sessions USING btree (id);
```

### test_participants · qa.TestParticipant

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
device_text text NOT NULL
played_minutes integer NULL
overall_comment text NOT NULL
status character varying(24) NOT NULL
consent_at timestamp with time zone NULL
contact_id uuid NOT NULL
organization_id uuid NOT NULL
tester_member_id uuid NULL
video_file_id uuid NULL
session_id uuid NOT NULL
```

- `rd_test_participants_contact` · FOREIGN KEY (organization_id, contact_id) REFERENCES contacts(organization_id, id)
- `rd_test_participants_fields` · CHECK ((((status)::text = ANY ((ARRAY['invited'::character varying, 'started'::character varying, 'withdrawn'::character varying, 'completed'::character varying])::text[])) AND (((status)::text <> ALL ((ARRAY['started'::character varying, 'completed'::character varying])::text[])) OR (consent_at IS NOT NULL))))
- `rd_test_participants_key` · UNIQUE (session_id, contact_id)
- `rd_test_participants_scope` · UNIQUE (organization_id, id)
- `rd_test_participants_session` · FOREIGN KEY (organization_id, session_id) REFERENCES test_sessions(organization_id, id)
- `rd_test_participants_session_uq` · UNIQUE (session_id, id)
- `rd_test_participants_tester_member` · FOREIGN KEY (organization_id, tester_member_id) REFERENCES memberships(organization_id, id)
- `rd_test_participants_video_file` · FOREIGN KEY (organization_id, video_file_id) REFERENCES files(organization_id, id)
- `test_participants_contact_id_7d5e9ab6_fk_contacts_id` · FOREIGN KEY (contact_id) REFERENCES contacts(id) DEFERRABLE INITIALLY DEFERRED
- `test_participants_organization_id_2f7f8f22_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `test_participants_pkey` · PRIMARY KEY (id)
- `test_participants_played_minutes_check` · CHECK ((played_minutes >= 0))
- `test_participants_session_id_193dc8b0_fk_test_sessions_id` · FOREIGN KEY (session_id) REFERENCES test_sessions(id) DEFERRABLE INITIALLY DEFERRED
- `test_participants_tester_member_id_eea14817_fk_memberships_id` · FOREIGN KEY (tester_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `test_participants_video_file_id_c9262f4e_fk_files_id` · FOREIGN KEY (video_file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_session`, `rd_a_scope → rd_lock_scope`, `rd_keep_history → cc_reject_truncate`, `rd_participant → rd_participant`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX rd_test_participants_key ON public.test_participants USING btree (session_id, contact_id);
CREATE UNIQUE INDEX rd_test_participants_scope ON public.test_participants USING btree (organization_id, id);
CREATE UNIQUE INDEX rd_test_participants_session_uq ON public.test_participants USING btree (session_id, id);
CREATE INDEX test_participants_contact_id_7d5e9ab6 ON public.test_participants USING btree (contact_id);
CREATE INDEX test_participants_organization_id_2f7f8f22 ON public.test_participants USING btree (organization_id);
CREATE UNIQUE INDEX test_participants_pkey ON public.test_participants USING btree (id);
CREATE INDEX test_participants_session_id_193dc8b0 ON public.test_participants USING btree (session_id);
CREATE INDEX test_participants_tester_member_id_eea14817 ON public.test_participants USING btree (tester_member_id);
CREATE INDEX test_participants_video_file_id_c9262f4e ON public.test_participants USING btree (video_file_id);
```

### questions · qa.Question

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
position integer NOT NULL
prompt text NOT NULL
kind character varying(32) NOT NULL
required boolean NOT NULL
organization_id uuid NOT NULL
session_id uuid NOT NULL
```

- `questions_organization_id_307bbe1f_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `questions_pkey` · PRIMARY KEY (id)
- `questions_position_check` · CHECK (("position" >= 0))
- `questions_session_id_6232d3ef_fk_test_sessions_id` · FOREIGN KEY (session_id) REFERENCES test_sessions(id) DEFERRABLE INITIALLY DEFERRED
- `rd_questions_fields` · CHECK ((((kind)::text = ANY ((ARRAY['text'::character varying, 'rating'::character varying])::text[])) AND (prompt ~ '\S'::text)))
- `rd_questions_key` · UNIQUE (session_id, "position")
- `rd_questions_scope` · UNIQUE (organization_id, id)
- `rd_questions_session` · FOREIGN KEY (organization_id, session_id) REFERENCES test_sessions(organization_id, id)
- `rd_questions_session_uq` · UNIQUE (session_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_session`, `rd_a_scope → rd_lock_scope`, `rd_keep_history → cc_reject_truncate`, `rd_question → rd_question`.

**İndeks tanımları**

```sql
CREATE INDEX questions_organization_id_307bbe1f ON public.questions USING btree (organization_id);
CREATE UNIQUE INDEX questions_pkey ON public.questions USING btree (id);
CREATE INDEX questions_session_id_6232d3ef ON public.questions USING btree (session_id);
CREATE UNIQUE INDEX rd_questions_key ON public.questions USING btree (session_id, "position");
CREATE UNIQUE INDEX rd_questions_scope ON public.questions USING btree (organization_id, id);
CREATE UNIQUE INDEX rd_questions_session_uq ON public.questions USING btree (session_id, id);
```

### responses · qa.Response

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
text_value text NOT NULL
rating_value integer NULL
organization_id uuid NOT NULL
question_id uuid NOT NULL
participant_id uuid NOT NULL
session_id uuid NOT NULL
```

- `rd_participant_session_fk` · FOREIGN KEY (session_id, participant_id) REFERENCES test_participants(session_id, id)
- `rd_question_session_fk` · FOREIGN KEY (session_id, question_id) REFERENCES questions(session_id, id)
- `rd_responses_fields` · CHECK (((((rating_value >= 1) AND (rating_value <= 5)) AND (rating_value IS NOT NULL) AND (text_value = ''::text)) OR ((rating_value IS NULL) AND (text_value ~ '\S'::text))))
- `rd_responses_key` · UNIQUE (participant_id, question_id)
- `rd_responses_participant` · FOREIGN KEY (organization_id, participant_id) REFERENCES test_participants(organization_id, id)
- `rd_responses_question` · FOREIGN KEY (organization_id, question_id) REFERENCES questions(organization_id, id)
- `rd_responses_scope` · UNIQUE (organization_id, id)
- `rd_responses_session` · FOREIGN KEY (organization_id, session_id) REFERENCES test_sessions(organization_id, id)
- `responses_organization_id_db45e0f4_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `responses_participant_id_1f4f92ec_fk_test_participants_id` · FOREIGN KEY (participant_id) REFERENCES test_participants(id) DEFERRABLE INITIALLY DEFERRED
- `responses_pkey` · PRIMARY KEY (id)
- `responses_question_id_d207dd66_fk_questions_id` · FOREIGN KEY (question_id) REFERENCES questions(id) DEFERRABLE INITIALLY DEFERRED
- `responses_rating_value_check` · CHECK ((rating_value >= 0))
- `responses_session_id_04dab47e_fk_test_sessions_id` · FOREIGN KEY (session_id) REFERENCES test_sessions(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_session`, `rd_a_scope → rd_lock_scope`, `rd_keep_history → cc_reject_truncate`, `rd_response → rd_response`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX rd_responses_key ON public.responses USING btree (participant_id, question_id);
CREATE UNIQUE INDEX rd_responses_scope ON public.responses USING btree (organization_id, id);
CREATE INDEX responses_organization_id_db45e0f4 ON public.responses USING btree (organization_id);
CREATE INDEX responses_participant_id_1f4f92ec ON public.responses USING btree (participant_id);
CREATE UNIQUE INDEX responses_pkey ON public.responses USING btree (id);
CREATE INDEX responses_question_id_d207dd66 ON public.responses USING btree (question_id);
CREATE INDEX responses_session_id_04dab47e ON public.responses USING btree (session_id);
```

### bugs · qa.Bug

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
title character varying(255) NOT NULL
description text NOT NULL
steps text NOT NULL
expected text NOT NULL
actual text NOT NULL
severity character varying(32) NOT NULL
status character varying(24) NOT NULL
not_applicable_reason text NOT NULL
build_id uuid NOT NULL
duplicate_of_id uuid NULL
evidence_file_id uuid NULL
fixed_build_id uuid NULL
organization_id uuid NOT NULL
owner_member_id uuid NULL
project_id uuid NOT NULL
verified_build_id uuid NULL
participant_id uuid NULL
session_id uuid NULL
```

- `bugs_build_id_20065b0b_fk_builds_id` · FOREIGN KEY (build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_duplicate_of_id_80ed63e0_fk_bugs_id` · FOREIGN KEY (duplicate_of_id) REFERENCES bugs(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_evidence_file_id_28b7ca65_fk_files_id` · FOREIGN KEY (evidence_file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_fixed_build_id_f873762a_fk_builds_id` · FOREIGN KEY (fixed_build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_organization_id_3b2abeec_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_owner_member_id_8825240e_fk_memberships_id` · FOREIGN KEY (owner_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_participant_id_a850675a_fk_test_participants_id` · FOREIGN KEY (participant_id) REFERENCES test_participants(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_pkey` · PRIMARY KEY (id)
- `bugs_project_id_a7a94ba7_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_session_id_3ba557b4_fk_test_sessions_id` · FOREIGN KEY (session_id) REFERENCES test_sessions(id) DEFERRABLE INITIALLY DEFERRED
- `bugs_verified_build_id_e293ffae_fk_builds_id` · FOREIGN KEY (verified_build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `rd_bugs_build` · FOREIGN KEY (organization_id, build_id) REFERENCES builds(organization_id, id)
- `rd_bugs_duplicate_of` · FOREIGN KEY (organization_id, duplicate_of_id) REFERENCES bugs(organization_id, id)
- `rd_bugs_evidence_file` · FOREIGN KEY (organization_id, evidence_file_id) REFERENCES files(organization_id, id)
- `rd_bugs_fields` · CHECK ((((severity)::text = ANY ((ARRAY['minor'::character varying, 'major'::character varying, 'critical'::character varying, 'blocker'::character varying])::text[])) AND ((status)::text = ANY ((ARRAY['open'::character varying, 'triaged'::character varying, 'in_progress'::character varying, 'resolved'::character varying, 'verified'::character varying, 'closed'::character varying, 'reopened'::character varying, 'duplicate'::character varying, 'not_applicable'::character varying])::text[])) AND ((participant_id IS NULL) OR (session_id IS NOT NULL)) AND (((status)::text = 'duplicate'::text) = (duplicate_of_id IS NOT NULL)) AND ((duplicate_of_id IS NULL) OR (duplicate_of_id <> id)) AND (((status)::text <> 'not_applicable'::text) OR (not_applicable_reason ~ '\S'::text))))
- `rd_bugs_fixed_build` · FOREIGN KEY (organization_id, fixed_build_id) REFERENCES builds(organization_id, id)
- `rd_bugs_owner_member` · FOREIGN KEY (organization_id, owner_member_id) REFERENCES memberships(organization_id, id)
- `rd_bugs_participant` · FOREIGN KEY (organization_id, participant_id) REFERENCES test_participants(organization_id, id)
- `rd_bugs_project` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `rd_bugs_project_uq` · UNIQUE (project_id, id)
- `rd_bugs_scope` · UNIQUE (organization_id, id)
- `rd_bugs_session` · FOREIGN KEY (organization_id, session_id) REFERENCES test_sessions(organization_id, id)
- `rd_bugs_verified_build` · FOREIGN KEY (organization_id, verified_build_id) REFERENCES builds(organization_id, id)
- `rd_duplicate` · FOREIGN KEY (project_id, duplicate_of_id) REFERENCES bugs(project_id, id)
- `rd_fixed` · FOREIGN KEY (project_id, fixed_build_id) REFERENCES builds(project_id, id)
- `rd_participant_session` · FOREIGN KEY (session_id, participant_id) REFERENCES test_participants(session_id, id)
- `rd_reported` · FOREIGN KEY (project_id, build_id) REFERENCES builds(project_id, id)
- `rd_session_build` · FOREIGN KEY (build_id, session_id) REFERENCES test_sessions(build_id, id)
- `rd_verified` · FOREIGN KEY (project_id, verified_build_id) REFERENCES builds(project_id, id)

**Trigger** · `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`, `rd_a_scope → rd_lock_scope`, `rd_bug → rd_bug`, `rd_gate → rd_recheck`, `rd_keep_history → cc_reject_truncate`, `rd_owner → rd_owner`.

**İndeks tanımları**

```sql
CREATE INDEX bugs_build_id_20065b0b ON public.bugs USING btree (build_id);
CREATE INDEX bugs_duplicate_of_id_80ed63e0 ON public.bugs USING btree (duplicate_of_id);
CREATE INDEX bugs_evidence_file_id_28b7ca65 ON public.bugs USING btree (evidence_file_id);
CREATE INDEX bugs_fixed_build_id_f873762a ON public.bugs USING btree (fixed_build_id);
CREATE INDEX bugs_organization_id_3b2abeec ON public.bugs USING btree (organization_id);
CREATE INDEX bugs_owner_member_id_8825240e ON public.bugs USING btree (owner_member_id);
CREATE INDEX bugs_participant_id_a850675a ON public.bugs USING btree (participant_id);
CREATE UNIQUE INDEX bugs_pkey ON public.bugs USING btree (id);
CREATE INDEX bugs_project_id_a7a94ba7 ON public.bugs USING btree (project_id);
CREATE INDEX bugs_session_id_3ba557b4 ON public.bugs USING btree (session_id);
CREATE INDEX bugs_verified_build_id_e293ffae ON public.bugs USING btree (verified_build_id);
CREATE UNIQUE INDEX rd_bugs_project_uq ON public.bugs USING btree (project_id, id);
CREATE UNIQUE INDEX rd_bugs_scope ON public.bugs USING btree (organization_id, id);
CREATE INDEX rd_gate_bug_idx ON public.bugs USING btree (build_id, status, severity);
```

### assets · assets.Asset

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
name character varying(255) NOT NULL
category character varying(16) NOT NULL
description text NOT NULL
visibility character varying(16) NOT NULL
archived_at timestamp with time zone NULL
organization_id uuid NOT NULL
```

- `asset_scope_uq` · UNIQUE (organization_id, id)
- `asset_values_ck` · CHECK ((((name)::text ~ '[^[:space:]]'::text) AND ((category)::text = ANY ((ARRAY['model'::character varying, 'animation'::character varying, 'audio'::character varying, 'image'::character varying, 'code'::character varying, 'other'::character varying])::text[])) AND ((visibility)::text = ANY ((ARRAY['internal'::character varying, 'client'::character varying])::text[]))))
- `assets_organization_id_3a792aab_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `assets_pkey` · PRIMARY KEY (id)

**Trigger** · Yok.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX asset_scope_uq ON public.assets USING btree (organization_id, id);
CREATE INDEX assets_organiz_1842a8_idx ON public.assets USING btree (organization_id, category, updated_at);
CREATE INDEX assets_organization_id_3a792aab ON public.assets USING btree (organization_id);
CREATE UNIQUE INDEX assets_pkey ON public.assets USING btree (id);
```

### asset_versions · assets.AssetVersion

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
version_label character varying(255) NOT NULL
engine character varying(100) NOT NULL
compatibility_note text NOT NULL
notes text NOT NULL
file_snapshot jsonb NOT NULL
asset_id uuid NOT NULL
author_member_id uuid NULL
file_id uuid NOT NULL
organization_id uuid NOT NULL
```

- `a_asset_versions_asset_fk` · FOREIGN KEY (organization_id, asset_id) REFERENCES assets(organization_id, id)
- `a_asset_versions_author_member_fk` · FOREIGN KEY (organization_id, author_member_id) REFERENCES memberships(organization_id, id)
- `a_asset_versions_file_fk` · FOREIGN KEY (organization_id, file_id) REFERENCES files(organization_id, id)
- `asset_label_ck` · CHECK (((version_label)::text ~ '[^[:space:]]'::text))
- `asset_license_required` · TRIGGER DEFERRABLE INITIALLY DEFERRED
- `asset_version_label_uq` · UNIQUE (asset_id, version_label)
- `asset_version_scope_uq` · UNIQUE (organization_id, id)
- `asset_versions_asset_id_f5f18999_fk_assets_id` · FOREIGN KEY (asset_id) REFERENCES assets(id) DEFERRABLE INITIALLY DEFERRED
- `asset_versions_author_member_id_a9865aaf_fk_memberships_id` · FOREIGN KEY (author_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `asset_versions_file_id_8f446ba7_fk_files_id` · FOREIGN KEY (file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `asset_versions_organization_id_8b0b8b59_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `asset_versions_pkey` · PRIMARY KEY (id)

**Trigger** · `asset_history_guard → asset_history_guard`, `asset_license_required → asset_license_required`, `asset_no_truncate → asset_history_guard`, `asset_version_snapshot → asset_version_snapshot`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX asset_version_label_uq ON public.asset_versions USING btree (asset_id, version_label);
CREATE UNIQUE INDEX asset_version_scope_uq ON public.asset_versions USING btree (organization_id, id);
CREATE INDEX asset_versions_asset_id_f5f18999 ON public.asset_versions USING btree (asset_id);
CREATE INDEX asset_versions_author_member_id_a9865aaf ON public.asset_versions USING btree (author_member_id);
CREATE INDEX asset_versions_file_id_8f446ba7 ON public.asset_versions USING btree (file_id);
CREATE INDEX asset_versions_organization_id_8b0b8b59 ON public.asset_versions USING btree (organization_id);
CREATE UNIQUE INDEX asset_versions_pkey ON public.asset_versions USING btree (id);
```

### asset_licenses · assets.AssetLicense

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
source_url character varying(2048) NOT NULL
reuse_status character varying(12) NOT NULL
restrictions_text text NOT NULL
client_permission_note text NOT NULL
reviewed_at timestamp with time zone NULL
client_permission_file_id uuid NULL
license_file_id uuid NULL
organization_id uuid NOT NULL
owner_party_id uuid NULL
reviewed_by_id uuid NULL
asset_version_id uuid NOT NULL
```

- `a_asset_licenses_asset_version_fk` · FOREIGN KEY (organization_id, asset_version_id) REFERENCES asset_versions(organization_id, id)
- `a_asset_licenses_client_permission_file_fk` · FOREIGN KEY (organization_id, client_permission_file_id) REFERENCES files(organization_id, id)
- `a_asset_licenses_license_file_fk` · FOREIGN KEY (organization_id, license_file_id) REFERENCES files(organization_id, id)
- `a_asset_licenses_owner_party_fk` · FOREIGN KEY (organization_id, owner_party_id) REFERENCES parties(organization_id, id)
- `a_asset_licenses_reviewed_by_fk` · FOREIGN KEY (organization_id, reviewed_by_id) REFERENCES memberships(organization_id, id)
- `asset_license_required` · TRIGGER DEFERRABLE INITIALLY DEFERRED
- `asset_license_values_ck` · CHECK ((((reuse_status)::text = ANY ((ARRAY['allowed'::character varying, 'restricted'::character varying, 'unknown'::character varying])::text[])) AND ((reviewed_at IS NULL) = (reviewed_by_id IS NULL)) AND (((source_url)::text = ''::text) OR ((source_url)::text ~ '^https?://[^/@?#[:space:]]+(/[^?#[:space:]]*)?$'::text))))
- `asset_licenses_asset_version_id_99895e7d_fk_asset_versions_id` · FOREIGN KEY (asset_version_id) REFERENCES asset_versions(id) DEFERRABLE INITIALLY DEFERRED
- `asset_licenses_asset_version_id_key` · UNIQUE (asset_version_id)
- `asset_licenses_client_permission_file_id_0723a73f_fk_files_id` · FOREIGN KEY (client_permission_file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `asset_licenses_license_file_id_8da91491_fk_files_id` · FOREIGN KEY (license_file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `asset_licenses_organization_id_a1967462_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `asset_licenses_owner_party_id_c48ace40_fk_parties_id` · FOREIGN KEY (owner_party_id) REFERENCES parties(id) DEFERRABLE INITIALLY DEFERRED
- `asset_licenses_pkey` · PRIMARY KEY (id)
- `asset_licenses_reviewed_by_id_1a6853a0_fk_memberships_id` · FOREIGN KEY (reviewed_by_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `asset_license_check → asset_license_check`, `asset_license_required → asset_license_required`, `asset_no_truncate → asset_history_guard`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX asset_licenses_asset_version_id_key ON public.asset_licenses USING btree (asset_version_id);
CREATE INDEX asset_licenses_client_permission_file_id_0723a73f ON public.asset_licenses USING btree (client_permission_file_id);
CREATE INDEX asset_licenses_license_file_id_8da91491 ON public.asset_licenses USING btree (license_file_id);
CREATE INDEX asset_licenses_organization_id_a1967462 ON public.asset_licenses USING btree (organization_id);
CREATE INDEX asset_licenses_owner_party_id_c48ace40 ON public.asset_licenses USING btree (owner_party_id);
CREATE UNIQUE INDEX asset_licenses_pkey ON public.asset_licenses USING btree (id);
CREATE INDEX asset_licenses_reviewed_by_id_1a6853a0 ON public.asset_licenses USING btree (reviewed_by_id);
```

### project_assets · assets.ProjectAsset

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
purpose text NOT NULL
checked_at timestamp with time zone NOT NULL
exception_reason text NOT NULL
status_at_check character varying(12) NOT NULL
asset_version_id uuid NOT NULL
checked_by_id uuid NOT NULL
organization_id uuid NOT NULL
project_id uuid NOT NULL
```

- `a_project_assets_asset_version_fk` · FOREIGN KEY (organization_id, asset_version_id) REFERENCES asset_versions(organization_id, id)
- `a_project_assets_checked_by_fk` · FOREIGN KEY (organization_id, checked_by_id) REFERENCES memberships(organization_id, id)
- `a_project_assets_project_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `asset_purpose_ck` · CHECK ((purpose ~ '[^[:space:]]'::text))
- `project_asset_version_uq` · UNIQUE (project_id, asset_version_id)
- `project_assets_asset_version_id_d4b8e045_fk_asset_versions_id` · FOREIGN KEY (asset_version_id) REFERENCES asset_versions(id) DEFERRABLE INITIALLY DEFERRED
- `project_assets_checked_by_id_0595c77d_fk_memberships_id` · FOREIGN KEY (checked_by_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `project_assets_organization_id_8f35bfa8_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `project_assets_pkey` · PRIMARY KEY (id)
- `project_assets_project_id_62bde771_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · `asset_check_link → asset_check_link`, `asset_history_guard → asset_history_guard`, `asset_no_truncate → asset_history_guard`, `core_keep_history → core_keep_archived_history`, `core_open_project → core_open_direct`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX project_asset_version_uq ON public.project_assets USING btree (project_id, asset_version_id);
CREATE INDEX project_assets_asset_version_id_d4b8e045 ON public.project_assets USING btree (asset_version_id);
CREATE INDEX project_assets_checked_by_id_0595c77d ON public.project_assets USING btree (checked_by_id);
CREATE INDEX project_assets_organization_id_8f35bfa8 ON public.project_assets USING btree (organization_id);
CREATE UNIQUE INDEX project_assets_pkey ON public.project_assets USING btree (id);
CREATE INDEX project_assets_project_id_62bde771 ON public.project_assets USING btree (project_id);
```

### tags · assets.Tag

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
name character varying(100) NOT NULL
normalized_name text NOT NULL
organization_id uuid NOT NULL
```

- `tag_normalized_uq` · UNIQUE (organization_id, normalized_name)
- `tag_scope_uq` · UNIQUE (organization_id, id)
- `tags_organization_id_9c031ee1_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `tags_pkey` · PRIMARY KEY (id)

**Trigger** · `asset_tag_normalize → asset_tag_normalize`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX tag_normalized_uq ON public.tags USING btree (organization_id, normalized_name);
CREATE UNIQUE INDEX tag_scope_uq ON public.tags USING btree (organization_id, id);
CREATE INDEX tags_organization_id_9c031ee1 ON public.tags USING btree (organization_id);
CREATE UNIQUE INDEX tags_pkey ON public.tags USING btree (id);
```

### asset_tags · assets.AssetTag

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
asset_id uuid NOT NULL
organization_id uuid NOT NULL
tag_id uuid NOT NULL
```

- `a_asset_tags_asset_fk` · FOREIGN KEY (organization_id, asset_id) REFERENCES assets(organization_id, id)
- `a_asset_tags_tag_fk` · FOREIGN KEY (organization_id, tag_id) REFERENCES tags(organization_id, id)
- `asset_tag_uq` · UNIQUE (asset_id, tag_id)
- `asset_tags_asset_id_f071da0c_fk_assets_id` · FOREIGN KEY (asset_id) REFERENCES assets(id) DEFERRABLE INITIALLY DEFERRED
- `asset_tags_organization_id_54dbf07b_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `asset_tags_pkey` · PRIMARY KEY (id)
- `asset_tags_tag_id_eab9bb81_fk_tags_id` · FOREIGN KEY (tag_id) REFERENCES tags(id) DEFERRABLE INITIALLY DEFERRED

**Trigger** · Yok.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX asset_tag_uq ON public.asset_tags USING btree (asset_id, tag_id);
CREATE INDEX asset_tags_asset_id_f071da0c ON public.asset_tags USING btree (asset_id);
CREATE INDEX asset_tags_organization_id_54dbf07b ON public.asset_tags USING btree (organization_id);
CREATE UNIQUE INDEX asset_tags_pkey ON public.asset_tags USING btree (id);
CREATE INDEX asset_tags_tag_id_eab9bb81 ON public.asset_tags USING btree (tag_id);
```

### opportunities · crm.Opportunity

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
type character varying(20) NOT NULL
title character varying(255) NOT NULL
stage character varying(20) NOT NULL
previous_stage character varying(20) NOT NULL
next_followup_on date NULL
estimated_value_original numeric(18,2) NULL
currency character varying(3) NOT NULL
lost_reason text NOT NULL
contact_id uuid NULL
converted_project_id uuid NULL
organization_id uuid NOT NULL
owner_member_id uuid NULL
party_id uuid NOT NULL
project_id uuid NULL
```

- `c_opportunities_contact_fk` · FOREIGN KEY (organization_id, contact_id) REFERENCES contacts(organization_id, id)
- `c_opportunities_converted_project_fk` · FOREIGN KEY (organization_id, converted_project_id) REFERENCES projects(organization_id, id)
- `c_opportunities_owner_member_fk` · FOREIGN KEY (organization_id, owner_member_id) REFERENCES memberships(organization_id, id)
- `c_opportunities_party_fk` · FOREIGN KEY (organization_id, party_id) REFERENCES parties(organization_id, id)
- `c_opportunities_project_fk` · FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id)
- `crm_contact_party_fk` · FOREIGN KEY (party_id, contact_id) REFERENCES contacts(party_id, id)
- `crm_opportunity_ck` · CHECK ((((type)::text = ANY ((ARRAY['publisher_deal'::character varying, 'codev_sale'::character varying])::text[])) AND ((title)::text ~ '[^[:space:]]'::text) AND ((stage)::text = ANY ((ARRAY['identified'::character varying, 'contacted'::character varying, 'materials_sent'::character varying, 'meeting'::character varying, 'proposal'::character varying, 'won'::character varying, 'lost'::character varying, 'paused'::character varying])::text[])) AND (((estimated_value_original IS NULL) AND ((currency)::text = ''::text)) OR ((estimated_value_original IS NOT NULL) AND (estimated_value_original >= (0)::numeric) AND ((currency)::text ~ '^[A-Z]{3}$'::text))) AND (((stage)::text <> 'lost'::text) OR (lost_reason ~ '[^[:space:]]'::text))))
- `crm_party_opp_key` · UNIQUE (party_id, id)
- `opportunities_contact_id_4ffcc056_fk_contacts_id` · FOREIGN KEY (contact_id) REFERENCES contacts(id) DEFERRABLE INITIALLY DEFERRED
- `opportunities_converted_project_id_9411acdb_fk_projects_id` · FOREIGN KEY (converted_project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `opportunities_organization_id_9a96ecb8_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `opportunities_owner_member_id_ee63181c_fk_memberships_id` · FOREIGN KEY (owner_member_id) REFERENCES memberships(id) DEFERRABLE INITIALLY DEFERRED
- `opportunities_party_id_d6bc39f8_fk_parties_id` · FOREIGN KEY (party_id) REFERENCES parties(id) DEFERRABLE INITIALLY DEFERRED
- `opportunities_pkey` · PRIMARY KEY (id)
- `opportunities_project_id_ed3760d9_fk_projects_id` · FOREIGN KEY (project_id) REFERENCES projects(id) DEFERRABLE INITIALLY DEFERRED
- `opportunity_scope_uq` · UNIQUE (organization_id, id)

**Trigger** · `crm_guard → crm_opportunity_guard`.

**İndeks tanımları**

```sql
CREATE UNIQUE INDEX crm_party_opp_key ON public.opportunities USING btree (party_id, id);
CREATE INDEX opportuniti_organiz_eff32a_idx ON public.opportunities USING btree (organization_id, stage, next_followup_on);
CREATE INDEX opportunities_contact_id_4ffcc056 ON public.opportunities USING btree (contact_id);
CREATE INDEX opportunities_converted_project_id_9411acdb ON public.opportunities USING btree (converted_project_id);
CREATE INDEX opportunities_organization_id_9a96ecb8 ON public.opportunities USING btree (organization_id);
CREATE INDEX opportunities_owner_member_id_ee63181c ON public.opportunities USING btree (owner_member_id);
CREATE INDEX opportunities_party_id_d6bc39f8 ON public.opportunities USING btree (party_id);
CREATE UNIQUE INDEX opportunities_pkey ON public.opportunities USING btree (id);
CREATE INDEX opportunities_project_id_ed3760d9 ON public.opportunities USING btree (project_id);
CREATE UNIQUE INDEX opportunity_scope_uq ON public.opportunities USING btree (organization_id, id);
```

### activities · crm.Activity

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
occurred_at timestamp with time zone NOT NULL
channel character varying(12) NOT NULL
summary text NOT NULL
next_action text NOT NULL
followup_on date NULL
contact_id uuid NULL
organization_id uuid NOT NULL
opportunity_id uuid NOT NULL
party_id uuid NOT NULL
```

- `activities_contact_id_d97aeee7_fk_contacts_id` · FOREIGN KEY (contact_id) REFERENCES contacts(id) DEFERRABLE INITIALLY DEFERRED
- `activities_opportunity_id_34f2ec07_fk_opportunities_id` · FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) DEFERRABLE INITIALLY DEFERRED
- `activities_organization_id_ebf969e4_fk_organizations_id` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `activities_pkey` · PRIMARY KEY (id)
- `c_activities_contact_fk` · FOREIGN KEY (organization_id, contact_id) REFERENCES contacts(organization_id, id)
- `c_activities_opportunity_fk` · FOREIGN KEY (organization_id, opportunity_id) REFERENCES opportunities(organization_id, id)
- `crm_activity_ck` · CHECK ((((channel)::text = ANY ((ARRAY['call'::character varying, 'email'::character varying, 'meeting'::character varying, 'other'::character varying])::text[])) AND (summary ~ '[^[:space:]]'::text)))
- `crm_activity_contact_fk` · FOREIGN KEY (party_id, contact_id) REFERENCES contacts(party_id, id)
- `crm_activity_party_fk` · FOREIGN KEY (party_id, opportunity_id) REFERENCES opportunities(party_id, id)

**Trigger** · `crm_activity_context → crm_activity_context`, `crm_activity_no_truncate → crm_history_guard`, `crm_followup → crm_followup`, `crm_history → crm_history_guard`.

**İndeks tanımları**

```sql
CREATE INDEX activities_contact_id_d97aeee7 ON public.activities USING btree (contact_id);
CREATE INDEX activities_opportu_759fea_idx ON public.activities USING btree (opportunity_id, occurred_at, id);
CREATE INDEX activities_opportunity_id_34f2ec07 ON public.activities USING btree (opportunity_id);
CREATE INDEX activities_organization_id_ebf969e4 ON public.activities USING btree (organization_id);
CREATE UNIQUE INDEX activities_pkey ON public.activities USING btree (id);
```

### opportunity_materials · crm.OpportunityMaterial

```sql
id uuid NOT NULL
created_at timestamp with time zone NOT NULL
updated_at timestamp with time zone NOT NULL
sent_at timestamp with time zone NOT NULL
note text NOT NULL
evidence_snapshot jsonb NOT NULL
build_id uuid NULL
file_id uuid NULL
opportunity_id uuid NOT NULL
organization_id uuid NOT NULL
build_project_id uuid NULL
```

- `c_opportunity_materials_build_fk` · FOREIGN KEY (organization_id, build_id) REFERENCES builds(organization_id, id)
- `c_opportunity_materials_file_fk` · FOREIGN KEY (organization_id, file_id) REFERENCES files(organization_id, id)
- `c_opportunity_materials_opportunity_fk` · FOREIGN KEY (organization_id, opportunity_id) REFERENCES opportunities(organization_id, id)
- `crm_material_ck` · CHECK (((file_id IS NOT NULL) OR (build_id IS NOT NULL)))
- `crm_material_project_fk` · FOREIGN KEY (build_project_id, build_id) REFERENCES builds(project_id, id)
- `opportunity_material_opportunity_id_7bcb9d83_fk_opportuni` · FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) DEFERRABLE INITIALLY DEFERRED
- `opportunity_material_organization_id_5dc7b227_fk_organizat` · FOREIGN KEY (organization_id) REFERENCES organizations(id) DEFERRABLE INITIALLY DEFERRED
- `opportunity_materials_build_id_0f64b40f_fk_builds_id` · FOREIGN KEY (build_id) REFERENCES builds(id) DEFERRABLE INITIALLY DEFERRED
- `opportunity_materials_file_id_979b9b9d_fk_files_id` · FOREIGN KEY (file_id) REFERENCES files(id) DEFERRABLE INITIALLY DEFERRED
- `opportunity_materials_pkey` · PRIMARY KEY (id)

**Trigger** · `crm_history → crm_history_guard`, `crm_material_evidence → crm_material_evidence`, `crm_material_no_truncate → crm_history_guard`.

**İndeks tanımları**

```sql
CREATE INDEX opportunity_materials_build_id_0f64b40f ON public.opportunity_materials USING btree (build_id);
CREATE INDEX opportunity_materials_file_id_979b9b9d ON public.opportunity_materials USING btree (file_id);
CREATE INDEX opportunity_materials_opportunity_id_7bcb9d83 ON public.opportunity_materials USING btree (opportunity_id);
CREATE INDEX opportunity_materials_organization_id_5dc7b227 ON public.opportunity_materials USING btree (organization_id);
CREATE UNIQUE INDEX opportunity_materials_pkey ON public.opportunity_materials USING btree (id);
CREATE INDEX opportunity_opportu_2261b9_idx ON public.opportunity_materials USING btree (opportunity_id, sent_at, id);
```

## Eklenti dışı rutinler

- `FUNCTION asset_check_link()`
- `FUNCTION asset_history_guard()`
- `FUNCTION asset_license_check()`
- `FUNCTION asset_license_required()`
- `FUNCTION asset_owner_kind_check()`
- `FUNCTION asset_tag_key(input text)`
- `FUNCTION asset_tag_normalize()`
- `FUNCTION asset_version_snapshot()`
- `FUNCTION cc_allocation()`
- `FUNCTION cc_apply_decision()`
- `FUNCTION cc_billing()`
- `FUNCTION cc_change_quotes()`
- `FUNCTION cc_contract_open()`
- `FUNCTION cc_contract_versions()`
- `FUNCTION cc_currency()`
- `FUNCTION cc_decision()`
- `FUNCTION cc_deliverable()`
- `FUNCTION cc_item()`
- `FUNCTION cc_payment()`
- `FUNCTION cc_preserve_contract()`
- `FUNCTION cc_project_open()`
- `FUNCTION cc_protect_file()`
- `FUNCTION cc_quote_status()`
- `FUNCTION cc_refresh_quote()`
- `FUNCTION cc_reject_truncate()`
- `FUNCTION cc_request()`
- `FUNCTION cc_submission()`
- `FUNCTION cc_submission_status()`
- `FUNCTION cc_transition()`
- `FUNCTION cc_write_guard()`
- `FUNCTION core_keep_archived_history()`
- `FUNCTION core_open_bill()`
- `FUNCTION core_open_build()`
- `FUNCTION core_open_contract()`
- `FUNCTION core_open_decision()`
- `FUNCTION core_open_delivery()`
- `FUNCTION core_open_direct()`
- `FUNCTION core_open_quote()`
- `FUNCTION core_open_release()`
- `FUNCTION core_open_request()`
- `FUNCTION core_open_session()`
- `FUNCTION core_project_state()`
- `FUNCTION costing_apply_decision()`
- `PROCEDURE costing_approve_time(IN p_org uuid, IN p_actor uuid, IN p_entry uuid, IN p_request text)`
- `FUNCTION costing_guard_currency()`
- `FUNCTION costing_guard_expense()`
- `FUNCTION costing_guard_plan()`
- `FUNCTION costing_guard_time()`
- `FUNCTION costing_lock_member(p_member uuid)`
- `FUNCTION costing_mark_currency()`
- `FUNCTION crm_activity_context()`
- `FUNCTION crm_file_evidence(file_key uuid)`
- `FUNCTION crm_followup()`
- `FUNCTION crm_history_guard()`
- `FUNCTION crm_material_evidence()`
- `FUNCTION crm_opportunity_guard()`
- `FUNCTION rd_bug()`
- `FUNCTION rd_build()`
- `FUNCTION rd_candidate_changed()`
- `FUNCTION rd_check()`
- `FUNCTION rd_derived_audit()`
- `FUNCTION rd_file()`
- `FUNCTION rd_gate(rel uuid, candidate uuid)`
- `FUNCTION rd_lock_scope()`
- `FUNCTION rd_own_tester(member uuid, contact uuid)`
- `FUNCTION rd_owner()`
- `FUNCTION rd_participant()`
- `FUNCTION rd_project_assignee(member uuid, project uuid)`
- `FUNCTION rd_question()`
- `FUNCTION rd_recheck()`
- `FUNCTION rd_release()`
- `FUNCTION rd_response()`
- `FUNCTION rd_session()`
- `FUNCTION rd_shared(file_key uuid, build_key uuid)`
- `FUNCTION reject_audit_mutation()`
