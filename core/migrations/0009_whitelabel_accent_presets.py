from django.db import migrations, models


def reset_legacy_presets_to_monochrome(apps, schema_editor):
    Organization = apps.get_model("core", "Organization")
    Organization.objects.filter(theme_preset__in=("magna_mater", "gda_tech")).update(
        theme_preset="piksel"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0008_organization_theme_preset"),
    ]

    operations = [
        migrations.RunPython(
            reset_legacy_presets_to_monochrome,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="organization",
            name="theme_preset",
            field=models.CharField(
                choices=[
                    ("piksel", "Varsayılan Monokrom"),
                    ("magenta", "Magenta"),
                    ("cyan", "Cyan"),
                    ("orange", "Turuncu"),
                    ("emerald", "Zümrüt"),
                ],
                default="piksel",
                max_length=24,
            ),
        ),
    ]
