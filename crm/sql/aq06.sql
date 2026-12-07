WITH pipeline AS (
    SELECT o.*,a.occurred_at,a.next_action,m.sent_at,
           o.stage NOT IN ('won','lost','paused') AS active
    FROM opportunities o
    LEFT JOIN LATERAL (SELECT occurred_at,next_action FROM activities WHERE opportunity_id=o.id
                       ORDER BY occurred_at DESC,id DESC LIMIT 1) a ON true
    LEFT JOIN LATERAL (SELECT sent_at FROM opportunity_materials WHERE opportunity_id=o.id
                       ORDER BY sent_at DESC,id DESC LIMIT 1) m ON true
    WHERE o.organization_id=%(org)s
)
SELECT stage,party_id,owner_member_id,currency,count(*) AS opportunities,
       sum(count(*)) OVER (PARTITION BY stage) AS stage_total,
       sum(estimated_value_original) AS estimated_value,
       count(*) FILTER (WHERE active AND next_followup_on=%(today)s) AS today,
       count(*) FILTER (WHERE active AND next_followup_on<%(today)s) AS overdue,
       count(*) FILTER (WHERE active AND owner_member_id IS NULL) AS unassigned,
       count(*) FILTER (WHERE active AND coalesce(next_action,'') !~ '[^[:space:]]') AS missing_action,
       count(*) FILTER (WHERE converted_project_id IS NOT NULL) AS converted,
       max(occurred_at) AS last_activity,max(sent_at) AS last_material
FROM pipeline GROUP BY stage,party_id,owner_member_id,currency
ORDER BY stage,party_id,owner_member_id,currency
