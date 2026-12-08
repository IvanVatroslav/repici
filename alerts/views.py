"""Public pages for radius alerts: sign up, confirm, unsubscribe.

None of these pages shows an address or a chosen place: the confirm and
unsubscribe pages show only the distance and the animals.
"""

from http import HTTPStatus

from django.conf import settings
from django.shortcuts import redirect, render
from django.utils.translation import get_language
from django.views.decorators.http import require_http_methods

from adapters.maps import map_config
from core import ratelimit
from core.dates import SECONDS_PER_HOUR, SECONDS_PER_MINUTE
from core.net import client_network
from core.search_engines import open_to_search_engines
from messaging.models import normalise_email

from . import links, services
from .forms import AlertSignupForm
from .models import (
    DEFAULT_RADIUS_CATS,
    DEFAULT_RADIUS_DOGS,
    AlertSubscription,
    NearbyFindsSubscription,
)


@require_http_methods(["GET", "POST"])
@open_to_search_engines  # the empty form only (core/search_engines.py)
def signup(request):
    window = settings.ALERT_SIGNUP_WINDOW
    if request.method == "POST":
        ip = client_network(request)
        if ratelimit.is_limited("alert-ip", ip, settings.ALERT_SIGNUP_IP_LIMIT, window):
            return render(request, "alerts/rate_limited.html", status=HTTPStatus.TOO_MANY_REQUESTS)
        form = AlertSignupForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            address = normalise_email(data["email"])
            ratelimit.record("alert-ip", ip, window)
            # Over the per-address limit nothing is sent, but the page is the
            # same, so the form never tells whether an address is known.
            if not ratelimit.is_limited(
                "alert-email", address, settings.ALERT_SIGNUP_EMAIL_LIMIT, window
            ):
                ratelimit.record("alert-email", address, window)
                services.sign_up(
                    email=data["email"],
                    point=data["point"],
                    radius_m=data["radius"],
                    species=data["species"],
                    language=get_language() or settings.LANGUAGE_CODE,
                )
            return redirect("alerts:signup_done")
        if form.is_honeypot_hit:
            return redirect("alerts:signup_done")
        status = HTTPStatus.BAD_REQUEST
    else:
        form = AlertSignupForm()
        status = HTTPStatus.OK
    return render(
        request,
        "alerts/signup.html",
        {
            "form": form,
            "map_config": map_config(),
            "radius_cats": DEFAULT_RADIUS_CATS,
            "radius_dogs": DEFAULT_RADIUS_DOGS,
            # Whole hours are said in hours ("one email an hour"), anything else in minutes.
            **interval_words(settings.ALERT_MIN_INTERVAL_SECONDS),
        },
        status=status,
    )


def interval_words(seconds: int) -> dict:
    """The alerts' interval for the signup page: interval_hours when it is
    whole hours, else interval_minutes (at least one)."""
    if seconds >= SECONDS_PER_HOUR and seconds % SECONDS_PER_HOUR == 0:
        return {"interval_hours": seconds // SECONDS_PER_HOUR, "interval_minutes": None}
    return {"interval_hours": None, "interval_minutes": max(1, seconds // SECONDS_PER_MINUTE)}


def signup_done(request):
    return render(request, "alerts/signup_done.html")


def _subscription(public_id: str) -> AlertSubscription | None:
    return AlertSubscription.objects.filter(public_id=public_id).first()


@require_http_methods(["GET", "POST"])
def confirm(request, public_id: str, token: str):
    """The link from the confirmation email. Opening it only shows a page
    (mail scanners open links); the button on it confirms."""
    subscription = _subscription(public_id)
    if subscription is None or not subscription.confirm_token_matches(token):
        return render(request, "alerts/link_invalid.html", status=HTTPStatus.NOT_FOUND)
    if request.method == "POST":
        services.confirm(subscription)
    return render(
        request,
        "alerts/confirm.html",
        {
            "confirmed": subscription.is_confirmed,
            "radius": subscription.radius_label,
            "species": subscription.get_species_display(),
            "unsubscribe_url": links.unsubscribe_url(subscription.public_id),
        },
    )


@require_http_methods(["GET", "POST"])
def unsubscribe(request, public_id: str, token: str):
    """The one-click link in every alert email. GET asks, POST deletes the row."""
    if not links.unsubscribe_token_ok(token, public_id):
        return render(request, "alerts/link_invalid.html", status=HTTPStatus.NOT_FOUND)
    subscription = _subscription(public_id)
    if request.method == "POST" and subscription is not None:
        subscription.delete()
        subscription = None
    return render(
        request,
        "alerts/unsubscribe.html",
        {
            "active": subscription is not None,
            "radius": subscription.radius_label if subscription else "",
            "species": subscription.get_species_display() if subscription else "",
        },
    )


@require_http_methods(["GET", "POST"])
def nearby_stop(request, public_id: str, token: str):
    """The stop link in emails about finds near a lost report. GET asks, POST stops.

    The page names no report: a forwarded email's link tells nothing more
    than that such emails exist.
    """
    if not links.nearby_stop_token_ok(token, public_id):
        return render(request, "alerts/link_invalid.html", status=HTTPStatus.NOT_FOUND)
    subscription = NearbyFindsSubscription.objects.filter(public_id=public_id).first()
    if request.method == "POST" and subscription is not None:
        subscription.delete()
        subscription = None
    return render(request, "alerts/nearby_stop.html", {"active": subscription is not None})
