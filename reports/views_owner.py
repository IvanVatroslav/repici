"""Owner views: manage a report via the magic link token or the ownership cookie."""

import functools

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from adapters.maps import map_config
from contacts.models import PosterContact
from core import ratelimit
from core.net import client_ip
from jobs.queue import enqueue
from messaging.services import owner_summaries

from . import nudges, ownership, services
from .forms import CONTACT_REQUIRED_TYPES, LinkRequestForm, PhotoAddForm, ReportDetailsForm
from .images import ACCEPT_ATTR
from .models import Report, Status
from .search_plan import plan_for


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


def _extended_message() -> str:
    return _("The report is active for another %(days)d days.") % {
        "days": settings.REPORT_EXPIRY_DAYS
    }


def _resolved_message() -> str:
    return _("Marked as resolved. We are glad! Thank you for letting us know.")


def _plan(report):
    """The search plan for an active lost cat or dog report, else None."""
    if report.effective_status != Status.ACTIVE:
        return None
    return plan_for(report.report_type, report.species)


def _poster_url(report) -> str:
    """The printable poster exists for active, visible lost and found reports."""
    if report.effective_status != Status.ACTIVE or report.report_type not in ("lost", "found"):
        return ""
    return reverse("reports:poster", args=[report.public_id])


def _ctx(request, report, **extra):
    token = request.owner_token
    ctx = {
        "report": report,
        "token": token,
        "urls": {
            name: ownership.owner_url(name, report.public_id, token)
            for name in (
                "manage",
                "edit",
                "photos",
                "contact_setting",
                "resolve",
                "extend",
                "delete",
            )
        },
    }
    ctx.update(extra)
    return ctx


@require_http_methods(["GET"])
@owner_required
def manage(request, report):
    contact = PosterContact.objects.filter(report=report).first()
    return render(
        request,
        "reports/manage.html",
        _ctx(
            request,
            report,
            photos=list(report.photos.all()),
            # Without a contact record (deleted by retention) the report cannot
            # be reactivated: nobody could be reached about it.
            can_extend=services.can_extend(report),
            can_resolve=services.can_resolve(report),
            expiry_days=settings.REPORT_EXPIRY_DAYS,
            has_contact=contact is not None,
            email_verified=bool(contact and contact.email_confirmed_at),
            accepts_messages=bool(contact and contact.consent_contact),
            contact_required=report.report_type in CONTACT_REQUIRED_TYPES,
            conversations=owner_summaries(report, _("The person who wrote to you")),
            plan=_plan(report),
            poster_url=_poster_url(report),
        ),
    )


@require_POST
@owner_required
def contact_setting(request, report):
    """Turn contact through the site on or off for this report."""
    contact = PosterContact.objects.filter(report=report).first()
    allow = request.POST.get("allow") == "1"
    if contact is not None and not allow and report.report_type in CONTACT_REQUIRED_TYPES:
        # Lost and found reports always accept messages while they are active;
        # resolving or deleting the report is how an owner stops them.
        messages.error(
            request,
            _(
                "The contact form cannot be turned off for lost and found reports. "
                "If you no longer need messages, mark the report as resolved or delete it."
            ),
        )
    elif contact is not None:
        contact.consent_contact = allow
        contact.consent_contact_at = timezone.now() if allow else None
        contact.save(update_fields=["consent_contact", "consent_contact_at", "updated_at"])
        if allow:
            messages.success(request, _("People can now contact you through the site."))
        else:
            messages.success(
                request,
                _(
                    "The contact form is turned off. Conversations you already have "
                    "stay open until you close them."
                ),
            )
    return redirect(ownership.owner_url("manage", report.public_id, request.owner_token))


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
    return _render_edit(request, report, form=form, status=status)


