SELECT s.id AS session_id,q.id,q.position,q.prompt,q.kind,count(a.id) AS answers,
 count(a.rating_value) AS rating_sample,avg(a.rating_value) AS average_rating,
 array_agg(a.text_value ORDER BY a.id) FILTER (WHERE q.kind='text' AND a.id IS NOT NULL AND a.text_value<>'[anonimleştirildi]') AS comments
FROM questions q JOIN test_sessions s ON s.id=q.session_id JOIN builds b ON b.id=s.build_id
LEFT JOIN responses a ON a.question_id=q.id
WHERE b.project_id=%(project)s AND s.organization_id=%(org)s GROUP BY s.id,q.id ORDER BY s.id,q.position
