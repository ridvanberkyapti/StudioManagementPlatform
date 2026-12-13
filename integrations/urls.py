from django.urls import path
from . import account_views, google, import_views

urlpatterns = [
    path("ayarlar/profil/", account_views.profile, name="edit_profile"),
    path("hesap/etkinlestir/", account_views.confirm, {"purpose":"activate"}, name="activate_account"),
    path("hesap/adres-dogrula/", account_views.confirm, {"purpose":"email"}, name="confirm_address"),
    path("uyeler/<uuid:pk>/yeni-davet/", account_views.reinvite, name="reinvite"),
    path("giris/google/", google.start, name="google_start"),
    path("giris/google/donus/", google.callback, name="google_callback"),
    path("firmalar/aktar/", import_views.import_parties, name="import_parties"),
]
