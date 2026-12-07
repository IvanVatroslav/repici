"""What search engines may index: closed by default, opened page by page.

Every response carries ``X-Robots-Tag: noindex`` unless its view marked it
open (``open_to_search_engines`` or ``mark_indexable``). A header, not a
meta tag, so images, the poster, error pages and pages a new view adds are
covered too without touching any template; Google treats the two the same
(docs/DECISIONS.md, "Search engines").

robots.txt keeps crawlers only out of the admin. It must not list the pages
that say noindex: a crawler that may not fetch a page never reads its
noindex, and the bare address can still be listed in results.
"""

from functools import wraps
from http import HTTPStatus

from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from django.views.decorators.http import require_safe

NOINDEX = "noindex"
_INDEXABLE = "indexable"


def is_open_address(method: str, query_string: str) -> bool:
    """A page open to search engines is open only when read at its plain
    address: a filtered list, a later page or a form's answer is not."""
    return method in ("GET", "HEAD") and not query_string


def mark_indexable(request, response):
    """Open this response to search engines if it was read at a plain address."""
    if is_open_address(request.method, request.META.get("QUERY_STRING", "")):
        setattr(response, _INDEXABLE, True)
    return response


def open_to_search_engines(view):
    """A view whose successful pages search engines may index."""

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        response = view(request, *args, **kwargs)
        if response.status_code == HTTPStatus.OK:
            mark_indexable(request, response)
        return response

    return wrapped


class NoIndexMiddleware:
    """Adds ``X-Robots-Tag: noindex`` to every response not marked open."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not (getattr(response, _INDEXABLE, False) and response.status_code == HTTPStatus.OK):
            response["X-Robots-Tag"] = NOINDEX
        return response


@require_safe
def robots_txt(request):
    lines = [
        "User-agent: *",
        "Disallow: /admin/",
        "",
        f"Sitemap: {settings.SITE_URL}{reverse('sitemap')}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
