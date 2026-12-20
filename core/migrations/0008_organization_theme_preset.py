from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0007_archived_history"),
    ]

    operations = [
        migrations.AddField(
            model_name="organization",
            name="theme_preset",
            field=models.CharField(
                choices=[
                    ("piksel", "Piksel Varsayılan (Mor)"),
                    ("magna_mater", "Magna Mater Editorial (Obsidyen & Magenta)"),
                    ("gda_tech", "GDA Tech Hub (Siyah & Neon Mor/Cyan)"),
                ],
                default="piksel",
                max_length=24,
            ),
        ),
    ]
