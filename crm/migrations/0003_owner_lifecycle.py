from pathlib import Path
from django.db import migrations


def sql(name):
    return (Path(__file__).parent / "sql" / name).read_text(encoding="utf8")


class Migration(migrations.Migration):
    dependencies = [("crm", "0002_rules")]
    operations = [migrations.RunSQL(sql("owner_lifecycle.sql"), sql("owner_lifecycle_reverse.sql"))]
