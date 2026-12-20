from pathlib import Path

from django.db import migrations


SQL = Path(__file__).with_name("sql")


class Migration(migrations.Migration):
    dependencies = [
        ("releases", "0001_release_qa_schema"),
        ("qa", "0003_release_qa_rules"),
    ]
    operations = [
        migrations.RunSQL(
            (SQL / "procedures_views.sql").read_text(encoding="utf-8"),
            (SQL / "procedures_views_reverse.sql").read_text(encoding="utf-8"),
        ),
    ]
