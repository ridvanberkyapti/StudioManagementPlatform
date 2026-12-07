CREATE FUNCTION cc_write_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    field text;
BEGIN
    IF TG_OP = 'DELETE' AND TG_TABLE_NAME <> 'quote_items' THEN
        RAISE EXCEPTION 'Ticari kayıt silinemez.' USING ERRCODE='23514';
    END IF;
    IF TG_OP <> 'INSERT' AND TG_TABLE_NAME IN ('decisions','deliverable_submissions') THEN
        RAISE EXCEPTION 'Geçmiş kayıt değiştirilemez.' USING ERRCODE='23514';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        FOREACH field IN ARRAY TG_ARGV LOOP
            IF to_jsonb(NEW)->field IS DISTINCT FROM to_jsonb(OLD)->field THEN
                RAISE EXCEPTION 'Kaydın kapsamı değiştirilemez: %', field USING ERRCODE='23514';
            END IF;
        END LOOP;
    END IF;
    -- A parent write serializes aggregate checks, including under snapshot isolation.
    UPDATE organizations SET updated_at = statement_timestamp()
    WHERE id = COALESCE(NEW.organization_id, OLD.organization_id);
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON contracts
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'project_id', 'client_party_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON contract_versions
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'contract_id', 'version_no');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON deliverables
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'project_id', 'contract_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON deliverable_submissions
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'deliverable_id', 'submitted_by_member_id', 'evidence_file_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON change_requests
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'project_id', 'contract_id', 'requester_member_id', 'deliverable_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON change_quotes
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'change_request_id', 'version_no');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON quote_items
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'quote_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON decisions
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'actor_member_id', 'contract_version_id', 'change_quote_id', 'deliverable_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON billing_items
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'project_id', 'deliverable_id', 'contract_version_id', 'change_quote_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON payments
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'client_party_id');

CREATE TRIGGER cc_a_scope BEFORE INSERT OR UPDATE OR DELETE ON payment_allocations
FOR EACH ROW EXECUTE FUNCTION cc_write_guard('id', 'organization_id', 'created_at', 'payment_id', 'billing_item_id');

CREATE FUNCTION cc_transition() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='INSERT' THEN
        IF NEW.status <> TG_ARGV[0] THEN
            RAISE EXCEPTION 'Geçersiz başlangıç durumu.' USING ERRCODE='23514';
        END IF;
    ELSIF OLD.status <> NEW.status THEN
        IF NOT ((OLD.status || '>' || NEW.status) = ANY(TG_ARGV)) THEN
            RAISE EXCEPTION 'Geçersiz durum geçişi: % → %', OLD.status, NEW.status USING ERRCODE='23514';
        END IF;
    ELSIF TG_TABLE_NAME='deliverables' AND
        (to_jsonb(OLD)-ARRAY['client_visible','updated_at']) = (to_jsonb(NEW)-ARRAY['client_visible','updated_at']) THEN
        RETURN NEW;
    ELSIF OLD.status IN ('closed','cancelled','completed','void','reversed','rejected','accepted','approved','superseded','sent','recorded') THEN
        RAISE EXCEPTION 'Kilitli kayıt değiştirilemez.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON contracts
FOR EACH ROW EXECUTE FUNCTION cc_transition('draft', 'draft>active', 'draft>cancelled', 'active>closed', 'active>cancelled');

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON contract_versions
FOR EACH ROW EXECUTE FUNCTION cc_transition('draft', 'draft>sent', 'sent>accepted', 'sent>rejected', 'sent>superseded');

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON deliverables
FOR EACH ROW EXECUTE FUNCTION cc_transition('planned', 'planned>in_progress', 'planned>cancelled', 'in_progress>submitted', 'in_progress>cancelled', 'submitted>accepted', 'submitted>rejected', 'submitted>revision_required', 'revision_required>in_progress', 'revision_required>submitted', 'revision_required>cancelled');

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON change_requests
FOR EACH ROW EXECUTE FUNCTION cc_transition('new', 'new>reviewing', 'new>cancelled', 'reviewing>quoted', 'reviewing>cancelled', 'quoted>approved', 'quoted>rejected', 'quoted>cancelled', 'approved>completed', 'approved>cancelled');

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON change_quotes
FOR EACH ROW EXECUTE FUNCTION cc_transition('draft', 'draft>sent', 'sent>approved', 'sent>rejected', 'sent>superseded');

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON billing_items
FOR EACH ROW EXECUTE FUNCTION cc_transition('planned', 'planned>ready', 'planned>void', 'ready>recorded', 'ready>void', 'recorded>void');

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON payments
FOR EACH ROW EXECUTE FUNCTION cc_transition('posted', 'posted>void');

