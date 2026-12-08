from io import StringIO

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction
from django.test import TestCase

from common.models import AuditEvent, File, IdempotencyRecord, Notification
from common.services import PayloadConflict
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project, Task
from contracts.models import (
    BillingItem, ChangeQuote, ChangeRequest, Contract, ContractVersion, Decision,
    Deliverable, DeliverableSubmission, Payment, PaymentAllocation, QuoteItem,
)
from contracts.queries import commercial_summary
from contracts.services import CommercialError, CommercialProject, CustomerPayments


class CommercialTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"] == "test_studio_management"
        call_command("seed_demo", contracts=True, stdout=StringIO())
        cls.org = demo_id("org")
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.admin = Membership.objects.get(pk=demo_id("member/admin")).user
        cls.approver = Membership.objects.get(user__email="approver@studio.example.invalid").user
        cls.c = Contract.objects.get()
        cls.v = ContractVersion.objects.get(status="accepted")
        cls.d = Deliverable.objects.get()
        cls.q = ChangeQuote.objects.get()
        cls.b = BillingItem.objects.get()
        cls.p = Payment.objects.get()
        cls.a = PaymentAllocation.objects.get()

    def setUp(self):
        self.office = CommercialProject(self.admin, self.org, self.project.pk)
        self.portal = CommercialProject(self.approver, self.org, self.project.pk)
        self.fx = dict(currency="EUR", fx_rate="40.20", fx_source="Örnek", fx_date=self.p.fx_date)

    def rejected(self, operation):
        with self.assertRaises(DatabaseError), transaction.atomic():
            operation()

    def test_demo_replay_and_arithmetic(self):
        before = AuditEvent.objects.count()
        call_command("seed_demo", contracts=True, stdout=StringIO())
        self.assertEqual(before, AuditEvent.objects.count())
        self.assertEqual(Decision.objects.count(), 3)
        self.assertEqual((self.v.total_original, self.v.total_base), (1200, 48240))
        self.assertEqual((self.q.total_original, self.q.total_base, self.q.effort_minutes), (200, 8040, 180))
        self.assertEqual((self.b.gross_original, self.p.amount_base, self.a.allocated_original), (240, 4020, 100))
        self.assertEqual(ContractVersion.objects.filter(status="superseded").count(), 1)

    def test_frozen_history_and_rate(self):
        for model, fields in [(ContractVersion, {"net_original": 1}), (ChangeQuote, {"fx_rate": 2}),
                              (QuoteItem, {"unit_price": 1}), (DeliverableSubmission, {"note": "X"}),
                              (Decision, {"comment": "X"}), (BillingItem, {"net_original": 5}),
                              (Payment, {"amount_original": 1}), (PaymentAllocation, {"allocated_original": 1})]:
            with self.subTest(model=model):
                self.rejected(lambda: model.objects.all().update(**fields))
        self.rejected(lambda: Decision.objects.all().delete())
        self.rejected(lambda: File.objects.filter(pk=demo_id("commercial-evidence")).update(external_url="https://example.invalid/other"))
        File.objects.filter(pk=demo_id("commercial-evidence")).update(visibility="internal")
        self.assertEqual(commercial_summary(self.approver, self.org, self.project.pk)["submissions"], [])
        self.rejected(lambda: Organization.objects.filter(pk=self.org).update(base_currency="USD"))

    def test_invalid_states_and_immutable_closed_contract(self):
        with self.assertRaises(CommercialError):
            self.office.contract_status("wrong", self.c.pk, "draft")
        with self.assertRaises(CommercialError):
            self.office.contract_status("cancel", self.c.pk, "cancelled")
        self.office.contract_status("close", self.c.pk, "closed")
        with self.assertRaises(CommercialError):
            self.office.edit_contract("edit", self.c.pk, "Tarihçe")

    def test_allocations_both_limits_and_void_reversal(self):
        with self.assertRaises(CommercialError):
            self.office.allocate("too-much", self.p.pk, self.b.pk, 1)
        other = self.office.post_payment("other", self.p.paid_on, amount_original=200, **self.fx)["id"]
        with self.assertRaises(CommercialError):
            self.office.allocate("over-bill", other, self.b.pk, 141)
        with self.assertRaises(CommercialError):
            self.office.void_payment("void", self.p.pk, "Düzeltme")
        with self.assertRaises(CommercialError):
            self.office.billing_status("void-bill", self.b.pk, "void", "Düzeltme")
        with self.assertRaises(CommercialError):
            self.office.reverse_allocation("empty", self.a.pk, "")
        self.office.reverse_allocation("reverse", self.a.pk, "Yanlış dağıtım")
        self.office.void_payment("void", self.p.pk, "Düzeltme")
        self.office.billing_status("void-bill", self.b.pk, "void", "Düzeltme")
        self.assertTrue(PaymentAllocation.objects.filter(pk=self.a.pk, status="reversed").exists())
        audit = AuditEvent.objects.get(action="contracts.reverse_allocation", request_id="reverse")
        self.assertEqual(audit.before_json["status"], "active")
        self.assertEqual(audit.after_json["record"]["status"], "reversed")
        self.assertEqual(audit.reason, "Yanlış dağıtım")

    def test_foreign_currency_and_budget(self):
        other = self.office.post_payment("other", self.p.paid_on, "TRY", 900, 1, self.p.fx_date, "Örnek")["id"]
        with self.assertRaises(CommercialError):
            self.office.allocate("cross", other, self.b.pk, 1)
        with self.assertRaises(CommercialError):
            self.office.new_bill("over", self.d.pk, "Aşım", 1, 0, **self.fx, change_quote_id=self.q.pk)
        with self.assertRaises(CommercialError):
            self.office.new_bill("negative", self.d.pk, "Eksi", -1, 0, **self.fx, contract_version_id=self.v.pk)
        with self.assertRaises(CommercialError):
            self.office.new_bill("both", self.d.pk, "İki kaynak", 0, 0, **self.fx,
                                 change_quote_id=self.q.pk, contract_version_id=self.v.pk)
        # The version's 1,000 EUR net at 40.20 supports exactly 40,200 TRY.
        self.office.new_bill("different", self.d.pk, "TRY alacak", 40200, 0, "TRY", 1,
                             self.p.fx_date, "Baz", contract_version_id=self.v.pk)
        with self.assertRaises(CommercialError):
            self.office.new_bill("extra-cent", self.d.pk, "Aşım", "0.01", 0, **self.fx,
                                 contract_version_id=self.v.pk)

    def test_pending_delivery_cannot_bill_or_decide(self):
        delivery = self.office.new_delivery("next", self.c.pk, "İkinci", "Kriter")["id"]
        bill = self.office.new_bill("second", delivery, "Plan", 1, 0, **self.fx, contract_version_id=self.v.pk)["id"]
        with self.assertRaises(CommercialError):
            self.office.billing_status("ready", bill, "ready")
        with self.assertRaises(CommercialError):
            self.portal.decide("no", "deliverable", delivery, "accept", 1)
        data = commercial_summary(self.approver, self.org, self.project.pk)
        self.assertNotIn(delivery, [str(d["id"]) for d in data["deliverables"]])
        self.assertNotIn("billing", data)

    def test_revision_and_decision_target(self):
        d = self.office.new_delivery("new", self.c.pk, "Yeni", "Kriter", client_visible=True)["id"]
        self.office.delivery_status("start", d, "in_progress")
        with self.assertRaises(CommercialError):
            self.office.submit("private", d, demo_id("file"))
        with self.assertRaises(PermissionDenied):
            self.office.submit("none", d, None)
        evidence = demo_id("commercial-evidence")
        self.office.submit("first", d, evidence)
        self.portal.decide("revise", "deliverable", d, "revision_required", 1)
        self.office.submit("second", d, evidence)
        with self.assertRaises(CommercialError):
            self.portal.decide("old", "deliverable", d, "accept", 1)
        self.portal.decide("ok", "deliverable", d, "accept", 2)
        with self.assertRaises(CommercialError):
            self.portal.decide("again", "deliverable", d, "reject", 2)
        self.rejected(lambda: Decision.objects.create(organization_id=self.org, actor_member_id=demo_id("member/admin"),
                                                       choice="accept", contract_version=self.v, deliverable=self.d))

    def test_roles_and_other_organization(self):
        for role in ("member", "sales", "tester", "client"):
            actor = Membership.objects.get(pk=demo_id(f"member/{role}")).user
            with self.assertRaises(PermissionDenied):
                CommercialProject(actor, self.org, self.project.pk).post_payment("x", self.p.paid_on, amount_original=1, **self.fx)
        viewer = Membership.objects.get(pk=demo_id("member/client")).user
        with self.assertRaises(PermissionDenied):
            CommercialProject(viewer, self.org, self.project.pk).decide("viewer", "deliverable", self.d.pk, "accept", 1)
        self.assertEqual(commercial_summary(viewer, self.org, self.project.pk)["requests"], [])
        with self.assertRaises(PermissionDenied):
            commercial_summary(viewer, self.org, self.project.pk, export=True)
        other = Organization.objects.create(name="Diğer", timezone="UTC", base_currency="TRY")
        self.rejected(lambda: Contract.objects.create(organization=other, project=self.project,
                                                       client_party=self.project.client_party, title="X"))
        with self.assertRaises(PermissionDenied):
            commercial_summary(self.approver, other.pk, self.project.pk)

    def test_task_project_and_contract_scope(self):
        other = Project.objects.create(organization_id=self.org, manager_member=self.project.manager_member,
                                       client_party=self.project.client_party, code="OTHER", name="Diğer", kind="client_codev", state="active")
        task = Task.objects.get(pk=demo_id("task"))
        Task.objects.filter(pk=task.pk).update(deliverable=self.d, change_request=self.q.change_request)
        self.rejected(lambda: Task.objects.filter(pk=task.pk).update(project=other))
        self.rejected(lambda: Deliverable.objects.create(organization_id=self.org, project=other, contract=self.c,
                                                         title="X", acceptance_criteria="Kriter"))
        for state in ("active", "completed", "archived"):
            Project.objects.filter(pk=self.project.pk).update(state=state)
        with self.assertRaises(CommercialError):
            self.office.create_contract("archived", "Kapalı proje")

    def test_audit_idempotency_and_commit(self):
        before = AuditEvent.objects.count()
        with self.captureOnCommitCallbacks(execute=True):
            result = self.office.post_payment("repeat", self.p.paid_on, amount_original="5", **self.fx)
            self.assertEqual(result, self.office.post_payment("repeat", self.p.paid_on, amount_original="5", **self.fx))
        self.assertEqual(AuditEvent.objects.count(), before+1)
        event = AuditEvent.objects.get(action="contracts.post_payment", request_id="repeat")
        self.assertTrue(Notification.objects.filter(event_key=event.pk).exists())
        with self.assertRaises(PayloadConflict):
            self.office.post_payment("repeat", self.p.paid_on, amount_original="6", **self.fx)
        with self.assertRaises(CommercialError):
            self.office.post_payment("invalid", self.p.paid_on, amount_original=-1, **self.fx)
        self.assertFalse(IdempotencyRecord.objects.filter(request_id="invalid").exists())
        self.assertFalse(AuditEvent.objects.filter(request_id="invalid").exists())

    def test_free_quote_and_rejected_request(self):
        req = self.portal.new_request("new", self.c.pk, "Kapsam içi", "Düzeltme", "in_scope")["id"]
        self.office.request_status("review", req, "reviewing")
        q1 = self.office.new_quote("q1", req, **self.fx)["id"]
        item = self.office.quote_item("free", q1, "Düzeltme", 1, 0, 30)["id"]
        with self.assertRaises(CommercialError):
            self.office.send_quote("send-free", q1)
        self.office.edit_quote_item("price", item, "Düzeltme", 3, "0.55", 60)
        self.office.send_quote("send-first", q1)
        q2 = self.office.new_quote("q2", req, **self.fx, zero_price_reason="Sözleşme kapsamı")["id"]
        self.office.quote_item("second-item", q2, "Düzeltme", 1, 0, 30)
        self.office.send_quote("send-free", q2)
        self.assertEqual(ChangeQuote.objects.get(pk=q1).status, "superseded")
        with self.assertRaises(CommercialError):
            self.portal.decide("old-quote", "change_quote", q1, "accept")
        self.portal.decide("reject", "change_quote", q2, "reject")
        self.assertEqual(ChangeRequest.objects.get(pk=req).status, "rejected")
        with self.assertRaises(CommercialError):
            self.office.new_quote("terminal", req, **self.fx)
        with self.assertRaises(CommercialError):
            self.office.new_quote("approved", self.q.change_request_id, **self.fx)

    def test_pending_version_target_and_customer_identity(self):
        version = self.office.new_version("version", self.c.pk, "Yeni", 200, 20, **self.fx)["id"]
        self.office.send_version("sent", version)
        with self.assertRaises(CommercialError):
            self.portal.decide("wrong-choice", "contract_version", version, "revision_required")
        with self.assertRaises(CommercialError):
            self.portal.decide("wrong-submission", "contract_version", version, "accept", 2)
        viewer = Membership.objects.get(pk=demo_id("member/client"))
        self.rejected(lambda: Decision.objects.create(organization_id=self.org, actor_member=viewer,
                                                      choice="accept", contract_version_id=version))
        self.portal.decide("reject-version", "contract_version", version, "reject")
        self.assertEqual(ContractVersion.objects.get(pk=version).status, "rejected")

    def test_wrong_current_quote_and_duplicate_versions(self):
        req = self.office.new_request("new", self.c.pk, "Başka", "Yeni iş", "extra")["id"]
        self.rejected(lambda: ChangeRequest.objects.filter(pk=req).update(current_quote=self.q))
        self.rejected(lambda: ContractVersion.objects.create(organization_id=self.org, contract=self.c,
                      version_no=self.v.version_no, scope_text="Aynı numara", net_original=1, tax_original=0, **self.fx))
        wrong_org = Organization.objects.create(name="Başka", timezone="UTC", base_currency="TRY")
        with self.assertRaises(PermissionDenied):
            CommercialProject(self.admin, wrong_org.pk, self.project.pk).edit_contract("x", self.c.pk, "X")

    def test_shared_approver_and_internal_request(self):
        req = self.office.new_request("internal", self.c.pk, "Ek", "Stüdyo talebi", "extra")["id"]
        self.office.request_status("review", req, "reviewing")
        q = self.office.new_quote("new", req, **self.fx)["id"]
        self.office.quote_item("item", q, "Sahne", 1, 12, 45)
        self.office.send_quote("send", q)
        data = commercial_summary(self.approver, self.org, self.project.pk)
        self.assertNotIn(req, [str(row["id"]) for row in data["requests"]])
        self.assertIn(q, [str(row["id"]) for row in data["quotes"]])
        self.portal.decide("approve", "change_quote", q, "accept")

    def test_project_finance_export_and_tenant_isolation(self):
        from core.models import Party, ProjectMember
        manager = self.project.manager_member
        result = commercial_summary(manager.user, self.org, self.project.pk, export=True)
        self.assertNotIn("billing", result)
        ProjectMember.objects.filter(member=manager, project=self.project).update(finance_access=True)
        self.assertIn("billing", commercial_summary(manager.user, self.org, self.project.pk, export=True))
        stranger = Party.objects.create(organization_id=self.org, name="Başka firma", kind="client")
        Membership.objects.filter(user=self.approver).update(client_party=stranger)
        with self.assertRaises(PermissionDenied):
            commercial_summary(self.approver, self.org, self.project.pk)

    def test_sharing_can_be_revoked_after_acceptance(self):
        self.office.contract_status("closed", self.c.pk, "closed")
        self.office.share_delivery("hide", self.d.pk, False)
        result = commercial_summary(self.approver, self.org, self.project.pk)
        self.assertEqual(result["deliverables"], [])
        self.assertEqual(result["submissions"], [])
        self.assertEqual(Deliverable.objects.get(pk=self.d.pk).status, "accepted")
        with self.assertRaises(CommercialError):
            self.office.new_delivery("closed-new", self.c.pk, "Yeni", "Kriter")

    def test_partial_payments_many_to_many(self):
        second_bill = self.office.new_bill("another", self.d.pk, "İkinci alacak", 100, 0, **self.fx,
                                           contract_version_id=self.v.pk)["id"]
        self.office.billing_status("ready", second_bill, "ready")
        self.office.billing_status("record", second_bill, "recorded")
        second_payment = self.office.post_payment("another", self.p.paid_on, amount_original=200, **self.fx)["id"]
        self.office.allocate("one", second_payment, self.b.pk, 140)
        self.office.allocate("two", second_payment, second_bill, 60)
        self.assertEqual(PaymentAllocation.objects.filter(payment_id=second_payment).count(), 2)
        self.assertEqual(sum(PaymentAllocation.objects.filter(billing_item=self.b).values_list("allocated_original",flat=True)), 240)

    def test_customer_advance_before_project_and_wrong_payer(self):
        from core.models import Party
        other = Party.objects.create(organization_id=self.org, kind="client", name="Sentetik ikinci müşteri")
        cashier = CustomerPayments(self.admin, self.org, other.pk)
        advance = cashier.post_payment("advance", self.p.paid_on, amount_original=70, **self.fx)["id"]
        self.assertFalse(Project.objects.filter(client_party=other).exists())
        with self.assertRaises(PermissionDenied):
            self.office.allocate("wrong-payer", advance, self.b.pk, 20)
        self.rejected(lambda: PaymentAllocation.objects.create(
            organization_id=self.org, billing_item=self.b, payment_id=advance, allocated_original=20))
        cashier.void_payment("void-advance", advance, "Müşteri avansı iade edildi.")

    def test_currency_latched_by_first_commercial_snapshot(self):
        from core.models import Party, User
        org = Organization.objects.create(name="Yeni", timezone="UTC", base_currency="TRY")
        user = User.objects.create_user("new@studio.example.invalid", "Yeni")
        admin = Membership.objects.create(organization=org, user=user, role="admin")
        party = Party.objects.create(organization=org, name="Firma", kind="client")
        p = Project.objects.create(organization=org, code="X", name="Yeni", kind="client_codev", state="planned",
                                   manager_member=admin, client_party=party)
        api = CommercialProject(user, org.pk, p.pk)
        c = api.create_contract("c", "Yeni")["id"]
        self.assertIsNone(Organization.objects.get(pk=org.pk).currency_locked_at)
        api.new_version("v", c, "Kapsam", 1, 0, **self.fx)
        self.rejected(lambda: Organization.objects.filter(pk=org.pk).update(base_currency="EUR"))
