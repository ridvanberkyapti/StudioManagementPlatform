from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.db import DatabaseError, connection, connections, transaction
from django.test import SimpleTestCase

from common.models import File
from core.models import Membership, Organization, Project, ProjectPlatform, User
from qa.models import Bug
from releases.models import Build, Release


class ReadinessRaces(SimpleTestCase):
    databases = {"default"}

    def setUp(self):
        self.assertEqual(connection.settings_dict["NAME"],"test_studio_management")
        self.org = Organization.objects.create(name="Sentetik QA yarış",timezone="UTC",base_currency="TRY")
        self.user = User.objects.create_user(f"{uuid4()}@example.invalid","Yarış")
        self.addCleanup(self.clean)
        member = Membership.objects.create(organization=self.org,user=self.user,role="admin")
        self.project = Project.objects.create(organization=self.org,manager_member=member,code="QA",name="QA",kind="owned_steam",state="active")
        ProjectPlatform.objects.create(organization=self.org,project=self.project,platform="steam")
        file = File.objects.create(organization=self.org,project=self.project,owner_member=member,name="Oyun",
                                   kind="build",visibility="internal",external_url="https://example.invalid/build")
        self.build = Build.objects.create(organization=self.org,project=self.project,platform="steam",file=file,
                                          version_label="1",build_number=1)

    def clean(self):
        with transaction.atomic(), connection.cursor() as c:
            c.execute("SELECT current_database()")
            self.assertEqual(c.fetchone()[0],"test_studio_management")
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")
            for table,guard in (("audit_events","audit_events_append_only"),("bugs","rd_a_scope"),
                                ("releases","rd_a_scope"),("builds","rd_a_scope")):
                c.execute(f"ALTER TABLE {table} DISABLE TRIGGER {guard}")
                c.execute(f"DELETE FROM {table} WHERE organization_id=%s",[self.org.pk])
                c.execute(f"ALTER TABLE {table} ENABLE TRIGGER {guard}")
            File.objects.filter(organization=self.org).delete()
            ProjectPlatform.objects.filter(organization=self.org).delete()
            Project.objects.filter(organization=self.org).delete()
            Membership.objects.filter(organization=self.org).delete()
            self.user.delete()
            self.org.delete()

    def race(self,left,right):
        barrier = Barrier(2,timeout=10)
        def run(operation):
            try:
                with connections["default"].cursor() as c:
                    c.execute("SELECT pg_backend_pid()")
                    pid = c.fetchone()[0]
                barrier.wait()
                # Direct row updates can already hold a tuple before the tenant trigger runs.
                # Retry the complete transaction on PostgreSQL's concurrency errors only.
                for attempt in range(3):
                    try:
                        with transaction.atomic():
                            operation()
                        return pid,"ok"
                    except DatabaseError as exc:
                        code = exc.__cause__.sqlstate
                        if code not in ("40P01","40001") or attempt==2:
                            return pid,code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run,op) for op in (left,right)]
            result = [f.result(timeout=20) for f in futures]
        self.assertNotEqual(result[0][0],result[1][0])
        return [state for _,state in result]

    def bug(self,severity):
        return Bug.objects.create(organization=self.org,project=self.project,build=self.build,title="Hata",
                                  description="D",steps="S",expected="E",actual="A",severity=severity)

    def test_ready_races_critical_insert(self):
        release = Release.objects.create(organization=self.org,project=self.project,platform="steam",name="Yayın",candidate_build=self.build)
        result = self.race(lambda: Release.objects.filter(pk=release.pk).update(state="ready"),lambda:self.bug("critical"))
        self.assertIn(result[0],("ok","23514"))
        self.assertEqual(result[1],"ok")
        release.refresh_from_db()
        self.assertEqual(release.state,"preparing")
        self.assertEqual(Bug.objects.filter(build=self.build,severity="critical").count(),1)

    def test_concurrent_duplicate_cycle(self):
        a,b = self.bug("major"),self.bug("minor")
        Bug.objects.filter(build=self.build).update(status="triaged")
        result = self.race(lambda:Bug.objects.filter(pk=a.pk).update(status="duplicate",duplicate_of=b),
                           lambda:Bug.objects.filter(pk=b.pk).update(status="duplicate",duplicate_of=a))
        self.assertCountEqual(result,["ok","23514"])
        self.assertEqual(Bug.objects.filter(build=self.build,status="duplicate").count(),1)
