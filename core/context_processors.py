from django.conf import settings
from django.utils.functional import SimpleLazyObject

from places.public import places_shown

from .in_app import is_in_app_browser
from .languages import language_links


def languages(request):
    # base.html: the switch, hreflang alternates, canonical and og:locale
    # (core/languages.py).
    return {"LANGUAGE_LINKS": language_links(request)}


def site(request):
    return {
        "SITE_NAME": settings.SITE_NAME,
        # Whether templates may link to the vets and shelters pages (places/):
        # switched on and a place to show. Asked only by a page that uses it.
        "PLACES_VISIBLE": SimpleLazyObject(places_shown),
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
