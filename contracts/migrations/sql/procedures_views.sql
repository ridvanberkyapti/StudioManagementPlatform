CREATE OR REPLACE VIEW vw_project_financial_summary AS
WITH labor AS (
    SELECT
        t.project_id,
        COALESCE(sum(t.cost_base) FILTER (WHERE t.status = 'approved'), 0)::numeric(18,2) AS approved_labor_base,
        count(*) FILTER (WHERE t.status = 'submitted') AS awaiting_time_entries
    FROM time_entries t
    GROUP BY t.project_id
),
spend AS (
    SELECT
        e.project_id,
        COALESCE(sum(e.amount_base), 0)::numeric(18,2) AS approved_expense_base
    FROM expenses e
    WHERE e.status = 'approved'
    GROUP BY e.project_id
),
latest_contract AS (
    SELECT DISTINCT ON (v.contract_id)
        c.project_id,
        v.net_base,
        v.total_base
    FROM contract_versions v
    JOIN contracts c ON c.id = v.contract_id
    WHERE v.status = 'accepted'
    ORDER BY v.contract_id, v.version_no DESC
),
contract_val AS (
    SELECT
        lc.project_id,
        COALESCE(sum(lc.net_base), 0)::numeric(18,2) AS approved_contract_net_base,
        COALESCE(sum(lc.total_base), 0)::numeric(18,2) AS approved_contract_total_base
    FROM latest_contract lc
    GROUP BY lc.project_id
),
quote_val AS (
    SELECT
        r.project_id,
        COALESCE(sum(q.total_base), 0)::numeric(18,2) AS approved_quote_base
    FROM change_quotes q
    JOIN change_requests r ON r.id = q.change_request_id
    WHERE q.status = 'approved'
    GROUP BY r.project_id
),
billing_agg AS (
    SELECT
        b.project_id,
        COALESCE(sum(b.net_base) FILTER (WHERE d.status = 'accepted'), 0)::numeric(18,2) AS valued_delivery_net_base,
        COALESCE(sum(b.net_base + b.tax_base) FILTER (WHERE b.status = 'recorded'), 0)::numeric(18,2) AS recorded_gross_base
    FROM billing_items b
    JOIN deliverables d ON d.id = b.deliverable_id
    WHERE b.status <> 'void'
    GROUP BY b.project_id
),
alloc_agg AS (
    SELECT
        b.project_id,
        COALESCE(sum(round(a.allocated_original * p.fx_rate, 2)), 0)::numeric(18,2) AS collected_base
    FROM payment_allocations a
    JOIN billing_items b ON b.id = a.billing_item_id
    JOIN payments p ON p.id = a.payment_id
    WHERE a.status = 'active' AND p.status = 'posted'
    GROUP BY b.project_id
)
SELECT
    pr.id AS project_id,
    pr.organization_id,
    pr.code,
    pr.name,
    pr.state,
    pr.budget_base,
    pr.remaining_estimate_base,
    COALESCE(l.approved_labor_base, 0)::numeric(18,2) AS approved_labor_base,
    COALESCE(sp.approved_expense_base, 0)::numeric(18,2) AS approved_expense_base,
    (COALESCE(l.approved_labor_base, 0) + COALESCE(sp.approved_expense_base, 0))::numeric(18,2) AS actual_cost_base,
    CASE
        WHEN pr.budget_base IS NULL THEN NULL
        ELSE (pr.budget_base - COALESCE(l.approved_labor_base, 0) - COALESCE(sp.approved_expense_base, 0))::numeric(18,2)
    END AS remaining_budget_base,
    COALESCE(cv.approved_contract_net_base, 0)::numeric(18,2) AS approved_contract_net_base,
    COALESCE(cv.approved_contract_total_base, 0)::numeric(18,2) AS approved_contract_total_base,
    COALESCE(qv.approved_quote_base, 0)::numeric(18,2) AS approved_quote_base,
    COALESCE(ba.valued_delivery_net_base, 0)::numeric(18,2) AS valued_delivery_net_base,
    COALESCE(ba.recorded_gross_base, 0)::numeric(18,2) AS recorded_gross_base,
    COALESCE(aa.collected_base, 0)::numeric(18,2) AS collected_base,
    (COALESCE(ba.recorded_gross_base, 0) - COALESCE(aa.collected_base, 0))::numeric(18,2) AS open_receivable_base,
    COALESCE(l.awaiting_time_entries, 0) AS awaiting_time_entries
