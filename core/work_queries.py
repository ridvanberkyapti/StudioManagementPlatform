from django.db.models import Q
from django.shortcuts import get_object_or_404

from core.access import project_summaries
from core.models import Project
from core.workspace import choice, options


PROJECT_READ = ("admin", "finance", "project_manager", "member", "sales")
TASK_ROLES = ("admin", "project_manager", "member")


def projects(request):
    scope = project_summaries(request.user, request.studio.organization_id).values("pk")
    return Project.objects.filter(pk__in=scope).defer("budget_base","remaining_estimate_base")


def project_for(request, pk):
    return get_object_or_404(projects(request).select_related("client_party","manager_member__user"), pk=pk)


def project_filter(rows):
    return choice("Proje",options(rows,"name"),required=False)


def search(label="Ara"):
    from django import forms
    return forms.CharField(label=label,required=False,max_length=160)


def filtered(rows, values, mapping):
    for field, lookup in mapping.items():
        if values.get(field):
            rows=rows.filter(**{lookup:values[field]})
    return rows


def project_team_links(request, project):
    from core.workspace import link
    from core.access import financial_projects
    role=request.studio.role
    links=[link("Genel bakış","project",project.pk)]
    links.append(link("Dosyalar","files",project=project.pk))
    if role in TASK_ROLES:
        links.append(link("Kullanılan varlıklar","asset_catalog",project=project.pk))
    if role in ("admin","finance","sales","project_manager"):
        links.append(link("Satış fırsatları","opportunities",project=project.pk))
    if role in TASK_ROLES:
        links.append(link("Görevler","tasks",project=project.pk))
        for title,route in [("Build arşivi","builds"),("Yayınlar","releases"),("Test oturumları","sessions"),("Hatalar","bugs")]:
            links.append(link(title,route,project=project.pk))
    if role in ("admin","project_manager"):
        links.extend([link("Yayına hazırlık","release_report",project.pk),link("QA raporları","qa_report",project.pk)])
    if role in ("admin","project_manager"):
        links.append(link("Proje ekibi","project_team",project.pk))
    if role in ("admin","finance","project_manager","member"):
        links.append(link("Çalışma kayıtları","times",project=project.pk))
        links.append(link("Kapasite ve atamalar","allocations",project=project.pk))
    if role in ("admin","finance") or (role=="project_manager" and financial_projects(request.user,project.organization_id).filter(pk=project.pk).exists()):
        links.append(link("Bütçe ve maliyet","cost_report",project.pk))
    if project.client_party_id:
        if role in ("admin","finance","project_manager","sales"):
            links.extend([link("Sözleşmeler","trade_contracts",project=project.pk),link("Teklifler","trade_quotes",project=project.pk)])
        if role != "sales":
            links.append(link("Teslimatlar","deliveries",project=project.pk))
        if role in ("admin","finance","project_manager"):
            links.append(link("Ek iş talepleri","changes",project=project.pk))
            if financial_projects(request.user,project.organization_id).filter(pk=project.pk).exists():
                links.extend([link("Ticari durum","trade_report",project.pk),link("Alacaklar ve tahsilatlar","bills",project=project.pk)])
    return links
