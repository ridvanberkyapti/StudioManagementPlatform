from django.urls import reverse

from core.access import financial_projects
from core.models import Membership


ROLE_LABELS = {
    "admin": "Yönetici", "finance": "Finans", "project_manager": "Proje yöneticisi",
    "member": "Ekip üyesi", "sales": "Satış", "client": "Müşteri", "tester": "Testçi",
}

# Groups keep a flat list for role-filtered navigation while declaring their 3 top sections.
GROUPS = (
    ("Projeler ve görevler", "folder", "Üretim", ("projects", "tasks")),
    ("Build ve yayın", "rocket", "Üretim", ("builds", "releases")),
    ("Test ve kalite", "bug", "Üretim", ("sessions", "bugs", "tester_portal")),
    ("Varlık kütüphanesi", "box", "Üretim", ("asset_catalog", "asset_risks", "wireframe_templates", "files")),
    ("Finans ve maliyet", "wallet", "Ticaret & Finans", ("costs", "expenses", "rates", "bills", "payments")),
    ("Sözleşme ve müşteri", "contract", "Ticaret & Finans", ("portal", "trade_contracts", "deliveries", "changes", "trade_quotes")),
    ("Publisher CRM", "contact", "Ticaret & Finans", ("opportunities", "parties", "crm_followups", "crm_pipeline")),
    ("Ekip yönetimi", "team", "Stüdyo", ("team", "members", "times")),
    ("Raporlar", "chart", "Stüdyo", ("report_center", "trade_reports", "import_hub", "audit")),
    ("Ayarlar", "gear", "Stüdyo", ("settings", "studio")),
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
    ("UI Wireframe şablonları", "grid", "wireframe_templates", ("admin", "project_manager", "member")),
    ("Satış fırsatları", "team", "opportunities", ("admin", "sales", "finance", "project_manager")),
    ("Firmalar", "team", "parties", ("admin", "sales")),
    ("Satış takipleri", "task", "crm_followups", ("admin", "sales")),
    ("Satış hattı", "chart", "crm_pipeline", ("admin", "sales")),
    ("Lisans riskleri", "alert", "asset_risks", ("admin", "project_manager")),
    ("Rapor merkezi", "grid", "report_center", ("admin", "finance", "project_manager", "sales", "member")),
    ("Toplu veri aktarımı", "folder", "import_hub", ("admin", "sales")),
    ("Dosyalar", "folder", "files", tuple(ROLE_LABELS)),
    ("Denetim kayıtları", "task", "audit", ("admin", "finance")),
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
        if route in ("parties", "crm_followups", "crm_pipeline", "asset_risks", "import_hub", "import_entity", "import_game_pack"):
            page = "import_hub" if route in ("import_hub", "import_entity", "import_game_pack") else route
        visible = {}
        for label, icon, section, roles in MODULES:
            if member.role not in roles:
                continue
            if section in ("costs", "expenses", "bills", "trade_reports") and not show_costs:
                continue
            if section:
                visible[section] = {"label": label, "icon": icon, "url": reverse(section), "active": page == section}
                links.append(visible[section])
            else:
                planned.append(label)
        for title, icon, section_name, sections in GROUPS:
            items = [visible[key] for key in sections if key in visible]
            if items:
                groups.append({"title": title, "icon": icon, "section": section_name, "items": items,
                               "active": any(item["active"] for item in items)})
        links.append({"label": "Bildirimler", "icon": "alert", "url": reverse("inbox"),
                      "active": page == "inbox"})
    studio_accent = member.organization.theme_preset if member else "piksel"
    return {"memberships": memberships, "member": member, "nav_links": links, "nav_groups": groups,
            "planned_modules": planned, "role_name": ROLE_LABELS.get(member.role) if member else None,
            "page_name": page, "show_costs": show_costs, "studio_accent": studio_accent}
