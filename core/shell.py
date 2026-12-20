from django.urls import reverse

from core.access import financial_projects
from core.models import Membership


ROLE_LABELS = {
    "admin": "Yönetici", "finance": "Finans", "project_manager": "Proje yöneticisi",
    "member": "Ekip üyesi", "sales": "Satış", "client": "Müşteri", "tester": "Testçi",
}

STUDIO_THEMES = {
    "magna_mater": [
        ("magna_mater", "Magna Mater · Editorial"),
        ("gda_tech", "GDA · Tech Hub"),
    ],
    "gda_tech": [
        ("gda_tech", "GDA · Tech Hub"),
    ],
}

# Groups only arrange destinations that have already passed the role filters.
GROUPS = (
    ("Projeler ve görevler", "folder", ("projects", "tasks")),
    ("Ekip yönetimi", "team", ("team", "members", "times")),
    ("Finans ve maliyet", "wallet", ("costs", "expenses", "rates", "bills", "payments")),
    ("Sözleşme ve müşteri", "contract", ("portal", "trade_contracts", "deliveries", "changes", "trade_quotes")),
    ("Build ve yayın", "rocket", ("builds", "releases")),
    ("Test ve kalite", "bug", ("sessions", "bugs", "tester_portal")),
    ("Varlık kütüphanesi", "box", ("asset_catalog", "asset_risks", "files")),
    ("Publisher CRM", "contact", ("opportunities", "parties", "crm_followups", "crm_pipeline")),
    ("Raporlar", "chart", ("report_center", "trade_reports", "import_hub", "audit")),
    ("Ayarlar", "gear", ("settings", "studio")),
)

MODULES = (
    ("Projeler", "folder", "projects", ("admin", "finance", "project_manager", "member", "sales")),
    ("Görevler", "task", "tasks", ("admin", "project_manager", "member")),
    ("Ekip ve kapasite", "team", "team", ("admin", "finance", "project_manager", "member")),
    ("Maliyet yönetimi", "grid", "costs", ("admin", "finance", "project_manager")),
    ("Çalışma kayıtları", "task", "times", ("admin", "finance", "project_manager", "member")),
    ("Dış giderler", "folder", "expenses", ("admin", "finance", "project_manager")),
    ("Tarifeler", "grid", "rates", ("admin", "finance")),
    ("Üyeler", "team", "members", ("admin",)),
    ("Müşteri alanı", "grid", "portal", ("client",)),
    ("Sözleşmeler", "folder", "trade_contracts", ("admin", "finance", "project_manager", "client", "sales")),
    ("Teslimatlar", "folder", "deliveries", ("admin", "finance", "project_manager", "client", "member")),
    ("Ek iş talepleri", "task", "changes", ("admin", "finance", "project_manager", "client")),
    ("Teklifler", "folder", "trade_quotes", ("admin", "finance", "project_manager", "sales", "client")),
    ("Faturalandırma", "grid", "bills", ("admin", "finance", "project_manager")),
    ("Ödemeler", "grid", "payments", ("admin", "finance")),
    ("Ticari raporlar", "grid", "trade_reports", ("admin", "finance", "project_manager")),
    ("Build arşivi", "folder", "builds", ("admin", "project_manager", "member")),
    ("Yayınlar", "folder", "releases", ("admin", "project_manager", "member")),
    ("Test oturumları", "task", "sessions", ("admin", "project_manager", "member")),
    ("Hatalar", "task", "bugs", ("admin", "project_manager", "member")),
    ("Test davetlerim", "task", "tester_portal", ("tester",)),
    ("Varlık kütüphanesi", "folder", "asset_catalog", ("admin", "project_manager", "member")),
    ("Satış fırsatları", "team", "opportunities", ("admin", "sales", "finance", "project_manager")),
    ("Firmalar", "team", "parties", ("admin", "sales")),
    ("Satış takipleri", "task", "crm_followups", ("admin", "sales")),
    ("Satış hattı", "chart", "crm_pipeline", ("admin", "sales")),
    ("Lisans riskleri", "alert", "asset_risks", ("admin", "project_manager")),
    ("Rapor merkezi", "grid", "report_center", ("admin", "finance", "project_manager", "sales", "member")),
    ("Toplu veri aktarımı", "folder", "import_hub", ("admin", "sales")),
    ("Dosyalar", "folder", "files", tuple(ROLE_LABELS)),
    ("Denetim kayıtları", "task", "audit", ("admin","finance")),
    ("Profil ve ayarlar", "menu", "settings", tuple(ROLE_LABELS)),
    ("Stüdyo ayarları", "menu", "studio", ("admin",)),
)


def shell_context(request, page):
    memberships = list(Membership.objects.filter(user=request.user, active=True, user__is_active=True)
                       .select_related("organization").order_by("organization__name", "id"))
    selected = request.session.get("studio_org")
    member = next((m for m in memberships if str(m.organization_id) == selected),
                  memberships[0] if memberships else None)
    home = reverse("dashboard")
    links = [{"label": "Genel bakış", "icon": "grid", "url": home, "active": page == "dashboard"}]
    planned = []
    show_costs = bool(member and (member.role in ("admin", "finance") or (
        member.role == "project_manager" and financial_projects(request.user, member.organization_id).exists()
    )))
    groups = []
    if member:
        route = request.resolver_match.url_name
        if route in ("parties", "crm_followups", "crm_pipeline", "asset_risks", "import_hub", "import_entity"):
            page = "import_hub" if route in ("import_hub", "import_entity") else route
        visible = {}
        for label, icon, section, roles in MODULES:
            if member.role not in roles:
                continue
            if section in ("costs","expenses","bills","trade_reports") and not show_costs:
                continue
            if section:
                visible[section] = {"label": label, "icon": icon, "url": reverse(section), "active": page == section}
                links.append(visible[section])
            else:
                planned.append(label)
        for title, icon, sections in GROUPS:
            items = [visible[key] for key in sections if key in visible]
            if items:
                groups.append({"title": title, "icon": icon, "items": items,
                               "active": any(item["active"] for item in items)})
        links.append({"label": "Bildirimler", "icon": "alert", "url": reverse("inbox"),
                      "active": page == "inbox"})
    studio_themes = STUDIO_THEMES.get(member.organization.theme_preset, []) if member else []
    allowed_themes = ",".join(["light", "dark", "system", *[key for key, _ in studio_themes]])
    return {"memberships": memberships, "member": member, "nav_links": links, "nav_groups": groups,
            "planned_modules": planned, "role_name": ROLE_LABELS.get(member.role) if member else None,
            "page_name": page, "show_costs": show_costs,
            "studio_themes": studio_themes, "allowed_themes": allowed_themes}