CREATE TRIGGER cc_b_transition BEFORE INSERT OR UPDATE ON payment_allocations
FOR EACH ROW EXECUTE FUNCTION cc_transition('active', 'active>reversed');

CREATE TRIGGER cc_currency BEFORE INSERT ON contract_versions
FOR EACH ROW EXECUTE FUNCTION costing_mark_currency();

CREATE TRIGGER cc_currency BEFORE INSERT ON change_quotes
FOR EACH ROW EXECUTE FUNCTION costing_mark_currency();

CREATE TRIGGER cc_currency BEFORE INSERT ON billing_items
FOR EACH ROW EXECUTE FUNCTION costing_mark_currency();

CREATE TRIGGER cc_currency BEFORE INSERT ON payments
FOR EACH ROW EXECUTE FUNCTION costing_mark_currency();

CREATE FUNCTION cc_currency() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.currency = (SELECT base_currency FROM organizations WHERE id=NEW.organization_id)
        AND NEW.fx_rate <> 1 THEN
        RAISE EXCEPTION 'Baz para birimi için kur 1 olmalıdır.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_validate_fx BEFORE INSERT OR UPDATE ON contract_versions
FOR EACH ROW EXECUTE FUNCTION cc_currency();

CREATE TRIGGER cc_validate_fx BEFORE INSERT OR UPDATE ON change_quotes
FOR EACH ROW EXECUTE FUNCTION cc_currency();

CREATE TRIGGER cc_validate_fx BEFORE INSERT OR UPDATE ON billing_items
FOR EACH ROW EXECUTE FUNCTION cc_currency();

CREATE TRIGGER cc_validate_fx BEFORE INSERT OR UPDATE ON payments
FOR EACH ROW EXECUTE FUNCTION cc_currency();

CREATE FUNCTION cc_contract_versions() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status='superseded' AND pg_trigger_depth()=1 THEN
        RAISE EXCEPTION 'Önceki sürüm yeni gönderimle değiştirilir.' USING ERRCODE='23514';
    END IF;

    IF (SELECT status FROM contracts WHERE id=NEW.contract_id) IN ('closed','cancelled') THEN
        RAISE EXCEPTION 'Üst kayıt yeni ticari işleme kapalı.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='INSERT' AND NEW.version_no <> (SELECT COALESCE(max(version_no),0)+1 FROM contract_versions WHERE contract_id=NEW.contract_id) THEN
        RAISE EXCEPTION 'Sürüm numarası sıradaki değer olmalıdır.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND OLD.status <> 'draft' AND
        (to_jsonb(OLD)-ARRAY['status','updated_at']) IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['status','updated_at']) THEN
        RAISE EXCEPTION 'Gönderilmiş sürümün değerleri kilitlidir.' USING ERRCODE='23514';
    END IF;
    NEW.total_original := NEW.net_original + NEW.tax_original;
    NEW.net_base := round(NEW.net_original * NEW.fx_rate,2);
    NEW.total_base := round(NEW.total_original * NEW.fx_rate,2);
    IF NEW.status='draft' THEN NEW.sent_at := NULL; END IF;
    IF NEW.status='sent' AND OLD.status='draft' THEN
    IF EXISTS (SELECT FROM contract_versions WHERE contract_id=NEW.contract_id AND version_no > NEW.version_no) THEN
        RAISE EXCEPTION 'Yalnızca son sürüm gönderilebilir.' USING ERRCODE='23514';
    END IF;

        UPDATE contract_versions SET status='superseded',updated_at=statement_timestamp()
        WHERE contract_id=NEW.contract_id AND status='sent' AND id<>NEW.id;
        NEW.sent_at := statement_timestamp();
    END IF;
    IF NEW.status IN ('accepted','rejected') AND NOT EXISTS (SELECT FROM decisions WHERE contract_version_id=NEW.id AND choice=CASE WHEN NEW.status='rejected' THEN 'reject' ELSE 'accept' END) THEN
        RAISE EXCEPTION 'Bu geçiş için müşteri kararı gerekir.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE ON contract_versions
FOR EACH ROW EXECUTE FUNCTION cc_contract_versions();

