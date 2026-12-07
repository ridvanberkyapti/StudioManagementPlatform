"""Server-side scopes for callers that have authenticated the requesting user."""

from django.core.exceptions import PermissionDenied

from core.choices import ProjectRole, Role
from core.models import Membership, Project, ProjectMember, Task


def require_membership(user, organization_id, *, roles=None):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    members = Membership.objects.filter(
        user=user, user__is_active=True, organization_id=organization_id, active=True,
    )
    if roles is not None:
        members = members.filter(role__in=roles)
    try:
        return members.get()
    except Membership.DoesNotExist:
        raise PermissionDenied from None


def _internal_projects(member):
    projects = Project.objects.filter(organization_id=member.organization_id)
    if member.role in (Role.ADMIN, Role.FINANCE, Role.SALES):
        return projects
    if member.role == Role.PROJECT_MANAGER:
        return projects.filter(manager_member=member)
    if member.role == Role.MEMBER:
        return projects.filter(projectmember__member=member, projectmember__project_role=ProjectRole.MEMBER)
    return projects.none()


def project_summaries(user, organization_id):
    member = require_membership(user, organization_id)
    return _internal_projects(member).values("id", "code", "name", "kind", "state")


def accessible_tasks(user, organization_id):
    member = require_membership(user, organization_id)
    tasks = Task.objects.filter(organization_id=organization_id)
    if member.role == Role.ADMIN:
        return tasks
    if member.role == Role.PROJECT_MANAGER:
        return tasks.filter(project__manager_member=member)
    if member.role == Role.MEMBER:
        return tasks.filter(project__in=_internal_projects(member), owner_member=member)
    return tasks.none()


def client_project_ids(user, organization_id, *, for_approval=False):
    """Scope for shared content. Callers must also filter its client_visible flag."""
    member = require_membership(user, organization_id, roles=[Role.CLIENT])
    roles = [ProjectRole.CLIENT_APPROVER]
    if not for_approval:
        roles.append(ProjectRole.CLIENT_VIEWER)
    return ProjectMember.objects.filter(
        organization_id=organization_id, member=member, project_role__in=roles,
        project__client_party_id=member.client_party_id,
    ).values_list("project_id", flat=True)


def financial_projects(user, organization_id):
    member = require_membership(user, organization_id)
    projects = Project.objects.filter(organization_id=organization_id)
    if member.role in (Role.ADMIN, Role.FINANCE):
        return projects
    if member.role == Role.PROJECT_MANAGER:
        return projects.filter(manager_member=member, projectmember__member=member,
                               projectmember__project_role=ProjectRole.MANAGER,
                               projectmember__finance_access=True)
    return projects.none()
