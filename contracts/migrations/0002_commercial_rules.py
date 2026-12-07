from pathlib import Path

from django.db import migrations


SQL = Path(__file__).with_name("sql")


class Migration(migrations.Migration):
    dependencies = [
        ("contracts", "0001_commercial_schema"),
        ("core", "0005_commercial_schema"),
        ("costing", "0003_decision_fields"),
    ]
    operations = [
        migrations.RunSQL(
            (SQL / f"{name}.sql").read_text(encoding="utf-8"),
            (SQL / f"{name}_reverse.sql").read_text(encoding="utf-8"),
        )
        for name in ("schema", "workflow", "history")
    ]
