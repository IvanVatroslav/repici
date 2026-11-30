"""Owner views: manage a report via the magic link token or the ownership cookie."""

import functools

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from adapters.maps import map_config
from contacts.models import PosterContact
from core import ratelimit
from core.net import client_ip
from jobs.queue import enqueue

from . import ownership
from .forms import LinkRequestForm, ReportDetailsForm
from .models import Report, Status


def owner_required(view):
    """Resolve the report and check the token or cookie. Hidden reports stay manageable."""

    @functools.wraps(view)
    def wrapper(request, public_id: str, token: str | None = None):
        report = Report.objects.filter(public_id=public_id).first()
        if report is None:
            raise Http404
        token_ok = False
        if token:
            contact = PosterContact.objects.filter(report=report).first()
            token_ok = contact is not None and contact.token_matches(token)
            if token_ok and contact.email_confirmed_at is None:
                contact.email_confirmed_at = timezone.now()
                contact.save(update_fields=["email_confirmed_at", "updated_at"])
        if not token_ok and not ownership.has_cookie_access(request, public_id):
            return render(request, "reports/no_access.html", {"public_id": public_id}, status=403)
        request.owner_token = token if token_ok else None
        response = view(request, report)
        if token_ok and report.pk is not None and response.status_code < 400:
            # Opening the magic link also remembers this browser.
            ownership.remember(request, response, public_id)
        return response

    return wrapper


def _ctx(request, report, **extra):
    token = request.owner_token
    ctx = {
        "report": report,
        "token": token,
        "urls": {
            name: ownership.owner_url(name, report.public_id, token)
            for name in ("manage", "edit", "resolve", "extend", "delete")
        },
    }
    ctx.update(extra)
    return ctx


@require_http_methods(["GET"])
@owner_required
def manage(request, report):
    return render(
        request,
        "reports/manage.html",
        _ctx(
            request,
            report,
            photos=list(report.photos.all()),
            can_extend=report.effective_status in (Status.ACTIVE, Status.EXPIRED),
            can_resolve=report.effective_status in (Status.ACTIVE, Status.EXPIRED),
            expiry_days=settings.REPORT_EXPIRY_DAYS,
        ),
    )


@require_http_methods(["GET", "POST"])
@owner_required
def edit(request, report):
    if request.method == "POST":
        form = ReportDetailsForm(request.POST, instance=report, report_type=report.report_type)
        if form.is_valid():
            updated = form.save(commit=False)
            form.apply_to(updated)
            updated.save()
            messages.success(request, _("Changes saved."))
            return redirect(ownership.owner_url("manage", report.public_id, request.owner_token))
        status = 400
    else:
        form = ReportDetailsForm(instance=report, report_type=report.report_type)
        status = 200
    return render(
        request,
        "reports/edit.html",
        _ctx(request, report, form=form, map_config=map_config()),
        status=status,
    )


@require_POST
@owner_required
def resolve(request, report):
    if report.effective_status in (Status.ACTIVE, Status.EXPIRED):
        report.resolve()
        messages.success(
            request, _("Marked as resolved. We are glad! Thank you for letting us know.")
        )
    return redirect(ownership.owner_url("manage", report.public_id, request.owner_token))


@require_POST
@owner_required
def extend(request, report):
    if report.effective_status in (Status.ACTIVE, Status.EXPIRED):
        report.extend()
        messages.success(
            request,
            _("The report is active for another %(days)d days.")
            % {"days": settings.REPORT_EXPIRY_DAYS},
        )
    return redirect(ownership.owner_url("manage", report.public_id, request.owner_token))


@require_http_methods(["GET", "POST"])
@owner_required
def delete(request, report):
    if request.method == "POST":
        public_id = report.public_id
        report.delete_with_files()
        messages.success(request, _("The report, its photos and your contact details are deleted."))
        response = redirect("reports:home")
        ownership.forget(request, response, public_id)
        return response
    return render(request, "reports/delete.html", _ctx(request, report))


@require_http_methods(["GET", "POST"])
def link_request(request):
    """Send fresh owner links for every report posted with an email address.

    This is the recovery path for people who lost the email and the cookie,
    including people who want their data deleted. The response is the same
    whether or not the address is known.
    """
    if request.method == "POST":
        form = LinkRequestForm(request.POST)
        if form.is_valid() and not form.cleaned_data.get("website"):
            email = form.cleaned_data["email"].strip().lower()
            ip = client_ip(request)
            limit, window = settings.LINK_REQUEST_RATE_LIMIT, settings.LINK_REQUEST_RATE_WINDOW
            if not (
                ratelimit.is_limited("link-ip", ip, limit, window)
                or ratelimit.is_limited("link-email", email, 3, window)
            ):
                ratelimit.record("link-ip", ip, window)
                ratelimit.record("link-email", email, window)
                enqueue("reports.send_owner_links_for_email", email=email)
            return redirect("reports:link_request_done")
        if form.is_valid():  # honeypot filled
            return redirect("reports:link_request_done")
    else:
        form = LinkRequestForm()
    return render(request, "reports/link_request.html", {"form": form})


def link_request_done(request):
    return render(request, "reports/link_request_done.html")
