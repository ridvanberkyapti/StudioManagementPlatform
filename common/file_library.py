"""Metadata-only files. External readers inherit the live evidence scopes."""
import re
from urllib.parse import unquote, urlsplit

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import URLValidator
from django.db.models import Q
from django.utils import timezone

from common.commands import OrganizationCommands
from common.models import File
from contracts.models import DeliverableSubmission
from contracts.queries import client_visible_evidence, license_file_ids
from core.access import client_project_ids, project_summaries
from core.models import Project
from qa.models import TestParticipant

WRITERS = ("admin","project_manager","member","sales")
KINDS = {"document":"Belge", "archive":"Arşiv", "build":"Build", "image":"Görsel", "video":"Video", "other":"Diğer"}
VISIBILITY = {"internal":"Stüdyo içi","client":"Müşteriyle paylaşılabilir"}


def public_address(value):
    """Accept stable HTTP references only, including when checked on a legacy read."""
    URLValidator(schemes=["https","http"])(value)
    parts = urlsplit(value)
    decoded = unquote(unquote(value))
    if (parts.username is not None or parts.password is not None or any(c in decoded for c in "?#\\")
            or any(ord(c)<32 for c in decoded)
            or re.search(r"(?:token|password|passwd|secret|signature|api[_-]?key)(?:[=:/]|%3d)",decoded,re.I)):
        raise ValidationError("Kimlik bilgisi veya geçici erişim parametresi içermeyen kalıcı bir adres girin.")
    return value


def client_submissions(member):
    return client_visible_evidence(DeliverableSubmission.objects.filter(
        organization_id=member.organization_id,deliverable__client_visible=True,
        deliverable__project_id__in=client_project_ids(member.user,member.organization_id)))


def playable(member):
    now = timezone.now()
    return TestParticipant.objects.filter(organization_id=member.organization_id,tester_member=member,
        contact__linked_user=member.user,status="started",consent_at__isnull=False,session__status="open",
        session__opens_at__lte=now,session__closes_at__gt=now,session__build__status="available",session__build__file__archived_at=None)


def visible_files(member):
    rows = File.objects.filter(organization_id=member.organization_id)
    if member.role=="admin":
        return rows
    if member.role=="client":
        submissions = client_submissions(member)
        return rows.filter(Q(pk__in=submissions.values("evidence_file_id")) |
                           Q(pk__in=submissions.values("evidence_build__file_id")),archived_at=None,visibility="client")
    if member.role=="tester":
        return rows.filter(pk__in=playable(member).values("session__build__file_id")).exclude(pk__in=license_file_ids())
    if member.role=="finance":
        return rows.filter(owner_member=member)
    scope = project_summaries(member.user,member.organization_id).values("id")
    own = Q(owner_member=member) & (Q(project_id=None)|Q(project_id__in=scope))
    if member.role=="project_manager":
        return rows.filter(own|Q(project_id__in=scope))
    if member.role=="sales":
        shared = Q(visibility="client") & (Q(project_id=None)|Q(project_id__in=scope))
        return rows.filter(own|shared).exclude(pk__in=license_file_ids())
    return rows.filter(own)


def can_archive(member, file):
    return member.role=="admin" or (member.role in WRITERS and file.owner_member_id==member.pk
            and (file.project_id is None or project_summaries(member.user,member.organization_id).filter(pk=file.project_id).exists()))


class FileLibrary(OrganizationCommands):
    def create(self, key, *, name, kind, external_url, version_ref, visibility, project_id):
        public_address(external_url)
        data = dict(name=name,kind=kind,external_url=external_url,version_ref=version_ref,visibility=visibility,project_id=project_id)

        def authorize(actor):
            if project_id:
                scope = project_summaries(self.user,self.organization_id).values("pk")
                get_project = Project.objects.select_for_update().filter(pk__in=scope,pk=project_id).exclude(state="archived")
                if not get_project.exists():
                    raise PermissionDenied

        def create(actor):
            row = File.objects.create(organization_id=self.organization_id,owner_member=actor,**data)
            return row,None,{"visibility":visibility}

        return self.command(WRITERS,"files.create",key,data,create,authorize)

    def archive(self,pk,key):
        def authorize(actor):
            file = visible_files(actor).get(pk=pk)
            if not can_archive(actor,file) or (file.project_id and Project.objects.filter(pk=file.project_id,state="archived").exists()):
                raise PermissionDenied

        def archive(actor):
            row = visible_files(actor).select_for_update().get(pk=pk)
            if row.archived_at is None:
                row.archived_at = timezone.now()
                row.save(update_fields=["archived_at","updated_at"])
            return row,None,{"archived":True}

        return self.command(WRITERS,"files.archive",key,pk,archive,authorize)
