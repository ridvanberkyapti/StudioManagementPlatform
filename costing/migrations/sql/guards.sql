-- The first financial row leaves a permanent marker even if that row is later deleted.
CREATE FUNCTION costing_mark_currency() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE organizations SET currency_locked_at = statement_timestamp(), updated_at = statement_timestamp()
    WHERE id = NEW.organization_id AND currency_locked_at IS NULL;
    RETURN NEW;
END $$;

CREATE FUNCTION costing_guard_currency() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.currency_locked_at IS NOT NULL AND
        (NEW.currency_locked_at IS DISTINCT FROM OLD.currency_locked_at OR NEW.base_currency <> OLD.base_currency) THEN
        RAISE EXCEPTION 'Mali kayıt sonrası baz para birimi kilitlidir.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER protect_currency BEFORE UPDATE ON organizations
FOR EACH ROW EXECUTE FUNCTION costing_guard_currency();
CREATE TRIGGER rate_currency BEFORE INSERT OR UPDATE OF organization_id ON cost_rates
FOR EACH ROW EXECUTE FUNCTION costing_mark_currency();
CREATE TRIGGER time_currency BEFORE INSERT OR UPDATE OF organization_id ON time_entries
FOR EACH ROW EXECUTE FUNCTION costing_mark_currency();
CREATE TRIGGER expense_currency BEFORE INSERT OR UPDATE OF organization_id ON expenses
FOR EACH ROW EXECUTE FUNCTION costing_mark_currency();

-- Serialize competing totals even when no child row exists yet. A physical parent
-- update also creates a write conflict under REPEATABLE READ / SERIALIZABLE.
CREATE FUNCTION costing_lock_member(p_member uuid) RETURNS void LANGUAGE sql AS $$
    UPDATE memberships SET updated_at = updated_at WHERE id = p_member;
$$;

CREATE FUNCTION costing_guard_time() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    used_minutes bigint;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status IN ('approved','submitted') THEN
            RAISE EXCEPTION 'Onaylı veya gönderilmiş çalışma silinemez.' USING ERRCODE='23514';
        END IF;
        RETURN OLD;
    END IF;
    IF TG_OP = 'INSERT' AND NEW.status <> 'draft' THEN
        RAISE EXCEPTION 'Çalışma taslak olarak başlar.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='INSERT' AND NOT EXISTS (
        SELECT 1 FROM memberships m JOIN users u ON u.id=m.user_id
        JOIN projects p ON p.id=NEW.project_id AND p.organization_id=m.organization_id
        WHERE m.id=NEW.member_id AND m.organization_id=NEW.organization_id AND m.active AND u.is_active
          AND (m.role='admin' OR (m.role='project_manager' AND p.manager_member_id=m.id)
               OR (m.role='member' AND EXISTS (SELECT 1 FROM project_members pm
                   WHERE pm.project_id=p.id AND pm.member_id=m.id AND pm.project_role IN ('member','manager'))))
    ) THEN
        RAISE EXCEPTION 'Çalışan projeye atanmış olmalıdır.' USING ERRCODE='23514';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF (NEW.id, NEW.organization_id, NEW.member_id, NEW.project_id)
            IS DISTINCT FROM (OLD.id, OLD.organization_id, OLD.member_id, OLD.project_id) THEN
            RAISE EXCEPTION 'Çalışmanın kimliği ve kapsamı değiştirilemez.' USING ERRCODE='23514';
        END IF;
        IF pg_trigger_depth() = 1 AND (OLD.status IN ('approved','submitted') OR
            NOT (NEW.status IN ('draft','submitted') OR (OLD.status='returned' AND NEW.status='returned'))) THEN
            RAISE EXCEPTION 'Geçersiz çalışma geçişi veya korunan kayıt.' USING ERRCODE='23514';
        END IF;
    END IF;
    IF NEW.status <> 'approved' AND (NEW.rate_snapshot_base IS NOT NULL OR NEW.cost_base IS NOT NULL OR
        NEW.approved_by IS NOT NULL OR NEW.approved_at IS NOT NULL) THEN
        RAISE EXCEPTION 'Maliyet snapshot alanları onay sırasında yazılır.' USING ERRCODE='23514';
    END IF;
    IF NEW.status='approved' AND (NEW.approved_by IS NULL OR NEW.approved_at IS NULL
        OR NEW.rate_snapshot_base IS NULL OR NEW.cost_base IS DISTINCT FROM round(NEW.minutes*NEW.rate_snapshot_base/60,2)) THEN
        RAISE EXCEPTION 'Onaylı çalışma için geçerli snapshot gereklidir.' USING ERRCODE='23514';
    END IF;
    IF NEW.status <> 'returned' THEN NEW.return_reason := NULL; END IF;
    PERFORM costing_lock_member(NEW.member_id);
    SELECT coalesce(sum(minutes),0) INTO used_minutes FROM time_entries
      WHERE member_id=NEW.member_id AND work_date=NEW.work_date AND id<>NEW.id;
    IF used_minutes + NEW.minutes > 1440 THEN
        RAISE EXCEPTION 'Günlük çalışma süresi 1440 dakikayı aşamaz.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER protect_time BEFORE INSERT OR UPDATE OR DELETE ON time_entries
