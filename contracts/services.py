"""Project-scoped application commands. Callers supply the authenticated Django user."""
import json
from functools import wraps
from inspect import signature

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import DatabaseError, transaction
from django.db.models import Max
from django.utils import timezone

from common.models import AuditEvent, File, Notification
from common.services import execute_once, notification_target
from core.access import client_project_ids, project_summaries, require_membership
from core.models import Organization, Party, Project, ProjectMember
from contracts.models import (
    BillingItem, ChangeQuote, ChangeRequest, Contract, ContractVersion, Decision,
    Deliverable, DeliverableSubmission, Payment, PaymentAllocation, QuoteItem,
)


class CommercialError(ValueError):
    def __init__(self, message, sqlstate=None):
        super().__init__(message)
        self.sqlstate = sqlstate


TRADE = ("admin", "finance", "project_manager")
DELIVERY = ("admin", "project_manager")
FINANCE = ("admin", "finance")

EVENT_MESSAGES = {
    "send_version": "Sözleşme sürümü müşteri kararına gönderildi.",
    "submit": "Teslimat için yeni kanıt gönderildi.",
    "send_quote": "Ek iş teklifi müşteri kararına gönderildi.",
    "new_request": "Yeni bir ek iş talebi açıldı.",
    "billing_status": "Faturalandırma kaleminin durumu değişti.",
    "post_payment": "Müşteri ödemesi kaydedildi.",
    "allocate": "Ödeme alacağa tahsis edildi.",
    "reverse_allocation": "Ödeme tahsisi gerekçeli ters işlemle kaldırıldı.",
    "void_payment": "Müşteri ödemesi iptal edildi.",
}


def command(*roles):
    """Serialize before business reads. Recheck access even for an idempotent replay."""
    def decorate(method):
        action = "contracts." + method.__name__
        parameters = signature(method)

        @wraps(method)
        def wrapped(self, request_id, *args, **kwargs):
            inputs = parameters.bind(self, *args, **kwargs)
            inputs.apply_defaults()
            payload = {k: v for k, v in inputs.arguments.items() if k != "self"}
            if method.__name__ == "submit" and payload.get("build_id") is None:
                payload.pop("build_id", None)  # Preserve hashes of file-only submissions from phase 2C.
            if any(isinstance(v, float) for v in payload.values()):
                raise CommercialError("Parasal ve sayısal alanlarda kesin ondalık değer kullanın.")
            payload.update(self.scope)
            data = json.loads(json.dumps(payload, cls=DjangoJSONEncoder))
            if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 255:
                raise CommercialError("Geçerli bir istek kimliği gerekir.")
            try:
                with transaction.atomic():
                    self.authorize(roles, approval=method.__name__ == "decide")
                    Organization.objects.select_for_update().get(pk=self.org)
                    self.authorize(roles, approval=method.__name__ == "decide")
                    if self.project is not None and self.project.state == "archived":
                        raise CommercialError("Arşivlenmiş projeye yazılamaz.")

                    def operation():
                        self._before = None
                        row = method(self, *args, **kwargs)
                        row.refresh_from_db()
                        state = getattr(row, "status", None)
                        reason = payload.get("reason")
                        snapshot = audit_values(row)
                        audit = AuditEvent.objects.create(
                            organization_id=self.org, actor_member=self.actor, action=action,
                            entity_type=row._meta.db_table, entity_id=row.pk, request_id=request_id,
                            reason=reason, before_json=self._before,
                            after_json={"record": json.loads(json.dumps(snapshot, cls=DjangoJSONEncoder))},
                        )
                        recipients = {self.actor.pk}
                        if self.project is not None:
                            recipients.add(self.project.manager_member_id)
                        if method.__name__ in ("send_version", "submit", "send_quote"):
                            recipients.update(ProjectMember.objects.filter(
                                project=self.project, project_role="client_approver", member__active=True,
                                member__client_party_id=self.project.client_party_id,
                            ).values_list("member_id", flat=True))
                            if method.__name__ == "submit" and not row.deliverable.client_visible:
                                recipients = {self.project.manager_member_id, self.actor.pk}
                        org = self.org
                        message = EVENT_MESSAGES.get(method.__name__, "Projede ticari kayıt güncellendi.")
                        if isinstance(row, Decision):
                            message = {"accept": "Müşteri kabul kararı verdi.", "reject": "Müşteri ret kararı verdi.",
                                       "revision_required": "Müşteri teslimat için revizyon istedi."}[row.choice]
                        manager_id = self.project.manager_member_id if self.project else None
                        linked = set()
                        if method.__name__ == "submit" and row.deliverable.client_visible:
                            linked = recipients - {self.actor.pk, manager_id}
                        elif method.__name__ in ("send_version","send_quote","new_request"):
                            linked = recipients
                        elif isinstance(row, Decision):
                            linked = {manager_id}
                        def notify():
                            for recipient in recipients:
                                Notification.objects.get_or_create(
                                    organization_id=org, recipient_member_id=recipient, event_key=str(audit.pk),
                                    defaults={"message": message, **(notification_target(org) if recipient in linked else {"target_path":"/panel/"})},
                                )
                        transaction.on_commit(notify, robust=True)
                        return {"id": str(row.pk), "status": state}

                    return execute_once(actor=self.actor, action=action, request_id=request_id,
                                        payload=data, operation=operation)
            except ValidationError as exc:
                raise CommercialError("Alan değeri veya veri biçimi geçersiz.") from exc
            except DatabaseError as exc:
                cause = exc.__cause__
                code = getattr(cause, "sqlstate", None)
                if code == "42501":
                    raise PermissionDenied("Bu işlem için yetkiniz yok.") from exc
                messages = {"23503": "İlişkili kayıt proje veya organizasyonla uyuşmuyor.",
                            "23505": "Bu kayıt veya karar zaten mevcut.", "23502": "Zorunlu alan eksik.",
                            "22003": "Sayısal değer izin verilen sınırı aşıyor.",
                            "40P01": "Eşzamanlı işlem çakıştı. Aynı istekle tekrar deneyin.",
                            "40001": "Kayıt değişti. Aynı istekle tekrar deneyin."}
                if code == "23514":
                    diag = cause.diag
                    message = "Alan değerleri ticari kayıt kuralını ihlal ediyor." if diag.constraint_name else diag.message_primary
                    raise CommercialError(message, code) from exc
                if code in messages:
                    raise CommercialError(messages[code], code) from exc
                raise
        return wrapped
    return decorate


