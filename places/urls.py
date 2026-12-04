from django.urls import path

from . import views

app_name = "places"

urlpatterns = [
    path("hitno/", views.emergency, name="emergency"),
    path("veterinari/", views.place_list, name="list"),
    path("veterinari/karta.geojson", views.place_geojson, name="geojson"),
]