CREATE FUNCTION cc_change_quotes() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status='superseded' AND pg_trigger_depth()=1 THEN
        RAISE EXCEPTION 'Önceki teklif yeni gönderimle değiştirilir.' USING ERRCODE='23514';
    END IF;

    IF (SELECT status FROM change_requests WHERE id=NEW.change_request_id) IN ('approved','completed','cancelled','rejected') THEN
        RAISE EXCEPTION 'Üst kayıt yeni ticari işleme kapalı.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='INSERT' AND NEW.version_no <> (SELECT COALESCE(max(version_no),0)+1 FROM change_quotes WHERE change_request_id=NEW.change_request_id) THEN
        RAISE EXCEPTION 'Sürüm numarası sıradaki değer olmalıdır.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND OLD.status <> 'draft' AND
        (to_jsonb(OLD)-ARRAY['status','updated_at']) IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['status','updated_at']) THEN
        RAISE EXCEPTION 'Gönderilmiş sürümün değerleri kilitlidir.' USING ERRCODE='23514';
    END IF;
    SELECT COALESCE(sum(round(quantity*unit_price,2)),0), COALESCE(sum(effort_minutes),0)
    INTO NEW.total_original,NEW.effort_minutes FROM quote_items WHERE quote_id=NEW.id;
    NEW.total_base := round(NEW.total_original * NEW.fx_rate,2);
    IF NEW.status='draft' THEN NEW.sent_at := NULL; END IF;
    IF NEW.status='sent' AND OLD.status='draft' THEN
    IF EXISTS (SELECT FROM change_quotes WHERE change_request_id=NEW.change_request_id AND version_no > NEW.version_no) THEN
        RAISE EXCEPTION 'Yalnızca son sürüm gönderilebilir.' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (SELECT FROM quote_items WHERE quote_id=NEW.id) THEN
        RAISE EXCEPTION 'Teklif en az bir kalem içermelidir.' USING ERRCODE='23514';
    END IF;
        UPDATE change_quotes SET status='superseded',updated_at=statement_timestamp()
        WHERE change_request_id=NEW.change_request_id AND status='sent' AND id<>NEW.id;
        NEW.sent_at := statement_timestamp();
    END IF;
    IF NEW.status IN ('approved','rejected') AND NOT EXISTS (SELECT FROM decisions WHERE change_quote_id=NEW.id AND choice=CASE WHEN NEW.status='rejected' THEN 'reject' ELSE 'accept' END) THEN
        RAISE EXCEPTION 'Bu geçiş için müşteri kararı gerekir.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE ON change_quotes
FOR EACH ROW EXECUTE FUNCTION cc_change_quotes();

CREATE FUNCTION cc_item() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT status FROM change_quotes WHERE id=COALESCE(NEW.quote_id,OLD.quote_id)) <> 'draft' THEN
        RAISE EXCEPTION 'Gönderilmiş teklifin kalemleri kilitlidir.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE OR DELETE ON quote_items
FOR EACH ROW EXECUTE FUNCTION cc_item();

CREATE FUNCTION cc_refresh_quote() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE change_quotes SET updated_at=statement_timestamp() WHERE id=COALESCE(NEW.quote_id,OLD.quote_id);
    RETURN NULL;
END $$;

CREATE TRIGGER cc_totals AFTER INSERT OR UPDATE OR DELETE ON quote_items
FOR EACH ROW EXECUTE FUNCTION cc_refresh_quote();

CREATE FUNCTION cc_request() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN

    IF NEW.status IN ('quoted','approved','rejected') AND NOT EXISTS (
        SELECT FROM change_quotes WHERE id=NEW.current_quote_id AND change_request_id=NEW.id
        AND status=CASE NEW.status WHEN 'quoted' THEN 'sent' ELSE NEW.status END) THEN
        RAISE EXCEPTION 'Güncel teklif ile talep durumu uyuşmuyor.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE ON change_requests
FOR EACH ROW EXECUTE FUNCTION cc_request();

CREATE FUNCTION cc_quote_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status IN ('sent','approved','rejected') AND OLD.status IS DISTINCT FROM NEW.status THEN
        UPDATE change_requests SET current_quote_id=NEW.id,
            status=CASE WHEN NEW.status='sent' THEN 'quoted' ELSE NEW.status END,updated_at=statement_timestamp()
        WHERE id=NEW.change_request_id;
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER cc_sync_request AFTER UPDATE ON change_quotes
FOR EACH ROW EXECUTE FUNCTION cc_quote_status();

