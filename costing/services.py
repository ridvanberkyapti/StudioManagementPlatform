"""Costing entry points. Callers pass the authenticated user, never an actor selected by a client."""

from contextlib import contextmanager

from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from common.models import IdempotencyRecord, Notification
from common.services import notification_target
from core.access import financial_projects, require_membership
from core.choices import ProjectRole, Role
from core.models import Membership, Project, ProjectMember, Task
from costing.models import Allocation, CapacityWeek, CostRate, Expense, TimeEntry, TimeStatus


class CostingError(ValueError):
    def __init__(self, message, sqlstate=None):
        self.sqlstate = sqlstate
        super().__init__(message)


@contextmanager
def write_transaction():
    try:
        with transaction.atomic():
            yield
    except DatabaseError as exc:
        state = getattr(exc.__cause__, "sqlstate", None)
        if state == "42501":
            raise PermissionDenied from exc
        messages = {
            "23P01": "Üyenin maliyet tarifeleri çakışıyor.",
            "23503": "Bağlantılı kayıt organizasyon veya proje ile uyumsuz.",
            "23505": "Aynı anahtarla bir kayıt zaten mevcut.",
            "23502": "Zorunlu bir alan eksik.",
            "22003": "Sayısal değer izin verilen aralığı aşıyor.",
        }
        if state in messages:
            raise CostingError(messages[state], state) from exc
        if state in ("23514", "22023"):
            diag = exc.__cause__.diag
            message = "Alan değeri veri kısıtına uymuyor." if diag.constraint_name else diag.message_primary
            raise CostingError(message, state) from exc
        raise


def _project(actor, project_id):
    try:
        return Project.objects.get(pk=project_id, organization_id=actor.organization_id)
    except Project.DoesNotExist:
        raise PermissionDenied from None


def _writable(project):
    if project.state == "archived":
        raise CostingError("Arşivlenmiş projeye yazılamaz.")


def _manager(actor, project):
    return actor.role == Role.ADMIN or (actor.role == Role.PROJECT_MANAGER and project.manager_member_id == actor.id)


def _assigned(member, project):
    return project.manager_member_id == member.pk or ProjectMember.objects.filter(
        project=project, member=member, project_role__in=(ProjectRole.MEMBER, ProjectRole.MANAGER),
    ).exists()


def _staff(org, member_id):
    try:
        return Membership.objects.get(pk=member_id, organization_id=org, active=True, user__is_active=True,
                                      role__in=(Role.MEMBER, Role.ADMIN, Role.FINANCE, Role.PROJECT_MANAGER, Role.SALES))
    except Membership.DoesNotExist:
        raise PermissionDenied from None


def set_rate(user, org, member_id, valid_from, valid_to, hourly_base, *, rate_id=None):
    require_membership(user, org, roles=[Role.ADMIN, Role.FINANCE])
    member = _staff(org, member_id)
    with write_transaction():
        if rate_id is None:
            return CostRate.objects.create(organization_id=org, member=member, valid_from=valid_from,
                                           valid_to=valid_to, hourly_base=hourly_base)
        rate = CostRate.objects.select_for_update().get(pk=rate_id, organization_id=org, member=member)
        rate.valid_from, rate.valid_to, rate.hourly_base = valid_from, valid_to, hourly_base
        rate.save()
        return rate


def rates_for_member(user, org, member_id, *, project_id=None):
    actor = require_membership(user, org)
    if actor.role not in (Role.ADMIN, Role.FINANCE):
        if not project_id or actor.role != Role.PROJECT_MANAGER:
            raise PermissionDenied
        project = financial_projects(user, org).filter(pk=project_id).first()
        if not project or not _assigned(_staff(org, member_id), project):
            raise PermissionDenied
    return CostRate.objects.filter(member_id=member_id, organization_id=org).order_by("valid_from")


def _own_project(user, org, project_id):
    actor = require_membership(user, org, roles=[Role.ADMIN, Role.PROJECT_MANAGER, Role.MEMBER])
    project = _project(actor, project_id)
    if not (_manager(actor, project) or (actor.role == Role.MEMBER and _assigned(actor, project))):
        raise PermissionDenied
    return actor, project


def own_time_entries(user, org, project_id):
    actor, project = _own_project(user, org, project_id)
    return TimeEntry.objects.filter(member=actor, project=project, organization_id=org).values(
        "id", "work_date", "minutes", "note", "task_id", "status", "return_reason",
    )


