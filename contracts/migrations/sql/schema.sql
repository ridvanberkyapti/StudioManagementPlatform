ALTER TABLE files ADD CONSTRAINT cc_files_scope
    UNIQUE (organization_id, id);

ALTER TABLE contracts ADD CONSTRAINT cc_contracts_scope
    UNIQUE (organization_id, id);

ALTER TABLE contract_versions ADD CONSTRAINT cc_contract_versions_scope
    UNIQUE (organization_id, id);

ALTER TABLE deliverables ADD CONSTRAINT cc_deliverables_scope
    UNIQUE (organization_id, id);

ALTER TABLE deliverable_submissions ADD CONSTRAINT cc_deliverable_submissions_scope
    UNIQUE (organization_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_scope
    UNIQUE (organization_id, id);

ALTER TABLE change_quotes ADD CONSTRAINT cc_change_quotes_scope
    UNIQUE (organization_id, id);

ALTER TABLE quote_items ADD CONSTRAINT cc_quote_items_scope
    UNIQUE (organization_id, id);

ALTER TABLE decisions ADD CONSTRAINT cc_decisions_scope
    UNIQUE (organization_id, id);

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_scope
    UNIQUE (organization_id, id);

ALTER TABLE payments ADD CONSTRAINT cc_payments_scope
    UNIQUE (organization_id, id);

ALTER TABLE payment_allocations ADD CONSTRAINT cc_payment_allocations_scope
    UNIQUE (organization_id, id);

ALTER TABLE contracts ADD CONSTRAINT cc_contracts_project_id_fk
    FOREIGN KEY (organization_id, project_id) REFERENCES projects (organization_id, id);

ALTER TABLE contracts ADD CONSTRAINT cc_contracts_client_party_id_fk
    FOREIGN KEY (organization_id, client_party_id) REFERENCES parties (organization_id, id);

ALTER TABLE contract_versions ADD CONSTRAINT cc_contract_versions_contract_id_fk
    FOREIGN KEY (organization_id, contract_id) REFERENCES contracts (organization_id, id);

ALTER TABLE deliverables ADD CONSTRAINT cc_deliverables_project_id_fk
    FOREIGN KEY (organization_id, project_id) REFERENCES projects (organization_id, id);

ALTER TABLE deliverables ADD CONSTRAINT cc_deliverables_contract_id_fk
    FOREIGN KEY (organization_id, contract_id) REFERENCES contracts (organization_id, id);

ALTER TABLE deliverable_submissions ADD CONSTRAINT cc_deliverable_submissions_deliverable_id_fk
    FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables (organization_id, id);

ALTER TABLE deliverable_submissions ADD CONSTRAINT cc_deliverable_submissions_submitted_by_member_id_fk
    FOREIGN KEY (organization_id, submitted_by_member_id) REFERENCES memberships (organization_id, id);

ALTER TABLE deliverable_submissions ADD CONSTRAINT cc_deliverable_submissions_evidence_file_id_fk
    FOREIGN KEY (organization_id, evidence_file_id) REFERENCES files (organization_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_project_id_fk
    FOREIGN KEY (organization_id, project_id) REFERENCES projects (organization_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_contract_id_fk
    FOREIGN KEY (organization_id, contract_id) REFERENCES contracts (organization_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_requester_member_id_fk
    FOREIGN KEY (organization_id, requester_member_id) REFERENCES memberships (organization_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_deliverable_id_fk
    FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables (organization_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_current_quote_id_fk
    FOREIGN KEY (organization_id, current_quote_id) REFERENCES change_quotes (organization_id, id);

ALTER TABLE change_quotes ADD CONSTRAINT cc_change_quotes_change_request_id_fk
    FOREIGN KEY (organization_id, change_request_id) REFERENCES change_requests (organization_id, id);

ALTER TABLE quote_items ADD CONSTRAINT cc_quote_items_quote_id_fk
    FOREIGN KEY (organization_id, quote_id) REFERENCES change_quotes (organization_id, id);

ALTER TABLE decisions ADD CONSTRAINT cc_decisions_actor_member_id_fk
    FOREIGN KEY (organization_id, actor_member_id) REFERENCES memberships (organization_id, id);

ALTER TABLE decisions ADD CONSTRAINT cc_decisions_contract_version_id_fk
    FOREIGN KEY (organization_id, contract_version_id) REFERENCES contract_versions (organization_id, id);

ALTER TABLE decisions ADD CONSTRAINT cc_decisions_change_quote_id_fk
    FOREIGN KEY (organization_id, change_quote_id) REFERENCES change_quotes (organization_id, id);

ALTER TABLE decisions ADD CONSTRAINT cc_decisions_deliverable_id_fk
    FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables (organization_id, id);

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_project_id_fk
    FOREIGN KEY (organization_id, project_id) REFERENCES projects (organization_id, id);

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_deliverable_id_fk
    FOREIGN KEY (organization_id, deliverable_id) REFERENCES deliverables (organization_id, id);

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_contract_version_id_fk
    FOREIGN KEY (organization_id, contract_version_id) REFERENCES contract_versions (organization_id, id);

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_change_quote_id_fk
    FOREIGN KEY (organization_id, change_quote_id) REFERENCES change_quotes (organization_id, id);

ALTER TABLE payments ADD CONSTRAINT cc_payments_client_party_id_fk
    FOREIGN KEY (organization_id, client_party_id) REFERENCES parties (organization_id, id);

ALTER TABLE payment_allocations ADD CONSTRAINT cc_payment_allocations_payment_id_fk
    FOREIGN KEY (organization_id, payment_id) REFERENCES payments (organization_id, id);

ALTER TABLE payment_allocations ADD CONSTRAINT cc_payment_allocations_billing_item_id_fk
    FOREIGN KEY (organization_id, billing_item_id) REFERENCES billing_items (organization_id, id);

ALTER TABLE payment_allocations ADD CONSTRAINT cc_payment_allocations_reversed_by_id_fk
    FOREIGN KEY (organization_id, reversed_by_id) REFERENCES memberships (organization_id, id);

ALTER TABLE projects ADD CONSTRAINT cc_projects_client_party_id_uq
    UNIQUE (organization_id, client_party_id, id);

ALTER TABLE contracts ADD CONSTRAINT cc_contracts_project_id_client_party_id
    FOREIGN KEY (organization_id, client_party_id, project_id) REFERENCES projects (organization_id, client_party_id, id);

ALTER TABLE contracts ADD CONSTRAINT cc_contracts_project_id_uq
    UNIQUE (organization_id, project_id, id);

ALTER TABLE deliverables ADD CONSTRAINT cc_deliverables_contract_id_project_id
    FOREIGN KEY (organization_id, project_id, contract_id) REFERENCES contracts (organization_id, project_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_contract_id_project_id
    FOREIGN KEY (organization_id, project_id, contract_id) REFERENCES contracts (organization_id, project_id, id);

ALTER TABLE deliverables ADD CONSTRAINT cc_deliverables_contract_id_uq
    UNIQUE (organization_id, contract_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_deliverable_id_contract_id
    FOREIGN KEY (organization_id, contract_id, deliverable_id) REFERENCES deliverables (organization_id, contract_id, id);

ALTER TABLE deliverables ADD CONSTRAINT cc_deliverables_project_id_uq
    UNIQUE (organization_id, project_id, id);

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_deliverable_id_project_id
    FOREIGN KEY (organization_id, project_id, deliverable_id) REFERENCES deliverables (organization_id, project_id, id);

ALTER TABLE tasks ADD CONSTRAINT cc_tasks_deliverable_id_project_id
    FOREIGN KEY (organization_id, project_id, deliverable_id) REFERENCES deliverables (organization_id, project_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_project_id_uq
    UNIQUE (organization_id, project_id, id);

ALTER TABLE tasks ADD CONSTRAINT cc_tasks_change_request_id_project_id
    FOREIGN KEY (organization_id, project_id, change_request_id) REFERENCES change_requests (organization_id, project_id, id);

ALTER TABLE change_quotes ADD CONSTRAINT cc_change_quotes_change_request_id_uq
    UNIQUE (organization_id, change_request_id, id);

ALTER TABLE change_requests ADD CONSTRAINT cc_current_quote_owner
    FOREIGN KEY (organization_id, id, current_quote_id) REFERENCES change_quotes (organization_id, change_request_id, id);

ALTER TABLE decisions ADD CONSTRAINT cc_submission_exists
    FOREIGN KEY (deliverable_id, submission_no) REFERENCES deliverable_submissions (deliverable_id, submission_no);

ALTER TABLE contracts ADD CONSTRAINT cc_contracts_fields
    CHECK (status <> 'cancelled' OR btrim(cancellation_reason) <> '');

ALTER TABLE contract_versions ADD CONSTRAINT cc_contract_versions_fields
    CHECK (version_no > 0 AND net_original >= 0 AND tax_original >= 0 AND total_original = net_original + tax_original AND btrim(scope_text) <> '');

ALTER TABLE deliverables ADD CONSTRAINT cc_deliverables_fields
    CHECK (btrim(acceptance_criteria) <> '');

ALTER TABLE deliverable_submissions ADD CONSTRAINT cc_deliverable_submissions_fields
    CHECK (submission_no > 0);

ALTER TABLE change_requests ADD CONSTRAINT cc_change_requests_fields
    CHECK (classification IN ('extra','in_scope') AND (status <> 'cancelled' OR btrim(cancellation_reason) <> ''));

ALTER TABLE change_quotes ADD CONSTRAINT cc_change_quotes_fields
    CHECK (version_no > 0 AND (status = 'draft' OR total_original > 0 OR btrim(zero_price_reason) <> ''));

ALTER TABLE quote_items ADD CONSTRAINT cc_quote_items_fields
    CHECK (quantity > 0 AND quantity < 'NaN' AND unit_price >= 0 AND unit_price < 'NaN');

ALTER TABLE decisions ADD CONSTRAINT cc_decisions_fields
    CHECK (num_nonnulls(contract_version_id, change_quote_id, deliverable_id) = 1 AND ((deliverable_id IS NULL) = (submission_no IS NULL)) AND (choice IN ('accept','reject') OR (deliverable_id IS NOT NULL AND choice = 'revision_required')));

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_fields
    CHECK (num_nonnulls(contract_version_id, change_quote_id) = 1 AND gross_original = net_original + tax_original AND net_original >= 0 AND tax_original >= 0);

ALTER TABLE payments ADD CONSTRAINT cc_payments_fields
    CHECK (amount_original > 0 AND amount_original < 'NaN');

ALTER TABLE payment_allocations ADD CONSTRAINT cc_payment_allocations_fields
    CHECK (allocated_original > 0 AND allocated_original < 'NaN' AND ((status='active' AND reversed_at IS NULL AND reversed_by_id IS NULL AND reversal_reason='') OR (status='reversed' AND reversed_at IS NOT NULL AND reversed_by_id IS NOT NULL AND btrim(reversal_reason) <> '')));

ALTER TABLE contract_versions ADD CONSTRAINT cc_contract_versions_fx
    CHECK (currency ~ '^[A-Z]{3}$' AND fx_rate > 0 AND fx_rate < 'NaN' AND btrim(fx_source) <> '' AND net_original < 'NaN' AND tax_original < 'NaN');

ALTER TABLE change_quotes ADD CONSTRAINT cc_change_quotes_fx
    CHECK (currency ~ '^[A-Z]{3}$' AND fx_rate > 0 AND fx_rate < 'NaN' AND btrim(fx_source) <> '');

ALTER TABLE billing_items ADD CONSTRAINT cc_billing_items_fx
    CHECK (currency ~ '^[A-Z]{3}$' AND fx_rate > 0 AND fx_rate < 'NaN' AND btrim(fx_source) <> '' AND net_original < 'NaN' AND tax_original < 'NaN');

ALTER TABLE payments ADD CONSTRAINT cc_payments_fx
    CHECK (currency ~ '^[A-Z]{3}$' AND fx_rate > 0 AND fx_rate < 'NaN' AND btrim(fx_source) <> '');
