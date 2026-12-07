WITH usage AS (
    SELECT u.asset_version_id, count(*) AS project_count,
           jsonb_agg(jsonb_build_object('project',p.code,'checked_by',u.checked_by_id,
                     'status_at_check',u.status_at_check,'reason',u.exception_reason) ORDER BY p.code) AS projects
    FROM project_assets u JOIN projects p ON p.id=u.project_id
    WHERE u.organization_id=%(org)s AND ( %(admin)s OR p.manager_member_id=%(actor)s )
    GROUP BY u.asset_version_id
)
SELECT a.id AS asset_id,a.name,a.category,a.archived_at,v.id AS version_id,v.version_label,
       owner.name AS owner,l.reuse_status,l.reviewed_by_id,
       (l.client_permission_note ~ '[^[:space:]]' OR l.client_permission_file_id IS NOT NULL) AS permission_recorded,
       coalesce(u.project_count,0) AS project_count,coalesce(u.projects,'[]') AS projects,
       (l.reuse_status<>'allowed') AS current_risk
FROM asset_versions v JOIN assets a ON a.id=v.asset_id JOIN asset_licenses l ON l.asset_version_id=v.id
LEFT JOIN parties owner ON owner.id=l.owner_party_id LEFT JOIN usage u ON u.asset_version_id=v.id
WHERE v.organization_id=%(org)s AND (%(admin)s OR u.project_count>0 OR EXISTS (
    SELECT FROM files f JOIN projects p ON p.id=f.project_id WHERE f.id=v.file_id AND p.manager_member_id=%(actor)s))
ORDER BY a.name,v.version_label,v.id
