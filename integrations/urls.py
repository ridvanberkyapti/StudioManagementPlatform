from django.urls import path
from . import account_views, google, import_views, social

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
    path("firmalar/aktar/", import_views.import_parties, name="import_parties"),
    path("veri-aktar/", import_views.import_hub, name="import_hub"),
    path("veri-aktar/<slug:entity>/", import_views.import_entity, name="import_entity"),
    path("veri-aktar/<slug:entity>/sablon.<slug:fmt>", import_views.import_template, name="import_template"),
]
