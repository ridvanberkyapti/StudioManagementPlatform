from pathlib import Path

from django.db import migrations


SQL_DIR = Path(__file__).with_name("sql")


class Migration(migrations.Migration):
    dependencies = [
        ("costing", "0001_costing_foundation"), ("core", "0004_costing_foundation"),
        ("common", "0002_scoped_relations_and_audit"),
    ]
    operations = [
        migrations.RunSQL(
            (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8"),
            (SQL_DIR / f"{name}_reverse.sql").read_text(encoding="utf-8"),
        )
        for name in ("constraints", "guards", "workflow")
    ]
