"""Committed fixtures, two PostgreSQL backends, cleanup scoped to this test tenant."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.db import IntegrityError, connection, connections, transaction
from django.test import SimpleTestCase

from assets.models import AssetLicense, ProjectAsset, Tag
from assets.services import AssetLibrary
from common.models import File
from core.models import Membership, Organization, Party, Project, User
from crm.services import PublisherCRM


class Phase2ERaces(SimpleTestCase):
    databases = {"default"}

    def setUp(self):
        with connection.cursor() as cur:
            cur.execute("SELECT current_database()")
            self.assertEqual(cur.fetchone()[0],"test_studio_management")
        self.org = Organization.objects.create(name="Sentetik yarış",timezone="UTC",base_currency="TRY")
        self.user = User.objects.create_user(f"{uuid4()}@example.invalid","Sentetik")
        self.addCleanup(self.cleanup_fixture)
        self.admin = Membership.objects.create(organization=self.org,user=self.user,role="admin")
        self.party = Party.objects.create(organization=self.org,kind="client",name="Sentetik firma")
        self.project = Project.objects.create(organization=self.org,manager_member=self.admin,code="DEV",name="Oyun",
                                              state="planned",kind="client_codev",client_party=self.party)
        file = File.objects.create(organization=self.org,owner_member=self.admin,project=self.project,kind="model",
            name="Karakter",visibility="internal",version_ref="v1",external_url="https://example.invalid/v1")
        self.lib = AssetLibrary(self.user,self.org.pk)
        asset = self.lib.create_asset("asset",name="Karakter",category="model")
        self.version = self.lib.add_version(asset,"v1",version_label="1",file_id=file.pk)

    def cleanup_fixture(self):
        with transaction.atomic(), connection.cursor() as cur:
            cur.execute("SELECT current_database()")
            self.assertEqual(cur.fetchone()[0],"test_studio_management")
            for table,guard in (("project_assets","asset_history_guard"),("asset_versions","asset_history_guard"),
                                ("audit_events","audit_events_append_only")):
                cur.execute(f"ALTER TABLE {table} DISABLE TRIGGER {guard}")
            for table in ("audit_events","idempotency_records","project_assets","asset_licenses","asset_versions",
                          "assets","tags","opportunities","files","projects","memberships","parties"):
                cur.execute(f"DELETE FROM {table} WHERE organization_id=%s",[self.org.pk])
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            for table,guard in (("project_assets","asset_history_guard"),("asset_versions","asset_history_guard"),
                                ("audit_events","audit_events_append_only")):
                cur.execute(f"ALTER TABLE {table} ENABLE TRIGGER {guard}")
            self.org.delete()
            self.user.delete()

    def race(self, left, right):
        barrier = Barrier(2,timeout=10)
        def worker(operation):
            try:
                with transaction.atomic(), connections["default"].cursor() as cur:
                    cur.execute("SET LOCAL lock_timeout='10s'")
                    cur.execute("SELECT pg_backend_pid()")
                    pid, = cur.fetchone()
                    barrier.wait()
                    operation()
                return pid,"ok"
            except IntegrityError as exc:
                return pid,exc.__cause__.sqlstate
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker,(left,right)))
        self.assertNotEqual(results[0][0],results[1][0])
        return [outcome for pid,outcome in results]

    def test_normalized_tag(self):
        def add(name):
            Tag.objects.create(organization=self.org,name=name)
        self.assertCountEqual(self.race(lambda:add("Unity"),lambda:add("UNITY")),["ok","23505"])

    def test_unique_project_link(self):
        def link(key):
            self.lib.link(self.project.pk,self.version,key,purpose="Prototip",exception_reason="İnceleme")
        self.assertCountEqual(self.race(lambda:link("a"),lambda:link("b")),["ok","23505"])
        self.assertEqual(ProjectAsset.objects.filter(project=self.project).count(),1)

    def test_conversion(self):
        crm = PublisherCRM(self.user,self.org.pk)
        opp = crm.create("opp",party_id=self.party.pk,type="codev_sale",title="Sentetik",owner_member_id=self.admin.pk)
        for stage in ("contacted","materials_sent","meeting","proposal","won"):
            crm.transition(opp,stage,stage)
        def convert(key):
            crm.convert(opp,key,code="NEW",name="Yeni",manager_id=self.admin.pk)
        self.assertEqual(self.race(lambda:convert("1"),lambda:convert("2")),["ok","ok"])
        self.assertEqual(Project.objects.filter(organization=self.org,code="NEW").count(),1)

    def test_permission_withdrawn_during_link(self):
        self.lib.review_license(self.version,"allow",owner_party_id=self.party.pk,reuse_status="allowed",
                                client_permission_note="Yazılı izin")
        result = self.race(
            lambda:self.lib.review_license(self.version,"withdraw",reuse_status="restricted",client_permission_note=""),
            lambda:self.lib.link(self.project.pk,self.version,"link",purpose="Prototip"))
        self.assertEqual(result[0],"ok")
        self.assertIn(result[1],["ok","23514"])
        links = ProjectAsset.objects.filter(project=self.project)
        self.assertEqual(list(links.values_list("status_at_check",flat=True)),["allowed"] if result[1]=="ok" else [])
        self.assertEqual(AssetLicense.objects.get(asset_version_id=self.version).reuse_status,"restricted")
