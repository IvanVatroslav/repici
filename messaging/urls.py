from django.urls import path

from . import views

app_name = "messaging"

urlpatterns = [
    path("oglas/<str:public_id>/kontakt/", views.contact, name="contact"),
    path("poruka-poslana/", views.contact_sent, name="contact_sent"),
    path("razgovor/<str:conversation_id>/", views.thread, name="thread"),
    path(
        "razgovor/<str:conversation_id>/slika/<int:message_id>/",
        views.message_photo,
        name="message_photo",
    ),
    path("razgovor/<str:conversation_id>/<str:token>/", views.thread_token, name="thread_token"),
]
