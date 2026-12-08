from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

from django.db import IntegrityError, connection, connections, transaction
from django.test import SimpleTestCase
from core.models import Membership, Organization, Project, Task, User


class ArchiveRace(SimpleTestCase):
    databases = {"default"}

    def test_archive_serializes_with_new_task(self):
        self.assertEqual(connection.settings_dict["NAME"],"test_studio_management")
        org=Organization.objects.create(name="Sentetik yarış",base_currency="TRY",timezone="UTC")
        user=User.objects.create_user(f"{uuid4()}@example.invalid","Test")
        member=Membership.objects.create(organization=org,user=user,role="admin")
        p=Project.objects.create(organization=org,manager_member=member,name="Oyun",code="X",kind="owned_steam",state="completed")
        archived,writing=Event(),Event()

        def archive():
            try:
                with transaction.atomic(), connection.cursor() as c:
                    c.execute("SELECT pg_backend_pid()")
                    pid=c.fetchone()[0]
                    Project.objects.filter(pk=p.pk).update(state="archived")
                    archived.set()
                    self.assertTrue(writing.wait(5))
                return pid
            finally:
                connections.close_all()

        def write():
            try:
                self.assertTrue(archived.wait(5))
                with connection.cursor() as c:
                    c.execute("SELECT pg_backend_pid()")
                    pid=c.fetchone()[0]
                writing.set()
                try:
                    Task.objects.create(organization=org,project=p,title="Görev",priority="normal",status="todo")
                except IntegrityError as error:
                    return pid,error.__cause__.sqlstate
                return pid,None
            finally:
                connections.close_all()
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                first, second=pool.submit(archive),pool.submit(write)
                pid, state=second.result(timeout=12)
                self.assertNotEqual(pid,first.result(timeout=12))
            self.assertEqual(state,"23514")
            self.assertFalse(Task.objects.filter(project=p).exists())
        finally:
            Task.objects.filter(project=p).delete()
            # The permanent archive rule also protects this committed synthetic fixture.
            with transaction.atomic(), connection.cursor() as cursor:
                self.assertEqual(connection.settings_dict["NAME"], "test_studio_management")
                cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
                cursor.execute("ALTER TABLE projects DISABLE TRIGGER core_keep_history")
                p.delete()
                cursor.execute("ALTER TABLE projects ENABLE TRIGGER core_keep_history")
            member.delete()
            user.delete()
            org.delete()
