-- A write-only command view provides a nested, validated transition path.
-- It has no physical rows. PostgreSQL clients and the approval procedure use
-- the same permission, idempotency, snapshot and audit implementation.
CREATE VIEW costing_decisions AS
SELECT NULL::uuid AS org, NULL::uuid AS actor, NULL::uuid AS target,
       NULL::text AS action, NULL::text AS request_key, NULL::text AS reason,
       NULL::integer AS corrected_minutes WHERE false;

CREATE FUNCTION costing_apply_decision() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    entry time_entries%ROWTYPE;
    expense expenses%ROWTYPE;
    project projects%ROWTYPE;
    actor_role text;
    previous jsonb;
    result_row jsonb;
    rate numeric;
    event_id uuid := gen_random_uuid();
    reservation uuid;
    digest text;
    saved_digest text;
    stamp timestamptz := statement_timestamp();
    is_time boolean := NEW.action IN ('time.approve','time.return','time.correct');
BEGIN
    IF NEW.action IS NULL OR (NOT is_time AND NEW.action NOT IN ('expense.approve','expense.void'))
       OR nullif(btrim(NEW.request_key),'') IS NULL THEN
        RAISE EXCEPTION 'İşlem ve istek anahtarı geçersiz.' USING ERRCODE='22023';
    END IF;
    SELECT m.role INTO actor_role FROM memberships m JOIN users u ON m.user_id=u.id
      WHERE m.id=NEW.actor AND m.organization_id=NEW.org AND m.active AND u.is_active FOR SHARE OF m,u;
    IF is_time THEN
        SELECT * INTO STRICT entry FROM time_entries WHERE id=NEW.target AND organization_id=NEW.org FOR UPDATE;
        SELECT * INTO STRICT project FROM projects WHERE id=entry.project_id FOR SHARE;
        previous := to_jsonb(entry);
    ELSE
        SELECT * INTO STRICT expense FROM expenses WHERE id=NEW.target AND organization_id=NEW.org FOR UPDATE;
        SELECT * INTO STRICT project FROM projects WHERE id=expense.project_id FOR SHARE;
        previous := to_jsonb(expense);
    END IF;
    IF NOT coalesce(actor_role='admin' OR
        (is_time AND actor_role='project_manager' AND project.manager_member_id=NEW.actor) OR
        (NOT is_time AND actor_role='finance'),false) THEN
        RAISE EXCEPTION 'Bu projede mali karar yetkiniz yok.' USING ERRCODE='42501';
    END IF;

    digest := encode(sha256(convert_to(jsonb_build_array(NEW.target, NEW.reason, NEW.corrected_minutes)::text,'UTF8')),'hex');
    INSERT INTO idempotency_records(id,organization_id,actor_member_id,action,request_id,payload_hash,response_json,created_at,updated_at)
      VALUES(gen_random_uuid(),NEW.org,NEW.actor,NEW.action,NEW.request_key,digest,'{}',stamp,stamp)
      ON CONFLICT (actor_member_id,action,request_id) DO NOTHING RETURNING id INTO reservation;
    IF reservation IS NULL THEN
        SELECT payload_hash INTO STRICT saved_digest FROM idempotency_records
          WHERE actor_member_id=NEW.actor AND action=NEW.action AND request_id=NEW.request_key;
        IF saved_digest<>digest THEN
            RAISE EXCEPTION 'İstek anahtarı farklı içerikle kullanılmış.' USING ERRCODE='22023';
        END IF;
        RETURN NEW;
    END IF;
    IF project.state='archived' THEN
        RAISE EXCEPTION 'Arşivlenmiş projeye yazılamaz.' USING ERRCODE='23514';
    END IF;
    IF NEW.action IN ('time.return','time.correct','expense.void') AND nullif(btrim(NEW.reason),'') IS NULL THEN
        RAISE EXCEPTION 'İşlem gerekçesi zorunludur.' USING ERRCODE='23514';
    END IF;

    CASE NEW.action
    WHEN 'time.approve' THEN
        IF entry.status<>'submitted' THEN
            RAISE EXCEPTION 'Yalnız gönderilmiş çalışma onaylanabilir.' USING ERRCODE='23514';
        END IF;
        SELECT hourly_base INTO rate FROM cost_rates WHERE member_id=entry.member_id
          AND daterange(valid_from,valid_to,'[)') @> entry.work_date FOR SHARE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Çalışma gününde geçerli tarife yok.' USING ERRCODE='23514'; END IF;
        UPDATE time_entries SET status='approved',approved_by=NEW.actor,approved_at=stamp,
          rate_snapshot_base=rate,cost_base=round(minutes*rate/60,2),request_id=NEW.request_key,updated_at=stamp
          WHERE id=entry.id RETURNING to_jsonb(time_entries.*) INTO result_row;
    WHEN 'time.return' THEN
        IF entry.status<>'submitted' THEN RAISE EXCEPTION 'Yalnız gönderilmiş çalışma iade edilebilir.' USING ERRCODE='23514'; END IF;
        UPDATE time_entries SET status='returned',return_reason=NEW.reason,request_id=NEW.request_key,updated_at=stamp
          WHERE id=entry.id RETURNING to_jsonb(time_entries.*) INTO result_row;
    WHEN 'time.correct' THEN
        IF entry.status<>'approved' OR NEW.corrected_minutes IS NULL THEN
            RAISE EXCEPTION 'Düzeltme için onaylı kayıt ve yeni süre gerekir.' USING ERRCODE='23514';
        END IF;
        UPDATE time_entries SET minutes=NEW.corrected_minutes,cost_base=round(NEW.corrected_minutes*rate_snapshot_base/60,2),
          request_id=NEW.request_key,updated_at=stamp WHERE id=entry.id RETURNING to_jsonb(time_entries.*) INTO result_row;
    WHEN 'expense.approve' THEN
        IF expense.status<>'draft' THEN RAISE EXCEPTION 'Yalnız taslak gider onaylanabilir.' USING ERRCODE='23514'; END IF;
        UPDATE expenses SET status='approved',approved_by=NEW.actor,updated_at=stamp
          WHERE id=expense.id RETURNING to_jsonb(expenses.*) INTO result_row;
    WHEN 'expense.void' THEN
        IF expense.status='void' THEN RAISE EXCEPTION 'Gider zaten iptal edilmiş.' USING ERRCODE='23514'; END IF;
        UPDATE expenses SET status='void',void_reason=NEW.reason,updated_at=stamp
          WHERE id=expense.id RETURNING to_jsonb(expenses.*) INTO result_row;
    END CASE;

    INSERT INTO audit_events(id,organization_id,actor_member_id,action,entity_type,entity_id,
        before_json,after_json,reason,request_id,happened_at,created_at,updated_at)
      VALUES(event_id,NEW.org,NEW.actor,NEW.action,CASE WHEN is_time THEN 'time_entry' ELSE 'expense' END,
        NEW.target,previous,result_row,NEW.reason,NEW.request_key,stamp,stamp,stamp);
    UPDATE idempotency_records SET response_json=jsonb_build_object('id',NEW.target,'status',result_row->>'status',
        'event_id',event_id),updated_at=stamp WHERE id=reservation;
    RETURN NEW;
END $$;

CREATE TRIGGER apply_costing_decision INSTEAD OF INSERT ON costing_decisions
FOR EACH ROW EXECUTE FUNCTION costing_apply_decision();

CREATE PROCEDURE costing_approve_time(p_org uuid, p_actor uuid, p_entry uuid, p_request text)
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO costing_decisions(org,actor,target,action,request_key)
      VALUES(p_org,p_actor,p_entry,'time.approve',p_request);
END
$$;
REVOKE ALL ON PROCEDURE costing_approve_time(uuid,uuid,uuid,text) FROM PUBLIC;
