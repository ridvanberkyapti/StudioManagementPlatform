from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from contracts.workspace import finance_projects
from core.access import financial_projects
from core.choices import Role
from core.work_queries import projects, search
from core.workspace import ListFilter, link, listing, screen

REPORT_ROLES = ("admin", "finance", "project_manager", "sales", "member")
# Label, description, destination, roles, project scope, report parameters
REPORTS = {
    "maliyet": ("Proje maliyeti", "Onaylı işçilik ve dış giderler", "cost_report", ("admin","finance","project_manager"), "finance", {}),
    "kapasite": ("Kapasite planı", "Haftalık kapasite ve ekip atamaları", "team", ("admin","finance","project_manager","member"), None, {}),
    "butce": ("Bütçe görünümü", "Gerçekleşen, kalan bütçe ve tahmin", "cost_report", ("admin","finance","project_manager"), "finance", {}),
    "alacak": ("Sözleşme ve açık alacak", "Sözleşme değeri, tahsilat ve bakiye", "trade_report", ("admin","finance","project_manager"), "commercial", {}),
    "hata": ("Build bazlı hatalar", "Build, cihaz ve önem derecesi", "qa_report", ("admin","project_manager"), "project", {"section":"bugs"}),
    "test": ("Test sonuçları", "Cevaplar, eksikler ve puan örneklemi", "qa_report", ("admin","project_manager"), "project", {"section":"questions"}),
    "satis": ("Satış hattı", "Aşamalar, takipler ve döviz bazında tahmin", "crm_pipeline", ("admin","sales"), None, {}),
    "yayin": ("Yayına hazırlık", "Kontrol listesi ve yayın engelleri", "release_report", ("admin","project_manager"), "project", {}),
    "lisans": ("Varlık lisans riskleri", "Sürüm lisansı ve proje kullanımı", "asset_risks", ("admin","project_manager"), None, {}),
}


@screen("report_center", REPORT_ROLES)
def reports(request, family=None):
    member = request.studio
    visible = {key: spec for key, spec in REPORTS.items() if member.role in spec[3]
               and (spec[4] not in ("finance","commercial") or request.workspace["show_costs"])}
    if family is None:
        families = []
        for key, (title, description, route, _, scope, _) in visible.items():
            item = link(title,"report_pick",key) if scope else link(title,route)
            families.append({**item,"description":description})
        return render(request,"common/reports.html",{**request.workspace,"page_title":"Rapor merkezi","families":families})
    if family not in visible:
        raise PermissionDenied
    title, _, route, _, scope, params = visible[family]
    if scope == "finance":
        rows = financial_projects(request.user,member.organization_id)
    elif scope == "commercial":
        rows = finance_projects(request)
    elif scope == "project":
        rows = projects(request)
    else:
        raise PermissionDenied
    filters = ListFilter(request,{"q":search("Proje adı")},[("name","Proje adı"),("code","Kod")])
    if filters.values.get("q"):
        rows = rows.filter(name__icontains=filters.values["q"])
    return listing(request,title,rows,filters,filters.values.get("sort") or "name",["Proje","Kod"],
                   lambda p:[link(p.name,route,p.pk,**params),p.code],trail=[link("Rapor merkezi","report_center")])


@screen("settings", Role.values)
def settings_page(request):
    from integrations.google import configured
    actions = [link("Stüdyo ayarları","studio"),link("Üye yönetimi","members")] if request.studio.role=="admin" else []
    return render(request,"common/settings.html",{**request.workspace,"google_enabled":configured(), "page_title":"Profil ve ayarlar","actions":actions})
