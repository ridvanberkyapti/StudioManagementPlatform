WITH participation AS (
 SELECT p.*, EXISTS (SELECT FROM questions q WHERE q.session_id=p.session_id AND q.required
 AND NOT EXISTS (SELECT FROM responses a WHERE a.participant_id=p.id AND a.question_id=q.id)) AS missing
 FROM test_participants p WHERE p.organization_id=%(org)s
)
SELECT s.id,s.build_id,s.name,count(p.id) AS participants,
 count(p.id) FILTER (WHERE p.status='completed') AS completed,
 count(p.id) FILTER (WHERE p.status<>'completed') AS incomplete,
 count(p.id) FILTER (WHERE p.missing) AS missing_required,
 array_agg(p.overall_comment ORDER BY p.id) FILTER (WHERE p.overall_comment<>'' AND p.consent_at IS NOT NULL) AS comments
FROM test_sessions s JOIN builds b ON b.id=s.build_id LEFT JOIN participation p ON p.session_id=s.id
WHERE b.project_id=%(project)s AND s.organization_id=%(org)s GROUP BY s.id ORDER BY s.opens_at,s.id
