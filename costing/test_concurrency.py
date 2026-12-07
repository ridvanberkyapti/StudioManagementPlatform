from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from uuid import uuid4

from django.db import IntegrityError, connections, transaction
from django.test import SimpleTestCase

from core.models import Membership, Organization, Project, User
from costing.models import Allocation, CapacityWeek, CostRate, TimeEntry


class CostingRaceTests(SimpleTestCase):
    """Committed, isolated synthetic data for two independent PostgreSQL sessions."""

    databases = {"default"}
    day = date(2026, 11, 2)

    def setUp(self):
        self.org = Organization.objects.create(name="Yarış testi", timezone="UTC", base_currency="TRY")
        self.addCleanup(self.org.delete)
        user = User.objects.create_user(f"{uuid4()}@example.invalid", "Test")
        self.addCleanup(user.delete)
        self.member = Membership.objects.create(organization=self.org, user=user, role="admin")
        self.addCleanup(self.member.delete)
        self.projects = []
        for code in ("X", "Y"):
            p = Project.objects.create(organization=self.org, code=code, name=code, kind="owned_steam",
                                       manager_member=self.member, state="active")
            self.addCleanup(p.delete)
            self.projects.append(p)
        for model in (CostRate, TimeEntry, Allocation, CapacityWeek):
            self.addCleanup(model.objects.filter(organization=self.org).delete)
        # Finish the one-off currency latch before racing, so it cannot serialize the test.
        CostRate.objects.create(organization=self.org,member=self.member,hourly_base=1,
                                valid_from=date(2020,1,1),valid_to=date(2021,1,1))

    def race(self, left, right, expected_state):
        start = Barrier(2, timeout=10)

        def run(operation):
            try:
                with transaction.atomic(), connections["default"].cursor() as cursor:
                    cursor.execute("SET LOCAL lock_timeout = '8s'")
                    cursor.execute("SELECT pg_backend_pid()")
                    pid = cursor.fetchone()[0]
                    start.wait()
                    operation()
                return pid, "ok"
            except IntegrityError as exc:
                return pid, exc.__cause__.sqlstate
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run, op) for op in (left, right)]
            results = [future.result(timeout=18) for future in futures]
        self.assertNotEqual(results[0][0], results[1][0])
        self.assertCountEqual([r[1] for r in results], ["ok",expected_state])

    def add_time(self, minutes):
        return TimeEntry.objects.create(organization=self.org,member=self.member,project=self.projects[0],
                                        work_date=self.day,minutes=minutes)

    def test_simultaneous_open_ended_rates(self):
        def rate():
            CostRate.objects.create(organization=self.org,member=self.member,
                                    valid_from=self.day,hourly_base=10)
        self.race(rate,rate,"23P01")

    def test_daily_two_inserts(self):
        self.race(lambda: self.add_time(900),lambda: self.add_time(900),"23514")
        self.assertEqual(TimeEntry.objects.filter(member=self.member).count(), 1)

    def test_daily_two_updates(self):
        a,b = self.add_time(400),self.add_time(400)
        def change(pk):
            return TimeEntry.objects.filter(pk=pk).update(minutes=900)
        self.race(lambda: change(a.pk), lambda: change(b.pk),"23514")
        self.assertEqual(sum(TimeEntry.objects.filter(member=self.member).values_list("minutes",flat=True)), 1300)

    def test_daily_insert_and_update(self):
        entry = self.add_time(400)
        self.race(lambda: self.add_time(600),lambda: TimeEntry.objects.filter(pk=entry.pk).update(minutes=1000),"23514")

    def test_parallel_allocations_across_projects(self):
        CapacityWeek.objects.create(organization=self.org,member=self.member,week_start=self.day,available_hours=10)
        def allocate(project):
            Allocation.objects.create(organization=self.org,member=self.member,project=project,
                                      planned_hours=6,week_start=self.day)
        self.race(lambda: allocate(self.projects[0]),lambda: allocate(self.projects[1]),"23514")
        self.assertEqual(Allocation.objects.filter(member=self.member).count(), 1)
