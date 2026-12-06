from django.urls import path

from . import views

app_name = "firstaid"

urlpatterns = [
    path("prva-pomoc/", views.entry_list, name="list"),
    path("prva-pomoc/<slug:slug>/", views.entry_detail, name="detail"),
    path("sto-smije/", views.guide_list, name="guide_list"),
    path("sto-smije/<slug:slug>/", views.guide_detail, name="guide_detail"),
]
