from django.urls import path

import core.converters  # noqa: F401  (registers the id converters)

from . import views

app_name = "alerts"

urlpatterns = [
    path("obavijesti/", views.signup, name="signup"),
    path("obavijesti/provjeri-email/", views.signup_done, name="signup_done"),
    path(
        "obavijesti/potvrdi/<subscription_id:public_id>/<str:token>/", views.confirm, name="confirm"
    ),
    path(
        "obavijesti/odjava/<subscription_id:public_id>/<str:token>/",
        views.unsubscribe,
        name="unsubscribe",
    ),
    path(
        "obavijesti/u-blizini/odjava/<subscription_id:public_id>/<str:token>/",
        views.nearby_stop,
        name="nearby_stop",
    ),
]
