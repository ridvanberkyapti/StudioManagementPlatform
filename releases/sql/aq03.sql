WITH checklist AS (
 SELECT c.release_id, count(*) FILTER (WHERE c.required) AS required_count,
   count(*) FILTER (WHERE c.required AND c.state='done') AS done_count,
   count(*) FILTER (WHERE c.required AND c.state='waived') AS waived_count,
   count(*) FILTER (WHERE c.required AND c.state='todo') AS missing_count,
   count(*) FILTER (WHERE c.stale) AS stale_count
 FROM release_checks c JOIN releases r ON r.id=c.release_id WHERE r.project_id=%(project)s GROUP BY c.release_id
), defects AS (
 SELECT build_id, count(*) FILTER (WHERE severity='critical') AS critical,
   count(*) FILTER (WHERE severity='blocker') AS blocker FROM bugs
 WHERE project_id=%(project)s AND status IN ('open','triaged','in_progress','resolved','reopened') GROUP BY build_id
)
SELECT p.code,r.id,r.name,r.platform,r.state,r.candidate_build_id,b.version_label,
 coalesce(c.required_count,0) AS required_count, coalesce(c.done_count,0) AS done_count,
 coalesce(c.waived_count,0) AS waived_count, coalesce(c.missing_count,0) AS missing_count,
 coalesce(c.stale_count,0) AS stale_count, coalesce(d.critical,0) AS critical, coalesce(d.blocker,0) AS blocker,
 ARRAY(SELECT reason FROM rd_gate(r.id,r.candidate_build_id) ORDER BY reason) AS blockers
FROM releases r JOIN projects p ON p.id=r.project_id LEFT JOIN builds b ON b.id=r.candidate_build_id
LEFT JOIN checklist c ON c.release_id=r.id LEFT JOIN defects d ON d.build_id=b.id
WHERE r.project_id=%(project)s AND r.organization_id=%(org)s ORDER BY r.created_at,r.id
