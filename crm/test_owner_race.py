from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

from django.db import connection, connections, IntegrityError, transaction
from django.test import SimpleTestCase

from core.models import Membership, Organization, Party, User
from crm.models import Opportunity


class OwnerRace(SimpleTestCase):
    databases = {"default"}

    def test_first_contact_serializes_with_member_deactivation(self):
        self.assertEqual(connection.settings_dict["NAME"], "test_studio_management")
        org = Organization.objects.create(name="Örnek yarış", base_currency="TRY", timezone="UTC")
        self.addCleanup(org.delete)
        user = User.objects.create_user(f"{uuid4()}@example.invalid", "Sentetik")
        self.addCleanup(user.delete)
        member = Membership.objects.create(organization=org,user=user,role="sales")
        self.addCleanup(member.delete)
        party = Party.objects.create(organization=org, name="Firma", kind="client")
        self.addCleanup(party.delete)
        opp = Opportunity.objects.create(organization=org,party=party,type="codev_sale",title="Örnek",owner_member=member)
        self.addCleanup(opp.delete)
        started = Event()

        def disable():
            try:
                with transaction.atomic(), connection.cursor() as cursor:
                    cursor.execute("SET LOCAL lock_timeout = '5s'")
                    started.set()
                    Membership.objects.filter(pk=member.pk).update(active=False)
            except IntegrityError as error:
                return error.__cause__.sqlstate
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                Opportunity.objects.filter(pk=opp.pk).update(stage="contacted")
                result = pool.submit(disable)
                self.assertTrue(started.wait(5))
            self.assertEqual(result.result(timeout=8), "23514")
        self.assertTrue(Membership.objects.get(pk=member.pk).active)