CREATE FUNCTION cc_submission() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN

    IF NOT EXISTS (SELECT FROM deliverables d JOIN files f ON f.id=NEW.evidence_file_id
        WHERE d.id=NEW.deliverable_id AND d.status IN ('in_progress','revision_required')
        AND NEW.submission_no=d.current_submission_no+1 AND f.organization_id=d.organization_id
        AND f.archived_at IS NULL AND (NOT d.client_visible OR f.visibility='client') FOR SHARE OF f) THEN
        RAISE EXCEPTION 'Gönderim sırası, teslimat durumu veya kanıt görünürlüğü geçersiz.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT ON deliverable_submissions
FOR EACH ROW EXECUTE FUNCTION cc_submission();

CREATE FUNCTION cc_submission_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE deliverables SET status='submitted',current_submission_no=NEW.submission_no,updated_at=statement_timestamp() WHERE id=NEW.deliverable_id;
    RETURN NULL;
END $$;

CREATE TRIGGER cc_set_current AFTER INSERT ON deliverable_submissions
FOR EACH ROW EXECUTE FUNCTION cc_submission_status();

CREATE FUNCTION cc_deliverable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN

    IF NEW.current_submission_no <> (SELECT COALESCE(max(submission_no),0) FROM deliverable_submissions WHERE deliverable_id=NEW.id) THEN
        RAISE EXCEPTION 'Gönderim numarası kanıt geçmişiyle uyuşmuyor.' USING ERRCODE='23514';
    END IF;
    IF NEW.status='submitted' AND (NEW.current_submission_no=0 OR EXISTS (SELECT FROM decisions WHERE deliverable_id=NEW.id AND submission_no=NEW.current_submission_no)) THEN
        RAISE EXCEPTION 'Yeni kanıt gönderimi gerekir.' USING ERRCODE='23514';
    END IF;
    IF NEW.status IN ('accepted','rejected','revision_required') AND NOT EXISTS (SELECT FROM decisions WHERE deliverable_id=NEW.id AND submission_no=NEW.current_submission_no AND choice=CASE NEW.status WHEN 'accepted' THEN 'accept' WHEN 'rejected' THEN 'reject' ELSE 'revision_required' END) THEN
        RAISE EXCEPTION 'Son gönderime ait karar gerekir.' USING ERRCODE='23514';
    END IF;
    IF NEW.client_visible AND EXISTS (SELECT FROM deliverable_submissions s JOIN files f ON f.id=s.evidence_file_id WHERE s.deliverable_id=NEW.id AND f.visibility<>'client') THEN
        RAISE EXCEPTION 'İç kanıt müşteriye açılamaz.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE ON deliverables
FOR EACH ROW EXECUTE FUNCTION cc_deliverable();

CREATE FUNCTION cc_protect_file() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN

    IF EXISTS (SELECT FROM deliverable_submissions WHERE evidence_file_id=OLD.id) AND
        ((to_jsonb(NEW)-ARRAY['updated_at','archived_at','visibility']) IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['updated_at','archived_at','visibility'])
         OR (OLD.visibility='internal' AND NEW.visibility='client')) THEN
        RAISE EXCEPTION 'Teslimat kanıtı değiştirilemez.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_evidence BEFORE UPDATE ON files
FOR EACH ROW EXECUTE FUNCTION cc_protect_file();

CREATE FUNCTION cc_decision() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    project uuid;
BEGIN
    IF NEW.contract_version_id IS NOT NULL THEN
        SELECT c.project_id INTO project FROM contract_versions v JOIN contracts c ON c.id=v.contract_id
        WHERE v.id=NEW.contract_version_id AND v.status='sent';
    ELSIF NEW.change_quote_id IS NOT NULL THEN
        SELECT r.project_id INTO project FROM change_quotes q JOIN change_requests r ON r.current_quote_id=q.id
        WHERE q.id=NEW.change_quote_id AND q.status='sent' AND r.status='quoted';
    ELSE
        SELECT project_id INTO project FROM deliverables WHERE id=NEW.deliverable_id AND client_visible
        AND status='submitted' AND current_submission_no=NEW.submission_no AND EXISTS (
            SELECT FROM deliverable_submissions s JOIN files f ON f.id=s.evidence_file_id
            WHERE s.deliverable_id=NEW.deliverable_id AND s.submission_no=NEW.submission_no
            AND f.visibility='client' AND f.archived_at IS NULL FOR SHARE OF f);
    END IF;
    IF project IS NULL THEN
        RAISE EXCEPTION 'Kararın hedefi, güncel sürümü veya gönderimi geçersiz.' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (SELECT FROM project_members pm JOIN projects p ON p.id=pm.project_id
        JOIN memberships m ON m.id=pm.member_id JOIN users u ON u.id=m.user_id
        WHERE pm.project_id=project AND pm.project_role='client_approver' AND m.role='client' AND m.active AND u.is_active
        AND m.id=NEW.actor_member_id AND m.organization_id=NEW.organization_id AND m.client_party_id=p.client_party_id
        FOR SHARE OF m,pm,p,u) THEN
        RAISE EXCEPTION 'Bu proje için müşteri onay yetkisi gerekir.' USING ERRCODE='42501';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT ON decisions
