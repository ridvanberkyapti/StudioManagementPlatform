from django.contrib.auth.views import LogoutView
from django.urls import include, path

from core import views
from common import exports, inbox

urlpatterns = [
    path("healthz/", views.healthz, name="healthz"),
    path("", include("integrations.urls")),
    path("", include("common.urls")),
    path("", include("assets.urls")),
    path("", include("crm.urls")),
    path("", include("releases.urls")),
    path("", include("contracts.urls")),
    path("", include("core.work_urls")),
    path("arayuz-rehberi/", views.components, name="components"),
    path("bildirimler/", views.inbox, name="inbox"),
    path("rapor/<uuid:org>/<slug:report>.<slug:fmt>", exports.export_report, name="export_report"),
    path("bildirim/<uuid:org>/<uuid:pk>/", inbox.detail, name="notification_detail"),
    path("bildirim/<uuid:org>/<uuid:pk>/okundu/", inbox.mark_read, name="notification_read"),
    path("", views.StudioLogin.as_view(), name="home"),
    path("panel/", views.dashboard, name="dashboard"),
    path("organizasyon/<uuid:org>/", views.switch_org, name="switch_org"),
    path("cikis/", LogoutView.as_view(next_page="home"), name="logout"),
]