FROM projects pr
LEFT JOIN labor l ON l.project_id = pr.id
LEFT JOIN spend sp ON sp.project_id = pr.id
LEFT JOIN contract_val cv ON cv.project_id = pr.id
LEFT JOIN quote_val qv ON qv.project_id = pr.id
LEFT JOIN billing_agg ba ON ba.project_id = pr.id
LEFT JOIN alloc_agg aa ON aa.project_id = pr.id;

CREATE OR REPLACE PROCEDURE sp_allocate_payment(
    p_org uuid,
    p_payment_id uuid,
    p_billing_item_id uuid,
    p_allocated_original numeric,
    p_alloc_id uuid DEFAULT gen_random_uuid()
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_payment payments%ROWTYPE;
    v_bill billing_items%ROWTYPE;
    v_client_party_id uuid;
    v_project_state text;
    v_used_payment numeric(18,2);
    v_used_bill numeric(18,2);
    v_target_id uuid;
BEGIN
    IF p_allocated_original IS NULL OR p_allocated_original <= 0 THEN
        RAISE EXCEPTION 'Tahsis tutarı sıfırdan büyük olmalıdır.' USING ERRCODE = '23514';
    END IF;

    SELECT * INTO v_payment
    FROM payments
    WHERE id = p_payment_id AND organization_id = p_org
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ödeme bu stüdyoda bulunamadı.' USING ERRCODE = '23514';
    END IF;

    SELECT bi.* INTO v_bill
    FROM billing_items bi
    WHERE bi.id = p_billing_item_id AND bi.organization_id = p_org
    FOR UPDATE OF bi;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Alacak kalemi bu stüdyoda bulunamadı.' USING ERRCODE = '23514';
    END IF;

    SELECT p.client_party_id, p.state INTO v_client_party_id, v_project_state
    FROM projects p
    WHERE p.id = v_bill.project_id AND p.organization_id = p_org
    FOR SHARE;

    IF v_project_state = 'archived' THEN
        RAISE EXCEPTION 'Arşivlenmiş projede ödeme tahsisi yapılamaz.' USING ERRCODE = '23514';
    END IF;

    IF v_payment.status <> 'posted' OR v_bill.status <> 'recorded'
       OR v_payment.currency <> v_bill.currency
       OR v_payment.client_party_id IS DISTINCT FROM v_client_party_id THEN
        RAISE EXCEPTION 'Tahsis için müşteri, özgün para birimi ve kayıt durumları uyuşmalıdır.' USING ERRCODE = '23514';
    END IF;

    SELECT COALESCE(sum(allocated_original), 0) INTO v_used_payment
    FROM payment_allocations
    WHERE payment_id = v_payment.id AND status = 'active';
    IF v_used_payment + p_allocated_original > v_payment.amount_original THEN
        RAISE EXCEPTION 'Tahsis toplamı ödeme tutarını aşıyor.' USING ERRCODE = '23514';
    END IF;

    SELECT COALESCE(sum(allocated_original), 0) INTO v_used_bill
    FROM payment_allocations
    WHERE billing_item_id = v_bill.id AND status = 'active';
    IF v_used_bill + p_allocated_original > v_bill.gross_original THEN
        RAISE EXCEPTION 'Tahsis toplamı alacak tutarını aşıyor.' USING ERRCODE = '23514';
    END IF;

    v_target_id := COALESCE(p_alloc_id, gen_random_uuid());
    INSERT INTO payment_allocations (
        id, organization_id, payment_id, billing_item_id,
        allocated_original, status, reversal_reason, created_at, updated_at
    ) VALUES (
        v_target_id, p_org, v_payment.id, v_bill.id,
        p_allocated_original, 'active', '', statement_timestamp(), statement_timestamp()
    );
END;
$$;
