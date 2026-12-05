from django.conf import settings

from .in_app import is_in_app_browser
from .languages import language_links


def languages(request):
    # base.html: the switch, hreflang alternates, canonical, og:locale and
    # the suggestion line (core/languages.py).
    return {"LANGUAGE_LINKS": language_links(request)}


def site(request):
    return {
        "SITE_NAME": settings.SITE_NAME,
        # Whether templates may link to the emergency page (places/).
        "PLACES_VISIBLE": settings.PLACES_VISIBLE,
        # Whether templates may link to the first-aid section (firstaid/).
        "FIRST_AID_VISIBLE": settings.FIRST_AID_VISIBLE,
        # Whether templates may link to the support page (/podrzi/).
        "SUPPORT_PAGE_VISIBLE": settings.SUPPORT_PAGE_VISIBLE,
        # The address people write to about the site (footer, privacy, manage page).
        "CONTACT_EMAIL": settings.CONTACT_EMAIL,
        # Read only by templates/_in_app_line.html; a view whose template
        # includes it sends "Vary: User-Agent".
        "IN_APP_BROWSER": is_in_app_browser(request.headers.get("User-Agent", "")),
    }
