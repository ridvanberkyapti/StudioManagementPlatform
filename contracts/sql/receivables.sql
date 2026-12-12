-- Independently aggregate approved work, accepted delivery valuation and ledger flows.
WITH current_version AS (
    SELECT DISTINCT ON (v.contract_id) v.* FROM contract_versions v JOIN contracts c ON c.id=v.contract_id
    WHERE c.project_id=%(project)s AND c.organization_id=%(org)s AND v.status='accepted'
    ORDER BY v.contract_id,v.version_no DESC
), ledger AS (
    SELECT currency,net_original AS contract_net,0::numeric AS quote_value,0::numeric AS delivered_net,
           0::numeric AS recorded_gross,0::numeric AS collected FROM current_version
    UNION ALL
    SELECT q.currency,0,q.total_original,0,0,0 FROM change_quotes q JOIN change_requests r ON r.id=q.change_request_id
    WHERE r.project_id=%(project)s AND r.organization_id=%(org)s AND q.status='approved'
    UNION ALL
    SELECT b.currency,0,0,CASE WHEN d.status='accepted' THEN b.net_original ELSE 0 END,
           CASE WHEN b.status='recorded' THEN b.gross_original ELSE 0 END,0
    FROM billing_items b JOIN deliverables d ON d.id=b.deliverable_id
    WHERE b.project_id=%(project)s AND b.organization_id=%(org)s AND b.status<>'void'
    UNION ALL
    SELECT b.currency,0,0,0,0,a.allocated_original FROM payment_allocations a
    JOIN billing_items b ON b.id=a.billing_item_id JOIN payments p ON p.id=a.payment_id
    WHERE b.project_id=%(project)s AND b.organization_id=%(org)s AND a.status='active' AND p.status='posted'
), totals AS (
SELECT currency,sum(contract_net) AS approved_contract_net,sum(quote_value) AS approved_quote_value,
       sum(delivered_net) AS valued_delivery_net,sum(recorded_gross) AS recorded_gross,sum(collected) AS collected,
       sum(recorded_gross)-sum(collected) AS open_receivable
FROM ledger GROUP BY currency
), unvalued AS (
    SELECT count(*) AS unvalued_deliveries FROM deliverables d
    WHERE d.organization_id=%(org)s AND d.project_id=%(project)s AND d.status='accepted'
      AND NOT EXISTS (SELECT FROM billing_items b WHERE b.deliverable_id=d.id AND b.status<>'void')
), credits AS (
    SELECT p.currency, sum(p.amount_original - COALESCE(applied.amount,0)) AS unallocated
    FROM payments p LEFT JOIN LATERAL (
        SELECT sum(a.allocated_original) AS amount FROM payment_allocations a
        WHERE a.payment_id=p.id AND a.status='active'
    ) applied ON true
    WHERE p.organization_id=%(org)s AND p.client_party_id=%(customer)s::uuid AND p.status='posted'
    GROUP BY p.currency
), currencies AS (
    SELECT currency FROM totals UNION SELECT currency FROM credits
)
SELECT c.currency,t.approved_contract_net,t.approved_quote_value,t.valued_delivery_net,
       t.recorded_gross,t.collected,t.open_receivable,u.unvalued_deliveries,
       CASE WHEN %(customer)s::uuid IS NOT NULL AND c.currency IS NOT NULL THEN COALESCE(cr.unallocated,0) END AS customer_unallocated
FROM unvalued u LEFT JOIN currencies c ON true LEFT JOIN totals t USING(currency)
LEFT JOIN credits cr USING(currency) ORDER BY c.currency
