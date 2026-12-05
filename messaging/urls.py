from django.urls import path

import core.converters  # noqa: F401  (registers the id converters)

from . import views

app_name = "messaging"

urlpatterns = [
    path("oglas/<report_id:public_id>/kontakt/", views.contact, name="contact"),
    path("poruka-poslana/", views.contact_sent, name="contact_sent"),
    path("razgovor/<conversation_id:conversation_id>/", views.thread, name="thread"),
    path(
        "razgovor/<conversation_id:conversation_id>/slika/<message_id:message_id>/",
        views.message_photo,
        name="message_photo",
    ),
    path(
        "razgovor/<conversation_id:conversation_id>/<str:token>/",
        views.thread_token,
        name="thread_token",
    ),
]
