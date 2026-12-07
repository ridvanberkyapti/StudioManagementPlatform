"""Committed fixtures are scoped to one generated tenant in the dedicated test DB."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.db import IntegrityError, connection, connections, transaction
from django.test import SimpleTestCase

from core.models import Membership, Organization, Party, Project, ProjectMember, User
from contracts.models import ChangeQuote, ContractVersion, PaymentAllocation
from contracts.services import CommercialError, CommercialProject


class CommercialRaceTests(SimpleTestCase):
    databases = {"default"}

    def setUp(self):
        self.assertEqual(connection.settings_dict["NAME"], "test_studio_management")
        self.org = Organization.objects.create(name="Sentetik yarış", base_currency="TRY", timezone="UTC")
        self.users = []
        self.addCleanup(self.remove_fixture)
        party = Party.objects.create(organization=self.org, kind="client", name="Sentetik firma")

        def member(role):
            user = User.objects.create_user(f"{uuid4()}@example.invalid", role)
            self.users.append(user.pk)
            return Membership.objects.create(organization=self.org, role=role, user=user,
                                             client_party=party if role=="client" else None)

        admin, client = member("admin"), member("client")
        self.project = Project.objects.create(organization=self.org, kind="client_codev", code="R", name="R",
                                              state="active", manager_member=admin, client_party=party)
        ProjectMember.objects.create(organization=self.org, project=self.project, member=client, project_role="client_approver")
        self.admin = admin.user
        self.office = CommercialProject(self.admin, self.org.pk, self.project.pk)
        self.client_api = CommercialProject(client.user, self.org.pk, self.project.pk)
        self.c = self.office.create_contract("contract", "Sentetik")["id"]
        self.fx = dict(currency="TRY", fx_rate=1, fx_date="2026-11-02", fx_source="Sentetik")

    def remove_fixture(self):
        # ACCESS EXCLUSIVE is held until commit. Only test-owned rows are removed.
        # Historical append-only rows cannot be deleted through application commands.
        tables = ("notifications", "audit_events", "idempotency_records", "payment_allocations", "payments",
                  "billing_items", "decisions", "quote_items", "change_quotes", "change_requests",
                  "deliverable_submissions", "deliverables", "contract_versions", "contracts", "files",
                  "project_members", "projects", "memberships", "parties")
        with transaction.atomic(), connection.cursor() as cur:
            cur.execute("SELECT current_database()")
            self.assertEqual(cur.fetchone()[0], "test_studio_management")
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            # Suspend only our history guards that fire on these cleanup operations.
            guards = {t: ["cc_a_scope"] for t in ("payments","billing_items","contract_versions","contracts",
                       "change_quotes","decisions","deliverables","deliverable_submissions","payment_allocations")}
            guards["change_requests"] = ["cc_a_scope","cc_b_transition","cc_business","cc_parent_open","cc_check_project"]
            guards["quote_items"] = ["cc_totals","cc_business","cc_parent_open","cc_check_project"]
            guards["audit_events"] = ["audit_events_append_only"]
            for table, names in guards.items():
                for name in names:
                    cur.execute(f"ALTER TABLE {table} DISABLE TRIGGER {name}")
            cur.execute("UPDATE change_requests SET current_quote_id=NULL WHERE organization_id=%s", [self.org.pk])
            for table in tables:
                cur.execute(f"DELETE FROM {table} WHERE organization_id=%s", [self.org.pk])
            for table, names in guards.items():
                for name in names:
                    cur.execute(f"ALTER TABLE {table} ENABLE TRIGGER {name}")
            self.org.delete()
            User.objects.filter(pk__in=self.users).delete()

    def race(self, operation):
        barrier = Barrier(2, timeout=10)
        def run(index):
            try:
                with transaction.atomic(), connections["default"].cursor() as cursor:
                    cursor.execute("SET LOCAL lock_timeout='10s'")
                    cursor.execute("SELECT pg_backend_pid()")
                    pid = cursor.fetchone()[0]
                    api = CommercialProject(self.admin, self.org.pk, self.project.pk)
                    barrier.wait()
                    operation(api, index)
                return pid, "ok"
            except CommercialError as exc:
                return pid, exc.sqlstate
            except IntegrityError as exc:
                return pid, exc.__cause__.sqlstate
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(run, (1, 2)))
        self.assertNotEqual(outcomes[0][0], outcomes[1][0])
        return [state for _, state in outcomes]

    def test_parallel_version_numbers_and_send(self):
        def create(api, i):
            api.new_version(str(i), self.c, "Kapsam", 100, 0, **self.fx)
        self.assertEqual(self.race(create), ["ok", "ok"])
        versions = ContractVersion.objects.filter(contract_id=self.c).order_by("version_no")
        self.assertEqual(list(versions.values_list("version_no", flat=True)), [1, 2])
        last = versions.last().pk
        self.assertCountEqual(self.race(lambda api,i: api.send_version(str(i), last)), ["ok","23514"])
        self.assertEqual(versions.filter(status="sent").count(), 1)

    def test_parallel_quote_creation_and_send(self):
        req = self.office.new_request("req", self.c, "Ek", "Ek iş", "extra")["id"]
        self.office.request_status("review", req, "reviewing")
        self.assertEqual(self.race(lambda api,i: api.new_quote(str(i), req, **self.fx)), ["ok","ok"])
        quotes = ChangeQuote.objects.filter(change_request_id=req).order_by("version_no")
        self.assertEqual(list(quotes.values_list("version_no", flat=True)), [1,2])
        last = quotes.last().pk
        self.office.quote_item("item", last, "Kalem", 1, 10, 30)
        self.assertCountEqual(self.race(lambda api,i: api.send_quote(str(i), last)), ["ok","23514"])

    def test_parallel_payment_distribution(self):
        from common.models import File
        v = self.office.new_version("version", self.c, "Kapsam", 100, 0, **self.fx)["id"]
        self.office.send_version("sent", v)
        self.client_api.decide("accept", "contract_version", v, "accept")
        d = self.office.new_delivery("delivery", self.c, "Paket", "Kriter", client_visible=True)["id"]
        self.office.delivery_status("start", d, "in_progress")
        file = File.objects.create(organization=self.org, owner_member=self.project.manager_member, visibility="client",
                                   name="Kanıt", kind="file", external_url="https://example.invalid/demo")
        self.office.submit("submit", d, file.pk)
        self.client_api.decide("accept-d", "deliverable", d, "accept", 1)
        b = self.office.new_bill("bill", d, "Alacak", 100, 0, **self.fx, contract_version_id=v)["id"]
        self.office.billing_status("ready", b, "ready")
        self.office.billing_status("recorded", b, "recorded")
        p = self.office.post_payment("payment", "2026-11-02", amount_original=100, **self.fx)["id"]
        self.assertCountEqual(self.race(lambda api,i: api.allocate(str(i), p, b, 70)), ["ok","23514"])
        self.assertEqual(list(PaymentAllocation.objects.filter(payment_id=p).values_list("allocated_original",flat=True)), [70])
        # Bypass the service serializer. Two different payments compete for the same remaining 30.
        payments = [self.office.post_payment(f"extra-{i}", "2026-11-02", amount_original=100, **self.fx)["id"]
                    for i in (1, 2)]
        def raw_allocate(api, i):
            PaymentAllocation.objects.create(organization=self.org, payment_id=payments[i-1],
                                             billing_item_id=b, allocated_original=25)
        self.assertCountEqual(self.race(raw_allocate), ["ok", "23514"])
        self.assertEqual(sum(PaymentAllocation.objects.filter(billing_item_id=b).values_list("allocated_original", flat=True)), 95)
