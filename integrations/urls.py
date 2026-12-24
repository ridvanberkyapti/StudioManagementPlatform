from django.urls import path
from . import account_views, drive, google, import_views, media, social, wireframes

urlpatterns = [
    path("ayarlar/profil/", account_views.profile, name="edit_profile"),
    path("ayarlar/sosyal-baglanti/kaldir/", social.unlink, name="social_unlink"),
    path("hesap/etkinlestir/", account_views.confirm, {"purpose":"activate"}, name="activate_account"),
    path("hesap/adres-dogrula/", account_views.confirm, {"purpose":"email"}, name="confirm_address"),
    path("uyeler/<uuid:pk>/yeni-davet/", account_views.reinvite, name="reinvite"),
    path("giris/google/", google.start, name="google_start"),
    path("giris/google/donus/", google.callback, name="google_callback"),
    path("giris/github/", social.start, {"provider": "github"}, name="github_start"),
    path("giris/github/donus/", social.callback, {"provider": "github"}, name="github_callback"),
    path("giris/discord/", social.start, {"provider": "discord"}, name="discord_start"),
    path("giris/discord/donus/", social.callback, {"provider": "discord"}, name="discord_callback"),
    path("studyo/drive/bagla/", drive.start, name="drive_connect"),
    path("studyo/drive/donus/", drive.callback, name="drive_callback"),
    path("studyo/drive/kaldir/", drive.disconnect, name="drive_disconnect"),
    path("varlik-medya/<uuid:pk>/onizleme/", media.serve_preview, name="asset_media_preview"),
    path("varlik-medya/<uuid:pk>/model/", media.serve_model, name="asset_media_model"),
    path("varlik-medya/<uuid:pk>/dosya/", media.serve_file, name="asset_media_file"),
    path("varlik-medya/<uuid:pk>/drive-indir/", media.serve_drive_download, name="asset_media_drive_download"),
    path("wireframe-sablonlari/", wireframes.panel, name="wireframe_templates"),
    path("wireframe-sablonlari/aktar/", wireframes.export_tasks, name="wireframe_export_tasks"),
    path("firmalar/aktar/", import_views.import_parties, name="import_parties"),
    path("veri-aktar/", import_views.import_hub, name="import_hub"),
    path("veri-aktar/<slug:entity>/", import_views.import_entity, name="import_entity"),
    path("veri-aktar/<slug:entity>/sablon.<slug:fmt>", import_views.import_template, name="import_template"),
]
