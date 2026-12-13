from django.urls import path
from common import audit_views, center, file_views

urlpatterns = [
    path("raporlar/",center.reports,name="report_center"),
    path("raporlar/<slug:family>/",center.reports,name="report_pick"),
    path("dosyalar/",file_views.files,name="files"),
    path("dosyalar/yeni/",file_views.manage,name="file_new"),
    path("dosyalar/<uuid:pk>/",file_views.detail,name="file_detail"),
    path("dosyalar/<uuid:pk>/arsiv/",file_views.manage,name="file_archive"),
    path("denetim/",audit_views.audit,name="audit"),
    path("denetim/<uuid:pk>/",audit_views.detail,name="audit_detail"),
    path("ayarlar/",center.settings_page,name="settings"),
]
