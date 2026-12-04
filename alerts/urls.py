from django.urls import path

from . import views

app_name = "alerts"

urlpatterns = [
    path("obavijesti/", views.signup, name="signup"),
    path("obavijesti/provjeri-email/", views.signup_done, name="signup_done"),
    path("obavijesti/potvrdi/<str:public_id>/<str:token>/", views.confirm, name="confirm"),
    path("obavijesti/odjava/<str:public_id>/<str:token>/", views.unsubscribe, name="unsubscribe"),
    path(
        "obavijesti/u-blizini/odjava/<str:public_id>/<str:token>/",
        views.nearby_stop,
        name="nearby_stop",
    ),
]
