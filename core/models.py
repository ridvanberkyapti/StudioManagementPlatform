from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower

from common.models import OrganizationScopedModel, TimestampedModel
from core.choices import (
    PartyKind, Platform, Priority, ProjectKind, ProjectRole, ProjectState, Role, TaskStatus,
    ThemePreset,
)


class Organization(TimestampedModel):
    name = models.CharField(max_length=255)
    base_currency = models.CharField(max_length=3)
    currency_locked_at = models.DateTimeField(null=True, editable=False)
    timezone = models.CharField(max_length=64)
    theme_preset = models.CharField(
        max_length=24, choices=ThemePreset, default=ThemePreset.PIKSEL
    )

    class Meta:
        db_table = "organizations"

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    def _by_email(self, email):
        return self.alias(email_key=Lower("email")).filter(email_key=Lower(models.Value(email)))

    def get_by_natural_key(self, username):
        return self._by_email(username).get()

    async def aget_by_natural_key(self, username):
        return await self._by_email(username).aget()

    def create_user(self, email, full_name, password=None, **extra_fields):
        if not email or not full_name.strip():
            raise ValueError("E-posta ve ad soyad gereklidir.")
        user = self.model(email=self.normalize_email(email), full_name=full_name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name, password, **extra_fields):
        extra_fields.setdefault("is_superuser", True)
        if extra_fields["is_superuser"] is not True:
            raise ValueError("Süper kullanıcı için is_superuser=True gereklidir.")
        return self.create_user(email, full_name, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, TimestampedModel):
    full_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128, db_column="password_hash")
    is_active = models.BooleanField(default=True)
    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "users"
        constraints = [
            models.UniqueConstraint(Lower("email"), name="users_email_lower_unique"),
        ]

    def __str__(self):
        return self.email


class Party(OrganizationScopedModel):
    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=16, choices=PartyKind)
    website = models.URLField(blank=True, null=True)
    tax_ref = models.CharField(max_length=128, blank=True, null=True)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = "parties"
        constraints = [
            models.UniqueConstraint(fields=["organization", "id"], name="party_org_id_uq"),
            models.CheckConstraint(condition=models.Q(kind__in=PartyKind.values), name="party_kind_ck"),
        ]


class Membership(OrganizationScopedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    role = models.CharField(max_length=20, choices=Role)
    client_party = models.ForeignKey(Party, on_delete=models.PROTECT, blank=True, null=True)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = "memberships"
        constraints = [
            models.UniqueConstraint(fields=["organization", "id"], name="membership_org_id_uq"),
            models.UniqueConstraint(fields=["organization", "user"], name="membership_org_user_uq"),
            models.UniqueConstraint(fields=["id", "role"], name="membership_id_role_uq"),
            models.CheckConstraint(condition=models.Q(role__in=Role.values), name="membership_role_ck"),
            models.CheckConstraint(
                condition=~models.Q(role=Role.CLIENT) | models.Q(client_party__isnull=False),
                name="membership_client_party_ck",
            ),
        ]


class Contact(OrganizationScopedModel):
    party = models.ForeignKey(Party, on_delete=models.PROTECT)
    name = models.CharField(max_length=255)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=64, blank=True, null=True)
    linked_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, blank=True, null=True)

    class Meta:
        db_table = "contacts"


class Project(OrganizationScopedModel):
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=20, choices=ProjectKind)
    state = models.CharField(max_length=16, choices=ProjectState)
    manager_member = models.ForeignKey(Membership, on_delete=models.PROTECT)
    client_party = models.ForeignKey(Party, on_delete=models.PROTECT, blank=True, null=True)
    start_date = models.DateField(blank=True, null=True)
    target_date = models.DateField(blank=True, null=True)
    budget_base = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    remaining_estimate_base = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)

    class Meta:
        db_table = "projects"
        constraints = [
            models.UniqueConstraint(fields=["organization", "id"], name="project_org_id_uq"),
            models.UniqueConstraint(fields=["organization", "code"], name="project_org_code_uq"),
            models.CheckConstraint(condition=models.Q(kind__in=ProjectKind.values), name="project_kind_ck"),
            models.CheckConstraint(condition=models.Q(state__in=ProjectState.values), name="project_state_ck"),
            models.CheckConstraint(
                condition=~models.Q(kind=ProjectKind.CLIENT_CODEV) | models.Q(client_party__isnull=False),
                name="project_client_party_ck",
            ),
            models.CheckConstraint(condition=models.Q(budget_base__gte=0), name="project_budget_ck"),
            models.CheckConstraint(condition=models.Q(remaining_estimate_base__gte=0), name="project_estimate_ck"),
        ]


class ProjectPlatform(OrganizationScopedModel):
    project = models.ForeignKey(Project, on_delete=models.PROTECT)
    platform = models.CharField(max_length=16, choices=Platform)

    class Meta:
        db_table = "project_platforms"
        constraints = [
            models.UniqueConstraint(fields=["project", "platform"], name="project_platform_uq"),
            models.CheckConstraint(condition=models.Q(platform__in=Platform.values), name="project_platform_ck"),
        ]


class ProjectMember(OrganizationScopedModel):
    project = models.ForeignKey(Project, on_delete=models.PROTECT)
    member = models.ForeignKey(Membership, on_delete=models.PROTECT)
    project_role = models.CharField(max_length=20, choices=ProjectRole)
    finance_access = models.BooleanField(default=False)
    # A composite FK uses this discriminator for client-only assignments (FR-20).
    required_org_role = models.GeneratedField(
        expression=models.Case(
            models.When(project_role__in=[ProjectRole.CLIENT_VIEWER, ProjectRole.CLIENT_APPROVER],
                        then=models.Value(Role.CLIENT.value)),
            default=models.Value(None),
        ),
        output_field=models.CharField(max_length=20),
        db_persist=True,
        null=True,
    )

    class Meta:
        db_table = "project_members"
        constraints = [
            models.UniqueConstraint(fields=["project", "member"], name="project_member_uq"),
            models.CheckConstraint(condition=models.Q(project_role__in=ProjectRole.values), name="project_role_ck"),
        ]


class Task(OrganizationScopedModel):
    deliverable = models.ForeignKey("contracts.Deliverable", on_delete=models.PROTECT, null=True, blank=True)
    change_request = models.ForeignKey("contracts.ChangeRequest", on_delete=models.PROTECT, null=True, blank=True)
    project = models.ForeignKey(Project, on_delete=models.PROTECT)
    title = models.CharField(max_length=255)
    owner_member = models.ForeignKey(Membership, on_delete=models.PROTECT, blank=True, null=True)
    status = models.CharField(max_length=16, choices=TaskStatus)
    priority = models.CharField(max_length=16, choices=Priority)
    estimate_minutes = models.PositiveIntegerField(blank=True, null=True)
    due_date = models.DateField(blank=True, null=True)
    blocked_reason = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "tasks"
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=TaskStatus.values), name="task_status_ck"),
            models.CheckConstraint(condition=models.Q(priority__in=Priority.values), name="task_priority_ck"),
            models.CheckConstraint(
                condition=~models.Q(status=TaskStatus.BLOCKED) | (
                    models.Q(blocked_reason__isnull=False) & models.Q(blocked_reason__regex=r"\S")
                ),
                name="task_blocked_reason_ck",
            ),
        ]
