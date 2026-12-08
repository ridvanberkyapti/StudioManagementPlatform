"""Mask locally held QA identity data on an authenticated external tester's request."""
from django.db import connection, transaction
from django.db.models import Case, F, Q, Value, When
from django.utils import timezone

from common.models import AuditEvent, File
from assets.models import AssetVersion, AssetLicense
from crm.models import OpportunityMaterial
from contracts.models import DeliverableSubmission
from core.access import require_membership
from core.models import Contact, Membership, Organization, User
from qa.models import Bug, Response, TestParticipant
from releases.models import Build, ReleaseCheck
from releases.services import WorkflowError


@transaction.atomic
def anonymize_external_tester(user, organization_id, *, confirmed, request_id):
    actor = require_membership(user, organization_id, roles=("tester",))
    if confirmed is not True or not isinstance(request_id,str) or not request_id.strip() or len(request_id)>255:
        raise WorkflowError("Hesap anonimleştirme için açık kullanıcı talebi gerekir.")
    Organization.objects.select_for_update().get(pk=organization_id)
    account = User.objects.select_for_update().get(pk=user.pk)
    actor = require_membership(account,organization_id,roles=("tester",))
    if account.is_superuser or Membership.objects.filter(user=account).exclude(pk=actor.pk).exists() or Contact.objects.filter(
            linked_user=account).exclude(organization_id=organization_id).exists():
        raise WorkflowError("Paylaşılan hesap için organizasyonlar arası kimlik incelemesi gerekir.")
    participants = TestParticipant.objects.filter(organization_id=organization_id,tester_member=actor)
    if participants.exclude(contact__linked_user=account).exists():
        raise WorkflowError("Katılımcı ve kişi bağlantıları incelenmelidir.")
    videos = File.objects.filter(organization_id=organization_id).filter(
        Q(pk__in=participants.values("video_file_id")) | Q(owner_member=actor,kind="video"))
    # Serialize with evidence snapshot writers before deciding a file is private.
    list(videos.select_for_update().order_by("pk").values_list("pk", flat=True))
    for ids in (AssetVersion.objects.values("file_id"), AssetLicense.objects.values("license_file_id"),
                AssetLicense.objects.values("client_permission_file_id"), OpportunityMaterial.objects.values("file_id"),
                Build.objects.values("file_id"), ReleaseCheck.objects.values("evidence_file_id"),
                Bug.objects.values("evidence_file_id"), DeliverableSubmission.objects.values("evidence_file_id"),
                TestParticipant.objects.exclude(tester_member=actor).values("video_file_id")):
        if videos.filter(pk__in=ids).exists():
            raise WorkflowError("Paylaşılan video kanıtı için erişim ve saklama incelemesi gerekir.")
    if videos.exclude(owner_member=actor).exists():
        raise WorkflowError("Video dosyasının sahipliği incelenmelidir.")
    now = timezone.now()
    with connection.cursor() as c:
        c.execute("SELECT current_setting('studio.actor',true),current_setting('studio.redact',true)")
        old = c.fetchone()
        c.execute("SELECT set_config('studio.actor',%s,true),set_config('studio.redact','yes',true)",[str(actor.pk)])
        videos.update(name="Anonim video",external_url="https://redacted.invalid/",version_ref=None,archived_at=now,updated_at=now)
        Response.objects.filter(participant__in=participants,rating_value__isnull=True).update(text_value="[anonimleştirildi]",updated_at=now)
        participants.update(device_text="",overall_comment="",video_file=None,updated_at=now,
            status=Case(When(status__in=("invited","started"),then=Value("withdrawn")),default=F("status")))
        c.execute("SELECT set_config('studio.actor',%s,true),set_config('studio.redact',%s,true)",[v or "" for v in old])
    Contact.objects.filter(organization_id=organization_id,linked_user=account).update(name="Anonim testçi",email=None,phone=None,updated_at=now)
    account.full_name="Anonim testçi"
    account.email=f"anonymous-{account.pk}@example.invalid"
    account.is_active=False
    account.set_unusable_password()
    account.save(update_fields=["full_name","email","is_active","password","updated_at"])
    Membership.objects.filter(pk=actor.pk).update(active=False,updated_at=now)
    AuditEvent.objects.create(organization_id=organization_id,actor_member=actor,action="qa.anonymize",
        entity_type="memberships",entity_id=actor.pk,request_id=request_id,after_json={"anonymized":True})
