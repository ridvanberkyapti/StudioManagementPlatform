from django.db import migrations


def rename_secondary_demo_studio(apps, schema_editor):
    Organization = apps.get_model("core", "Organization")
    Party = apps.get_model("core", "Party")
    Project = apps.get_model("core", "Project")
    Organization.objects.filter(name="Kıyı Oyun Stüdyosu").update(name="Poyraz Oyun Stüdyosu")
    Party.objects.filter(name="Kıyı Yayıncılık").update(name="Poyraz Yayıncılık")
    Project.objects.filter(code="KIYI-01").update(code="POYR-01")


def revert_secondary_demo_studio(apps, schema_editor):
    Organization = apps.get_model("core", "Organization")
    Party = apps.get_model("core", "Party")
    Project = apps.get_model("core", "Project")
    Organization.objects.filter(name="Poyraz Oyun Stüdyosu").update(name="Kıyı Oyun Stüdyosu")
    Party.objects.filter(name="Poyraz Yayıncılık").update(name="Kıyı Yayıncılık")
    Project.objects.filter(code="POYR-01").update(code="KIYI-01")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0009_whitelabel_accent_presets"),
    ]

    operations = [
        migrations.RunPython(
            rename_secondary_demo_studio,
            revert_secondary_demo_studio,
        ),
    ]
