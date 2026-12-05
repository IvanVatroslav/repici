from django.urls import path

from . import views

app_name = "firstaid"

urlpatterns = [
    path("prva-pomoc/", views.entry_list, name="list"),
    path("prva-pomoc/<slug:slug>/", views.entry_detail, name="detail"),
]
