from django.urls import path
from . import google, import_views

urlpatterns = [
    path("giris/google/", google.start, name="google_start"),
    path("giris/google/donus/", google.callback, name="google_callback"),
    path("firmalar/aktar/", import_views.import_parties, name="import_parties"),
]