FOR EACH ROW EXECUTE FUNCTION costing_guard_time();

CREATE FUNCTION costing_guard_expense() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        IF OLD.status <> 'draft' THEN
            RAISE EXCEPTION 'Onaylı veya iptal edilmiş gider silinemez.' USING ERRCODE='23514';
        END IF;
        RETURN OLD;
    END IF;
    IF TG_OP='INSERT' AND NEW.status <> 'draft' THEN
        RAISE EXCEPTION 'Gider taslak olarak başlar.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND (OLD.status='void' OR
        (pg_trigger_depth()=1 AND (OLD.status<>'draft' OR OLD.status<>NEW.status)) OR
        (OLD.organization_id, OLD.project_id, OLD.id) IS DISTINCT FROM (NEW.organization_id, NEW.project_id, NEW.id)) THEN
        RAISE EXCEPTION 'Gider geçişi veya mali alan değişikliği yasak.' USING ERRCODE='23514';
    END IF;
    IF NEW.status='void' AND nullif(btrim(NEW.void_reason),'') IS NULL THEN
        RAISE EXCEPTION 'İptal gerekçesi zorunludur.' USING ERRCODE='23514';
    END IF;
    IF NEW.status='draft' AND (NEW.approved_by IS NOT NULL OR NEW.void_reason IS NOT NULL) THEN
        RAISE EXCEPTION 'Taslak giderde karar bilgisi olamaz.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND OLD.status='approved' AND (
        NEW.status<>'void' OR (NEW.amount_original,NEW.currency,NEW.fx_rate,NEW.fx_date,NEW.fx_source,
        NEW.incurred_on,NEW.expense_type,NEW.approved_by,NEW.document_ref,NEW.description)
        IS DISTINCT FROM (OLD.amount_original,OLD.currency,OLD.fx_rate,OLD.fx_date,OLD.fx_source,
        OLD.incurred_on,OLD.expense_type,OLD.approved_by,OLD.document_ref,OLD.description)) THEN
        RAISE EXCEPTION 'Onaylı giderin mali değerleri korunur.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER protect_expense BEFORE INSERT OR UPDATE OR DELETE ON expenses
FOR EACH ROW EXECUTE FUNCTION costing_guard_expense();

CREATE FUNCTION costing_guard_plan() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    capacity numeric;
    planned numeric;
BEGIN
    PERFORM costing_lock_member(NEW.member_id);
    IF TG_TABLE_NAME='allocations' THEN
        SELECT available_hours INTO capacity FROM capacity_weeks
          WHERE member_id=NEW.member_id AND week_start=NEW.week_start;
        SELECT coalesce(sum(planned_hours),0) INTO planned FROM allocations
          WHERE member_id=NEW.member_id AND week_start=NEW.week_start AND id<>NEW.id;
        IF planned + NEW.planned_hours > capacity THEN
            IF nullif(btrim(NEW.override_reason),'') IS NULL OR NOT EXISTS (
                SELECT 1 FROM memberships m JOIN users u ON u.id=m.user_id
                JOIN projects p ON p.id=NEW.project_id AND p.organization_id=m.organization_id
                WHERE m.id=NEW.override_by_id AND m.active AND u.is_active AND
                  (m.role='admin' OR (m.role='project_manager' AND p.manager_member_id=m.id))
            ) THEN
                RAISE EXCEPTION 'Kapasite aşımı için yetkili yönetici ve gerekçe gerekir.' USING ERRCODE='23514';
            END IF;
        END IF;
    ELSE
        SELECT sum(planned_hours) INTO planned FROM allocations
          WHERE member_id=NEW.member_id AND week_start=NEW.week_start;
        IF NEW.available_hours < planned AND
            (TG_OP='INSERT' OR NEW.available_hours IS DISTINCT FROM OLD.available_hours) THEN
            RAISE EXCEPTION 'Kapasiteyi azaltmadan önce haftalık atamaları düzenleyin.' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER guard_allocation BEFORE INSERT OR UPDATE ON allocations
FOR EACH ROW EXECUTE FUNCTION costing_guard_plan();
CREATE TRIGGER guard_capacity BEFORE INSERT OR UPDATE ON capacity_weeks
FOR EACH ROW EXECUTE FUNCTION costing_guard_plan();
