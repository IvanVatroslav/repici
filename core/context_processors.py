from django.conf import settings


def site(request):
    return {
        "SITE_NAME": settings.SITE_NAME,
        # Whether templates may link to the emergency page (places/).
        "PLACES_VISIBLE": settings.PLACES_VISIBLE,
        # The address people write to about the site (footer, privacy, manage page).
        "CONTACT_EMAIL": settings.CONTACT_EMAIL,
    }
