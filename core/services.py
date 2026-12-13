from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection

from common.commands import OrganizationCommands
from core.models import Membership, Organization, Party, Project, ProjectMember, Task, User


class ProjectWorkflow(OrganizationCommands):
    roles = ("admin", "project_manager")

    def create_project(self, request_id, *, code, name, kind, manager_id, client_party_id=None,
                       start_date=None, target_date=None, budget_base=None, platforms=(), remaining_estimate_base=None):
        from core.models import Party, ProjectPlatform
        data = dict(code=code,name=name,kind=kind,manager_member_id=manager_id,client_party_id=client_party_id,
                    start_date=start_date,target_date=target_date,budget_base=budget_base)
        if remaining_estimate_base is not None:
            data["remaining_estimate_base"] = remaining_estimate_base
        def create(actor):
            Membership.objects.get(organization_id=self.organization_id,pk=manager_id,active=True,
                                   user__is_active=True,role__in=self.roles)
            if client_party_id:
                Party.objects.get(organization_id=self.organization_id,pk=client_party_id,kind="client",active=True)
            if not code.strip() or not name.strip():
                raise ValidationError("Proje kodu ve adı gerekli.")
            project = Project.objects.create(organization_id=self.organization_id,state="idea",**data)
            ProjectPlatform.objects.bulk_create([ProjectPlatform(organization_id=self.organization_id,
                project=project,platform=platform) for platform in platforms])
            return project,None,{"code":code,"state":"idea"}
        return self.command(("admin",),"core.create_project",request_id,[data,list(platforms)],create)

    def _project(self, actor, project_id):
        rows = Project.objects.filter(organization_id=actor.organization_id)
        if actor.role == "project_manager":
            rows = rows.filter(manager_member=actor)
        project = rows.select_for_update().filter(pk=project_id).first()
        if project is None:
            raise PermissionDenied
        return project

    def transition(self, project_id, state, request_id, *, reason=""):
        def authorize(actor):
            Organization.objects.select_for_update().get(pk=actor.organization_id)
            self._project(actor, project_id)

        def change(actor):
            project = self._project(actor, project_id)
            old = project.state
            if old == state or (old == "completed" and state == "active" and not reason.strip()):
                raise ValidationError("Geçerli bir durum geçişi ve yeniden açmada gerekçe gerekli.")
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_setting('studio.reopen_reason',true)")
                previous, = cursor.fetchone()
                cursor.execute("SELECT set_config('studio.reopen_reason',%s,true)", [reason])
                project.state = state
                project.save(update_fields=["state","updated_at"])
                cursor.execute("SELECT set_config('studio.reopen_reason',%s,true)", [previous or ""])
            return project, {"state": old}, {"state": state, "reason": reason}
        return self.command(self.roles, "core.project_state", request_id, [project_id,state,reason], change, authorize)

    def save_task(self, project_id, request_id, *, task_id=None, **changes):
        if changes.keys() - {"title","owner_member_id","status","priority","estimate_minutes","due_date",
                             "blocked_reason","deliverable_id","change_request_id"}:
            raise ValidationError("Geçersiz görev alanı.")
        def authorize(actor):
            if actor.role == "member":
                if not task_id or changes.keys() - {"status","blocked_reason"} or not Task.objects.filter(
                    pk=task_id,organization_id=self.organization_id,project_id=project_id,owner_member=actor,
                    project__projectmember__member=actor,project__projectmember__project_role="member").exists():
                    raise PermissionDenied
            else:
                self._project(actor, project_id)
        def save(actor):
            project = self._project(actor, project_id)
            if project.state == "archived":
                raise ValidationError("Arşivlenmiş proje yazmaya kapalı.")
            if task_id:
                task = Task.objects.select_for_update().get(organization_id=self.organization_id,project=project,pk=task_id)
                authorize(actor)
            else:
                task = Task(organization_id=self.organization_id,project=project,status="todo",priority="normal")
            before = {"status": task.status} if task_id else None
            for field,value in changes.items():
                setattr(task,field,value)
            if not task.title.strip():
                raise ValidationError("Görev başlığı gerekli.")
            if task.owner_member_id:
                active = Membership.objects.filter(pk=task.owner_member_id,organization_id=self.organization_id,
                                                   active=True,user__is_active=True)
                assigned = ProjectMember.objects.filter(project=project,member_id=task.owner_member_id,
                                                        project_role__in=("member","manager"))
                if not active.exists() or (project.manager_member_id!=task.owner_member_id and not assigned.exists()):
                    raise ValidationError("Görev sorumlusu etkin proje ekibinde olmalı.")
            task.save()
            return task,before,{"status": task.status,"owner": task.owner_member_id}
        return self.command((*self.roles,"member"),"core.task",request_id,[project_id,task_id,changes],save,authorize)


class StudioDirectory(OrganizationCommands):
    def enroll(self, request_id, *, email, full_name, role, client_party_id=None):
        def enroll(actor):
            if role == "client":
                Party.objects.get(pk=client_party_id,organization_id=self.organization_id,kind="client",active=True)
            Organization.objects.select_for_update().get(pk=self.organization_id)
            new_account = False
            try:
                user = User.objects.get_by_natural_key(email)
            except User.DoesNotExist:
                user = User.objects.create_user(email,full_name,is_active=False)
                new_account = True
            member = Membership.objects.create(organization_id=self.organization_id,user=user,
                                               role=role,client_party_id=client_party_id)
            if new_account:
                from integrations.accounts import issue
                issue(user, member, "activate", user.email)
            return member,None,{"role":role}
        return self.command(("admin",),"core.enroll",request_id,[email,full_name,role,client_party_id],enroll)

    def change_membership(self, member_id, request_id, *, role, active, client_party_id=None):
        def change(actor):
            Organization.objects.select_for_update().get(pk=self.organization_id)
            if role == "client":
                Party.objects.get(pk=client_party_id,organization_id=self.organization_id,kind="client",active=True)
            member = Membership.objects.select_for_update().get(pk=member_id,organization_id=self.organization_id)
            if (member.active and member.role == "admin" and (not active or role != "admin")
                and not Membership.objects.filter(organization_id=self.organization_id, role="admin",
                    active=True, user__is_active=True).exclude(pk=member.pk).exists()):
                raise ValidationError("Önce başka bir etkin yönetici atayın.")
            before = {"role":member.role,"active":member.active,"party":member.client_party_id}
            member.role, member.active, member.client_party_id = role, active, client_party_id
            member.save(update_fields=["role","active","client_party","updated_at"])
            return member,before,{"role":role,"active":active,"party":client_party_id}
        return self.command(("admin",),"core.membership",request_id,[member_id,role,active,client_party_id],change)
