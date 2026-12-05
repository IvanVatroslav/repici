from django.urls import path

import core.converters  # noqa: F401  (registers the id converters)

from . import views

app_name = "flags"

urlpatterns = [
    path("oglas/<report_id:public_id>/sumnjiv/", views.flag, name="flag"),
    # No report in the address: the page is the same whatever was flagged.
    path("sumnjiv-oglas/hvala/", views.thanks, name="thanks"),
]
