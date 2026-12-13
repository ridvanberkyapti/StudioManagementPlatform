from django.urls import path
from crm import screens

urlpatterns = [
    path("firmalar/", screens.parties, name="parties"),
    path("firmalar/yeni/", screens.directory_form, name="party_new"),
    path("firmalar/<uuid:pk>/", screens.directory_detail, name="party"),
    path("firmalar/<uuid:pk>/duzenle/", screens.directory_form, {"mode":"party_edit"}, name="party_edit"),
    path("firmalar/<uuid:pk>/kisi/", screens.directory_form, {"mode":"contact_new"}, name="contact_new"),
    path("kisiler/<uuid:pk>/", screens.directory_detail, {"contact":True}, name="contact"),
    path("kisiler/<uuid:pk>/duzenle/", screens.directory_form, {"mode":"contact_edit"}, name="contact_edit"),
    path("firsatlar/", screens.opp_list, name="opportunities"),
    path("satis-hatti/", screens.pipeline_view, name="crm_pipeline"),
    path("satis-takipleri/", screens.followups, name="crm_followups"),
    path("firmalar/<uuid:pk>/firsat/", screens.opp_form, {"mode":"new"}, name="opp_new"),
    path("firsatlar/<uuid:pk>/", screens.opp_detail, name="opp"),
    path("firsatlar/<uuid:pk>/duzenle/", screens.opp_form, {"mode":"edit"}, name="opp_edit"),
    path("firsatlar/<uuid:pk>/asama/", screens.opp_form, {"mode":"stage"}, name="opp_stage"),
    path("firsatlar/<uuid:pk>/gorusme/", screens.opp_form, {"mode":"activity"}, name="opp_activity"),
    path("firsatlar/<uuid:pk>/materyal/", screens.opp_form, {"mode":"material"}, name="opp_material"),
    path("firsatlar/<uuid:pk>/donusum/", screens.opp_form, {"mode":"convert"}, name="opp_convert"),
]
