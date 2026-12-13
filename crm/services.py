from zoneinfo import ZoneInfo

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import OuterRef, Q, Subquery
from django.utils import timezone

from common.commands import OrganizationCommands, json_value
from common.models import AuditEvent, File
from common.services import execute_once
from core.models import Contact, Membership, Party, Project
from releases.models import Build
from crm.models import Activity, Opportunity, OpportunityMaterial

SALES = ("admin", "sales")
READERS = (*SALES, "finance", "project_manager")
INACTIVE = ("paused", "won", "lost")


class PublisherCRM(OrganizationCommands):
    def update_directory(self, record_id, request_id, *, contact=False, **changes):
        model = Contact if contact else Party
        allowed = {"name", "email", "phone"} if contact else {"name", "kind", "website", "tax_ref", "active"}
        if not changes or changes.keys() - allowed:
            raise ValidationError("Bu alan değiştirilemez.")

        def update(actor):
            obj = model.objects.select_for_update().get(organization_id=self.organization_id, pk=record_id)
            if not contact and changes.get("kind", obj.kind) != obj.kind:
                if obj.kind == "client" and (Project.objects.filter(client_party=obj).exists()
                                              or Membership.objects.filter(client_party=obj).exists()):
                    raise ValidationError("Proje veya üyelikte kullanılan müşterinin türü değiştirilemez.")
                if self._opportunities().filter(party=obj, converted_project__isnull=False).exists():
                    raise ValidationError("Dönüşüm geçmişi olan firmanın türü korunur.")
            for key, value in changes.items():
                setattr(obj, key, value)
            obj.save(update_fields=[*changes, "updated_at"])
            return obj, None, {"fields": sorted(changes)}

        action = "crm.contact_edit" if contact else "crm.party_edit"
        return self.command(SALES, action, request_id, [record_id, changes], update)

    def create_party(self, request_id, *, name, kind, website=None, tax_ref=None):
        data = dict(name=name, kind=kind, website=website, tax_ref=tax_ref)
        return self.command(SALES, "crm.party", request_id, data, lambda actor: (
            Party.objects.create(organization_id=self.organization_id, **data), None, {"kind": kind}))

    def create_contact(self, request_id, *, party_id, name, email=None, phone=None):
        data = dict(party_id=party_id, name=name, email=email, phone=phone)
        return self.command(SALES, "crm.contact", request_id, data, lambda actor: (
            Contact.objects.create(organization_id=self.organization_id, **data), None, {"party": party_id}))

    def _read_scope(self):
        actor = self.member(READERS)
        rows = self._opportunities()
        if actor.role == "project_manager":
            rows = rows.filter(Q(project__manager_member=actor) | Q(converted_project__manager_member=actor))
        return actor, rows

    def _opportunities(self):
        return Opportunity.objects.filter(organization_id=self.organization_id)

    def _owner(self, owner_id):
        if owner_id:
            Membership.objects.get(pk=owner_id, organization_id=self.organization_id, active=True,
                                   user__is_active=True, role__in=SALES)

    def _stage_owner(self, stage, previous, owner):
        effective = previous if stage == "paused" else stage
        if effective in ("contacted", "materials_sent", "meeting", "proposal"):
            if not Membership.objects.filter(pk=owner, organization_id=self.organization_id,
                    active=True, user__is_active=True, role__in=SALES).exists():
                raise ValidationError("Bu aşama için etkin bir satış sorumlusu atayın.")

    def create(self, request_id, *, party_id, type, title, project_id=None, contact_id=None,
               owner_member_id=None, next_followup_on=None, estimated_value_original=None, currency=""):
        data = dict(party_id=party_id, type=type, title=title, project_id=project_id, contact_id=contact_id,
                    owner_member_id=owner_member_id, next_followup_on=next_followup_on,
                    estimated_value_original=estimated_value_original, currency=currency)
        def create(actor):
            self._owner(owner_member_id)
            obj = self._opportunities().create(organization_id=self.organization_id, **data)
            return obj, None, {"party": party_id, "owner": owner_member_id}
        return self.command(SALES, "crm.create", request_id, data, create)

    def edit(self, opportunity_id, request_id, **changes):
        if changes.keys() - {"title", "type", "owner_member_id", "next_followup_on",
                             "estimated_value_original", "currency", "contact_id"}:
            raise ValueError("Geçersiz fırsat alanı.")
        def edit(actor):
            obj = self._opportunities().select_for_update().get(pk=opportunity_id)
            owner = changes.get("owner_member_id", obj.owner_member_id)
            if str(owner) != str(obj.owner_member_id):
                if obj.stage in ("won", "lost"):
                    raise ValidationError("Kapanmış fırsatta sorumlu değiştirilemez.")
                self._owner(owner)
            self._stage_owner(obj.stage, obj.previous_stage, owner)
            before = {key: getattr(obj, key) for key in changes}
            for key,value in changes.items():
                setattr(obj,key,value)
            obj.save()
            return obj,before,changes
        return self.command(SALES, "crm.edit", request_id, [opportunity_id, changes], edit)

    def transition(self, opportunity_id, stage, request_id, *, reason=""):
        def change(actor):
            obj = self._opportunities().select_for_update().get(pk=opportunity_id)
            before = {"stage": obj.stage}
            self._stage_owner(obj.previous_stage if stage=="resume" else stage, obj.stage, obj.owner_member_id)
            obj.stage = obj.previous_stage if stage=="resume" else stage
            if obj.stage=="lost":
                obj.lost_reason = reason
            obj.save(update_fields=["stage","lost_reason","updated_at"])
            return obj,before,{"stage": obj.stage,"lost_reason": obj.lost_reason}
        return self.command(SALES, "crm.stage", request_id, [opportunity_id, stage, reason], change)

    def activity(self, opportunity_id, request_id, *, channel, summary, contact_id=None,
                 next_action="", followup_on=None, occurred_at=None):
        data = dict(channel=channel, summary=summary, contact_id=contact_id, next_action=next_action, followup_on=followup_on)
        if occurred_at is not None:
            data["occurred_at"] = occurred_at
        def record(actor):
            obj = Activity.objects.create(organization_id=self.organization_id, opportunity_id=opportunity_id, **data)
            return obj, None, {"opportunity": opportunity_id}
        return self.command(SALES, "crm.activity", request_id, [opportunity_id, data], record)

    def material(self, opportunity_id, request_id, *, file_id=None, build_id=None, note="", sent_at=None):
        data = dict(file_id=file_id, build_id=build_id, note=note)
        if sent_at is not None:
            data["sent_at"] = sent_at
        def authorize(actor):
            if actor.role == "sales":
                if file_id and not File.objects.select_for_update().filter(organization_id=self.organization_id, pk=file_id,
                    archived_at=None).filter(Q(owner_member=actor) | Q(visibility="client")).exists():
                    raise PermissionDenied
                if build_id and not Build.objects.select_for_update().filter(organization_id=self.organization_id, pk=build_id,
                    client_visible=True, file__visibility="client", file__archived_at=None).exists():
                    raise PermissionDenied
        def record(actor):
            obj = OpportunityMaterial.objects.create(organization_id=self.organization_id, opportunity_id=opportunity_id, **data)
            return obj, None, {"opportunity": opportunity_id, "file": file_id, "build": build_id}
        return self.command(SALES, "crm.material", request_id, [opportunity_id, data], record, authorize)

    def convert(self, opportunity_id, request_id, *, project_id=None, code=None, name=None, manager_id=None):
        new_project = dict(code=code, name=name, manager_member_id=manager_id)
        if project_id and any(new_project.values()):
            raise ValidationError("Tek proje hedefi belirtin.")
        def convert(actor):
            obj = self._opportunities().select_for_update().get(pk=opportunity_id)
            if obj.stage != "won":
                raise ValidationError("Yalnızca kazanılmış fırsatlar dönüştürülebilir.")
            if obj.converted_project_id:
                existing = obj.converted_project
                if (project_id and str(project_id)!=str(existing.pk)) or any(
                    value is not None and str(getattr(existing,k))!=str(value) for k,value in new_project.items()):
                    raise ValidationError("Fırsat başka bir projeye dönüştürüldü.")
                return existing
            if project_id:
                project = Project.objects.get(pk=project_id, organization_id=self.organization_id)
            else:
                if not all(new_project.values()) or not code.strip() or not name.strip():
                    raise ValidationError("Proje kodu, adı ve yöneticisi gerekli.")
                Party.objects.get(pk=obj.party_id, organization_id=self.organization_id, kind="client", active=True)
                Membership.objects.get(pk=manager_id, organization_id=self.organization_id, active=True,
                                       user__is_active=True, role__in=("admin","project_manager"))
                project = Project.objects.create(organization_id=self.organization_id, kind="client_codev",
                    state="planned", client_party_id=obj.party_id, **new_project)
            obj.converted_project = project
            obj.save(update_fields=["converted_project","updated_at"])
            AuditEvent.objects.create(organization_id=self.organization_id, actor_member=actor, action="crm.convert",
                entity_type="opportunities", entity_id=obj.pk, request_id=request_id, after_json={"project":str(project.pk)})
            return project

        actor = self.member(SALES)
        if not request_id or not str(request_id).strip():
            raise ValueError("İstek kimliği gerekli.")
        result = execute_once(actor=actor, action="crm.convert", request_id=str(request_id),
            payload=json_value([opportunity_id,project_id,new_project]), operation=lambda: {"id":str(convert(actor).pk)})
        return result["id"]

    def opportunities(self, *, party_id=None, project_id=None, stage=None):
        actor, rows = self._read_scope()
        if party_id:
            rows = rows.filter(party_id=party_id)
        if project_id:
            rows = rows.filter(project_id=project_id)
        if stage:
            rows = rows.filter(stage=stage)
        fields = [f.attname for f in Opportunity._meta.concrete_fields
                  if actor.role != "project_manager" or f.name not in ("estimated_value_original","currency")]
        return rows.order_by("title","id").values(*fields)

    def history(self, opportunity_id):
        actor, rows = self._read_scope()
        obj = rows.get(pk=opportunity_id)
        scope = dict(organization_id=self.organization_id, opportunity=obj)
        materials = list(OpportunityMaterial.objects.filter(**scope).order_by("-sent_at","-id").values())
        for row in materials:
            evidence = row["evidence_snapshot"]
            if actor.role != "admin":
                row["evidence_snapshot"] = {
                    "file_version": evidence.get("file", {}).get("version_ref"),
                    "build_number": evidence.get("build", {}).get("number"),
                    "build_label": evidence.get("build", {}).get("label"),
                }
        return {"activities": list(Activity.objects.filter(**scope).order_by("-occurred_at","-id").values()),
                "materials": materials}

    def followups(self, queue="due", *, today=None):
        actor = self.member(SALES)
        today = today or timezone.localdate(timezone=ZoneInfo(actor.organization.timezone))
        latest = Activity.objects.filter(opportunity_id=OuterRef("id")).order_by("-occurred_at","-id")
        rows = self._opportunities().exclude(stage__in=INACTIVE).annotate(action=Subquery(latest.values("next_action")[:1]))
        filters = {"today":{"next_followup_on":today}, "overdue":{"next_followup_on__lt":today},
                   "due":{"next_followup_on__lte":today}, "unassigned":{"owner_member_id":None}}
        if queue=="no_action":
            rows = rows.exclude(action__regex=r"[^[:space:]]", action__isnull=False)
        else:
            rows = rows.filter(**filters[queue])
        return rows.order_by("next_followup_on","id").values()
