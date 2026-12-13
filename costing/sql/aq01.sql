WITH scope AS (
    SELECT id, code, budget_base, remaining_estimate_base FROM projects
    WHERE organization_id = %(org)s AND id = ANY(%(projects)s::uuid[])
), work AS (
    SELECT t.project_id,
        sum(t.cost_base) FILTER (WHERE t.status = 'approved') AS labor,
        count(*) FILTER (WHERE t.status <> 'approved') AS pending_entries,
        count(*) FILTER (WHERE t.status = 'submitted') AS awaiting_approval,
        count(*) FILTER (WHERE t.status <> 'approved' AND r.id IS NULL) AS missing_rate_entries
    FROM time_entries t JOIN scope s ON s.id=t.project_id
    -- The rate exclusion constraint permits at most one match for each work day.
    LEFT JOIN cost_rates r ON r.member_id=t.member_id
        AND daterange(r.valid_from,r.valid_to,'[)') @> t.work_date
    GROUP BY t.project_id
), external AS (
    SELECT e.project_id, sum(e.amount_base) AS expenses
    FROM expenses e JOIN scope s ON s.id=e.project_id
    WHERE e.status='approved' GROUP BY e.project_id
), amounts AS (
    SELECT s.*, coalesce(w.labor,0) AS labor, coalesce(e.expenses,0) AS expenses,
           coalesce(w.pending_entries,0) AS pending_entries, coalesce(w.awaiting_approval,0) AS awaiting_approval,
           coalesce(w.missing_rate_entries,0) AS missing_rate_entries
    FROM scope s LEFT JOIN work w ON s.id=w.project_id LEFT JOIN external e ON s.id=e.project_id
)
SELECT *, labor+expenses AS actual, budget_base-labor-expenses AS remaining_budget
FROM amounts ORDER BY code, id
