from pathlib import Path

from django.db import migrations


SQL = Path(__file__).with_name("sql")


class Migration(migrations.Migration):
    dependencies = [
        ("contracts", "0003_release_qa_schema"),
        ("costing", "0004_generated_amount_required"),
    ]
    operations = [
        migrations.RunSQL(
            (SQL / "procedures_views.sql").read_text(encoding="utf-8"),
            (SQL / "procedures_views_reverse.sql").read_text(encoding="utf-8"),
        ),
    ]
