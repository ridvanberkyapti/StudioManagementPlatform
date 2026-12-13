from io import StringIO
from uuid import uuid4

from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from assets.models import AssetVersion, ProjectAsset, Tag
from common.models import File
from contracts.models import Contract, BillingItem, Payment
from core.management.commands.seed_demo import demo_id
from core.models import Contact, Membership, Organization, Party, Project
from crm.models import Opportunity


class LibraryAndCRMScreens(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"] == "test_studio_management"
        call_command("demo_phase2e",stdout=StringIO())
        cls.org = demo_id("org")
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.file = File.objects.get(pk=demo_id("2e/file"))
        cls.other = Organization.objects.create(name="Diğer stüdyo",timezone="UTC",base_currency="TRY")
        cls.foreign = Party.objects.create(organization=cls.other,name="Dış firma",kind="client")

    def login(self,role):
        member = Membership.objects.get(organization_id=self.org,role=role)
        self.client.force_login(member.user)
        session = self.client.session
        session["studio_org"] = str(self.org)
        session.save()

    def get(self,route,*args,**params):
        return self.client.get(reverse(route,args=args),params)

    def post(self,route,*args,key=None,**data):
        return self.client.post(reverse(route,args=args),dict(workspace_id=self.org,request_id=key or uuid4(),**data))

    def saved(self,response):
        self.assertEqual(response.status_code,302,response.context["form"].errors if response.status_code==200 else response.status_code)
        return response.url.split("?")[0].rstrip("/").split("/")[-1]

    def test_asset_tags_filter_version_license_and_archive(self):
        self.login("admin")
        asset = self.saved(self.post("asset_new",name="Kıyı",category="audio",visibility="internal"))
        for tag in ("Dalga","DALGA"):
            self.saved(self.post("asset_tags",asset,name=tag,action="add"))
        self.assertEqual(Tag.objects.filter(normalized_name="dalga").count(),1)
        v = self.saved(self.post("asset_version_new",asset,file_id=self.file.pk,version_label="1.0",engine="Godot"))
        owner = self.project.client_party_id
        self.assertContains(self.post("asset_review",v,owner_party_id=owner,reuse_status="allowed"),"kaydedilemedi")
        self.assertContains(self.post("asset_link",v,project=self.project.pk,purpose="Ses"),"kaydedilemedi")
        self.saved(self.post("asset_link",v,project=self.project.pk,purpose="Ses",exception_reason="İç prototip"))
        self.assertContains(self.post("asset_link",v,project=self.project.pk,purpose="Ses",exception_reason="Tekrar"),"kaydedilemedi")
        self.saved(self.post("asset_review",v,owner_party_id=owner,reuse_status="allowed",client_permission_note="Yazılı izin"))
        new_source = dict(url="https://studio.example.invalid/ses",file_project=self.project.pk,version_ref="rev-2")
        self.assertContains(self.post("asset_version_new",asset,version_label="1.0",**new_source),"kaydedilemedi")
        self.assertFalse(File.objects.filter(external_url=new_source["url"]).exists())
        self.saved(self.post("asset_version_new",asset,version_label="2.0",**new_source))
        self.assertTrue(ProjectAsset.objects.filter(asset_version_id=v,status_at_check="unknown").exists())
        self.assertContains(self.get("asset_version",v),"Yazılı izin")
        filters = dict(category="audio",tag=Tag.objects.get(normalized_name="dalga").pk,engine="Godot",version="1.0",
                       owner=owner,status="allowed",project=self.project.pk,updated_since=timezone.now().date().isoformat())
        self.assertContains(self.get("asset_catalog",**filters),"Kıyı")
        self.assertNotContains(self.get("asset_catalog",**dict(filters,engine="Unity")),"Kıyı")
        self.assertContains(self.get("asset_risks"),"Kıyı")
        self.saved(self.post("asset_archive",asset))
        self.assertNotContains(self.get("asset_catalog",search="Kıyı"),"Kıyı</a>")
        self.assertContains(self.get("asset_catalog",archive="archived"),"Kıyı")
        self.assertTrue(AssetVersion.objects.filter(pk=v).exists())

    def test_directory_history_and_optional_email(self):
        self.login("sales")
        party = self.saved(self.post("party_new",name="Kum",kind="supplier"))
        contact = self.saved(self.post("contact_new",party,name="Demo kişi"))
        self.saved(self.post("contact_new",party,name="Demo kişi"))
        self.assertEqual(Contact.objects.filter(party_id=party,email=None).count(),2)
        self.saved(self.post("contact_edit",contact,name="Kayıt güncellendi"))
        self.saved(self.post("party_edit",party,name="Kum",kind="supplier",active="on",tax_ref="SENTETIK"))
        self.assertContains(self.get("party",party),"Firma düzenlendi")
        self.assertContains(self.get("contact",contact),"Kişi düzenlendi")
        self.assertEqual(self.get("party",self.foreign.pk).status_code,404)
        self.assertEqual(self.post("contact_new",self.foreign.pk,name="Test").status_code,404)

    def test_stage_queue_material_and_single_conversion(self):
        self.login("admin")
        p = self.project.client_party_id
        bad = self.post("opp_new",p,title="Test",type="codev_sale",contact_id=uuid4())
        self.assertContains(bad,"kaydedilemedi")
        opp = self.saved(self.post("opp_new",p,title="Yeni ortaklık",type="codev_sale",project_id=self.project.pk,
                                   estimated_value_original="150",currency="EUR"))
        self.saved(self.post("opp_activity",opp,channel="call",summary="Teklif istendi",followup_on=timezone.now().date()))
        self.assertContains(self.get("crm_followups",queue="no_action"),"Yeni ortaklık")
        deck = File.objects.get(pk=demo_id("2e/deck"))
        self.saved(self.post("opp_material",opp,file_id=deck.pk,note="İlk paket"))
        File.objects.filter(pk=deck.pk).update(version_ref="rev-3")
        self.assertContains(self.get("opp",opp,section="materials"),"rev-1")
        self.saved(self.post("opp_stage",opp,stage="paused"))
        self.assertNotContains(self.get("crm_followups",queue="unassigned"),"Yeni ortaklık")
        self.saved(self.post("opp_stage",opp,stage="resume"))
        self.assertContains(self.post("opp_stage",opp,stage="lost"),"Kaybedilen fırsatın gerekçesini girin.")
        self.saved(self.post("opp_edit",opp,title="Yeni ortaklık",type="codev_sale",owner_member_id=demo_id("member/sales"),
                             estimated_value_original="150",currency="EUR"))
        for stage in ("contacted","materials_sent","meeting","proposal","won"):
            self.saved(self.post("opp_stage",opp,stage=stage))
        before = [m.objects.count() for m in (Party,Contract,BillingItem,Payment)]
        data = dict(code="KUM-YENI",name="Yeni oyun",manager_id=self.project.manager_member_id)
        key = uuid4()
        result = self.saved(self.post("opp_convert",opp,key=key,**data))
        for repeat in (key,uuid4()):
            self.assertEqual(self.saved(self.post("opp_convert",opp,key=repeat,**data)),result)
        self.assertNotEqual(result,str(self.project.pk))
        self.assertEqual(Project.objects.filter(code=data["code"]).count(),1)
        self.assertEqual([m.objects.count() for m in (Party,Contract,BillingItem,Payment)],before)
        self.assertContains(self.get("opp",opp),"Yeni oyun")
        self.assertEqual(self.post("opp_stage",opp,stage="lost",reason="Olmaz").status_code,403)
        self.assertContains(self.get("crm_pipeline"),"EUR")

    def test_publisher_conversion_and_lost_history(self):
        self.login("sales")
        publisher = self.saved(self.post("party_new",name="Kuzey yayıncısı",kind="publisher"))
        project = Project.objects.get(code="DEMO-2E")
        common = dict(type="publisher_deal",project_id=project.pk)
        lost = self.saved(self.post("opp_new",publisher,title="İlk teklif",**common))
        self.saved(self.post("opp_stage",lost,stage="lost",reason="Takvim uymadı"))
        self.assertContains(self.get("opp",lost),"Takvim uymadı")
        self.assertNotContains(self.get("crm_followups",queue="unassigned"),"İlk teklif")
        won = self.saved(self.post("opp_new",publisher,title="İkinci teklif",owner_member_id=demo_id("member/sales"),**common))
        for stage in ("contacted","materials_sent","meeting","proposal","won"):
            self.saved(self.post("opp_stage",won,stage=stage))
        self.assertNotContains(self.get("opp_convert",won),'name="manager_id"')
        self.assertContains(self.post("opp_convert",won,project_id=self.project.pk),"kaydedilemedi")
        self.assertEqual(self.saved(self.post("opp_convert",won,project_id=project.pk)),str(project.pk))
        self.assertTrue(Party.objects.filter(pk=publisher,kind="publisher").exists())
        self.assertEqual(Opportunity.objects.get(pk=lost).converted_project_id,None)

    def test_internal_scopes_and_sales_file_choices(self):
        version = AssetVersion.objects.get(asset__name="Sentetik karakter",version_label="1")
        opp = Opportunity.objects.get(title=self.project.name)
        for role in ("client","tester"):
            self.login(role)
            for route,args in (("asset_catalog",()),("asset_version",(version.pk,)),("asset_review",(version.pk,)),
                               ("asset_risks",()),("opp",(opp.pk,)),("crm_pipeline",()),("parties",())):
                self.assertEqual(self.get(route,*args).status_code,403)
        self.login("sales")
        self.assertNotContains(self.get("opp_material",opp.pk),str(self.file.pk))
        self.assertContains(self.post("opp_material",opp.pk,file_id=self.file.pk),"kaydedilemedi")
        self.login("finance")
        self.assertContains(self.get("opp",opp.pk),"Tahmini ticari değer")
        self.assertEqual(self.get("opp_edit",opp.pk).status_code,403)
        self.login("project_manager")
        self.assertNotContains(self.get("opp",opp.pk),"Tahmini ticari değer")
        self.assertEqual(self.get("opp",Opportunity.objects.get(title="İkinci oyun").pk).status_code,404)
        self.login("member")
        self.assertEqual(self.get("asset_review",version.pk).status_code,403)
        self.assertEqual(self.get("opportunities").status_code,403)
