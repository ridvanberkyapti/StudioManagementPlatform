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
        extra_actions = [link("Toplu veri aktarımı", "import_hub")] if member.role in ("admin", "sales") else []
        return render(request,"common/reports.html",{**request.workspace,"page_title":"Rapor merkezi","families":families,"extra_actions":extra_actions})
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
    from django.urls import reverse
    from integrations.google import configured
    from integrations.models import GoogleIdentity, SocialAccount
    from integrations.social import provider_configured

    linked = list(SocialAccount.objects.filter(user=request.user).order_by("provider"))
    by_provider = {sa.provider: sa for sa in linked}
    has_google_legacy = GoogleIdentity.objects.filter(user=request.user).exists()
    if "google" not in by_provider and has_google_legacy:
        linked.append({"provider": "google", "get_provider_display": "Google", "provider_email": request.user.email})

    google_ok = configured()
    github_ok = provider_configured("github")
    discord_ok = provider_configured("discord")
    provider_flags = {"google": google_ok, "github": github_ok, "discord": discord_ok}
    oauth_providers = []
    for key, label in (("google", "Google"), ("github", "GitHub"), ("discord", "Discord")):
        sa = by_provider.get(key)
        is_linked = bool(sa) or (key == "google" and has_google_legacy)
        email = sa.provider_email if sa else (request.user.email if is_linked else "")
        oauth_providers.append({
            "key": key,
            "label": label,
            "configured": provider_flags[key],
            "linked": is_linked,
            "provider_email": email,
            "start_url": reverse(f"{key}_start"),
            "callback_path": f"/giris/{key}/donus/",
        })

    actions = [link("Profilimi düzenle", "edit_profile")]
    if request.studio.role == "admin":
        actions.extend([link("Stüdyo ayarları", "studio"), link("Üye yönetimi", "members")])
    return render(request,"common/settings.html",{
        **request.workspace,
        "google_enabled": google_ok,
        "github_enabled": github_ok,
        "discord_enabled": discord_ok,
        "social_accounts": linked,
        "oauth_providers": oauth_providers,
        "page_title": "Profil ve ayarlar",
        "actions": actions,
    })