def audit_values(row, changed=None):
    # Free-form negotiations, external references and contact details stay on the source object.
    keys = {"id","status","choice","currency","fx_rate","fx_date","net_original","tax_original",
            "gross_original","amount_original","allocated_original","total_original","total_base",
            "net_base","tax_base","amount_base","quantity","unit_price","version_no","submission_no",
            "current_submission_no","effort_minutes","delivery_effect_days","client_visible"}
    return {f.attname:getattr(row,f.attname) for f in row._meta.concrete_fields
            if (changed is None or f.name in changed) and (f.is_relation or f.name in keys)}


class CustomerPayments:
    """Finance may post a customer advance before the first project exists."""

    def __init__(self, user, organization_id, client_party_id):
        self.user = user
        self.org = organization_id
        self.client_party_id = client_party_id
        self.project = None
        self.scope = {"client_party": client_party_id}

    def authorize(self, roles, *, approval=False):
        self.actor = require_membership(self.user, self.org, roles=roles)
        if not Party.objects.filter(pk=self.client_party_id, organization_id=self.org, kind="client").exists():
            raise PermissionDenied("Bu müşteri firmasına erişim yetkiniz yok.")

    def _payment(self, pk):
        payment = Payment.objects.filter(pk=pk, organization_id=self.org, client_party_id=self.client_party_id).first()
        if payment is None:
            raise PermissionDenied("Ödeme bu müşteri firmasına ait olmalıdır.")
        return payment

    def _create(self, model, **fields):
        return model.objects.create(organization_id=self.org, **fields)

    def _update(self, row, **fields):
        previous = audit_values(row,fields)
        self._before = json.loads(json.dumps(previous, cls=DjangoJSONEncoder))
        for name, value in fields.items():
            setattr(row, name, value)
        row.save(update_fields=[*fields, "updated_at"])
        return row

    @command(*FINANCE)
    def post_payment(self, paid_on, currency, amount_original, fx_rate, fx_date, fx_source, external_ref=""):
        return self._create(Payment, client_party_id=self.client_party_id, paid_on=paid_on, currency=currency,
                           amount_original=amount_original, fx_rate=fx_rate, fx_date=fx_date, fx_source=fx_source,
                           external_ref=external_ref)

    @command(*FINANCE)
    def void_payment(self, payment_id, reason):
        return self._update(self._payment(payment_id), status="void", void_reason=reason)


