from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("costing","0003_decision_fields")]
    operations = [migrations.RunSQL(
        "ALTER TABLE expenses ALTER COLUMN amount_base SET NOT NULL",
        "ALTER TABLE expenses ALTER COLUMN amount_base DROP NOT NULL",
    )]
