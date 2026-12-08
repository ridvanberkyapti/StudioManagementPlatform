CREATE FUNCTION core_project_state() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.state='archived' AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'Arşivlenmiş proje değiştirilemez.' USING ERRCODE='23514';
    END IF;
    IF OLD.state=NEW.state THEN RETURN NEW; END IF;
    -- Leave the existing named value constraint responsible for unknown states.
    IF NEW.state NOT IN ('idea','planned','active','paused','completed','archived') THEN RETURN NEW; END IF;
    IF (OLD.state,NEW.state) IN (('idea','planned'),('planned','active'),('active','paused'),
        ('paused','active'),('active','completed'),('completed','archived')) THEN RETURN NEW; END IF;
    IF OLD.state='completed' AND NEW.state='active' AND
       coalesce(current_setting('studio.reopen_reason',true),'') ~ '[^[:space:]]' THEN RETURN NEW; END IF;
    RAISE EXCEPTION 'Proje geçişi geçersiz veya yeniden açma gerekçesi eksik.' USING ERRCODE='23514';
END $$;

CREATE TRIGGER core_project_state BEFORE UPDATE ON projects FOR EACH ROW EXECUTE FUNCTION core_project_state();

CREATE FUNCTION core_open_direct() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    IF TG_TABLE_NAME='files' AND TG_OP='UPDATE' AND current_setting('studio.redact',true)='yes' THEN
        IF NEW.kind='video' AND NEW.owner_member_id::text=current_setting('studio.actor',true)
           AND NEW.external_url='https://redacted.invalid/' AND NEW.archived_at IS NOT NULL
           AND (to_jsonb(OLD)-ARRAY['external_url','name','archived_at','updated_at','version_ref'])
             = (to_jsonb(NEW)-ARRAY['external_url','name','archived_at','updated_at','version_ref']) THEN RETURN NEW; END IF;
    END IF;
    target := NEW.project_id;
    IF TG_OP='UPDATE' THEN prior := OLD.project_id; END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON project_members FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON project_platforms FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON tasks FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON time_entries FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON expenses FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON allocations FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON contracts FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON deliverables FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON change_requests FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON billing_items FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON builds FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON releases FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON bugs FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON project_assets FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON files FOR EACH ROW EXECUTE FUNCTION core_open_direct();

CREATE FUNCTION core_open_contract() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := (SELECT project_id FROM contracts WHERE id=NEW.contract_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT project_id FROM contracts WHERE id=OLD.contract_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON contract_versions FOR EACH ROW EXECUTE FUNCTION core_open_contract();

CREATE FUNCTION core_open_delivery() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := (SELECT project_id FROM deliverables WHERE id=NEW.deliverable_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT project_id FROM deliverables WHERE id=OLD.deliverable_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON deliverable_submissions FOR EACH ROW EXECUTE FUNCTION core_open_delivery();

CREATE FUNCTION core_open_request() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := (SELECT project_id FROM change_requests WHERE id=NEW.change_request_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT project_id FROM change_requests WHERE id=OLD.change_request_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON change_quotes FOR EACH ROW EXECUTE FUNCTION core_open_request();

CREATE FUNCTION core_open_quote() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := (SELECT r.project_id FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id WHERE q.id=NEW.quote_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT r.project_id FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id WHERE q.id=OLD.quote_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON quote_items FOR EACH ROW EXECUTE FUNCTION core_open_quote();

CREATE FUNCTION core_open_bill() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := (SELECT project_id FROM billing_items WHERE id=NEW.billing_item_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT project_id FROM billing_items WHERE id=OLD.billing_item_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON payment_allocations FOR EACH ROW EXECUTE FUNCTION core_open_bill();

CREATE FUNCTION core_open_release() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := (SELECT project_id FROM releases WHERE id=NEW.release_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT project_id FROM releases WHERE id=OLD.release_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON release_checks FOR EACH ROW EXECUTE FUNCTION core_open_release();

CREATE FUNCTION core_open_build() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := (SELECT project_id FROM builds WHERE id=NEW.build_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT project_id FROM builds WHERE id=OLD.build_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON test_sessions FOR EACH ROW EXECUTE FUNCTION core_open_build();

CREATE FUNCTION core_open_session() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    IF TG_TABLE_NAME='test_participants' THEN
IF TG_OP='UPDATE' AND current_setting('studio.redact',true)='yes' AND rd_own_tester(OLD.tester_member_id,OLD.contact_id)
   AND (to_jsonb(NEW)-ARRAY['device_text','overall_comment','video_file_id','status','updated_at']) =
       (to_jsonb(OLD)-ARRAY['device_text','overall_comment','video_file_id','status','updated_at'])
   AND NEW.device_text='' AND NEW.overall_comment='' AND NEW.video_file_id IS NULL
   AND NEW.status=(CASE WHEN OLD.status IN ('invited','started') THEN 'withdrawn' ELSE OLD.status END) THEN
    RETURN NEW;
END IF;
    ELSIF TG_TABLE_NAME='responses' THEN
IF TG_OP='UPDATE' AND current_setting('studio.redact',true)='yes'
   AND NEW.text_value='[anonimleştirildi]' AND OLD.rating_value IS NULL
   AND (to_jsonb(NEW)-ARRAY['text_value','updated_at'])=(to_jsonb(OLD)-ARRAY['text_value','updated_at'])
   AND EXISTS (SELECT FROM test_participants p WHERE p.id=OLD.participant_id AND rd_own_tester(p.tester_member_id,p.contact_id)) THEN
    RETURN NEW;
END IF;
    END IF;
    target := (SELECT b.project_id FROM test_sessions s JOIN builds b ON b.id=s.build_id WHERE s.id=NEW.session_id);
    IF TG_OP='UPDATE' THEN prior := (SELECT b.project_id FROM test_sessions s JOIN builds b ON b.id=s.build_id WHERE s.id=OLD.session_id); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON questions FOR EACH ROW EXECUTE FUNCTION core_open_session();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON responses FOR EACH ROW EXECUTE FUNCTION core_open_session();

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON test_participants FOR EACH ROW EXECUTE FUNCTION core_open_session();

CREATE FUNCTION core_open_decision() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target uuid; prior uuid; project_state text;
BEGIN
    target := coalesce((SELECT project_id FROM deliverables WHERE id=NEW.deliverable_id),
      (SELECT c.project_id FROM contract_versions v JOIN contracts c ON c.id=v.contract_id WHERE v.id=NEW.contract_version_id),
      (SELECT r.project_id FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id WHERE q.id=NEW.change_quote_id));
    IF TG_OP='UPDATE' THEN prior := coalesce((SELECT project_id FROM deliverables WHERE id=OLD.deliverable_id),
      (SELECT c.project_id FROM contract_versions v JOIN contracts c ON c.id=v.contract_id WHERE v.id=OLD.contract_version_id),
      (SELECT r.project_id FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id WHERE q.id=OLD.change_quote_id)); END IF;
    FOR project_state IN SELECT state FROM projects WHERE id IN (prior,target) ORDER BY id FOR SHARE LOOP
        IF project_state='archived' THEN RAISE EXCEPTION 'Arşivlenmiş proje yazmaya kapalı.' USING ERRCODE='23514'; END IF;
    END LOOP;
    RETURN NEW;
END $$;

CREATE TRIGGER core_open_project BEFORE INSERT OR UPDATE ON decisions FOR EACH ROW EXECUTE FUNCTION core_open_decision();
