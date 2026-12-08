CREATE FUNCTION core_keep_archived_history() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    project_key uuid;
    project_state text;
BEGIN
    CASE TG_TABLE_NAME
        WHEN 'projects' THEN
            IF OLD.state = 'archived' THEN
                RAISE EXCEPTION 'Arşivlenmiş proje silinemez.' USING ERRCODE = '23514';
            END IF;
            RETURN OLD;
        WHEN 'contract_versions' THEN
            SELECT project_id INTO project_key FROM contracts WHERE id = OLD.contract_id;
        WHEN 'deliverable_submissions' THEN
            SELECT project_id INTO project_key FROM deliverables WHERE id = OLD.deliverable_id;
        WHEN 'change_quotes' THEN
            SELECT project_id INTO project_key FROM change_requests WHERE id = OLD.change_request_id;
        WHEN 'quote_items' THEN
            SELECT r.project_id INTO project_key FROM change_quotes q
            JOIN change_requests r ON r.id = q.change_request_id WHERE q.id = OLD.quote_id;
        WHEN 'payment_allocations' THEN
            SELECT project_id INTO project_key FROM billing_items WHERE id = OLD.billing_item_id;
        WHEN 'release_checks' THEN
            SELECT project_id INTO project_key FROM releases WHERE id = OLD.release_id;
        WHEN 'test_sessions' THEN
            SELECT project_id INTO project_key FROM builds WHERE id = OLD.build_id;
        WHEN 'decisions' THEN
            SELECT COALESCE(
                (SELECT project_id FROM deliverables WHERE id = OLD.deliverable_id),
                (SELECT c.project_id FROM contract_versions v JOIN contracts c ON c.id = v.contract_id WHERE v.id = OLD.contract_version_id),
                (SELECT r.project_id FROM change_quotes q JOIN change_requests r ON r.id = q.change_request_id WHERE q.id = OLD.change_quote_id)
            ) INTO project_key;
        ELSE
            IF TG_TABLE_NAME IN ('questions', 'responses', 'test_participants') THEN
                SELECT b.project_id INTO project_key FROM test_sessions s
                JOIN builds b ON b.id = s.build_id WHERE s.id = OLD.session_id;
            ELSE
                project_key := OLD.project_id;
            END IF;
    END CASE;
    SELECT state INTO project_state FROM projects WHERE id = project_key FOR SHARE;
    IF project_state = 'archived' THEN
        RAISE EXCEPTION 'Arşivlenmiş projenin geçmişi silinemez.' USING ERRCODE = '23514';
    END IF;
    RETURN OLD;
END $$;