FOR EACH ROW EXECUTE FUNCTION cc_decision();

CREATE FUNCTION cc_apply_decision() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.contract_version_id IS NOT NULL THEN
        UPDATE contract_versions SET status=CASE NEW.choice WHEN 'accept' THEN 'accepted' ELSE 'rejected' END,
            updated_at=statement_timestamp() WHERE id=NEW.contract_version_id;
    ELSIF NEW.change_quote_id IS NOT NULL THEN
        UPDATE change_quotes SET status=CASE NEW.choice WHEN 'accept' THEN 'approved' ELSE 'rejected' END,
            updated_at=statement_timestamp() WHERE id=NEW.change_quote_id;
    ELSE
        UPDATE deliverables SET status=CASE NEW.choice WHEN 'accept' THEN 'accepted' WHEN 'reject' THEN 'rejected' ELSE 'revision_required' END,
            updated_at=statement_timestamp() WHERE id=NEW.deliverable_id;
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER cc_apply AFTER INSERT ON decisions
FOR EACH ROW EXECUTE FUNCTION cc_apply_decision();

CREATE FUNCTION cc_billing() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    contract uuid;
    delivery_state text;
    ceiling numeric;
    source_currency text;
    source_rate numeric;
    used numeric;
BEGIN
    SELECT contract_id,status INTO contract,delivery_state FROM deliverables WHERE id=NEW.deliverable_id;
    IF NEW.contract_version_id IS NOT NULL THEN
        SELECT net_original,currency,fx_rate INTO ceiling,source_currency,source_rate FROM contract_versions
        WHERE id=NEW.contract_version_id AND contract_id=contract AND status='accepted';
    ELSE
        SELECT q.total_original,q.currency,q.fx_rate INTO ceiling,source_currency,source_rate
        FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id
        WHERE q.id=NEW.change_quote_id AND q.status='approved' AND r.contract_id=contract
        AND (r.deliverable_id IS NULL OR r.deliverable_id=NEW.deliverable_id);
    END IF;
    IF ceiling IS NULL THEN
        RAISE EXCEPTION 'Onaylı ticari kaynak ile teslimat eşleşmiyor.' USING ERRCODE='23514';
    END IF;
    IF NEW.status IN ('ready','recorded') AND delivery_state<>'accepted' THEN
        RAISE EXCEPTION 'Faturalandırma için teslimat kabulü gerekir.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND OLD.status='recorded' AND ((to_jsonb(NEW)-ARRAY['status','updated_at','void_reason']) IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['status','updated_at','void_reason']) OR btrim(NEW.void_reason)='' OR EXISTS (SELECT FROM payment_allocations WHERE billing_item_id=NEW.id AND status='active')) THEN
        RAISE EXCEPTION 'Kayıtlı alacakta önce gerekçeli tahsis ters işlemi gerekir.' USING ERRCODE='23514';
    END IF;
    NEW.gross_original := NEW.net_original + NEW.tax_original;
    NEW.net_base := round(NEW.net_original*NEW.fx_rate,2);
    NEW.tax_base := round(NEW.tax_original*NEW.fx_rate,2);
    IF NEW.status<>'void' THEN
        SELECT COALESCE(sum(CASE WHEN currency=source_currency THEN net_original ELSE net_base/source_rate END),0)
        INTO used FROM billing_items WHERE id<>NEW.id AND status<>'void' AND
            (contract_version_id=NEW.contract_version_id OR change_quote_id=NEW.change_quote_id);
    IF used + (CASE WHEN NEW.currency=source_currency THEN NEW.net_original ELSE NEW.net_base/source_rate END) > ceiling THEN
        RAISE EXCEPTION 'Alacakların net toplamı onaylı kaynak tutarını aşıyor.' USING ERRCODE='23514';
    END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE ON billing_items
FOR EACH ROW EXECUTE FUNCTION cc_billing();

