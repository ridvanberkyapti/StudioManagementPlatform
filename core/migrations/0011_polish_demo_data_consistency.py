from django.db import migrations


def polish_demo_records(apps, schema_editor):
    Organization = apps.get_model("core", "Organization")
    Party = apps.get_model("core", "Party")
    Contact = apps.get_model("core", "Contact")
    Expense = apps.get_model("costing", "Expense")
    BillingItem = apps.get_model("contracts", "BillingItem")
    Payment = apps.get_model("contracts", "Payment")
    AssetLicense = apps.get_model("assets", "AssetLicense")
    Opportunity = apps.get_model("crm", "Opportunity")
    Activity = apps.get_model("crm", "Activity")

    org = Organization.objects.filter(name="Magna Mater Studio").first()
    if not org:
        return

    # Disable only USER triggers (PostgreSQL FK constraint triggers remain enforced!)
    # inside Django's atomic migration transaction; re-enable immediately before commit.
    tables = ("opportunities", "expenses", "billing_items", "payments", "asset_licenses")
    with schema_editor.connection.cursor() as cur:
        for table in tables:
            cur.execute(f"ALTER TABLE {table} DISABLE TRIGGER USER;")

        # 1. Align CURSELINK CRM opportunity currency with its USD contract
        Opportunity.objects.filter(
            organization=org,
            title="CURSELINK Co-Dev & Publishing Anlaşması",
            currency="EUR",
        ).update(currency="USD")

        # 2. Reassign Cursed Match publisher opportunity from parent studio GDA to PixelWave Mobile Publishers
        gda = Party.objects.filter(organization=org, name="Game Design Academia").first()
        pw = Party.objects.filter(organization=org, name="PixelWave Mobile Publishers").first()
        if gda and pw:
            pw_contact = Contact.objects.filter(organization=org, party=pw).first()
            cm_opp = Opportunity.objects.filter(
                organization=org,
                title="Cursed Match — Mobil Yayın Fırsatı",
                party=gda,
            ).first()
            if cm_opp and not Activity.objects.filter(opportunity=cm_opp).exists():
                Opportunity.objects.filter(pk=cm_opp.pk).update(
                    party=pw,
                    contact=pw_contact,
                )

        # 3. Clean English CLONE-* / (Klon) markers to Turkish DEMO-* / (Demo)
        for exp in Expense.objects.filter(organization=org):
            changed = []
            if exp.document_ref and exp.document_ref.startswith("CLONE-"):
                exp.document_ref = "DEMO-" + exp.document_ref[6:]
                changed.append("document_ref")
            if exp.fx_source and "(Klon)" in exp.fx_source:
                exp.fx_source = exp.fx_source.replace("(Klon)", "(Demo)")
                changed.append("fx_source")
            if changed:
                exp.save(update_fields=changed)

        for bill in BillingItem.objects.filter(organization=org, external_ref__startswith="CLONE-"):
            bill.external_ref = "DEMO-" + bill.external_ref[6:]
            bill.save(update_fields=["external_ref"])

        for pay in Payment.objects.filter(organization=org, external_ref__startswith="CLONE-"):
            pay.external_ref = "DEMO-" + pay.external_ref[6:]
            pay.save(update_fields=["external_ref"])

        AssetLicense.objects.filter(
            organization=org,
            restrictions_text="Klon lisans metadata kaydı.",
        ).update(restrictions_text="Örnek lisans kaydı.")

        cur.execute("SET CONSTRAINTS ALL IMMEDIATE;")
        for table in tables:
            cur.execute(f"ALTER TABLE {table} ENABLE TRIGGER USER;")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0010_rename_secondary_demo_studio"),
        ("costing", "0002_costing_rules"),
        ("contracts", "0002_commercial_rules"),
        ("assets", "0002_rules"),
        ("crm", "0002_rules"),
    ]

    operations = [
        migrations.RunPython(polish_demo_records, migrations.RunPython.noop),
    ]
