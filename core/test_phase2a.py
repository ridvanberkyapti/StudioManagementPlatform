from io import StringIO
from unittest.mock import Mock
from uuid import uuid4

from django.apps import apps
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from common.models import AuditEvent, File, IdempotencyRecord, Notification
from common.services import PayloadConflict, audit_history, execute_once
from core.access import accessible_tasks, client_project_ids, financial_projects, project_summaries, require_membership
from core.choices import Role
from core.management.commands.seed_demo import demo_id
from core.models import Contact, Membership, Organization, Party, Project, ProjectMember, ProjectPlatform, Task


class Phase2ATests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.org = Organization.objects.get(pk=demo_id("org"))
        cls.party = Party.objects.get(pk=demo_id("party"))
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.actors = {m.role: m for m in Membership.objects.select_related("user").filter(organization=cls.org)}
        cls.other = Organization.objects.create(name="Test B", base_currency="TRY", timezone="UTC")
        cls.other_party = Party.objects.create(organization=cls.other, name="Test B", kind="client")
        cls.other_member = Membership.objects.create(organization=cls.other, user=cls.actors["member"].user, role="admin")
        cls.other_project = Project.objects.create(
            organization=cls.other, code=cls.project.code, name="B", kind="owned_mobile",
            state="idea", manager_member=cls.other_member,
        )

    def fails_constraint(self, name, write):
        with self.assertRaises(IntegrityError) as error, transaction.atomic():
            write()
        self.assertEqual(error.exception.__cause__.diag.constraint_name, name)

    def test_seed_replay_and_synthetic_accounts(self):
        models = [*apps.get_app_config("core").get_models(), *apps.get_app_config("common").get_models()]
        before = {m: m.objects.count() for m in models}
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(before, {m: m.objects.count() for m in models})
        self.assertTrue(all(not m.user.has_usable_password() for m in self.actors.values()))
        self.assertEqual(set(self.actors), set(Role.values))

    def test_unique_keys(self):
        for model, fields, name in [
            (Membership, {"user": self.actors["member"].user, "role": "member"}, "membership_org_user_uq"),
            (Project, {"code": self.project.code, "manager_member": self.actors["admin"], "kind": "owned_steam",
                       "state": "idea", "name": "Example"}, "project_org_code_uq"),
            (ProjectPlatform, {"project": self.project, "platform": "web"}, "project_platform_uq"),
            (ProjectMember, {"project": self.project, "member": self.actors["member"], "project_role": "member"}, "project_member_uq"),
            (Notification, {"recipient_member": self.actors["member"], "event_key": "demo.task",
                            "message": "test", "target_path": "/"}, "notification_recipient_event_uq"),
            (IdempotencyRecord, {"actor_member": self.actors["admin"], "action": "demo.seed", "request_id": "demo-2a",
                                 "payload_hash": "a"*64, "response_json": {}}, "idempotency_request_uq"),
        ]:
            with self.subTest(model=model):
                self.fails_constraint(name, lambda: model.objects.create(organization=self.org, **fields))
        Notification.objects.create(organization=self.org, recipient_member=self.actors["admin"],
                                    event_key="demo.task", message="test", target_path="/")

    def test_each_scoped_fk(self):
        # Insert a fresh child so that append-only triggers and other unique keys do not mask the FK.
        manager = self.actors["admin"]
        new_user = type(manager.user).objects.create_user("test@example.invalid", "Test")
        for model, column, foreign, valid in [
            (Membership, "client_party", self.other_party, {"role": "client", "user": new_user}),
            (Contact, "party", self.other_party, {"name": "Test"}),
            (Project, "manager_member", self.other_member, {"kind": "owned_steam", "state": "idea", "code": "NEW", "name": "Test"}),
            (Project, "client_party", self.other_party, {"manager_member": manager, "kind": "client_codev", "state": "idea", "code": "NEW", "name": "Test"}),
            (ProjectMember, "member", self.other_member, {"project": self.project, "project_role": "member"}),
            (ProjectMember, "project", self.other_project, {"member": manager, "project_role": "member"}),
            (ProjectPlatform, "project", self.other_project, {"platform": "steam"}),
            (Task, "owner_member", self.other_member, {"project": self.project, "title": "T", "status": "todo", "priority": "low"}),
            (Task, "project", self.other_project, {"title": "T", "status": "todo", "priority": "low"}),
            (File, "owner_member", self.other_member, {"name": "F", "kind": "doc", "visibility": "internal", "external_url": "https://example.invalid/f"}),
            (AuditEvent, "actor_member", self.other_member, {"action": "test", "entity_type": "task", "entity_id": uuid4(), "request_id": "1"}),
            (Notification, "recipient_member", self.other_member, {"event_key": "key", "message": "msg", "target_path": "/"}),
            (IdempotencyRecord, "actor_member", self.other_member, {"action": "new", "request_id": "1", "payload_hash": "a"*64, "response_json": {}}),
        ]:
            name = f"{model._meta.db_table}_{column}_org_fk"
            with self.subTest(constraint=name):
                self.fails_constraint(name, lambda: model.objects.create(
                    organization=self.org, **valid, **{column: foreign},
                ))

    def test_controlled_values_and_conditions(self):
        for model, key, update, constraint in [
            (Party, "party", {"kind": "bad"}, "party_kind_ck"),
            (Membership, "member/member", {"role": "bad"}, "membership_role_ck"),
            (Membership, "member/client", {"client_party": None}, "membership_client_party_ck"),
            (Project, "project", {"kind": "bad"}, "project_kind_ck"),
            (Project, "project", {"state": "bad"}, "project_state_ck"),
            (Project, "project", {"client_party": None}, "project_client_party_ck"),
            (Project, "project", {"budget_base": -1}, "project_budget_ck"),
            (Project, "project", {"remaining_estimate_base": -1}, "project_estimate_ck"),
            (ProjectPlatform, "platform", {"platform": "bad"}, "project_platform_ck"),
            (ProjectMember, "assignment/member", {"project_role": "bad"}, "project_role_ck"),
            (Task, "task", {"status": "bad"}, "task_status_ck"),
            (Task, "task", {"priority": "bad"}, "task_priority_ck"),
            (Task, "task", {"status": "blocked", "blocked_reason": "   "}, "task_blocked_reason_ck"),
            (Task, "task", {"status": "blocked", "blocked_reason": None}, "task_blocked_reason_ck"),
            (File, "file", {"visibility": "all"}, "file_visibility_ck"),
            (File, "file", {"external_url": "https://user:secret@example.invalid"}, "file_public_url_ck"),
            (File, "file", {"external_url": "https://example.invalid/?token=test"}, "file_public_url_ck"),
        ]:
            with self.subTest(constraint=constraint):
                self.fails_constraint(constraint, lambda: model.objects.filter(pk=demo_id(key)).update(**update))
        self.assertEqual(Task.objects.filter(pk=demo_id("task")).update(status="blocked", blocked_reason="Onay bekliyor"), 1)
        self.assertIsNone(self.project.budget_base)
        self.assertEqual(Project.objects.filter(pk=self.project.pk).update(budget_base=0), 1)
        self.assertTrue(Contact.objects.filter(party=self.party, email=None, linked_user=None).exists())

    def test_client_assignment_consistent_in_both_directions(self):
        assigned = ProjectMember.objects.filter(pk=demo_id("assignment/member"))
        for role in ["client_viewer", "client_approver"]:
            self.fails_constraint("project_member_client_role_fk", lambda: assigned.update(project_role=role))
        self.fails_constraint("project_member_client_role_fk", lambda: Membership.objects.filter(
            pk=self.actors["client"].pk).update(role="sales"))

    def test_protected_references(self):
        with self.assertRaises(ProtectedError):
            self.party.delete()
        with self.assertRaises(ProtectedError):
            self.actors["admin"].delete()

    def test_postgres_common_columns_and_nullability(self):
        optional = {
            "memberships": {"client_party_id"}, "parties": {"website", "tax_ref"},
            "contacts": {"email", "phone", "linked_user_id"},
            "projects": {"client_party_id", "start_date", "target_date", "budget_base", "remaining_estimate_base"},
            "project_members": {"required_org_role"}, "project_platforms": set(),
            "tasks": {"owner_member_id", "estimate_minutes", "due_date", "blocked_reason", "deliverable_id", "change_request_id"},
            "files": {"version_ref", "archived_at", "project_id"},
            "audit_events": {"actor_member_id", "before_json", "after_json", "reason"},
            "notifications": {"read_at"}, "idempotency_records": set(),
        }
        with connection.cursor() as cursor:
            for table, nullable in optional.items():
                with self.subTest(table=table):
                    cursor.execute("""
                        SELECT column_name, data_type, is_nullable, numeric_precision, numeric_scale
                        FROM information_schema.columns WHERE table_schema='public' AND table_name=%s
                    """, [table])
                    columns = {name: (kind, null, digits, scale) for name, kind, null, digits, scale in cursor}
                    self.assertEqual({name for name, col in columns.items() if col[1] == "YES"}, nullable)
                    for key in ("id", "organization_id"):
                        self.assertEqual(columns[key][0], "uuid")
                    for key in ("created_at", "updated_at"):
                        self.assertEqual(columns[key][0], "timestamp with time zone")
                    if table == "projects":
                        for key in ("budget_base", "remaining_estimate_base"):
                            self.assertEqual(columns[key], ("numeric", "YES", 18, 2))

    def test_audit_is_append_only_even_in_sql(self):
        event = AuditEvent.objects.create(organization=self.org, action="system", entity_type="project",
                                         entity_id=self.project.pk, request_id="system")
        # TestCase wraps inserts in one transaction. Drain deferred FK checks before TRUNCATE.
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        for statement in ["UPDATE audit_events SET reason='changed'", "DELETE FROM audit_events", "TRUNCATE audit_events"]:
            with self.subTest(sql=statement), self.assertRaises(IntegrityError) as error, transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(statement)
            self.assertEqual(error.exception.__cause__.sqlstate, "23514")
        event.refresh_from_db()
        self.assertIsNone(event.reason)

    def test_idempotency_replay_conflict_and_rollback(self):
        args = dict(actor=self.actors["admin"], action="test", request_id="key")
        callback = Mock(return_value={"ok": True})
        result = execute_once(**args, payload={"a": 1, "b": 2}, operation=callback)
        self.assertEqual(result, execute_once(**args, payload={"b": 2, "a": 1}, operation=callback))
        with self.assertRaises(PayloadConflict):
            execute_once(**args, payload={}, operation=callback)
        callback.assert_called_once()
        def failing_operation():
            Task.objects.filter(pk=demo_id("task")).update(title="rolled back")
            raise ValueError
        with self.assertRaises(ValueError):
            execute_once(**dict(args, request_id="retry"), payload={}, operation=failing_operation)
        self.assertFalse(Task.objects.filter(title="rolled back").exists())
        self.assertEqual(execute_once(**dict(args, request_id="retry"), payload={}, operation=callback), result)

    def test_scoped_access_matrix(self):
        for role, member in self.actors.items():
            with self.subTest(role=role):
                projects = list(project_summaries(member.user, self.org.pk))
                self.assertEqual([p["id"] for p in projects], [] if role in ("client", "tester") else [self.project.pk])
                self.assertTrue(all("budget_base" not in p for p in projects))
                self.assertEqual(accessible_tasks(member.user, self.org.pk).count(),
                                 int(role in ("admin", "project_manager", "member")))
                self.assertEqual(financial_projects(member.user, self.org.pk).count(), int(role in ("admin", "finance")))
                if role in ("admin", "finance"):
                    self.assertEqual(audit_history(member.user, self.org.pk, "task", demo_id("task")).count(), 1)
                else:
                    with self.assertRaises(PermissionDenied):
                        audit_history(member.user, self.org.pk, "task", demo_id("task"))
        ProjectMember.objects.filter(pk=demo_id("assignment/project_manager")).update(finance_access=True)
        self.assertEqual(financial_projects(self.actors["project_manager"].user, self.org.pk).get(), self.project)
        ProjectMember.objects.filter(pk=demo_id("assignment/member")).delete()
        self.assertFalse(accessible_tasks(self.actors["member"].user, self.org.pk).exists())
        self.assertFalse(project_summaries(self.actors["member"].user, self.org.pk).exists())

    def test_client_and_inactive_memberships(self):
        client = self.actors["client"]
        self.assertEqual(list(client_project_ids(client.user, self.org.pk)), [self.project.pk])
        self.assertFalse(client_project_ids(client.user, self.org.pk, for_approval=True).exists())
        ProjectMember.objects.filter(pk=demo_id("assignment/client")).update(project_role="client_approver")
        self.assertTrue(client_project_ids(client.user, self.org.pk, for_approval=True).exists())
        party = Party.objects.create(organization=self.org, name="Test C", kind="client")
        Project.objects.filter(pk=self.project.pk).update(client_party=party)
        self.assertFalse(client_project_ids(client.user, self.org.pk).exists())
        with self.assertRaises(PermissionDenied):
            require_membership(client.user, self.other.pk)
        Membership.objects.filter(pk=client.pk).update(active=False)
        with self.assertRaises(PermissionDenied):
            project_summaries(client.user, self.org.pk)
        # The same account is a member in A and an admin in B.
        user = self.other_member.user
        self.assertEqual(require_membership(user, self.other.pk).role, Role.ADMIN)
        with self.assertRaises(PermissionDenied):
            require_membership(user, self.org.pk, roles=[Role.ADMIN])
        self.assertEqual(list(project_summaries(user, self.other.pk))[0]["id"], self.other_project.pk)
        type(user).objects.filter(pk=user.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            require_membership(user, self.other.pk)
