WITH staff AS (
    SELECT m.id, u.full_name FROM memberships m JOIN users u ON u.id=m.user_id
    WHERE m.organization_id=%(org)s AND m.role NOT IN ('tester','client')
      AND (%(self)s::uuid IS NULL OR m.id=%(self)s)
      AND (%(manager)s::uuid IS NULL OR EXISTS (
          SELECT 1 FROM projects p WHERE p.manager_member_id=%(manager)s AND
            (m.id=p.manager_member_id OR EXISTS (
                SELECT 1 FROM project_members pm WHERE pm.member_id=m.id AND pm.project_id=p.id
            ))
      ))
), plan AS (
    SELECT a.member_id, sum(a.planned_hours) FILTER (
               WHERE %(manager)s::uuid IS NULL OR p.manager_member_id=%(manager)s
           ) AS planned,
           bool_or(%(manager)s::uuid IS NOT NULL AND p.manager_member_id<>%(manager)s) AS partial_scope,
           string_agg(a.override_reason, ' | ' ORDER BY p.code) FILTER (
               WHERE %(manager)s::uuid IS NULL OR p.manager_member_id=%(manager)s
           ) AS override_reasons
    FROM allocations a JOIN staff s ON s.id=a.member_id JOIN projects p ON p.id=a.project_id
    WHERE a.week_start=%(week)s GROUP BY a.member_id
), estimates AS (
    SELECT t.owner_member_id, sum(t.estimate_minutes) AS task_minutes
    FROM tasks t JOIN staff s ON s.id=t.owner_member_id JOIN projects p ON p.id=t.project_id
    WHERE t.due_date >= %(week)s::date AND t.due_date < %(week)s::date+7 AND t.status<>'cancelled'
      AND (%(manager)s::uuid IS NULL OR p.manager_member_id=%(manager)s)
    GROUP BY t.owner_member_id
), totals AS (
    SELECT s.id AS member_id, s.full_name, %(week)s::date AS week_start, c.available_hours,
           coalesce(p.planned,0) AS planned_hours, coalesce(p.partial_scope,false) AS partial_scope,
           p.override_reasons, e.task_minutes
    FROM staff s LEFT JOIN capacity_weeks c ON c.member_id=s.id AND c.week_start=%(week)s
    LEFT JOIN plan p ON p.member_id=s.id LEFT JOIN estimates e ON e.owner_member_id=s.id
)
SELECT *,
    CASE WHEN available_hours IS NOT NULL AND NOT partial_scope THEN greatest(available_hours-planned_hours,0) END AS free_hours,
    CASE WHEN available_hours IS NOT NULL AND NOT partial_scope THEN greatest(planned_hours-available_hours,0) END AS excess_hours,
    CASE WHEN NOT partial_scope THEN round(100*planned_hours/nullif(available_hours,0),2) END AS utilization_pct
FROM totals ORDER BY full_name, member_id
