from django.db import migrations


# Snapshot of the tenant-owned relations introduced in this migration.
RELATIONS = (
    ("files", "owner_member", "memberships"),
    ("audit_events", "actor_member", "memberships"),
    ("notifications", "recipient_member", "memberships"),
    ("idempotency_records", "actor_member", "memberships"),
)


class Migration(migrations.Migration):
    dependencies = [("common", "0001_phase_2a"), ("core", "0003_scoped_relations")]

    operations = [
        migrations.RunSQL(
            f"ALTER TABLE {table} ADD CONSTRAINT {table}_{field}_org_fk "
            f"FOREIGN KEY (organization_id, {field}_id) REFERENCES {parent} (organization_id, id)",
            f"ALTER TABLE {table} DROP CONSTRAINT {table}_{field}_org_fk",
        )
        for table, field, parent in RELATIONS
    ] + [
        migrations.RunSQL(
            """
            CREATE FUNCTION reject_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Denetim kaydı değiştirilemez' USING ERRCODE = '23514';
            END;
            $$;
            CREATE TRIGGER audit_events_append_only
                BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events
                FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_mutation();
            """,
            """
            DROP TRIGGER audit_events_append_only ON audit_events;
            DROP FUNCTION reject_audit_mutation();
            """,
        ),
    ]