class CommercialProject(CustomerPayments):
    def __init__(self, user, organization_id, project_id):
        self.user = user
        self.org = organization_id
        self.project_id = project_id
        self.scope = {"project": project_id}

    def authorize(self, roles, *, approval=False):
        actor = require_membership(self.user, self.org, roles=roles)
        if actor.role == "client":
            ids = client_project_ids(self.user, self.org, for_approval=approval)
        else:
            ids = project_summaries(self.user, self.org).values("id")
        project = Project.objects.filter(pk=self.project_id, organization_id=self.org, pk__in=ids).first()
        if not project or not project.client_party_id:
            raise PermissionDenied("Bu müşteri projesine erişim yetkiniz yok.")
        self.project, self.actor = project, actor
        self.client_party_id = project.client_party_id

    def _get(self, model, pk):
        paths = {ContractVersion: "contract__project", ChangeQuote: "change_request__project",
                 QuoteItem: "quote__change_request__project", PaymentAllocation: "billing_item__project"}
        scope = {paths.get(model, "project"): self.project}
        obj = model.objects.filter(organization_id=self.org, pk=pk, **scope).first()
        if obj is None:
            raise PermissionDenied("Kayıt erişim kapsamınızda bulunamadı.")
        return obj

    @command(*TRADE)
    def create_contract(self, title):
        return self._create(Contract, project=self.project, client_party_id=self.project.client_party_id, title=title)

    @command(*TRADE)
    def edit_contract(self, contract_id, title):
        return self._update(self._get(Contract, contract_id), title=title)

    @command(*TRADE)
    def contract_status(self, contract_id, status, reason=""):
        return self._update(self._get(Contract, contract_id), status=status, cancellation_reason=reason)

    @command(*TRADE)
    def new_version(self, contract_id, scope_text, net_original, tax_original, currency, fx_rate, fx_date, fx_source, exclusions_text=""):
        contract = self._get(Contract, contract_id)
        last = contract.contractversion_set.aggregate(last=Max("version_no"))["last"] or 0
        return self._create(ContractVersion, contract=contract, version_no=last+1, scope_text=scope_text,
                           exclusions_text=exclusions_text, net_original=net_original, tax_original=tax_original,
                           currency=currency, fx_rate=fx_rate, fx_date=fx_date, fx_source=fx_source)

    @command(*TRADE)
    def send_version(self, version_id):
        return self._update(self._get(ContractVersion, version_id), status="sent")

    @command(*TRADE)
    def edit_version(self, version_id, scope_text, exclusions_text, net_original, tax_original,
                     currency, fx_rate, fx_date, fx_source):
        return self._update(self._get(ContractVersion, version_id), scope_text=scope_text, exclusions_text=exclusions_text,
                            net_original=net_original, tax_original=tax_original, currency=currency, fx_rate=fx_rate,
                            fx_date=fx_date, fx_source=fx_source)

    @command(*DELIVERY)
    def new_delivery(self, contract_id, title, acceptance_criteria, description="", due_date=None, client_visible=False):
        return self._create(Deliverable, contract=self._get(Contract, contract_id), project=self.project, title=title,
                           acceptance_criteria=acceptance_criteria, description=description, due_date=due_date,
                           client_visible=client_visible)

    @command(*DELIVERY)
    def edit_delivery(self, deliverable_id, title, acceptance_criteria, description="", due_date=None):
        delivery = self._get(Deliverable, deliverable_id)
        if delivery.status not in ("planned", "in_progress"):
            raise CommercialError("Gönderilmiş teslimatın tanımı değiştirilemez.")
        return self._update(delivery, title=title, acceptance_criteria=acceptance_criteria,
                            description=description, due_date=due_date)

    @command(*DELIVERY)
    def delivery_status(self, deliverable_id, status):
        return self._update(self._get(Deliverable, deliverable_id), status=status)

    @command(*DELIVERY)
    def share_delivery(self, deliverable_id, client_visible):
        if not isinstance(client_visible, bool):
            raise CommercialError("Görünürlük değeri geçersiz.")
        return self._update(self._get(Deliverable, deliverable_id), client_visible=client_visible)

    @command(*DELIVERY, "member")
    def submit(self, deliverable_id, file_id=None, note="", build_id=None):
        delivery = self._get(Deliverable, deliverable_id)
        evidence = File.objects.filter(pk=file_id, organization_id=self.org, archived_at__isnull=True).first()
        if (file_id is None and build_id is None) or (file_id is not None and (
                evidence is None or (self.actor.role == "member" and evidence.owner_member_id != self.actor.pk))):
            raise PermissionDenied("Bu dosyayı kanıt olarak gönderemezsiniz.")
        return self._create(DeliverableSubmission, deliverable=delivery, submission_no=delivery.current_submission_no+1,
                            evidence_file=evidence, evidence_build_id=build_id, submitted_by_member=self.actor, note=note)

    @command(*TRADE, "client")
    def new_request(self, contract_id, title, description, classification, deliverable_id=None):
        contract = self._get(Contract, contract_id)
        delivery = self._get(Deliverable, deliverable_id) if deliverable_id else None
        if self.actor.role == "client" and (not contract.contractversion_set.filter(status="accepted").exists()
                                            or (delivery and not delivery.client_visible)):
            raise PermissionDenied("Bu ticari kayıt müşteriyle paylaşılmamış.")
        return self._create(ChangeRequest, project=self.project, contract=contract, requester_member=self.actor,
                           title=title, description=description, classification=classification, deliverable=delivery)

    @command(*TRADE)
    def request_status(self, change_request_id, status, reason=""):
        return self._update(self._get(ChangeRequest, change_request_id), status=status, cancellation_reason=reason)

    @command(*TRADE)
    def new_quote(self, change_request_id, currency, fx_rate, fx_date, fx_source, delivery_effect_days=0, zero_price_reason=""):
        req = self._get(ChangeRequest, change_request_id)
        last = req.changequote_set.aggregate(last=Max("version_no"))["last"] or 0
        return self._create(ChangeQuote, change_request=req, version_no=last+1, currency=currency, fx_rate=fx_rate,
                           fx_date=fx_date, fx_source=fx_source, delivery_effect_days=delivery_effect_days,
                           zero_price_reason=zero_price_reason)

    @command(*TRADE)
    def quote_item(self, quote_id, description, quantity, unit_price, effort_minutes):
        return self._create(QuoteItem, quote=self._get(ChangeQuote, quote_id), description=description,
                           quantity=quantity, unit_price=unit_price, effort_minutes=effort_minutes)

    @command(*TRADE)
    def send_quote(self, quote_id):
        return self._update(self._get(ChangeQuote, quote_id), status="sent")

    @command(*TRADE)
    def edit_quote_item(self, item_id, description, quantity, unit_price, effort_minutes):
        return self._update(self._get(QuoteItem, item_id), description=description, quantity=quantity,
                            unit_price=unit_price, effort_minutes=effort_minutes)

    @command("client")
    def decide(self, target, target_id, choice, submission_no=None, comment=""):
        models = {"contract_version": ContractVersion, "change_quote": ChangeQuote, "deliverable": Deliverable}
        if target not in models:
            raise CommercialError("Karar hedefi geçersiz.")
        row = self._get(models[target], target_id)
        return self._create(Decision, actor_member=self.actor, choice=choice, comment=comment,
                           submission_no=submission_no, **{target: row})

    @command(*FINANCE)
    def new_bill(self, deliverable_id, description, net_original, tax_original, currency, fx_rate, fx_date, fx_source,
                 contract_version_id=None, change_quote_id=None, external_ref="", due_date=None):
        return self._create(BillingItem, project=self.project, deliverable=self._get(Deliverable, deliverable_id),
                           description=description, net_original=net_original, tax_original=tax_original, currency=currency,
                           fx_rate=fx_rate, fx_date=fx_date, fx_source=fx_source, external_ref=external_ref, due_date=due_date,
                           contract_version=self._get(ContractVersion, contract_version_id) if contract_version_id else None,
                           change_quote=self._get(ChangeQuote, change_quote_id) if change_quote_id else None)

    @command(*FINANCE)
    def billing_status(self, billing_item_id, status, reason=""):
        return self._update(self._get(BillingItem, billing_item_id), status=status, void_reason=reason)

    @command(*FINANCE)
    def allocate(self, payment_id, billing_item_id, amount):
        return self._create(PaymentAllocation, payment=self._payment(payment_id),
                           billing_item=self._get(BillingItem, billing_item_id), allocated_original=amount)

    @command(*FINANCE)
    def reverse_allocation(self, allocation_id, reason):
        return self._update(self._get(PaymentAllocation, allocation_id), status="reversed", reversal_reason=reason,
                           reversed_by=self.actor, reversed_at=timezone.now())
