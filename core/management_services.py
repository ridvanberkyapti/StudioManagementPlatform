"""Audited commands for the directory and project setup screens."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import PermissionDenied, ValidationError

from common.commands import OrganizationCommands
from core.choices import Platform, ProjectKind, ProjectRole, ThemePreset
from core.models import Membership, Organization, Party, ProjectMember, ProjectPlatform
from core.services import ProjectWorkflow


class OrganizationSettings(OrganizationCommands):
    def save(self, key, *, name, base_currency, timezone, theme_preset="", create=False):
        def authorize(actor):
            if create and not self.user.is_superuser:
                raise PermissionDenied

        def change(actor):
            try:
                ZoneInfo(timezone)
            except (ZoneInfoNotFoundError, ValueError):
                raise ValidationError("Geçerli bir IANA saat dilimi girin.") from None
            if theme_preset and theme_preset not in ThemePreset.values:
                raise ValidationError("Geçerli bir stüdyo tema ön ayarı seçin.")
            if create:
                preset = theme_preset or ThemePreset.PIKSEL
                data = dict(name=name, base_currency=base_currency, timezone=timezone, theme_preset=preset)
                studio = Organization.objects.create(**data)
                Membership.objects.create(organization=studio, user=actor.user, role="admin")
                return studio, None, data
            studio = Organization.objects.select_for_update().get(pk=actor.organization_id)
            if studio.currency_locked_at and base_currency != studio.base_currency:
                raise ValidationError("Mali kayıtlar nedeniyle temel para birimi kilitli.")
            preset = theme_preset or studio.theme_preset
            data = dict(name=name, base_currency=base_currency, timezone=timezone, theme_preset=preset)
            old = {k:getattr(studio,k) for k in data}
            for field,value in data.items():
                setattr(studio,field,value)
            studio.save(update_fields=[*data,"updated_at"])
            return studio, old, data
        action = "core.new_studio" if create else "core.edit_studio"
        return self.command(("admin",), action, key, [name,base_currency,timezone,theme_preset or ""], change, authorize)


class ProjectSetup(ProjectWorkflow):
    def edit_schedule(self, pk, key, *, name, start_date, target_date):
        def change(actor):
            project = self._open(actor,pk)
            fields = dict(name=name,start_date=start_date,target_date=target_date)
            before = {field:getattr(project,field) for field in fields}
            for field,value in fields.items():
                setattr(project,field,value)
            project.save(update_fields=[*fields,"updated_at"])
            return project,before,fields
        return self.command(("project_manager",),"core.project_schedule",key,[pk,name,start_date,target_date],
                            change,lambda actor:self._open(actor,pk))

    def _open(self, actor, pk):
        project = self._project(actor, pk)
        if project.state == "archived":
            raise PermissionDenied("Arşivlenmiş proje salt okunur.")
        return project

    def edit(self, pk, key, *, code, name, kind, manager_id, client_party_id, start_date,
             target_date, budget_base, remaining_estimate_base):
        data = dict(code=code,name=name,kind=kind,manager_member_id=manager_id,client_party_id=client_party_id,
                    start_date=start_date,target_date=target_date,budget_base=budget_base,
                    remaining_estimate_base=remaining_estimate_base)
        def change(actor):
            project = self._open(actor, pk)
            Membership.objects.get(pk=manager_id, organization_id=self.organization_id, role__in=self.roles,
                                   active=True, user__is_active=True)
            if client_party_id:
                Party.objects.get(pk=client_party_id,organization_id=self.organization_id,kind="client",active=True)
            if kind not in ProjectKind.values or (kind=="client_codev" and not client_party_id):
                raise ValidationError("Müşteri projesi için firma seçin.")
            old = {k:getattr(project,k) for k in data}
            for field,value in data.items():
                setattr(project,field,value)
            project.save(update_fields=[*data,"updated_at"])
            return project, old, data
        return self.command(("admin",), "core.edit_project", key, [pk,data], change, lambda a:self._open(a,pk))

    def assign(self, pk, key, member_id, project_role, finance_access, *, assignment=None):
        # A project manager cannot award their own financial permission.
        def change(actor):
            project = self._open(actor, pk)
            target = Membership.objects.get(pk=member_id,organization=project.organization_id,active=True,user__is_active=True)
            customer = project_role in ("client_viewer","client_approver")
            if (project_role not in ProjectRole.values or customer != (target.role=="client")
                or target.role=="tester" or (customer and target.client_party_id!=project.client_party_id)
                or (project_role=="manager" and target.role not in self.roles)
                or (finance_access and (project_role!="manager" or target.role!="project_manager"))):
                raise ValidationError("Organizasyon rolü, firma ve proje yetkisi birbiriyle uyumlu olmalı.")
            data = {"project_role":project_role,"finance_access":finance_access}
            if assignment:
                row = ProjectMember.objects.select_for_update().get(pk=assignment,project=project,member=target)
                before = {"project_role":row.project_role,"finance_access":row.finance_access}
                row.project_role, row.finance_access = project_role, finance_access
                row.save(update_fields=["project_role","finance_access","updated_at"])
            else:
                row = ProjectMember.objects.create(organization_id=actor.organization_id,project=project,member=target,**data)
                before = None
            return row,before,data
        return self.command(("admin",),"core.assign_project",key,[pk,member_id,project_role,finance_access,assignment],
                            change,lambda a:self._open(a,pk))

    def platforms(self, pk, key, platforms):
        def change(actor):
            project = self._open(actor, pk)
            values = set(platforms)
            if values.difference(Platform.values) or len(values)!=len(platforms):
                raise ValidationError("Platform seçimi geçersiz.")
            existing = ProjectPlatform.objects.filter(project=project)
            before = set(existing.values_list("platform",flat=True))
            existing.exclude(platform__in=values).delete()
            ProjectPlatform.objects.bulk_create([ProjectPlatform(organization_id=actor.organization_id,
                project=project,platform=v) for v in sorted(values-before)])
            return project, {"platforms":sorted(before)}, {"platforms":sorted(values)}
        return self.command(self.roles,"core.platforms",key,[pk,sorted(platforms)],change,lambda a:self._open(a,pk))
