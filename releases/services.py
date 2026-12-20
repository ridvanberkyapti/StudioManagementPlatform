"""Authenticated project commands shared with the playtest workflow."""
import json
from functools import wraps
from inspect import signature

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from common.models import AuditEvent, File, Notification
from common.services import execute_once, notification_target
from core.access import project_summaries, require_membership
from core.models import Organization, Project
from releases.models import Build, Release, ReleaseCheck


MANAGERS = ("admin", "project_manager")
TEAM = (*MANAGERS, "member")


class WorkflowError(ValueError):
    def __init__(self, message, code="23514"):
        super().__init__(message)
        self.sqlstate = code


def command(roles, message):
    def decorate(method):
        action = f"{method.__module__.split('.')[0]}.{method.__name__}"
        @wraps(method)
        def run(self, request_id, *args, **kwargs):
            if not isinstance(request_id, str) or not request_id.strip() or len(request_id)>255:
                raise WorkflowError("Geçerli bir istek kimliği gerekir.")
            bound = signature(method).bind(self, *args, **kwargs)
            bound.apply_defaults()
            payload = {k:v for k,v in bound.arguments.items() if k!="self"}
            payload["project"] = self.project_id
            payload = json.loads(json.dumps(payload, cls=DjangoJSONEncoder))
            try:
                with transaction.atomic():
                    self.authorize(roles)
                    Organization.objects.select_for_update().get(pk=self.org)
                    self.authorize(roles)
                    if self.project.state == "archived":
                        raise WorkflowError("Arşivlenmiş projeye yazılamaz.")
                    def operation():
                        with connection.cursor() as cur:
                            cur.execute("SELECT current_setting('studio.actor',true),current_setting('studio.request',true)")
                            previous = cur.fetchone()
                            cur.execute("SELECT set_config('studio.actor',%s,true),set_config('studio.request',%s,true)",
                                        [str(self.actor.pk),request_id])
                            self.before = None
                            row = method(self, *args, **kwargs)
                            row.refresh_from_db()
                            cur.execute("SELECT set_config('studio.actor',%s,true),set_config('studio.request',%s,true)",
                                        [v or "" for v in previous])
                        event = AuditEvent.objects.create(organization_id=self.org, actor_member=self.actor,
                            entity_type=row._meta.db_table, entity_id=row.pk, request_id=request_id,
                            action=action, before_json=self.before, after_json=self.snapshot(row),
                            reason=payload.get("reason") or None)
                        recipients = {self.project.manager_member_id}
                        if method.__name__ == "invite":
                            recipients = {row.tester_member_id} if row.tester_member_id else set()
                        if getattr(row, "owner_member_id", None):
                            recipients.add(row.owner_member_id)
                        notices = [(recipient,event.pk,message) for recipient in recipients]
                        demotions = AuditEvent.objects.filter(organization_id=self.org,actor_member=self.actor,
                            request_id=request_id,action="release.preparing",
                            entity_id__in=Release.objects.filter(project=self.project).values("pk")).values_list("id",flat=True)
                        notices.extend((self.project.manager_member_id, pk, "Yayın hazırlık koşullarını kaybetti.")
                                       for pk in demotions)
                        org = self.org
                        def notify():
                            for recipient,key,body in notices:
                                Notification.objects.get_or_create(organization_id=org,recipient_member_id=recipient,
                                    event_key=str(key),defaults={"message":body,**notification_target(org)})
                        transaction.on_commit(notify, robust=True)
                        return {"id": str(row.pk)}
                    return execute_once(actor=self.actor,action=action,request_id=request_id,payload=payload,operation=operation)
            except ValidationError as exc:
                raise WorkflowError("Alan biçimi geçersiz.") from exc
            except DatabaseError as exc:
                cause = exc.__cause__
                code = getattr(cause, "sqlstate", None)
                if code == "42501":
                    raise PermissionDenied("Bu işlem için yetkiniz yok.") from exc
                if code == "23514" and not cause.diag.constraint_name:
                    raise WorkflowError(cause.diag.message_primary,code) from exc
                messages = {"23514":"Alan değeri izin verilen aralığın dışında.", "23503":"Bağlantı proje veya organizasyonla uyuşmuyor.",
                            "23505":"Aynı kayıt zaten mevcut.", "23502":"Zorunlu alan eksik.", "40001":"Eşzamanlı işlem çakıştı.",
                            "40P01":"İşlem çakıştı. Aynı istek kimliğiyle yeniden deneyin."}
                if code in messages:
                    raise WorkflowError(messages[code],code) from exc
                raise
        return run
    return decorate


