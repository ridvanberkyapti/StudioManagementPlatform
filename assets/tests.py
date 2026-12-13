from io import StringIO
from uuid import uuid4

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.urls import reverse

from assets.models import Asset, AssetTag, AssetVersion, Tag
from assets.reports import license_risks
from assets.services import AssetLibrary
from common.models import AuditEvent, File, IdempotencyRecord
from common.services import PayloadConflict
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project


class AssetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.org = Organization.objects.get(pk=demo_id("org"))
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.file = File.objects.get(pk=demo_id("file"))
        cls.file.version_ref = "immutable-r1"
        cls.file.project = cls.project
        cls.file.save()
        cls.admin = Membership.objects.get(organization=cls.org, role="admin")
        cls.lib = AssetLibrary(cls.admin.user,cls.org.pk)
        cls.asset = cls.lib.create_asset("create", name="Karakter", category="model")
        cls.v = cls.lib.add_version(cls.asset,"v",version_label="1",file_id=cls.file.pk,engine="Unity")

    def rejected(self, sql, params, state):
        with self.assertRaises(IntegrityError) as caught, transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(sql,params)
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        self.assertEqual(caught.exception.__cause__.sqlstate,state)

    def test_version_license_cardinality_and_immutable_snapshot(self):
        self.rejected("DELETE FROM asset_licenses WHERE asset_version_id=%s",[self.v],"23514")
        self.rejected("UPDATE asset_versions SET version_label='2' WHERE id=%s",[self.v],"23514")
        self.rejected("""INSERT INTO asset_versions SELECT (jsonb_populate_record(NULL::asset_versions,
            to_jsonb(v)||jsonb_build_object('id',gen_random_uuid(),'version_label','orphan'))).* FROM asset_versions v WHERE id=%s""",[self.v],"23514")
        self.rejected("""INSERT INTO asset_licenses SELECT (jsonb_populate_record(NULL::asset_licenses,
            to_jsonb(l)||jsonb_build_object('id',gen_random_uuid()))).* FROM asset_licenses l WHERE asset_version_id=%s""",[self.v],"23505")
        self.rejected("""INSERT INTO asset_versions SELECT (jsonb_populate_record(NULL::asset_versions,
            to_jsonb(v)||jsonb_build_object('id',gen_random_uuid()))).* FROM asset_versions v WHERE id=%s""",[self.v],"23505")
        File.objects.filter(pk=self.file.pk).update(version_ref="r2")
        self.assertEqual(AssetVersion.objects.get(pk=self.v).file_snapshot["version_ref"],"immutable-r1")
        self.assertEqual(self.lib.version_detail(self.v)["file"]["version_ref"],"immutable-r1")

    def test_permission_audit_and_idempotency(self):
        owner = self.project.client_party_id
        sql = "UPDATE asset_licenses SET owner_party_id=%s,reuse_status='allowed',client_permission_note=%s WHERE asset_version_id=%s"
        self.rejected(sql,[owner," \t ",self.v],"23514")
        args = dict(owner_party_id=owner, reuse_status="allowed", client_permission_note="Onay belgesi")
        self.lib.review_license(self.v,"decision",**args)
        self.lib.review_license(self.v,"decision",**args)
        with self.assertRaises(PayloadConflict):
            self.lib.review_license(self.v,"decision",reuse_status="restricted")
        audit = AuditEvent.objects.get(action="asset.license", request_id="decision")
        self.assertEqual(audit.before_json["reuse_status"],"unknown")
        self.assertEqual(audit.after_json["reuse_status"],"allowed")

    def test_license_audit_omits_addresses_and_private_notes(self):
        private = {"source_url": "https://example.invalid/private", "restrictions_text": "Sentetik özel koşul",
                   "client_permission_note": "Sentetik iletişim notu"}
        self.lib.review_license(self.v, "first-review", **private)
        self.lib.review_license(self.v, "revised", **dict.fromkeys(private, ""))
        for event in AuditEvent.objects.filter(action="asset.license"):
            self.assertEqual(event.after_json["fields"], sorted(private))
            for value in private.values():
                self.assertNotIn(value, str([event.before_json, event.after_json]))

    def test_history_screen_filters_and_pages_versions(self):
        second = self.lib.add_version(self.asset,"second",version_label="İkinci",file_id=self.file.pk)
        self.client.force_login(self.admin.user)
        url = reverse("asset",args=[self.asset])
        page = self.client.get(url,{"sort":"-created_at","page_size":1})
        self.assertContains(page,reverse("asset_version",args=[second]))
        self.assertNotContains(page,reverse("asset_version",args=[self.v]))
        self.assertContains(self.client.get(url,{"sort":"-created_at","page_size":1,"page":2}),
                            reverse("asset_version",args=[self.v]))
        self.assertContains(self.client.get(url,{"q":"Eşleşmeyen sürüm"}),"Bu seçimle eşleşen kayıt yok.")

    def test_scoped_catalog_archive_and_history(self):
        tag = self.lib.create_tag("UnitY","tag")
        self.lib.tag(self.asset,tag,"attach")
        other = Organization.objects.create(name="Başka",base_currency="TRY",timezone="UTC")
        foreign_tag = Tag.objects.create(organization=other,name="Başka")
        self.rejected("UPDATE asset_tags SET tag_id=%s WHERE asset_id=%s",[foreign_tag.pk,self.asset],"23503")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.lib.link(self.project.pk,self.v,"bad",purpose="Oyun",exception_reason=" \t ")
        self.assertFalse(IdempotencyRecord.objects.filter(request_id="bad").exists())
        self.lib.link(self.project.pk,self.v,"link",purpose="Oyun",exception_reason="Prototip")
        self.rejected("""INSERT INTO project_assets SELECT (jsonb_populate_record(NULL::project_assets,
            to_jsonb(u)||jsonb_build_object('id',gen_random_uuid()))).* FROM project_assets u WHERE asset_version_id=%s""",[self.v],"23505")
        self.lib.review_license(self.v,"review",owner_party_id=self.project.client_party_id,reuse_status="restricted")
        self.rejected("""INSERT INTO project_assets SELECT (jsonb_populate_record(NULL::project_assets,
            to_jsonb(u)||jsonb_build_object('id',gen_random_uuid(),'exception_reason','   '))).*
            FROM project_assets u WHERE asset_version_id=%s""",[self.v],"23514")
        self.lib.add_version(self.asset,"v2",version_label="2",file_id=self.file.pk,engine="Other")
        filters = dict(search="Kar",category="model",tag=tag,engine="Unity",version="1",
                       owner=self.project.client_party_id,status="restricted",project=self.project.pk,
                       updated_since=Asset.objects.get(pk=self.asset).created_at)
        self.assertEqual(len(self.lib.catalog(**filters)),1)
        self.assertEqual(self.lib.catalog(**dict(filters, version="2")),[])
        self.assertEqual(self.lib.catalog(page=2,page_size=1),[])
        self.assertEqual(len(self.lib.history(self.asset)),2)
        self.assertEqual(str(self.lib.projects_using(self.asset)[0]["asset_version_id"]),self.v)
        risks = license_risks(self.admin.user,self.org.pk)
        used = next(r for r in risks if r["project_count"])
        self.assertTrue(used["current_risk"])
        self.assertEqual(used["projects"][0]["status_at_check"],"unknown")
        self.lib.tag(self.asset,tag,"remove",attach=False)
        self.assertFalse(AssetTag.objects.filter(asset_id=self.asset).exists())
        self.lib.archive(self.asset,"archive")
        self.assertEqual(self.lib.catalog(),[])
        self.assertEqual(len(self.lib.history(self.asset)),2)

    def test_access_scopes(self):
        for role in ("client","tester","sales","finance"):
            member = Membership.objects.get(organization=self.org,role=role)
            lib = AssetLibrary(member.user,self.org.pk)
            for read in (lib.catalog, lambda:lib.history(self.asset),lambda:license_risks(member.user,self.org.pk)):
                with self.assertRaises(PermissionDenied):
                    read()
        member = Membership.objects.get(organization=self.org,role="member")
        added = AssetLibrary(member.user,self.org.pk).add_version(self.asset,"member-version",version_label="2",
            file_id=self.file.pk)
        self.assertEqual(AssetVersion.objects.get(pk=added).author_member_id,member.pk)
        with self.assertRaises(PermissionDenied):
            AssetLibrary(member.user,self.org.pk).link(self.project.pk,self.v,"bad",purpose="x",exception_reason="x")
        pm = self.project.manager_member
        AssetLibrary(pm.user,self.org.pk).link(self.project.pk,self.v,"pm",purpose="Test",exception_reason="İnceleme")
        foreign = Project.objects.create(organization=self.org,manager_member=self.admin,code="X",name="X",kind="owned_steam",state="active")
        with self.assertRaises(Project.DoesNotExist):
            AssetLibrary(pm.user,self.org.pk).link(foreign.pk,self.v,"foreign",purpose="X",exception_reason="X")

    def test_unicode_and_normalized_unique_in_sql(self):
        for first,second in [(" Unity ","UNITY"),("ÖRGÜ","O\u0308rgu\u0308"),("İ","i\u0307"),("I","i")]:
            key = self.lib.create_tag(first,str(uuid4()))
            self.assertEqual(key,self.lib.create_tag(second,str(uuid4())))
            self.rejected("""INSERT INTO tags SELECT (jsonb_populate_record(NULL::tags,
                to_jsonb(t)||jsonb_build_object('id',gen_random_uuid(),'name',%s::text,'normalized_name','override'))).*
                FROM tags t WHERE id=%s""",[second,key],"23505")
        self.assertNotEqual(self.lib.create_tag("ı","dotless"), self.lib.create_tag("i","latin"))
