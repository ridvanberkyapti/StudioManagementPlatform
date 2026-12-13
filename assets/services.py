from django.core.exceptions import PermissionDenied
from django.db import connection
from django.db.models import Q, Subquery
from django.utils import timezone

from assets.models import Asset, AssetLicense, AssetTag, AssetVersion, ProjectAsset, Tag
from common.commands import OrganizationCommands
from common.models import File
from core.access import project_summaries

MANAGERS = ("admin", "project_manager")
READERS = (*MANAGERS, "member")
LICENSE_FIELDS = ("owner_party_id", "source_url", "license_file_id", "reuse_status",
                  "restrictions_text", "client_permission_note", "client_permission_file_id")


class AssetLibrary(OrganizationCommands):
    def _projects(self):
        return project_summaries(self.user, self.organization_id).values("id")

    def _versions(self, actor):
        versions = AssetVersion.objects.filter(organization_id=self.organization_id)
        if actor.role == "admin":
            return versions
        projects = self._projects()
        linked = ProjectAsset.objects.filter(project_id__in=projects).values("asset_version_id")
        return versions.filter(Q(file__project_id__in=projects) | Q(pk__in=linked))

    def _version(self, actor, version_id):
        return self._versions(actor).get(pk=version_id)

    def _file(self, actor, file_id):
        files = File.objects.filter(organization_id=self.organization_id, archived_at=None)
        if actor.role != "admin":
            files = files.filter(project_id__in=self._projects())
        return files.get(pk=file_id)

    def create_asset(self, request_id, *, name, category, description="", visibility="internal"):
        data = dict(name=name, category=category, description=description, visibility=visibility)
        return self.command(("admin",), "asset.create", request_id, data, lambda actor: (
            Asset.objects.create(organization_id=self.organization_id, **data), None, {"category": category}))

    def edit_asset(self, asset_id, request_id, **changes):
        if changes.keys() - {"name", "category", "description", "visibility"}:
            raise ValueError("Geçersiz varlık alanı.")
        def edit(actor):
            asset = Asset.objects.select_for_update().get(pk=asset_id, organization_id=self.organization_id, archived_at=None)
            for key, value in changes.items():
                setattr(asset, key, value)
            asset.save()
            return asset, None, {"fields": sorted(changes)}
        return self.command(("admin",), "asset.edit", request_id, [asset_id, changes], edit)

    def archive(self, asset_id, request_id):
        def archive(actor):
            asset = Asset.objects.select_for_update().get(pk=asset_id, organization_id=self.organization_id)
            asset.archived_at = asset.archived_at or timezone.now()
            asset.save(update_fields=["archived_at", "updated_at"])
            return asset, None, {"archived_at": asset.archived_at}
        return self.command(("admin",), "asset.archive", request_id, asset_id, archive)

    def add_version(self, asset_id, request_id, *, version_label, file_id, engine="", compatibility_note="", notes=""):
        data = dict(version_label=version_label, file_id=file_id, engine=engine, compatibility_note=compatibility_note, notes=notes)
        def authorize(actor):
            self._file(actor, file_id)
            if actor.role == "member" and not self._versions(actor).filter(asset_id=asset_id).exists():
                raise PermissionDenied
        def create(actor):
            version = AssetVersion.objects.create(organization_id=self.organization_id, asset_id=asset_id, author_member=actor, **data)
            AssetLicense.objects.create(organization_id=self.organization_id, asset_version=version)
            return version, None, {"asset": asset_id, "version": version_label}
        return self.command(("admin", "member"), "asset.version", request_id, [asset_id, data], create, authorize)

    def register_version_file(self, project_id, request_id, *, name, url, version_ref):
        data = dict(project_id=project_id, name=name, external_url=url, version_ref=version_ref)

        def authorize(actor):
            self._projects().exclude(state="archived").get(pk=project_id)

        def register(actor):
            file = File.objects.create(organization_id=self.organization_id, owner_member=actor,
                                       kind="archive", visibility="internal", **data)
            return file, None, {"project": project_id, "version_ref": version_ref}

        return self.command(("admin", "member"), "asset.version_file", request_id, data, register, authorize)

    def review_license(self, version_id, request_id, **changes):
        if not changes or changes.keys() - set(LICENSE_FIELDS):
            raise ValueError("Geçersiz lisans alanı.")
        def authorize(actor):
            version = self._version(actor, version_id)
            if actor.role != "admin" and (not self._projects().filter(pk=version.file.project_id).exists()
                    or ProjectAsset.objects.filter(asset_version=version).exclude(project_id__in=self._projects()).exists()):
                raise PermissionDenied
            for field in ("license_file_id", "client_permission_file_id"):
                if changes.get(field):
                    self._file(actor, changes[field])
        def review(actor):
            lic = AssetLicense.objects.select_for_update().get(asset_version_id=version_id, organization_id=self.organization_id)
            authorize(actor)
            audit_keys = changes.keys() & {"owner_party_id", "reuse_status", "license_file_id", "client_permission_file_id"}
            before = {k: getattr(lic, k) for k in audit_keys}
            for key, value in changes.items():
                setattr(lic, key, value)
            lic.reviewed_by, lic.reviewed_at = actor, timezone.now()
            lic.save()
            return lic, before, {"fields": sorted(changes), **{k: getattr(lic, k) for k in audit_keys}}
        return self.command(MANAGERS, "asset.license", request_id, [version_id, changes], review, authorize)

    def link(self, project_id, version_id, request_id, *, purpose, exception_reason=""):
        def authorize(actor):
            self._projects().get(pk=project_id)
            self._version(actor, version_id)
        def create(actor):
            link = ProjectAsset.objects.create(project_id=project_id, asset_version_id=version_id, purpose=purpose,
                checked_by=actor, exception_reason=exception_reason, organization_id=self.organization_id)
            link.refresh_from_db()
            return link, None, {"project": project_id, "version": version_id, "status": link.status_at_check,
                                "exception_reason": exception_reason}
        return self.command(MANAGERS, "asset.link", request_id, [project_id, version_id, purpose, exception_reason], create, authorize)

    def create_tag(self, name, request_id):
        def create(actor):
            with connection.cursor() as cursor:
                cursor.execute("SELECT asset_tag_key(%s)", [name])
                normalized, = cursor.fetchone()
            tag, created = Tag.objects.get_or_create(organization_id=self.organization_id,
                normalized_name=normalized, defaults={"name": name})
            return tag, None, {"created": created}
        return self.command(("admin",), "asset.tag", request_id, name, create)

    def tag(self, asset_id, tag_id, request_id, *, attach=True):
        def apply(actor):
            asset = Asset.objects.get(pk=asset_id, organization_id=self.organization_id, archived_at=None)
            refs = AssetTag.objects.filter(organization_id=self.organization_id, asset=asset, tag_id=tag_id)
            if attach:
                refs.get_or_create(organization_id=self.organization_id, asset=asset, tag_id=tag_id)
            else:
                refs.delete()
            return asset, None, {"tag": tag_id, "attached": attach}
        return self.command(("admin",), "asset.tag_link", request_id, [asset_id, tag_id, attach], apply)

    def catalog_rows(self, *, search="", category=None, tag=None, engine=None, version=None, owner=None,
                     status=None, project=None, updated_since=None, archived=False):
        actor = self.member(READERS)
        assets = Asset.objects.filter(organization_id=self.organization_id, archived_at__isnull=not archived)
        versions = self._versions(actor)
        for field, value in (("engine",engine), ("version_label",version), ("license__owner_party_id",owner),
                             ("license__reuse_status",status)):
            if value is not None:
                versions = versions.filter(**{field: value})
        if project:
            self._projects().get(pk=project)
            versions = versions.filter(pk__in=ProjectAsset.objects.filter(project_id=project).values("asset_version_id"))
        if actor.role != "admin" or any(v is not None for v in (engine, version, owner, status, project)):
            assets = assets.filter(pk__in=Subquery(versions.values("asset_id")))
        if category:
            assets = assets.filter(category=category)
        if search:
            assets = assets.filter(Q(name__icontains=search) | Q(description__icontains=search))
        if tag:
            assets = assets.filter(pk__in=AssetTag.objects.filter(tag_id=tag).values("asset_id"))
        if updated_since:
            assets = assets.filter(updated_at__gte=updated_since)
        return assets

    def catalog(self, *, page=1, page_size=50, **filters):
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("Geçersiz sayfa.")
        assets = self.catalog_rows(**filters)
        offset = (page-1)*page_size
        return list(assets.order_by("name","id").values("id","name","description","category","visibility","updated_at")[offset:offset+page_size])

    def history(self, asset_id):
        return list(self.history_rows(asset_id))

    def history_rows(self, asset_id):
        return self._versions(self.member(READERS)).filter(asset_id=asset_id).order_by("created_at","id").values(
            "id","version_label","engine","compatibility_note","notes")

    def version_detail(self, version_id):
        actor = self.member(READERS)
        version = self._version(actor, version_id)
        detail = {"version": version.version_label, "notes": version.notes, "engine": version.engine,
                  "compatibility_note": version.compatibility_note, "file_version": version.file_snapshot["version_ref"]}
        if actor.role == "admin" or self._projects().filter(pk=version.file.project_id).exists():
            detail["file"] = version.file_snapshot
        return detail

    def projects_using(self, asset_id):
        self.member(READERS)
        return list(ProjectAsset.objects.filter(asset_version__asset_id=asset_id, project_id__in=self._projects())
                    .order_by("project__code").values("project_id","project__code","asset_version_id","status_at_check"))
