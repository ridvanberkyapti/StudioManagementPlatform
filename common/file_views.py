from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404
from django.urls import reverse

from assets.models import AssetVersion
from assets.services import AssetLibrary
from common.file_library import (FileLibrary, KINDS, VISIBILITY, WRITERS, can_archive, client_submissions,
                                 playable, public_address, visible_files)
from contracts.models import DeliverableSubmission
from core.choices import Role
from core.work_queries import projects, search
from core.workspace import choice, link, listing, ListFilter, screen, show, workspace_form
from qa.models import Bug
from releases.models import Build, ReleaseCheck
from releases.workspace import select


class StableURLInput(forms.URLInput):
    def format_value(self,value):
        if value:
            try:
                public_address(value)
            except ValidationError:
                return None
        return super().format_value(value)


@screen("files",Role.values)
def files(request):
    member = request.studio
    external = member.role in ("client","tester")
    rows = visible_files(member)
    fields = {"q":search("Dosya adı"),"kind":choice("Tür",KINDS.items(),required=False)}
    if not external:
        fields.update(project=select("Proje",projects(request),"name",False),
                      state=choice("Durum",[("active","Etkin"),("archived","Arşiv")],required=False))
    filters = ListFilter(request,fields,[("name","Dosya adı"),("-created_at","En yeni")])
    values = filters.values
    if values.get("q"):
        rows = rows.filter(name__icontains=values["q"])
    for key in ("kind","project"):
        if values.get(key):
            rows = rows.filter(**{key:values[key]})
    if values.get("state"):
        rows = rows.filter(archived_at__isnull=values["state"]=="active")
    return listing(request,"Dosyalar",rows,filters,values.get("sort") or "name",["Dosya","Tür","Sürüm","Durum"],
                   lambda f:[link(f.name,"file_detail",f.pk),KINDS.get(f.kind,f.kind),f.version_ref,"Arşiv" if f.archived_at else "Etkin"],
                   actions=[link("Dosya bağlantısı oluştur","file_new")] if member.role in WRITERS else [])


def related_records(request,file):
    member = request.studio
    if member.role=="tester":
        return [link(p.session.name,"playtest",p.pk) for p in playable(member).filter(session__build__file=file).select_related("session")]
    if member.role=="client":
        from django.db.models import Q
        ids = client_submissions(member).filter(Q(evidence_file=file)|Q(evidence_build__file=file)).values_list(
            "deliverable_id","deliverable__title").distinct()
        return [link(title,"delivery",pk) for pk,title in ids]
    from contracts.workspace import deliveries
    result = []
    scope = projects(request)
    if member.role in ("admin","project_manager","member"):
        for b in Build.objects.filter(file=file,project__in=scope):
            result.append(link(b.version_label,"build",b.pk))
        library = AssetLibrary(request.user,member.organization_id)
        for v in library._versions(member).filter(file=file).select_related("asset"):
            result.append(link(f"{v.asset.name} · {v.version_label}","asset_version",v.pk))
        for bug in Bug.objects.filter(evidence_file=file,project__in=scope):
            result.append(link(bug.title,"bug",bug.pk))
        checks = ReleaseCheck.objects.filter(evidence_file=file,release__project__in=scope).select_related("release")
        result.extend(link(c.release.name,"release",c.release_id) for c in checks)
        if member.role in ("admin","project_manager"):
            from django.db.models import Q
            from qa.models import TestParticipant
            versions = library._versions(member).filter(Q(license__license_file=file)|Q(license__client_permission_file=file))
            result.extend(link(v.asset.name+" · "+v.version_label,"asset_version",v.pk) for v in versions.select_related("asset"))
            people = TestParticipant.objects.filter(video_file=file,session__build__project__in=scope).select_related("session")
            result.extend(link(p.session.name,"participant_answers",p.pk) for p in people)
    if member.role in ("admin","project_manager","member","finance"):
        submissions = DeliverableSubmission.objects.filter(evidence_file=file,deliverable__in=deliveries(request))
        if member.role=="member":
            submissions = submissions.filter(submitted_by_member=member)
        result.extend(link(title,"delivery",pk) for pk,title in submissions.values_list("deliverable_id","deliverable__title").distinct())
    if member.role in ("admin","project_manager","finance","sales"):
        from crm.services import PublisherCRM
        from crm.models import OpportunityMaterial
        api = PublisherCRM(request.user,member.organization_id)
        opps = api.opportunities().filter(pk__in=OpportunityMaterial.objects.filter(file=file).values("opportunity_id"))
        result.extend(link(o["title"],"opp",o["id"],section="materials") for o in opps)
    return result


@screen("files",Role.values)
def detail(request,pk):
    member = request.studio
    file = get_object_or_404(visible_files(member).select_related("project","owner_member__user"),pk=pk)
    facts = [("Tür",KINDS.get(file.kind,file.kind)),("Sürüm referansı",file.version_ref),("Durum","Arşiv" if file.archived_at else "Etkin")]
    if member.role not in ("client","tester"):
        facts.extend([("Sahibi",file.owner_member.user.full_name),("Proje",file.project.name if file.project else None),
                      ("Görünürlük",VISIBILITY[file.visibility])])
    actions = []
    if file.archived_at is None:
        try:
            actions.append({"label":"Harici bağlantıyı aç","url":public_address(file.external_url)})
        except ValidationError:
            facts.append(("Harici adres","Adres güvenli bağlantı biçimini karşılamıyor."))
        if can_archive(member,file) and (not file.project or file.project.state!="archived"):
            actions.append(link("Arşivle","file_archive",pk))
    return show(request,file.name,facts=facts,actions=actions,related=related_records(request,file),trail=[link("Dosyalar","files")])


@screen("files",WRITERS,write=True)
def manage(request,pk=None):
    member = request.studio
    api = FileLibrary(request.user,member.organization_id)
    file = get_object_or_404(visible_files(member),pk=pk) if pk else None
    if file and not can_archive(member,file):
        raise PermissionDenied
    fields = {} if file else {
        "name":forms.CharField(label="Dosya adı",max_length=255),"kind":choice("Dosya türü",KINDS.items()),
        "external_url":forms.URLField(label="Kalıcı harici adres",max_length=2048,validators=[public_address],widget=StableURLInput),
        "version_ref":forms.CharField(label="Sürüm referansı",max_length=255,required=False),
        "project_id":select("İlgili proje",projects(request).exclude(state="archived"),"name",False),
        "visibility":choice("Görünürlük",VISIBILITY.items())}
    def save(key,data):
        if file:
            result = api.archive(pk,key)
        else:
            data["project_id"] = data["project_id"] or None
            result = api.create(key,**data)
        return reverse("file_detail",args=[result])
    return workspace_form(request,"Dosyayı arşivle" if file else "Dosya bağlantısı oluştur",fields,save,
                          link(file.name,"file_detail",pk) if file else link("Dosyalar","files"),
                          confirm="Dosya uygulamada arşivlensin mi?" if file else None,
                          description="Harici sağlayıcıdaki izinleri ayrıca yönetebilirsiniz." if file else None)
