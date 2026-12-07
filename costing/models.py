from django.db import models
from django.db.models import F, Q

from common.models import OrganizationScopedModel


class TimeStatus(models.TextChoices):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    RETURNED = "returned"


class ExpenseStatus(models.TextChoices):
    DRAFT = "draft"
    APPROVED = "approved"
    VOID = "void"


class ExpenseType(models.TextChoices):
    EXTERNAL_SERVICE = "external_service"
    LICENSE = "license"
    EQUIPMENT = "equipment"
    TRAVEL = "travel"
    OTHER_EXTERNAL = "other_external"


def money(**kwargs):
    return models.DecimalField(max_digits=18, decimal_places=2, **kwargs)


def member_fk(**kwargs):
    return models.ForeignKey("core.Membership", on_delete=models.PROTECT, **kwargs)


class CostRate(OrganizationScopedModel):
    member = member_fk()
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)
    hourly_base = money()

    class Meta:
        db_table = "cost_rates"
        constraints = [
            models.CheckConstraint(condition=Q(valid_to__gt=F("valid_from")), name="rate_nonempty_period"),
            models.CheckConstraint(condition=Q(hourly_base__gte=0), name="rate_nonnegative"),
        ]


class TimeEntry(OrganizationScopedModel):
    member = member_fk()
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT)
    task = models.ForeignKey("core.Task", on_delete=models.PROTECT, null=True, blank=True)
    work_date = models.DateField()
    minutes = models.IntegerField()
    note = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=TimeStatus, default=TimeStatus.DRAFT)
    return_reason = models.TextField(null=True, blank=True)
    approved_by = member_fk(db_column="approved_by", related_name="+", null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    rate_snapshot_base = money(null=True, blank=True)
    cost_base = money(null=True, blank=True)
    request_id = models.CharField(max_length=255, null=True, blank=True)

    @property
    def cost_snapshot(self):
        """DR-11 name for the hourly snapshot stored as rate_snapshot_base."""
        return self.rate_snapshot_base

    class Meta:
        db_table = "time_entries"
        constraints = [
            models.CheckConstraint(condition=Q(minutes__range=(1, 1440)), name="time_minutes_range"),
            models.CheckConstraint(condition=Q(status__in=TimeStatus.values), name="time_status_valid"),
            models.CheckConstraint(
                condition=~Q(status=TimeStatus.RETURNED) | (
                    Q(return_reason__isnull=False) & Q(return_reason__regex=r"\S")
                ), name="time_return_reason_required",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "project", "status", "work_date"], name="time_project_cost_idx"),
            models.Index(fields=["member", "work_date"], name="time_member_day_idx"),
        ]


class Expense(OrganizationScopedModel):
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT)
    description = models.TextField()
    incurred_on = models.DateField()
    expense_type = models.CharField(max_length=24, choices=ExpenseType)
    currency = models.CharField(max_length=3)
    amount_original = money()
    fx_rate = models.DecimalField(max_digits=18, decimal_places=6)
    fx_date = models.DateField()
    fx_source = models.CharField(max_length=255)
    amount_base = models.GeneratedField(expression=F("amount_original") * F("fx_rate"),
                                        output_field=money(), db_persist=True)
    document_ref = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=12, choices=ExpenseStatus, default=ExpenseStatus.DRAFT)
    approved_by = member_fk(db_column="approved_by", related_name="+", null=True, blank=True)
    void_reason = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "expenses"
        constraints = [
            models.CheckConstraint(condition=Q(expense_type__in=ExpenseType.values), name="expense_external_type"),
            models.CheckConstraint(condition=Q(status__in=ExpenseStatus.values), name="expense_status_valid"),
            models.CheckConstraint(condition=Q(amount_original__gte=0, fx_rate__gt=0), name="expense_amount_rate"),
            models.CheckConstraint(condition=Q(currency__regex=r"^[A-Z]{3}$"), name="expense_currency_format"),
            models.CheckConstraint(
                condition=~Q(status=ExpenseStatus.APPROVED) | Q(approved_by__isnull=False),
                name="expense_approver_required",
            ),
        ]


class CapacityWeek(OrganizationScopedModel):
    member = member_fk()
    week_start = models.DateField()
    available_hours = models.DecimalField(max_digits=7, decimal_places=2)

    class Meta:
        db_table = "capacity_weeks"
        constraints = [
            models.UniqueConstraint(fields=["member", "week_start"], name="capacity_member_week"),
            models.CheckConstraint(condition=Q(available_hours__gte=0, week_start__iso_week_day=1), name="capacity_week_hours"),
        ]


class Allocation(OrganizationScopedModel):
    member = member_fk()
    project = models.ForeignKey("core.Project", on_delete=models.PROTECT)
    week_start = models.DateField()
    planned_hours = models.DecimalField(max_digits=7, decimal_places=2)
    override_reason = models.TextField(null=True, blank=True)
    override_by = member_fk(related_name="+", null=True, blank=True)

    class Meta:
        db_table = "allocations"
        constraints = [
            models.UniqueConstraint(fields=["member", "project", "week_start"], name="allocation_member_project_week"),
            models.CheckConstraint(condition=Q(planned_hours__gte=0, week_start__iso_week_day=1), name="allocation_week_hours"),
        ]
        indexes = [models.Index(fields=["organization", "member", "week_start"], name="allocation_week_idx")]
