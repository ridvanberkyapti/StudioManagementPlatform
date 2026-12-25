from django.urls import path
from assets import screens

urlpatterns = [
    path("varliklar/", screens.catalog, name="asset_catalog"),
    path("varliklar/yukle/", screens.quick_upload, name="asset_quick_upload"),
    path("varliklar/drive-toplu-aktar/", screens.bulk_drive_sync, name="asset_bulk_drive_sync"),
    path("varliklar/lisans-riskleri/", screens.risks, name="asset_risks"),
    path("varliklar/yeni/", screens.asset_form, name="asset_new"),
    path("varliklar/<uuid:pk>/", screens.detail, name="asset"),
    path("varliklar/<uuid:pk>/duzenle/", screens.asset_form, {"mode": "edit"}, name="asset_edit"),
    path("varliklar/<uuid:pk>/arsiv/", screens.asset_form, {"mode": "archive"}, name="asset_archive"),
    path("varliklar/<uuid:pk>/etiket/", screens.asset_form, {"mode": "tags"}, name="asset_tags"),
    path("varliklar/<uuid:pk>/surum/", screens.version_form, {"mode": "new"}, name="asset_version_new"),
    path("varlik-surumleri/<uuid:pk>/", screens.version, name="asset_version"),
    path("varlik-surumleri/<uuid:pk>/medya/", screens.version_media_upload, name="asset_version_media"),
    path("varlik-surumleri/<uuid:pk>/drive-aktar/", screens.version_drive_sync, name="asset_version_drive_sync"),
    path("varlik-surumleri/<uuid:pk>/lisans/", screens.version_form, {"mode": "review"}, name="asset_review"),
    path("varlik-surumleri/<uuid:pk>/kullanim/", screens.version_form, {"mode": "link"}, name="asset_link"),
]