def save_time(user, org, project_id, work_date, minutes, *, task_id=None, note=None, entry_id=None):
    actor, project = _own_project(user, org, project_id)
    _writable(project)
    if task_id and not Task.objects.filter(pk=task_id, organization_id=org, project=project).exists():
        raise CostingError("Görev aynı projeye ait olmalıdır.")
    with write_transaction():
        if entry_id:
            entry = TimeEntry.objects.select_for_update().get(pk=entry_id, organization_id=org, member=actor, project=project)
            if entry.status not in (TimeStatus.DRAFT, TimeStatus.RETURNED):
                raise CostingError("Yalnız taslak veya iade edilmiş çalışma düzenlenebilir.")
        else:
            entry = TimeEntry(organization_id=org, member=actor, project=project)
        entry.work_date, entry.minutes, entry.task_id, entry.note = work_date, minutes, task_id, note
        entry.status = TimeStatus.DRAFT
        entry.return_reason = None
        entry.save()
        return entry.id


def submit_time(user, org, project_id, entry_id):
    actor, project = _own_project(user, org, project_id)
    _writable(project)
    with write_transaction():
        changed = TimeEntry.objects.filter(pk=entry_id, organization_id=org, member=actor, project=project,
                                           status__in=[TimeStatus.DRAFT, TimeStatus.RETURNED]).update(
            status=TimeStatus.SUBMITTED, return_reason=None, updated_at=timezone.now())
        if not changed:
            raise CostingError("Gönderilebilir çalışma bulunamadı.")


def save_expense(user, org, project_id, *, expense_type, incurred_on, description, currency,
                 amount_original, fx_rate, fx_date, fx_source, document_ref=None, expense_id=None):
    actor = require_membership(user, org)
    project = _project(actor, project_id)
    if not (_manager(actor, project) or actor.role == Role.FINANCE):
        raise PermissionDenied
    _writable(project)
    with write_transaction():
        fields = dict(expense_type=expense_type, incurred_on=incurred_on,
            description=description, currency=currency, amount_original=amount_original, fx_rate=fx_rate,
            fx_date=fx_date, fx_source=fx_source, document_ref=document_ref,
        )
        if expense_id is None:
            return Expense.objects.create(organization_id=org, project=project, **fields).pk
        updated = Expense.objects.filter(pk=expense_id, organization_id=org, project=project, status="draft").update(
            **fields, updated_at=timezone.now(),
        )
        if not updated:
            raise CostingError("Düzenlenebilir taslak gider bulunamadı.")
        return expense_id


def decide(user, org, target_id, action, request_id, *, reason=None, corrected_minutes=None):
    """Time approve/return/correct and expense approve/void share the SQL decision transaction."""
    actor = require_membership(user, org)
    if action in ("time.approve", "time.return", "time.correct"):
        model = TimeEntry
    elif action in ("expense.approve", "expense.void"):
        model = Expense
    else:
        raise CostingError("Bilinmeyen karar.")
    target = model.objects.filter(organization_id=org, pk=target_id).select_related("project").first()
    if not target or (model == TimeEntry and not _manager(actor, target.project)) or (
        model == Expense and actor.role not in (Role.ADMIN, Role.FINANCE)
    ):
        raise PermissionDenied
    if (action != "time.correct" and corrected_minutes is not None) or (action.endswith(".approve") and reason is not None):
        raise CostingError("Bu karar için beklenmeyen alan.")
    with write_transaction(), connection.cursor() as cursor:
        if action == "time.approve":
            cursor.execute("CALL costing_approve_time(%s,%s,%s,%s)", [org, actor.pk, target_id, request_id])
        else:
            cursor.execute("""
                INSERT INTO costing_decisions(org,actor,target,action,request_key,reason,corrected_minutes)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, [org, actor.pk, target_id, action, request_id, reason, corrected_minutes])
        result = IdempotencyRecord.objects.get(actor_member=actor, action=action, request_id=request_id).response_json
        if action in ("time.approve", "time.return"):
            # A replay also retries a previously interrupted post-commit delivery.
            def notify():
                Notification.objects.get_or_create(
                    recipient_member_id=target.member_id, event_key=f"costing:{result['event_id']}",
                    defaults={"organization_id": org, **notification_target(org),
                              "message": "Çalışmanız onaylandı." if action == "time.approve" else "Çalışmanız iade edildi."},
                )
            transaction.on_commit(notify)
        return result


def set_capacity(user, org, member_id, week_start, available_hours):
    require_membership(user, org, roles=[Role.ADMIN])
    member = _staff(org, member_id)
    with write_transaction():
        return CapacityWeek.objects.update_or_create(
            organization_id=org, member=member, week_start=week_start, defaults={"available_hours": available_hours},
        )[0]


def set_allocation(user, org, member_id, project_id, week_start, planned_hours, *, reason=None):
    actor = require_membership(user, org)
    project = _project(actor, project_id)
    member = _staff(org, member_id)
    if not _manager(actor, project) or not _assigned(member, project):
        raise PermissionDenied
    _writable(project)
    with write_transaction():
        return Allocation.objects.update_or_create(
            organization_id=org, member=member, project=project, week_start=week_start,
            defaults={"planned_hours": planned_hours, "override_reason": reason, "override_by": actor if reason else None},
        )[0]
