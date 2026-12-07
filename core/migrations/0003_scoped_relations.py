from django.db import migrations


# Snapshot of the tenant-owned relations introduced in this migration.
RELATIONS = (
    ("memberships", "client_party", "parties"),
    ("contacts", "party", "parties"),
    ("projects", "manager_member", "memberships"),
    ("projects", "client_party", "parties"),
    ("project_members", "project", "projects"),
    ("project_members", "member", "memberships"),
    ("project_platforms", "project", "projects"),
    ("tasks", "project", "projects"),
    ("tasks", "owner_member", "memberships"),
)


class Migration(migrations.Migration):
    dependencies = [("core", "0002_phase_2a")]

    operations = [
        migrations.RunSQL(
            f"ALTER TABLE {table} ADD CONSTRAINT {table}_{field}_org_fk "
            f"FOREIGN KEY (organization_id, {field}_id) REFERENCES {parent} (organization_id, id)",
            f"ALTER TABLE {table} DROP CONSTRAINT {table}_{field}_org_fk",
        )
        for table, field, parent in RELATIONS
    ] + [
        migrations.RunSQL(
            "ALTER TABLE project_members ADD CONSTRAINT project_member_client_role_fk "
            "FOREIGN KEY (member_id, required_org_role) REFERENCES memberships (id, role)",
            "ALTER TABLE project_members DROP CONSTRAINT project_member_client_role_fk",
        ),
    ]
