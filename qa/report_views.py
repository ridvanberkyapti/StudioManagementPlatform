from django import forms
from django.core.paginator import Paginator
from core.work_queries import project_for
from core.workspace import screen, show, link, ListFilter, page_links, choice
from qa.models import Question
from qa.reports import playtest_analysis, compare_ratings
from releases.models import Build
from releases.reports import readiness
from releases.services import MANAGERS, WorkflowError
from releases.workspace import label

SECTIONS={"sessions":"Katılım ve eksik cevaplar","questions":"Soru sonuçları","bugs":"Build ve cihaz hataları"}

@screen("sessions",MANAGERS)
def report(request,pk,release=False):
    p=project_for(request,pk)
    section="readiness" if release else request.GET.get("section") or "sessions"
    filters=ListFilter(request,{} if release else {"section":choice("Rapor bölümü",list(SECTIONS.items()),required=False)},
        [("name","Ada göre"),("-name","Ada göre azalan")])
    actions=[]
    rows=[]
    columns=[]
    if not filters.errors:
        org=p.organization_id
        if release:
            columns=["Yayın","Platform","Aday","Durum","Zorunlu","Eksik","Eski kanıt","Kritik","Engelleyici","Engeller"]
            rows=[[link(r["name"],"release",r["id"]),r["platform"],r["version_label"],label(r["state"]),r["required_count"],r["missing_count"],
                   r["stale_count"],r["critical"],r["blocker"]," · ".join(r["blockers"])] for r in readiness(request.user,org,pk)]
        else:
            data=playtest_analysis(request.user,org,pk)[section]
            if section=="sessions":
                columns=["Oturum","Katılımcı","Tamamladı","Tamamlanmadı","Zorunlu yanıtı eksik","Yorumlar"]
                rows=[[link(r["name"],"session",r["id"]),r["participants"],r["completed"],r["incomplete"],r["missing_required"]," · ".join(r["comments"] or [])] for r in data]
            elif section=="questions":
                columns=["Soru","Sıra","Tür","Cevap","Puan örneklemi","Ortalama puan","Yorumlar"]
                rows=[[r["prompt"],r["position"],label(r["kind"]),r["answers"],r["rating_sample"],r["average_rating"]," · ".join(r["comments"] or [])] for r in data]
            else:
                names=dict(Build.objects.filter(project=p).values_list("id","version_label"))
                columns=["Build","Cihaz","Açık","Kritik","Engelleyici","Önemli","Düşük"]
                rows=[[names[r["build_id"]],r["device"],r["open_count"],r["critical"],r["blocker"],r["major"],r["minor"]] for r in data]
        params={"project":pk} if release else {"project":pk,"section":section}
        actions=[link(fmt.upper()+" indir","export_report",org,"readiness" if release else "qa",fmt,**params) for fmt in ("csv","pdf","xlsx","json","xml")]
    if not release:actions.append(link("Build puanlarını karşılaştır","compare_builds",pk))
    def title(row):
        return row[0]["label"] if isinstance(row[0],dict) else row[0]
    rows.sort(key=title,reverse=filters.values.get("sort")=="-name")
    page=Paginator(rows,filters.values.get("page_size") or 25).get_page(request.GET.get("page"))
    return show(request,"Yayına hazırlık" if release else "QA raporları",columns=columns,rows=page.object_list,
        page=page_links(page),filters=filters,actions=actions,trail=[link(p.name,"project",pk)])

@screen("sessions",MANAGERS)
def compare(request,pk):
    p=project_for(request,pk)
    qs=Question.objects.filter(session__build__project=p,kind="rating").select_related("session__build")
    choices=[(str(q.pk),f"{q.session.build.version_label} · {q.session.name} · {q.prompt}") for q in qs.order_by("session__name","position")]
    form=forms.Form(request.GET or None)
    form.fields.update(left=choice("İlk soru",choices),right=choice("İkinci soru",choices),device=forms.CharField(label="Aynı cihaz koşulu"))
    rows=[]
    if form.is_valid():
        try:
            data=compare_ratings(request.user,p.organization_id,pk,**form.cleaned_data)
            names=dict(Build.objects.filter(project=p).values_list("id","version_label"))
            rows=[[names[r["build_id"]],r["sample"],r["average"]] for r in data]
        except WorkflowError as exc:form.add_error(None,str(exc))
    return show(request,"Build karşılaştırması",filters=form,columns=["Build","Örneklem","Ortalama puan"],rows=rows,
        trail=[link("QA raporları","qa_report",pk)],description="Aynı soru, amaç, yönerge, platform ve cihaz koşulunu seçin.")
