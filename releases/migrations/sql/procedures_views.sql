CREATE OR REPLACE VIEW vw_release_readiness_status AS
WITH check_stats AS (
    SELECT
        c.release_id,
        count(*) FILTER (WHERE c.required) AS required_count,
        count(*) FILTER (WHERE c.required AND c.state = 'done') AS done_count,
        count(*) FILTER (WHERE c.required AND c.state = 'waived') AS waived_count,
        count(*) FILTER (WHERE c.required AND c.state = 'todo') AS missing_count,
        count(*) FILTER (WHERE c.stale) AS stale_count
    FROM release_checks c
    GROUP BY c.release_id
),
bug_stats AS (
    SELECT
        b.build_id,
        count(*) FILTER (WHERE b.severity = 'critical') AS critical_bug_count,
        count(*) FILTER (WHERE b.severity = 'blocker') AS blocker_bug_count
    FROM bugs b
    WHERE b.status IN ('open', 'triaged', 'in_progress', 'resolved', 'reopened')
    GROUP BY b.build_id
)
SELECT
    r.id AS release_id,
    r.organization_id,
    r.project_id,
    p.code AS project_code,
    r.name AS release_name,
    r.platform,
    r.state,
    r.target_date,
    r.released_at,
    r.candidate_build_id,
    b.version_label AS candidate_version,
    COALESCE(cs.required_count, 0) AS required_count,
    COALESCE(cs.done_count, 0) AS done_count,
    COALESCE(cs.waived_count, 0) AS waived_count,
    COALESCE(cs.missing_count, 0) AS missing_count,
    COALESCE(cs.stale_count, 0) AS stale_count,
    COALESCE(bs.critical_bug_count, 0) AS critical_bug_count,
    COALESCE(bs.blocker_bug_count, 0) AS blocker_bug_count,
    ARRAY(SELECT reason FROM rd_gate(r.id, r.candidate_build_id) ORDER BY reason) AS blockers,
    NOT EXISTS (SELECT 1 FROM rd_gate(r.id, r.candidate_build_id)) AS is_gate_passed
FROM releases r
JOIN projects p ON p.id = r.project_id
LEFT JOIN builds b ON b.id = r.candidate_build_id
LEFT JOIN check_stats cs ON cs.release_id = r.id
LEFT JOIN bug_stats bs ON bs.build_id = r.candidate_build_id;

CREATE OR REPLACE PROCEDURE sp_mark_release_ready(
    p_org uuid,
    p_release_id uuid
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_release releases%ROWTYPE;
    v_project_state text;
    v_blockers text;
BEGIN
    SELECT * INTO v_release
    FROM releases
    WHERE id = p_release_id AND organization_id = p_org
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Yayın kaydı bu stüdyoda bulunamadı.' USING ERRCODE = '23514';
    END IF;

    SELECT state INTO v_project_state
    FROM projects
    WHERE id = v_release.project_id AND organization_id = p_org
    FOR SHARE;
    IF v_project_state = 'archived' THEN
        RAISE EXCEPTION 'Arşivlenmiş projede yayın durumu değiştirilemez.' USING ERRCODE = '23514';
    END IF;

    IF v_release.state <> 'preparing' THEN
        RAISE EXCEPTION 'Yalnızca hazırlık (preparing) durumundaki yayın hazır olarak işaretlenebilir.' USING ERRCODE = '23514';
    END IF;

    SELECT string_agg(reason, E'\n' ORDER BY reason) INTO v_blockers
    FROM rd_gate(v_release.id, v_release.candidate_build_id);
    IF v_blockers IS NOT NULL THEN
        RAISE EXCEPTION '%', v_blockers USING ERRCODE = '23514';
    END IF;

    UPDATE releases
    SET state = 'ready', updated_at = statement_timestamp()
    WHERE id = p_release_id AND organization_id = p_org;
END;
$$;
