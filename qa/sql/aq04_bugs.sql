SELECT b.build_id, nullif(p.device_text,'') AS device, count(*) AS open_count,
 count(*) FILTER (WHERE b.severity='blocker') AS blocker, count(*) FILTER (WHERE b.severity='critical') AS critical,
 count(*) FILTER (WHERE b.severity='major') AS major, count(*) FILTER (WHERE b.severity='minor') AS minor
FROM bugs b LEFT JOIN test_participants p ON p.id=b.participant_id
WHERE b.project_id=%(project)s AND b.organization_id=%(org)s AND b.status IN ('open','triaged','in_progress','resolved','reopened')
GROUP BY b.build_id,nullif(p.device_text,'') ORDER BY b.build_id,device