def _render_edit(request, report, *, form=None, photo_form=None, status=200):
    photos = list(report.photos.all())
    if form is None:
        form = ReportDetailsForm(instance=report, report_type=report.report_type)
    if photo_form is None:
        photo_form = PhotoAddForm(free_slots=settings.REPORT_MAX_PHOTOS - len(photos))
    return render(
        request,
        "reports/edit.html",
        _ctx(
            request,
            report,
            form=form,
            photo_form=photo_form,
            photos=photos,
            max_photos=settings.REPORT_MAX_PHOTOS,
            free_slots=settings.REPORT_MAX_PHOTOS - len(photos),
            max_mb=settings.PHOTO_MAX_BYTES // (1024 * 1024),
            min_side=settings.PHOTO_MIN_SIDE,
            photo_accept=ACCEPT_ATTR,
            map_config=map_config(),
        ),
        status=status,
    )


def _photo_id(request) -> int | None:
    try:
        return int(request.POST.get("photo", ""))
    except ValueError:
        return None


@require_POST
@owner_required
def photos(request, report):
    """Add photos, remove one, or make one the cover. Posted from the edit page."""
    back = ownership.owner_url("edit", report.public_id, request.owner_token) + "#photos"
    action = request.POST.get("action")
    if action == "add":
        count = report.photos.count()
        form = PhotoAddForm(
            request.POST, request.FILES, free_slots=settings.REPORT_MAX_PHOTOS - count
        )
        if not form.is_valid():
            return _render_edit(request, report, photo_form=form, status=400)
        try:
            added, skipped = services.add_photos(report, form.processed_photos)
        except services.PhotoRuleError:
            messages.error(
                request,
                _("A report can have at most %(n)d photos.") % {"n": settings.REPORT_MAX_PHOTOS},
            )
            return redirect(back)
        if added:
            messages.success(request, _("Photos added."))
        if skipped:
            messages.info(request, _("Photos that were already in the report were skipped."))
        return redirect(back)

    photo_id = _photo_id(request)
    if action == "remove" and photo_id is not None:
        try:
            services.remove_photo(report, photo_id)
        except services.PhotoRuleError:
            messages.error(request, _("The report needs at least one photo."))
        else:
            messages.success(request, _("Photo removed."))
        return redirect(back)
    if action == "cover" and photo_id is not None:
        try:
            services.make_cover(report, photo_id)
        except services.PhotoRuleError:
            pass
        else:
            messages.success(request, _("This photo is now shown first."))
        return redirect(back)
    return redirect(back)


@require_POST
@owner_required
def resolve(request, report):
    if services.resolve_report(report):
        messages.success(request, _resolved_message())
    return redirect(ownership.owner_url("manage", report.public_id, request.owner_token))


@require_POST
@owner_required
def extend(request, report):
    if services.extend_report(report):
        messages.success(request, _extended_message())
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
    return render(
        request,
        "reports/delete.html",
        _ctx(request, report, message_days=settings.MESSAGE_RETENTION_DAYS),
    )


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


@require_http_methods(["GET", "POST"])
def reminder_action(request, public_id: str, action: str, token: str):
    """A "still looking" or "home" link from a reminder email.

    The signed link works without the ownership cookie. Opening it only shows
    a confirmation page (mail scanners open links); the POST from that page
    makes the change. The page shows nothing private: the report's name or
    animal, and its public page.
    """
    report = Report.objects.filter(public_id=public_id).first()
    if report is None or not nudges.action_token_ok(token, public_id, action):
        return render(request, "reports/no_access.html", {"public_id": public_id}, status=403)
    done = ""
    if request.method == "POST":
        if action == nudges.EXTEND:
            done = _extended_message() if services.extend_report(report) else ""
        else:
            done = _resolved_message() if services.resolve_report(report) else ""
        if not done:
            done = _("This report is no longer active, so nothing was changed.")
    can = services.can_extend if action == nudges.EXTEND else services.can_resolve
    possible = can(report)
    return render(
        request,
        "reports/reminder_action.html",
        {
            "action": action,
            "done": done,
            "possible": possible,
            "label": report.name or report.get_species_display(),
            "public_url": (
                reverse("reports:detail", args=[public_id])
                if report.status != Status.HIDDEN
                else ""
            ),
            "expiry_days": settings.REPORT_EXPIRY_DAYS,
        },
    )
