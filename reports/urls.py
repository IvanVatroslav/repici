from django.urls import include, path

import core.converters  # noqa: F401  (registers the id converters)

from . import share_card, views_owner, views_post, views_public

app_name = "reports"

# Owner actions. Mounted twice: once with the magic-link token in the path,
# once without (then the ownership cookie must be present).
owner_patterns = [
    path("", views_owner.manage, name="manage"),
    path("uredi/", views_owner.edit, name="edit"),
    path("uredi/fotografije/", views_owner.photos, name="photos"),
    path("kontakt/", views_owner.contact_setting, name="contact_setting"),
    path("rijeseno/", views_owner.resolve, name="resolve"),
    path("produlji/", views_owner.extend, name="extend"),
    path("ponovno-aktiviraj/", views_owner.reactivate, name="reactivate"),
    path("obrisi/", views_owner.delete, name="delete"),
    path("slicni/odbaci/", views_owner.dismiss_lookalike, name="dismiss_lookalike"),
    path("potvrdi/", views_owner.confirm_address, name="confirm_address"),
]

urlpatterns = [
    path("", views_public.home, name="home"),
    path("prijava/<slug:type_slug>/", views_post.create, name="create"),
    path("oglasi/", views_public.report_list, name="list"),
    path("oglasi/karta/", views_public.report_map, name="map"),
    path("oglasi/karta.geojson", views_public.report_geojson, name="geojson"),
    path("oglas/<report_id:public_id>/", views_public.detail, name="detail"),
    path("oglas/<report_id:public_id>/plakat/", views_public.poster, name="poster"),
    path("oglas/<report_id:public_id>/slika.jpg", views_public.share_image, name="share_image"),
    path(
        "oglas/<report_id:public_id>/prica.jpg",
        views_public.share_image,
        {"kind": share_card.STORY},
        name="story_image",
    ),
    path(
        "oglas/<report_id:public_id>/pregled.jpg",
        views_public.share_image,
        {"kind": share_card.PREVIEW},
        name="preview_image",
    ),
    path("oglas/<report_id:public_id>/slika/", views_public.image_page, name="image_page"),
    path(
        "oglas/<report_id:public_id>/slika/prica/",
        views_public.image_page,
        {"kind": share_card.STORY},
        name="story_page",
    ),
    path(
        "oglas/<report_id:public_id>/vlasnik/",
        include((owner_patterns, "owner"), namespace="owner"),
    ),
    path(
        "oglas/<report_id:public_id>/vlasnik/<str:token>/",
        include((owner_patterns, "owner_token"), namespace="owner_token"),
    ),
    # The "still looking" and "home" links from reminder emails (reports/nudges.py).
    path(
        "oglas/<report_id:public_id>/podsjetnik/produlji/<str:token>/",
        views_owner.reminder_action,
        {"action": "extend"},
        name="reminder_extend",
    ),
    path(
        "oglas/<report_id:public_id>/podsjetnik/rijeseno/<str:token>/",
        views_owner.reminder_action,
        {"action": "resolve"},
        name="reminder_resolve",
    ),
    path("izgubljena-poveznica/", views_owner.link_request, name="link_request"),
    path("izgubljena-poveznica/poslano/", views_owner.link_request_done, name="link_request_done"),
    path("privatnost/", views_public.privacy, name="privacy"),
    path("o-nama/", views_public.about, name="about"),
    path("podrzi/", views_public.support, name="support"),
    # The short address "/QD7JM8" is the site's last route, in core/urls.py.
]
