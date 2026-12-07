from pathlib import Path
from django.db import migrations

SQL = Path(__file__).with_name("sql")


class Migration(migrations.Migration):
    dependencies = [("qa", "0002_release_qa_schema"), ("contracts", "0003_release_qa_schema"),
                    ("common", "0003_release_qa_schema")]
    operations = [migrations.RunSQL((SQL / f"{part}.sql").read_text(encoding="utf-8"),
                                    (SQL / f"{part}_reverse.sql").read_text(encoding="utf-8"))
                  for part in ("scope", "workflow", "submissions", "history")]
