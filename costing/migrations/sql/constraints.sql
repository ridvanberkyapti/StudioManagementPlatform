ALTER TABLE tasks ADD CONSTRAINT task_costing_scope_uq
    UNIQUE (organization_id, project_id, id);

ALTER TABLE time_entries ADD CONSTRAINT time_task_project_fk
    FOREIGN KEY (organization_id, project_id, task_id) REFERENCES tasks (organization_id, project_id, id);

ALTER TABLE cost_rates ADD CONSTRAINT rate_member_period_excl
    EXCLUDE USING gist (member_id WITH =, daterange(valid_from, valid_to, '[)') WITH &&);

ALTER TABLE cost_rates ADD CONSTRAINT cost_rates_member_id_scope
    FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id);

ALTER TABLE time_entries ADD CONSTRAINT time_entries_member_id_scope
    FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id);

ALTER TABLE time_entries ADD CONSTRAINT time_entries_project_id_scope
    FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id);

ALTER TABLE time_entries ADD CONSTRAINT time_entries_approved_by_scope
    FOREIGN KEY (organization_id, approved_by) REFERENCES memberships(organization_id, id);

ALTER TABLE expenses ADD CONSTRAINT expenses_project_id_scope
    FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id);

ALTER TABLE expenses ADD CONSTRAINT expenses_approved_by_scope
    FOREIGN KEY (organization_id, approved_by) REFERENCES memberships(organization_id, id);

ALTER TABLE capacity_weeks ADD CONSTRAINT capacity_weeks_member_id_scope
    FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id);

ALTER TABLE allocations ADD CONSTRAINT allocations_member_id_scope
    FOREIGN KEY (organization_id, member_id) REFERENCES memberships(organization_id, id);

ALTER TABLE allocations ADD CONSTRAINT allocations_project_id_scope
    FOREIGN KEY (organization_id, project_id) REFERENCES projects(organization_id, id);

ALTER TABLE allocations ADD CONSTRAINT allocations_override_by_id_scope
    FOREIGN KEY (organization_id, override_by_id) REFERENCES memberships(organization_id, id);

ALTER TABLE cost_rates ADD CONSTRAINT cost_rates_finite
    CHECK (hourly_base <> 'NaN'::numeric);

ALTER TABLE expenses ADD CONSTRAINT expenses_finite
    CHECK (amount_original <> 'NaN'::numeric AND fx_rate <> 'NaN'::numeric);

ALTER TABLE capacity_weeks ADD CONSTRAINT capacity_weeks_finite
    CHECK (available_hours <> 'NaN'::numeric);

ALTER TABLE allocations ADD CONSTRAINT allocations_finite
    CHECK (planned_hours <> 'NaN'::numeric);
