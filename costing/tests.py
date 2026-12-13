from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import TestCase

from common.models import AuditEvent, IdempotencyRecord, Notification
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project, ProjectMember, Task
from costing.demo import DEMO_WEEK
from costing.models import Allocation, CapacityWeek, CostRate, Expense, TimeEntry
from costing.reports import project_costs, weekly_capacity
from costing.services import (
    CostingError, decide, own_time_entries, rates_for_member, save_expense, save_time,
    set_allocation, set_capacity, set_rate, submit_time,
)


class CostingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.org = demo_id("org")
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.staff = {m.role: m for m in Membership.objects.select_related("user").filter(organization_id=cls.org)}
        cls.member = cls.staff["member"]
        cls.admin = cls.staff["admin"].user
        cls.day = date(2026, 11, 2)

    def entry(self, minutes=60):
        pk = save_time(self.member.user, self.org, self.project.pk, self.day, minutes)
        submit_time(self.member.user, self.org, self.project.pk, pk)
        return pk

    def rate(self, value="90.00", start=None, end=None):
        return set_rate(self.admin, self.org, self.member.pk, start or self.day, end, Decimal(value))

    def decide(self, target, action, key="k", **kw):
        return decide(self.admin, self.org, target, action, key, **kw)

    def expense(self, amount=5, kind="license", fx="1.125000"):
        return save_expense(self.admin, self.org, self.project.pk, expense_type=kind, incurred_on=self.day,
                            description="Test", currency="EUR", amount_original=amount,
                            fx_rate=Decimal(fx), fx_date=self.day, fx_source="Test")

    def test_rate_bounds_overlap_open_end(self):
        with self.assertRaises(CostingError):
            self.rate(end=self.day)
        self.rate(end=self.day+timedelta(days=1))
        self.rate(start=self.day+timedelta(days=1))
        with self.assertRaises(CostingError) as error:
            self.rate(start=self.day+timedelta(days=3))
        self.assertEqual(error.exception.sqlstate, "23P01")

    def test_approval_uses_work_day_rate_across_periods(self):
        self.day = date(2001, 5, 2)
        change = self.day + timedelta(days=1)
        self.rate("80", end=change)
        self.rate("120", start=change)
        pk = self.entry(90)
        self.decide(pk, "time.approve")
        entry = TimeEntry.objects.get(pk=pk)
        self.assertGreaterEqual(entry.approved_at.date(), change)
        self.assertEqual((entry.cost_snapshot, entry.rate_snapshot_base, entry.cost_base), (80, 80, 120))

    def test_failed_approval_rolls_back_key_and_audit(self):
        pk = self.entry(65)
        with self.assertRaises(CostingError):
            self.decide(pk, "time.approve")
        self.assertEqual(TimeEntry.objects.get(pk=pk).status, "submitted")
        self.assertFalse(IdempotencyRecord.objects.filter(action="time.approve").exists())
        self.assertFalse(AuditEvent.objects.filter(entity_id=pk).exists())
        self.rate()
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            a = self.decide(pk, "time.approve")
            b = self.decide(pk, "time.approve")
            self.assertFalse(Notification.objects.filter(event_key__startswith="costing:").exists())
        self.assertTrue(callbacks)
        self.assertEqual(a, b)
        self.assertEqual(Notification.objects.filter(event_key__startswith="costing:").count(), 1)
        self.assertEqual(TimeEntry.objects.get(pk=pk).cost_base, Decimal("97.50"))
        self.assertEqual(AuditEvent.objects.filter(entity_id=pk).count(), 1)

    def test_audited_correction_preserves_snapshot_and_rejects_plain_writes(self):
        rate = self.rate()
        pk = self.entry(40)
        self.decide(pk, "time.approve")
        CostRate.objects.filter(pk=rate.pk).update(hourly_base=240)
        entries = TimeEntry.objects.filter(pk=pk)
        for write in (lambda: entries.update(minutes=50), entries.delete):
            with self.assertRaises(IntegrityError), transaction.atomic():
                write()
        with self.assertRaises(CostingError):
            self.decide(pk, "time.correct", corrected_minutes=50, reason=" ")
        self.decide(pk, "time.correct", corrected_minutes=50, reason="Sentetik düzeltme")
        with self.assertRaises(CostingError):
            self.decide(pk, "time.correct", corrected_minutes=55, reason="Farklı")
        entry = entries.get()
        self.assertEqual((entry.minutes, entry.rate_snapshot_base, entry.cost_base), (50, 90, 75))
        audit = AuditEvent.objects.get(entity_id=pk, action="time.correct")
        self.assertEqual((audit.before_json["minutes"], audit.after_json["minutes"]), (40, 50))
        self.assertEqual(audit.reason, "Sentetik düzeltme")

    def test_return_resubmit_and_transition_guards(self):
        pk = self.entry()
        with self.assertRaises(IntegrityError), transaction.atomic():
            TimeEntry.objects.filter(pk=pk).update(status="approved")
        with self.captureOnCommitCallbacks(execute=True):
            self.decide(pk, "time.return", reason="Süreyi kontrol edin")
        self.assertTrue(Notification.objects.filter(event_key__startswith="costing:").exists())
        self.assertEqual(TimeEntry.objects.get(pk=pk).return_reason, "Süreyi kontrol edin")
        with self.assertRaises(CostingError):
            self.decide(pk, "time.approve")
        save_time(self.member.user, self.org, self.project.pk, self.day, 12, entry_id=pk)
        submit_time(self.member.user, self.org, self.project.pk, pk)
        self.assertEqual(TimeEntry.objects.get(pk=pk).status, "submitted")

    def test_authorization_in_service_and_sql_procedure(self):
        self.rate()
        pk = self.entry()
        with self.assertRaises(PermissionDenied):
            rates_for_member(self.member.user, self.org, self.member.pk)
        with self.assertRaises(PermissionDenied):
            project_costs(self.member.user, self.org)
        with self.assertRaises(PermissionDenied):
            decide(self.member.user, self.org, pk, "time.approve", "bad")
        with self.assertRaises(DatabaseError) as exc, transaction.atomic(), connection.cursor() as cur:
            cur.execute("CALL costing_approve_time(%s,%s,%s,%s)", [self.org,self.member.pk,pk,"bad"])
        self.assertEqual(exc.exception.__cause__.sqlstate, "42501")
        self.assertNotIn("cost_base", own_time_entries(self.member.user, self.org, self.project.pk).get())
        pm = self.staff["project_manager"].user
        with self.assertRaises(PermissionDenied):
            project_costs(pm, self.org, self.project.pk)
        ProjectMember.objects.filter(pk=demo_id("assignment/project_manager")).update(finance_access=True)
        self.assertEqual(len(project_costs(pm, self.org, self.project.pk)), 1)
        with self.assertRaises(PermissionDenied):
            weekly_capacity(self.staff["client"].user, self.org, self.day)

    def test_task_project_and_tenant_fk(self):
        other = Project.objects.create(organization_id=self.org, code="B", name="B", kind="owned_steam",
                                       state="active", manager_member=self.staff["project_manager"])
        ProjectMember.objects.create(organization_id=self.org, project=other, member=self.member, project_role="member")
        with self.assertRaises(IntegrityError), transaction.atomic():
            TimeEntry.objects.create(organization_id=self.org, member=self.member, project=other,
                                     task_id=demo_id("task"), work_date=self.day, minutes=1)
        org = Organization.objects.create(name="B",base_currency="TRY",timezone="UTC")
        with self.assertRaises(IntegrityError), transaction.atomic():
            CostRate.objects.create(organization=org,member=self.member,valid_from=self.day,hourly_base=100)

    def test_expense_values_lifecycle_and_currency_latch(self):
        for args in ({"amount":-1}, {"kind":"internal_labor"}, {"fx":"0"}):
            with self.assertRaises(CostingError):
                self.expense(**args)
        pk = self.expense()
        self.assertEqual(Expense.objects.get(pk=pk).amount_base, Decimal("5.63"))
        self.decide(pk, "expense.approve")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Expense.objects.filter(pk=pk).update(fx_rate=10)
        with self.assertRaises(CostingError):
            self.decide(pk, "expense.void", reason="")
        self.decide(pk, "expense.void", reason="Mükerrer")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Expense.objects.filter(pk=pk).delete()
        self.assertEqual(project_costs(self.admin,self.org)[0]["expenses"], 0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Organization.objects.filter(pk=self.org).update(base_currency="USD",currency_locked_at=None)

    def test_currency_stays_locked_after_last_financial_row_deleted(self):
        self.rate().delete()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Organization.objects.filter(pk=self.org).update(base_currency="USD")

    def test_capacity_bounds_and_excess(self):
        for week,hours in ((self.day+timedelta(days=1),20),(self.day,-1)):
            with self.assertRaises(CostingError):
                set_capacity(self.admin,self.org,self.member.pk,week,hours)
            with self.assertRaises(CostingError):
                set_allocation(self.admin,self.org,self.member.pk,self.project.pk,week,hours)
        set_capacity(self.admin,self.org,self.member.pk,self.day,10)
        with self.assertRaises(CostingError):
            set_allocation(self.admin,self.org,self.member.pk,self.project.pk,self.day,11)
        set_allocation(self.admin,self.org,self.member.pk,self.project.pk,self.day,11, reason="Test")
        with self.assertRaises(CostingError):
            set_capacity(self.admin,self.org,self.member.pk,self.day,8)
        row = weekly_capacity(self.member.user,self.org,self.day)[0]
        self.assertEqual((row["free_hours"],row["excess_hours"],row["utilization_pct"]), (0,1,110))

    def test_demo_sql_reports_no_fanout_unknowns_and_idempotency(self):
        for _ in range(2):
            call_command("seed_demo",costing=True,stdout=StringIO())
        project = Project.objects.get(code="DEMO-COST",organization_id=self.org)
        costs = project_costs(self.admin,self.org,project.pk)[0]
        self.assertEqual([costs[k] for k in ("labor","expenses","actual","budget_base","remaining_budget",
            "remaining_estimate_base","pending_entries","missing_rate_entries")], [240,60,300,1000,700,210,1,1])
        self.assertIsNone(project_costs(self.admin,self.org,self.project.pk)[0]["remaining_budget"])
        Task.objects.filter(pk=demo_id("task")).update(due_date=DEMO_WEEK,estimate_minutes=120)
        cap = weekly_capacity(self.member.user,self.org,DEMO_WEEK)[0]
        self.assertEqual([cap[k] for k in ("available_hours","planned_hours","excess_hours","free_hours",
            "utilization_pct","task_minutes")], [30,35,5,0,Decimal("116.67"),120])
        unknown = weekly_capacity(self.member.user,self.org,DEMO_WEEK+timedelta(days=7))[0]
        self.assertTrue(all(unknown[k] is None for k in ("available_hours","free_hours","excess_hours","utilization_pct")))

    def test_outer_rollback_discards_audit_idempotency_notification_and_approval(self):
        self.rate()
        pk = self.entry()
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with self.assertRaises(RuntimeError), transaction.atomic():
                self.decide(pk, "time.approve")
                raise RuntimeError
        self.assertFalse(callbacks)
        self.assertFalse(AuditEvent.objects.filter(entity_id=pk).exists())
        self.assertFalse(IdempotencyRecord.objects.filter(action="time.approve").exists())
        self.assertEqual(TimeEntry.objects.get(pk=pk).status, "submitted")

    def test_exact_daily_boundary_and_unchanged_original_on_failed_edit(self):
        pk = save_time(self.member.user,self.org,self.project.pk,self.day,1439)
        save_time(self.member.user,self.org,self.project.pk,self.day,1)
        with self.assertRaises(CostingError):
            save_time(self.member.user,self.org,self.project.pk,self.day,1440,entry_id=pk)
        self.assertEqual(TimeEntry.objects.get(pk=pk).minutes,1439)

    def test_weekly_unique_keys_missing_and_zero_capacity(self):
        fields = dict(member=self.member,organization_id=self.org,week_start=self.day)
        Allocation.objects.create(**fields,project=self.project,planned_hours=2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Allocation.objects.create(**fields,project=self.project,planned_hours=2)
        row = weekly_capacity(self.member.user,self.org,self.day)[0]
        self.assertIsNone(row["excess_hours"])
        self.assertEqual(row["planned_hours"],2)
        CapacityWeek.objects.create(**fields,available_hours=10)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CapacityWeek.objects.create(**fields,available_hours=20)
        next_week = self.day+timedelta(days=7)
        set_capacity(self.admin,self.org,self.member.pk,next_week,0)
        self.assertIsNone(weekly_capacity(self.member.user,self.org,next_week)[0]["utilization_pct"])

    def test_draft_expense_edit_and_role_checks(self):
        pk = self.expense()
        fields = dict(expense_id=pk,expense_type="equipment",incurred_on=self.day,description="Test",
                      currency="TRY",amount_original=8,fx_rate=1,fx_date=self.day,fx_source="Test")
        save_expense(self.admin,self.org,self.project.pk,**fields)
        self.assertEqual(Expense.objects.get(pk=pk).amount_base,8)
        with self.assertRaises(PermissionDenied):
            save_expense(self.member.user,self.org,self.project.pk,**fields)
        self.decide(pk,"expense.void",reason="Test iptali")
        with self.assertRaises(CostingError):
            save_expense(self.admin,self.org,self.project.pk,**fields)
