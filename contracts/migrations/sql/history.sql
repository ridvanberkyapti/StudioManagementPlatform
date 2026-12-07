CREATE FUNCTION cc_preserve_contract() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT FROM parties WHERE id=NEW.client_party_id AND kind='client') THEN
        RAISE EXCEPTION 'Sözleşme müşteri firmasına ait olmalıdır.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND NEW.status IN ('closed','cancelled') AND NEW.title<>OLD.title THEN
        RAISE EXCEPTION 'Kapanış sırasında sözleşme içeriği değiştirilemez.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_contract_history BEFORE INSERT OR UPDATE ON contracts
FOR EACH ROW EXECUTE FUNCTION cc_preserve_contract();

CREATE FUNCTION cc_contract_open() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    parent uuid;
BEGIN
    CASE TG_TABLE_NAME
        WHEN 'deliverables','change_requests' THEN parent := NEW.contract_id;
        WHEN 'deliverable_submissions' THEN SELECT contract_id INTO parent FROM deliverables WHERE id=NEW.deliverable_id;
        WHEN 'change_quotes' THEN SELECT contract_id INTO parent FROM change_requests WHERE id=NEW.change_request_id;
        WHEN 'quote_items' THEN
            SELECT r.contract_id INTO parent FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id
            WHERE q.id=COALESCE(NEW.quote_id,OLD.quote_id);
    END CASE;
    IF TG_TABLE_NAME='deliverables' AND TG_OP='UPDATE' AND to_jsonb(NEW)->'client_visible'='false'::jsonb
        AND (to_jsonb(NEW)-ARRAY['client_visible','updated_at'])=(to_jsonb(OLD)-ARRAY['client_visible','updated_at']) THEN
        RETURN NEW;
    END IF;
    IF EXISTS (SELECT FROM contracts WHERE id=parent AND status IN ('closed','cancelled')) THEN
        RAISE EXCEPTION 'Kapalı sözleşmenin iş geçmişi korunur.' USING ERRCODE='23514';
    END IF;
    IF TG_OP='DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER cc_parent_open BEFORE INSERT OR UPDATE ON deliverables
FOR EACH ROW EXECUTE FUNCTION cc_contract_open();

CREATE TRIGGER cc_parent_open BEFORE INSERT OR UPDATE ON change_requests
FOR EACH ROW EXECUTE FUNCTION cc_contract_open();

CREATE TRIGGER cc_parent_open BEFORE INSERT OR UPDATE ON deliverable_submissions
FOR EACH ROW EXECUTE FUNCTION cc_contract_open();

CREATE TRIGGER cc_parent_open BEFORE INSERT OR UPDATE ON change_quotes
FOR EACH ROW EXECUTE FUNCTION cc_contract_open();

CREATE TRIGGER cc_parent_open BEFORE INSERT OR UPDATE OR DELETE ON quote_items
FOR EACH ROW EXECUTE FUNCTION cc_contract_open();

CREATE FUNCTION cc_reject_truncate() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Ticari kayıtların geçmişi topluca silinemez.' USING ERRCODE='23514';
END $$;

CREATE TRIGGER cc_history BEFORE TRUNCATE ON contracts
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON contract_versions
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON deliverables
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON deliverable_submissions
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON change_requests
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON change_quotes
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON quote_items
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON decisions
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON billing_items
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON payments
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();

CREATE TRIGGER cc_history BEFORE TRUNCATE ON payment_allocations
FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
