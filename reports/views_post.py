"""Posting a new report (no account needed)."""

from http import HTTPStatus

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods
from django.views.decorators.vary import vary_on_headers

from adapters.maps import map_config
from core import ratelimit
from core.dates import SECONDS_PER_DAY, SECONDS_PER_MINUTE
from core.net import client_network
from core.search_engines import open_to_search_engines
from messaging.models import normalise_email

from . import ownership
from .forms import ReportCreateForm
from .images import ACCEPT_ATTR, BYTES_PER_MB
from .models import ReportType
from .services import create_report

TYPE_SLUGS = {
    "nestao": ReportType.LOST,
    "pronaden": ReportType.FOUND,
    "viden": ReportType.SPOTTED,
}
SLUG_FOR_TYPE = {v: k for k, v in TYPE_SLUGS.items()}
POST_EMAIL_WINDOW = SECONDS_PER_DAY


def _too_many(request):
    """One answer for both limits, so it never says which one an address hit."""
    return render(
        request,
        "reports/rate_limited.html",
        {"window_minutes": settings.POST_RATE_WINDOW // SECONDS_PER_MINUTE},
        status=HTTPStatus.TOO_MANY_REQUESTS,
    )


def _held(request, report):
    """The site held the new report for a moderator (flags/screening.py): its
    public page does not exist yet, so the poster goes to the manage page.
    The answer names neither the reason nor another report."""
    messages.success(
        request,
        _(
            "Your report is saved. Before others can see it, a moderator will check it; "
            "you do not need to do anything. One more important step: open the email we "
            "have just sent you and tap the first link in it. From then on we email you "
            "whenever someone writes to you. Until you do, you get only one short "
            "email, when the first message arrives. Can't see it? Look in your "
            "spam folder."
        ),
    )
    response = redirect(ownership.owner_url("manage", report.public_id))
    ownership.remember(request, response, report.public_id)
    ownership.remember_posted(request, response, report.public_id)
    return response


@require_http_methods(["GET", "POST"])
@vary_on_headers("User-Agent")  # templates/_in_app_line.html
@open_to_search_engines  # the empty form only: a sent form's answer stays noindex
def create(request, type_slug: str):
    report_type = TYPE_SLUGS.get(type_slug)
    if report_type is None:
        raise Http404
    if request.method == "POST":
        network = client_network(request)
        if ratelimit.is_limited(
            "post", network, settings.POST_RATE_LIMIT, settings.POST_RATE_WINDOW
        ):
            return _too_many(request)
        form = ReportCreateForm(request.POST, request.FILES, report_type=report_type)
        if form.is_valid():
            # Every report emails its address, so the address has its own
            # daily cap: one connection must not fill a stranger's inbox.
            address = normalise_email(form.cleaned_data["email"])
            if ratelimit.is_limited(
                "post-email", address, settings.POST_EMAIL_DAILY_LIMIT, POST_EMAIL_WINDOW
            ):
                return _too_many(request)
            report = create_report(form)
            ratelimit.record("post", network, settings.POST_RATE_WINDOW)
            ratelimit.record("post-email", address, POST_EMAIL_WINDOW)
            if not report.is_public:
                return _held(request, report)
            # Tagged "posted": the report page puts the sharing buttons and,
            # for a found report, the finder's next steps right under it.
            # The report page shows these under "Oglas je objavljen", the first in bold.
            messages.success(
                request,
                _("Open the email we have just sent you and tap the first link in it."),
                extra_tags="posted",
            )
            messages.success(
                request,
                _(
                    "From then on we email you whenever someone writes to you. Until you "
                    "do, you get only one short email, when the first message arrives."
                ),
                extra_tags="posted",
            )
            if form.cleaned_data["show_phone"]:
                # contacts/disclosure.py shows the number only after that step.
                messages.success(
                    request,
                    _(
                        "Your phone number will appear on the report and the poster once "
                        "you open the link."
                    ),
                    extra_tags="posted",
                )
            response = redirect("reports:detail", public_id=report.public_id)
            ownership.remember(request, response, report.public_id)
            ownership.remember_posted(request, response, report.public_id)
            return response
        status = HTTPStatus.BAD_REQUEST
    else:
        form = ReportCreateForm(report_type=report_type)
        status = HTTPStatus.OK
    return render(
        request,
        "reports/create.html",
        {
            "form": form,
            "report_type": report_type,
            "max_photos": settings.REPORT_MAX_PHOTOS,
            "max_mb": settings.PHOTO_MAX_BYTES // BYTES_PER_MB,
            "min_side": settings.PHOTO_MIN_SIDE,
            "photo_accept": ACCEPT_ATTR,
            "map_config": map_config(),
        },
        status=status,
    )
