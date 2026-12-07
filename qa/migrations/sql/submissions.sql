CREATE FUNCTION rd_shared(file_key uuid, build_key uuid) RETURNS boolean LANGUAGE sql VOLATILE AS $$
    SELECT (file_key IS NOT NULL OR build_key IS NOT NULL)
       AND (file_key IS NULL OR EXISTS (SELECT FROM files WHERE id=file_key AND visibility='client' AND archived_at IS NULL FOR SHARE))
       AND (build_key IS NULL OR EXISTS (SELECT FROM builds b JOIN files f ON f.id=b.file_id WHERE b.id=build_key
           AND b.client_visible AND f.visibility='client' AND f.archived_at IS NULL FOR SHARE OF b,f));
$$;

CREATE OR REPLACE FUNCTION cc_submission() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN

    IF NOT EXISTS (SELECT FROM deliverables d 
        WHERE d.id=NEW.deliverable_id AND d.status IN ('in_progress','revision_required')
        AND NEW.submission_no=d.current_submission_no+1 AND num_nonnulls(NEW.evidence_file_id,NEW.evidence_build_id)>0
        AND (NEW.evidence_file_id IS NULL OR EXISTS (SELECT FROM files f WHERE f.id=NEW.evidence_file_id
            AND f.organization_id=d.organization_id AND (f.project_id IS NULL OR f.project_id=d.project_id) AND f.archived_at IS NULL FOR SHARE))
        AND (NEW.evidence_build_id IS NULL OR EXISTS (SELECT FROM builds b JOIN files f ON f.id=b.file_id WHERE b.id=NEW.evidence_build_id
            AND b.project_id=d.project_id AND b.status='available' AND f.archived_at IS NULL FOR SHARE OF b,f))
        AND (NOT d.client_visible OR rd_shared(NEW.evidence_file_id,NEW.evidence_build_id))) THEN
        RAISE EXCEPTION 'Gönderim sırası, teslimat durumu veya kanıt görünürlüğü geçersiz.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION cc_deliverable() RETURNS trigger LANGUAGE plpgsql AS $$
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
    IF NEW.client_visible AND NEW.client_visible IS DISTINCT FROM OLD.client_visible AND EXISTS (
        SELECT FROM deliverable_submissions s WHERE s.deliverable_id=NEW.id AND NOT rd_shared(s.evidence_file_id,s.evidence_build_id)) THEN
        RAISE EXCEPTION 'İç kanıt müşteriye açılamaz.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION cc_decision() RETURNS trigger LANGUAGE plpgsql AS $$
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
            SELECT FROM deliverable_submissions s
            WHERE s.deliverable_id=NEW.deliverable_id AND s.submission_no=NEW.submission_no
            AND rd_shared(s.evidence_file_id,s.evidence_build_id));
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
