from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import OrganizationScopedModel


def relation(target, *, optional=False):
    return models.ForeignKey(target, on_delete=models.PROTECT, null=optional, blank=optional)


def money(**kwargs):
    return models.DecimalField(max_digits=18, decimal_places=2, **kwargs)


class CurrencySnapshot(OrganizationScopedModel):
    currency = models.CharField(max_length=3)
    fx_rate = models.DecimalField(max_digits=18, decimal_places=6)
    fx_date = models.DateField()
    fx_source = models.CharField(max_length=255)

    class Meta:
        abstract = True


class Contract(OrganizationScopedModel):
    project = relation("core.Project")
    client_party = relation("core.Party")
    title = models.CharField(max_length=255)
    status = models.CharField(max_length=24, default="draft")
    cancellation_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "contracts"


class ContractVersion(CurrencySnapshot):
    contract = relation("Contract")
    version_no = models.PositiveIntegerField()
    scope_text = models.TextField()
    exclusions_text = models.TextField(blank=True, default="")
    net_original = money()
    tax_original = money()
    net_base = money(default=0, editable=False)
    total_original = money(default=0, editable=False)
    total_base = money(default=0, editable=False)
    sent_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=24, default="draft")

    class Meta:
        db_table = "contract_versions"
        constraints = [
            models.UniqueConstraint(fields=["contract","version_no"], name="contract_versions_number_uq"),
            models.UniqueConstraint(fields=["contract"], condition=Q(status="sent"), name="contract_versions_sent_uq"),
        ]


class Deliverable(OrganizationScopedModel):
    project = relation("core.Project")
    contract = relation("Contract")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    acceptance_criteria = models.TextField()
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=24, default="planned")
    client_visible = models.BooleanField(default=False)
    current_submission_no = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "deliverables"


class DeliverableSubmission(OrganizationScopedModel):
    deliverable = relation("Deliverable")
    submission_no = models.PositiveIntegerField()
    submitted_by_member = relation("core.Membership")
    submitted_at = models.DateTimeField(default=timezone.now)
    note = models.TextField(blank=True, default="")
    evidence_file = relation("common.File", optional=True)
    evidence_build = relation("releases.Build", optional=True)

    class Meta:
        db_table = "deliverable_submissions"
        constraints = [
            models.UniqueConstraint(fields=["deliverable","submission_no"], name="deliverable_submissions_number_uq"),
        ]


class ChangeRequest(OrganizationScopedModel):
    project = relation("core.Project")
    contract = relation("Contract")
    requester_member = relation("core.Membership")
    deliverable = relation("Deliverable", optional=True)
    title = models.CharField(max_length=255)
    description = models.TextField()
    classification = models.CharField(max_length=24)
    status = models.CharField(max_length=24, default="new")
    current_quote = relation("ChangeQuote", optional=True)
    cancellation_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "change_requests"


class ChangeQuote(CurrencySnapshot):
    change_request = relation("ChangeRequest")
    version_no = models.PositiveIntegerField()
    total_original = money(default=0, editable=False)
    total_base = money(default=0, editable=False)
    effort_minutes = models.PositiveIntegerField(default=0)
    delivery_effect_days = models.IntegerField(default=0)
    zero_price_reason = models.TextField(blank=True, default="")
    status = models.CharField(max_length=24, default="draft")
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "change_quotes"
        constraints = [
            models.UniqueConstraint(fields=["change_request","version_no"], name="change_quotes_number_uq"),
            models.UniqueConstraint(fields=["change_request"], condition=Q(status="sent"), name="change_quotes_sent_uq"),
        ]


class QuoteItem(OrganizationScopedModel):
    quote = relation("ChangeQuote")
    description = models.TextField()
    quantity = money()
    unit_price = money()
    effort_minutes = models.PositiveIntegerField()

    class Meta:
        db_table = "quote_items"


class Decision(OrganizationScopedModel):
    actor_member = relation("core.Membership")
    contract_version = relation("ContractVersion", optional=True)
    change_quote = relation("ChangeQuote", optional=True)
    deliverable = relation("Deliverable", optional=True)
    submission_no = models.PositiveIntegerField(null=True, blank=True)
    choice = models.CharField(max_length=24)
    comment = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "decisions"
        constraints = [
            models.UniqueConstraint(fields=["contract_version"], condition=Q(contract_version__isnull=False), name="decision_contract_version_uq"),
            models.UniqueConstraint(fields=["change_quote"], condition=Q(change_quote__isnull=False), name="decision_change_quote_uq"),
            models.UniqueConstraint(fields=["deliverable","submission_no"], condition=Q(deliverable__isnull=False), name="decision_deliverable_uq"),
        ]


class BillingItem(CurrencySnapshot):
    project = relation("core.Project")
    deliverable = relation("Deliverable")
    contract_version = relation("ContractVersion", optional=True)
    change_quote = relation("ChangeQuote", optional=True)
    description = models.TextField()
    net_original = money()
    tax_original = money()
    gross_original = money(default=0, editable=False)
    net_base = money(default=0, editable=False)
    tax_base = money(default=0, editable=False)
    status = models.CharField(max_length=24, default="planned")
    external_ref = models.TextField(blank=True, default="")
    due_date = models.DateField(null=True, blank=True)
    void_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "billing_items"


class Payment(CurrencySnapshot):
    client_party = relation("core.Party")
    paid_on = models.DateField()
    amount_original = money()
    amount_base = money(default=0, editable=False)
    external_ref = models.TextField(blank=True, default="")
    status = models.CharField(max_length=24, default="posted")
    void_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "payments"


class PaymentAllocation(OrganizationScopedModel):
    payment = relation("Payment")
    billing_item = relation("BillingItem")
    allocated_original = money()
    status = models.CharField(max_length=24, default="active")
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversed_by = relation("core.Membership", optional=True)
    reversal_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "payment_allocations"
