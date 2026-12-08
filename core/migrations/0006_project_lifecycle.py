from pathlib import Path
from django.db import migrations

SQL = Path(__file__).with_name("sql")


class Migration(migrations.Migration):
    dependencies = [("core", "0005_commercial_schema"), ("assets", "0002_rules"), ("crm", "0002_rules"),
                    ("costing", "0003_decision_fields")]
    operations = [migrations.RunSQL((SQL / "lifecycle.sql").read_text(encoding="utf-8"),
                                    (SQL / "lifecycle_reverse.sql").read_text(encoding="utf-8"))]