CREATE FUNCTION cc_payment() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN

    IF NOT EXISTS (SELECT FROM parties WHERE id=NEW.client_party_id AND kind='client') THEN
        RAISE EXCEPTION 'Ödeme bir müşteri firmasına ait olmalıdır.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND (NEW.status<>'void' OR btrim(NEW.void_reason)='' OR
        (to_jsonb(NEW)-ARRAY['status','updated_at','void_reason']) IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['status','updated_at','void_reason']) OR
        EXISTS (SELECT FROM payment_allocations WHERE payment_id=NEW.id AND status='active')) THEN
        RAISE EXCEPTION 'Ödeme düzeltmesi için tahsisler ters çevrilmeli ve gerekçe verilmelidir.' USING ERRCODE='23514';
    END IF;
    NEW.amount_base := round(NEW.amount_original*NEW.fx_rate,2);
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE ON payments
FOR EACH ROW EXECUTE FUNCTION cc_payment();

CREATE FUNCTION cc_allocation() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    payment payments%ROWTYPE;
    bill billing_items%ROWTYPE;
BEGIN
    IF TG_OP='UPDATE' THEN
    IF OLD.status<>'active' OR NEW.status<>'reversed' OR OLD.allocated_original<>NEW.allocated_original THEN
        RAISE EXCEPTION 'Tahsis yalnızca gerekçeli ters işlemle düzeltilebilir.' USING ERRCODE='23514';
    END IF;
        RETURN NEW;
    END IF;
    SELECT * INTO payment FROM payments WHERE id=NEW.payment_id FOR UPDATE;
    SELECT * INTO bill FROM billing_items WHERE id=NEW.billing_item_id FOR UPDATE;
    IF payment.status<>'posted' OR bill.status<>'recorded' OR payment.currency<>bill.currency OR payment.client_party_id IS DISTINCT FROM (SELECT client_party_id FROM projects WHERE id=bill.project_id) THEN
        RAISE EXCEPTION 'Tahsis için müşteri, özgün para birimi ve kayıt durumları uyuşmalıdır.' USING ERRCODE='23514';
    END IF;
    IF NEW.allocated_original + (SELECT COALESCE(sum(allocated_original),0) FROM payment_allocations WHERE payment_id=payment.id AND status='active') > payment.amount_original THEN
        RAISE EXCEPTION 'Tahsis toplamı ödeme tutarını aşıyor.' USING ERRCODE='23514';
    END IF;
    IF NEW.allocated_original + (SELECT COALESCE(sum(allocated_original),0) FROM payment_allocations WHERE billing_item_id=bill.id AND status='active') > bill.gross_original THEN
        RAISE EXCEPTION 'Tahsis toplamı alacak tutarını aşıyor.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_business BEFORE INSERT OR UPDATE ON payment_allocations
FOR EACH ROW EXECUTE FUNCTION cc_allocation();

CREATE FUNCTION cc_project_open() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    project uuid;
BEGIN
    CASE TG_TABLE_NAME
        WHEN 'contracts' THEN project := NEW.project_id;
        WHEN 'deliverables' THEN project := NEW.project_id;
        WHEN 'change_requests' THEN project := NEW.project_id;
        WHEN 'billing_items' THEN project := NEW.project_id;
        WHEN 'contract_versions' THEN project := (SELECT project_id FROM contracts WHERE id=NEW.contract_id);
        WHEN 'change_quotes' THEN project := (SELECT project_id FROM change_requests WHERE id=NEW.change_request_id);
        WHEN 'quote_items' THEN project := (SELECT r.project_id FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id WHERE q.id=COALESCE(NEW.quote_id,OLD.quote_id));
        WHEN 'deliverable_submissions' THEN project := (SELECT project_id FROM deliverables WHERE id=NEW.deliverable_id);
        WHEN 'payment_allocations' THEN project := (SELECT project_id FROM billing_items WHERE id=NEW.billing_item_id);
    END CASE;
    IF (SELECT state FROM projects WHERE id=project FOR SHARE)='archived' THEN
        RAISE EXCEPTION 'Arşivlenmiş projede ticari işlem yapılamaz.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON contracts
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON deliverables
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON change_requests
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON billing_items
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON contract_versions
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON change_quotes
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE OR DELETE ON quote_items
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON deliverable_submissions
FOR EACH ROW EXECUTE FUNCTION cc_project_open();

CREATE TRIGGER cc_check_project BEFORE INSERT OR UPDATE ON payment_allocations
FOR EACH ROW EXECUTE FUNCTION cc_project_open();
