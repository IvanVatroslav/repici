from django.urls import path

from . import views

urlpatterns = [
    # The hyphen keeps it apart from a report's short code (reports/codes.py).
    path("stanje-sustava/", views.health_check, name="health_check"),
]