class ReleaseProject:
    def __init__(self,user,organization_id,project_id):
        self.user, self.org, self.project_id = user, organization_id, project_id

    def authorize(self,roles):
        self.actor = require_membership(self.user,self.org,roles=roles)
        if self.actor.role=="tester":
            from qa.models import TestParticipant
            allowed = TestParticipant.objects.filter(organization_id=self.org,tester_member=self.actor,
                contact__linked_user=self.user,session__build__project_id=self.project_id).exists()
        else:
            allowed = project_summaries(self.user,self.org).filter(pk=self.project_id).exists()
        if not allowed:
            raise PermissionDenied("Projeye erişim yetkiniz yok.")
        self.project = Project.objects.get(pk=self.project_id,organization_id=self.org)

    def _get(self, model, pk, path="project"):
        item = model.objects.filter(organization_id=self.org,pk=pk,**{path:self.project}).first()
        if not item:
            raise PermissionDenied("Kayıt bu projede erişilebilir değil.")
        return item

    def _file(self,pk):
        file = self._get(File,pk)
        if file.archived_at or (self.actor.role in ("member","tester") and file.owner_member_id!=self.actor.pk):
            raise PermissionDenied("Bu dosya kullanılamaz.")
        return file

    def release_overview(self):
        self.authorize(TEAM)
        return {"builds":list(Build.objects.filter(project=self.project).values("id","version_label","platform","status")),
                "releases":list(Release.objects.filter(project=self.project).values("id","name","state","candidate_build_id")),
                "checks":list(ReleaseCheck.objects.filter(release__project=self.project).values(
                    "id","release_id","title","required","state","stale","owner_member_id"))}

    @staticmethod
    def snapshot(row):
        # Keep private responses, device identifiers and video URLs out of permanent audit JSON.
        fields = ("status","state","candidate_build_id","build_id","fixed_build_id","verified_build_id",
                  "duplicate_of_id","severity","evidence_build_id","stale","owner_member_id","consent_at")
        values = {k:getattr(row,k) for k in fields if hasattr(row,k)}
        return json.loads(json.dumps(values,cls=DjangoJSONEncoder))

    def _update(self,row,**fields):
        self.before = self.snapshot(row)
        for key,value in fields.items():
            setattr(row,key,value)
        row.save(update_fields=[*fields,"updated_at"])
        return row

    @command(TEAM,"Yeni build kaydedildi.")
    def new_build(self,platform,version_label,build_number,file_id,notes="",client_visible=False,commit_ref="",built_at=None):
        return Build.objects.create(organization_id=self.org,project=self.project,platform=platform,version_label=version_label,
            build_number=build_number,file=self._file(file_id),notes=notes,commit_ref=commit_ref,
            client_visible=client_visible,built_at=built_at or timezone.now())

    @command((*TEAM,"tester"),"Proje dosyası kaydedildi.")
    def register_file(self,name,kind,url,client_visible=False):
        if self.actor.role=="tester" and (kind!="video" or client_visible):
            raise PermissionDenied("Testçi yalnızca iç görünürlükte video kaydedebilir.")
        if self.actor.role=="tester":
            from qa.models import TestParticipant
            if not TestParticipant.objects.filter(tester_member=self.actor,contact__linked_user=self.user,
                    session__build__project=self.project,session__status="open",session__opens_at__lte=timezone.now(),
                    session__closes_at__gt=timezone.now(),status="started",consent_at__isnull=False).exists():
                raise PermissionDenied("Video kaydı için açık rızalı etkin katılım gerekir.")
        return File.objects.create(organization_id=self.org,project=self.project,owner_member=self.actor,
            name=name,kind=kind,external_url=url,visibility="client" if client_visible else "internal")

    @command(MANAGERS,"Build bilgileri güncellendi.")
    def edit_build(self,build_id,notes,client_visible):
        return self._update(self._get(Build,build_id),notes=notes,client_visible=client_visible)

    @command(MANAGERS,"Build emekliye ayrıldı.")
    def retire(self,build_id):
        return self._update(self._get(Build,build_id),status="retired")

    @command(MANAGERS,"Yayın hazırlığı oluşturuldu.")
    def new_release(self,platform,name,candidate_id=None,target_date=None,correction_of=None,reason=""):
        return Release.objects.create(organization_id=self.org,project=self.project,platform=platform,name=name,
            candidate_build=self._get(Build,candidate_id) if candidate_id else None,target_date=target_date,
            correction_of=self._get(Release,correction_of) if correction_of else None,correction_reason=reason)

    @command(MANAGERS,"Yayın adayı değişti.")
    def candidate(self,release_id,build_id):
        return self._update(self._get(Release,release_id),candidate_build=self._get(Build,build_id) if build_id else None)

    @command(MANAGERS,"Yayın durumu değişti.")
    def release_state(self,release_id,state,store_url=None):
        row = self._get(Release,release_id)
        if state == "ready" and store_url is None:
            self.before = self.snapshot(row)
            with connection.cursor() as cur:
                cur.execute("CALL sp_mark_release_ready(%s, %s)", [self.org, row.pk])
            row.refresh_from_db()
            return row
        fields = {"state":state}
        if store_url is not None:
            fields["store_url"] = store_url
        return self._update(row,**fields)

    @command(MANAGERS,"Yayın kontrolü eklendi.")
    def add_check(self,release_id,title,category,required=True,owner_id=None,due_date=None):
        return ReleaseCheck.objects.create(organization_id=self.org,release=self._get(Release,release_id),
            title=title,category=category,required=required,owner_member_id=owner_id,due_date=due_date)

    @command(TEAM,"Yayın kontrolü güncellendi.")
    def check_state(self,check_id,state,build_id=None,file_id=None,reason=""):
        row = self._get(ReleaseCheck,check_id,"release__project")
        if self.actor.role=="member" and (state=="waived" or row.owner_member_id not in (None,self.actor.pk)):
            raise PermissionDenied("Kontrol onay yetkiniz yok.")
        return self._update(row,state=state,evidence_build=self._get(Build,build_id) if build_id else None,
            evidence_file=self._file(file_id) if file_id else None,stale=False,
            waived_by=self.actor if state=="waived" else None,waiver_reason=reason)
