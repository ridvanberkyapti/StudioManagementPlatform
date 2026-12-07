from pathlib import Path

from django.db import migrations

SQL = Path(__file__).with_name("sql")


class Migration(migrations.Migration):
    dependencies = [("assets", "0001_initial"), ("qa", "0003_release_qa_rules")]
    operations = [migrations.RunSQL(
        (SQL / "rules.sql").read_text(encoding="utf-8"),
        (SQL / "rules_reverse.sql").read_text(encoding="utf-8"),
    )]
