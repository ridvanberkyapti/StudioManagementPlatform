from pathlib import Path

from django.db import migrations


SQL = Path(__file__).with_name("sql")
TABLES = (
    "projects",
    "allocations",
    "billing_items",
    "bugs",
    "builds",
    "change_quotes",
    "change_requests",
    "contract_versions",
    "contracts",
    "decisions",
    "deliverable_submissions",
    "deliverables",
    "expenses",
    "files",
    "payment_allocations",
    "project_assets",
    "project_members",
    "project_platforms",
    "questions",
    "quote_items",
    "release_checks",
    "releases",
    "responses",
    "tasks",
    "test_participants",
    "test_sessions",
    "time_entries",
)


class Migration(migrations.Migration):
    dependencies = [("core", "0006_project_lifecycle")]
    operations = [
        migrations.RunSQL(
            (SQL / "archived_history.sql").read_text(encoding="utf-8")
            + "\n".join(
                f"CREATE TRIGGER core_keep_history BEFORE DELETE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION core_keep_archived_history();"
                for table in TABLES
            ),
            "\n".join(f"DROP TRIGGER core_keep_history ON {table};" for table in TABLES)
            + "\nDROP FUNCTION core_keep_archived_history();",
        )
    ]
