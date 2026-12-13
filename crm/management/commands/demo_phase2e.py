from datetime import date, timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from assets.reports import license_risks
from assets.services import AssetLibrary
from common.models import File
from core.management.commands.seed_demo import demo_id
from core.models import Contact, Membership, Organization, Party, Project
from crm.reports import pipeline
from crm.models import Opportunity
from crm.services import PublisherCRM
from releases.models import Build


class Command(BaseCommand):
    help = "Ayrı test veritabanında tekrar çalıştırılabilir Faz 2E senaryosu."

    @transaction.atomic
    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            if cursor.fetchone()[0] != "test_studio_management":
                raise CommandError("Faz 2E demosu yalnızca test veritabanında çalışır.")
        call_command("seed_demo", stdout=self.stdout)
        org = Organization.objects.get(pk=demo_id("org"))
        admin = Membership.objects.get(organization=org, role="admin")
        first = Project.objects.get(pk=demo_id("project"))
        client = first.client_party
        second, _ = Project.objects.get_or_create(organization=org, code="DEMO-2E", defaults={
            "name":"İkinci oyun","kind":"owned_steam","manager_member":admin,"state":"active"})
        f, _ = File.objects.get_or_create(pk=demo_id("2e/file"), organization=org, defaults=dict(
            name="Karakter paketi", kind="archive", external_url="https://studio.example.invalid/v1",
            version_ref="rev-1", visibility="internal", owner_member=admin, project=first))
        lib = AssetLibrary(admin.user, org.pk)
        asset = lib.create_asset("demo.asset", name="Sentetik karakter", category="model")
        tag = lib.create_tag("Unity","demo.tag")
        lib.tag(asset,tag,"demo.attach")
        v1 = lib.add_version(asset,"demo.v1",version_label="1",file_id=f.pk,engine="Unity")
        lib.review_license(v1,"demo.owner",owner_party_id=client.pk)
        lib.link(first.pk,v1,"demo.use",purpose="Prototip",exception_reason="İç değerlendirme")
        lib.review_license(v1,"demo.permission",reuse_status="allowed",client_permission_note="Sentetik yazılı izin")
        f2, _ = File.objects.get_or_create(pk=demo_id("2e/file2"), organization=org, defaults=dict(
            name="Karakter ikinci sürüm", kind="archive", external_url="https://studio.example.invalid/v2",
            version_ref="rev-2", visibility="internal", owner_member=admin, project=second))
        v2 = lib.add_version(asset,"demo.v2",version_label="2",file_id=f2.pk,engine="Unity")
        lib.link(second.pk,v2,"demo.use2",purpose="İç deneme",exception_reason="Lisans incelemesi bekleniyor")
        crm = PublisherCRM(admin.user, org.pk)
        publisher, _ = Party.objects.get_or_create(pk=demo_id("2e/publisher"), organization=org,
                                                  defaults={"name":"Sentetik Yayıncı","kind":"publisher"})
        today = date(2026,12,7)
        for i, project in enumerate((first,second)):
            opp = crm.create(f"demo.publisher.{i}",party_id=publisher.pk,project_id=project.pk,
                type="publisher_deal",title=project.name,estimated_value_original=1000,currency=("TRY","USD")[i])
            crm.activity(opp,f"demo.call.{i}",channel="call",summary="Sunum değerlendirildi",
                         next_action="Takip",followup_on=today-timedelta(days=i))
            if not i:
                build, _ = Build.objects.get_or_create(pk=demo_id("2e/build"),organization=org,defaults={
                    "project":project,"platform":"web","version_label":"1","build_number":202,"file":f})
                deck, _ = File.objects.get_or_create(pk=demo_id("2e/deck"),organization=org,defaults={
                    "name":"Sunum","kind":"document","project":project,"visibility":"internal",
                    "external_url":"https://studio.example.invalid/deck/v1","version_ref":"rev-1","owner_member":admin})
                crm.material(opp,"demo.send",file_id=deck.pk,build_id=build.pk,note="Sentetik sunum")
        target = crm.create("demo.sale",party_id=client.pk,contact_id=Contact.objects.get(pk=demo_id("contact")).pk,
                            type="codev_sale",title="Ortak geliştirme")
        if Opportunity.objects.filter(pk=target, stage="identified", owner_member=None).exists():
            crm.edit(target, "demo.sale.owner", owner_member_id=admin.pk)
        for stage in ("contacted","materials_sent","meeting","proposal","won"):
            crm.transition(target,stage,"demo."+stage)
        crm.convert(target,"demo.convert",project_id=first.pk)
        crm.convert(target,"demo.convert.again",project_id=first.pk)
        risks = license_risks(admin.user,org.pk)
        sales = pipeline(admin.user,org.pk,today=today)
        self.stdout.write(f"AQ-05 sürüm={len(risks)}, risk={sum(r['current_risk'] for r in risks)}")
        self.stdout.write(f"AQ-06 bugün={sum(r['today'] for r in sales)}, gecikmiş={sum(r['overdue'] for r in sales)}, dönüşüm={sum(r['converted'] for r in sales)}")
