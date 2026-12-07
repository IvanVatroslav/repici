"""Owner views: manage a report via the magic link token or the ownership cookie."""

import functools
from http import HTTPStatus

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.vary import vary_on_headers

from adapters import vision
from adapters.maps import map_config
from alerts import nearby
from contacts import confirmation, disclosure, phones
from contacts.models import PosterContact
from core import ratelimit
from core.net import client_network
from flags import services as flag_services
from jobs.queue import enqueue
from messaging.services import owner_summaries

from . import matching, nudges, ownership, services
from .forms import (
    CONTACT_REQUIRED_TYPES,
    LinkRequestForm,
    NearbyFindsFields,
    PhoneFields,
    PhotoAddForm,
    ReportDetailsForm,
)
from .images import ACCEPT_ATTR, BYTES_PER_MB
from .models import Report, ReportType, Status, photo_required
from .public import poster_url, to_public
from .search_plan import current_stage, shown_plan
from .sharing import offered, share_context, update_context

# Link emails one address may ask for in LINK_REQUEST_RATE_WINDOW.
LINK_EMAIL_RATE_LIMIT = 3


def owner_required(view):
    """Resolve the report and check the token or cookie. Hidden reports stay manageable.

    Without access the answer is the same "no access" page for every
    well-formed id, whether a report has it or not, so an outsider cannot
    tell a hidden report from a deleted one.
    """

    def no_access(request, public_id):
        return render(
            request, "reports/no_access.html", {"public_id": public_id}, status=HTTPStatus.FORBIDDEN
        )

    @functools.wraps(view)
    def wrapper(request, public_id: str, token: str | None = None):
        report = Report.objects.filter(public_id=public_id).first()
        if report is None:
            return no_access(request, public_id)
        token_ok = False
        if token:
            contact = PosterContact.objects.filter(report=report).first()
            token_ok = contact is not None and contact.token_matches(token)
            # The link alone never confirms (contacts/confirmation.py): only in
            # the browser that posted the report, or with the page's button.
            if confirmation.link_confirms(
                link_ok=token_ok,
                from_first_browser=ownership.posted_here(request, public_id),
                pressed_button=False,
            ):
                confirmation.confirm_poster(contact)
        if not token_ok and not ownership.has_cookie_access(request, public_id):
            return no_access(request, public_id)
        request.owner_token = token if token_ok else None
        response = view(request, report)
        if token_ok and report.pk is not None and response.status_code < HTTPStatus.BAD_REQUEST:
            # Opening the magic link also remembers this browser.
            ownership.remember(request, response, public_id)
        return response

    return wrapper


def _extended_message() -> str:
    return _("The report is active for another %(days)d days.") % {
        "days": settings.REPORT_EXPIRY_DAYS
    }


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
                "reactivate",
                "delete",
                "dismiss_lookalike",
                "confirm_address",
            )
        },
    }
    ctx.update(extra)
    return ctx


def _lookalikes(report) -> dict | None:
    """The "look-alikes nearby" section, or None when it is not shown at all.

    Shown only to the owner of an active lost report, and only while
    MATCHES_VISIBLE_TO_OWNERS is on (off until the evaluation set is good
    enough, see docs/NEEDS_OWNER.md).
    """
    if not (
        settings.MATCHES_VISIBLE_TO_OWNERS
        and vision.matching_enabled()
        and report.report_type == ReportType.LOST
        and report.effective_status == Status.ACTIVE
    ):
        return None
    return {
        "pending": matching.comparison_pending(report),
        "reports": matching.lookalikes_for(report),
    }


@require_http_methods(["GET"])
@owner_required
def manage(request, report):
    contact = PosterContact.objects.filter(report=report).first()
    active = report.effective_status == Status.ACTIVE
    # Sharing buttons for an active report, built from its public form only.
    sharing = share_context(to_public(report)) if active else {}
    share_local, share_english = (
        offered(sharing, lambda: share_context(to_public(report))) if active else ({}, None)
    )
    # The manage page has its own poster link, also for the plan; the share
    # block's sets keep theirs.
    sharing = {key: value for key, value in sharing.items() if key != "poster_url"}
    # Ended by its owner: tell the places it was shared in (also right after resolving).
    resolved = report.effective_status == Status.RESOLVED
    update = update_context(to_public(report)) if resolved else {}
    update_local, update_english = (
        offered(update, lambda: update_context(to_public(report))) if resolved else ({}, None)
    )
    plan = shown_plan(report.effective_status, report.report_type, report.species)
    conversations = owner_summaries(report, _("The person who wrote to you"))
    ask_confirm = bool(request.owner_token and contact and not contact.email_confirmed_at)
    return render(
        request,
        "reports/manage.html",
        _ctx(
            request,
            report,
            **sharing,
            **update,
            share_local=share_local,
            share_english=share_english,
            update_local=update_local,
            update_english=update_english,
            sharing=bool(sharing),
            update=bool(update),
            ending=report.outcome,
            can_reactivate=services.can_reactivate(report),
            # The finder's "What now?": a found report, or any animal no longer alive.
            finder_steps=active and (report.report_type == ReportType.FOUND or report.is_dead),
            photos=list(report.photos.all()),
            # Without a contact record (deleted by retention) the report cannot
            # be reactivated: nobody could be reached about it.
            can_extend=services.can_extend(report),
            can_resolve=services.can_resolve(report),
            expiry_days=settings.REPORT_EXPIRY_DAYS,
            has_contact=contact is not None,
            is_active=active,
            # Unconfirmed: the page's one lavender tile. Opened through the
            # emailed link it asks "is this your report?"; through the
            # cookie alone, and only while the report is active (it says
            # messages will follow), it asks the poster to open that link.
            email_step=bool(active and contact and not contact.email_confirmed_at),
            ask_confirm=ask_confirm,
            # The page's filled button is "Podijeli" while sharing is offered,
            # unless the "is this your report?" question is asked.
            sharing_leads=bool(sharing) and not ask_confirm,
            accepts_messages=bool(contact and contact.consent_contact),
            phone_shown=disclosure.phone_to_show(report.effective_status, contact) is not None,
            phone_waiting=disclosure.phone_waits_for_confirmation(contact),
            contact_required=report.report_type in CONTACT_REQUIRED_TYPES,
            conversations=conversations,
            # Unread messages come before the search plan.
            has_unread=any(c.unread_count for c in conversations),
            plan=plan,
            plan_stage=plan and current_stage(plan, (timezone.now() - report.created_at).days),
            poster_url=poster_url(
                report.public_id,
                report.effective_status,
                report.report_type,
                is_dead=report.is_dead,
            ),
            lookalikes=_lookalikes(report),
            held_by_site=flag_services.held_by_site(report),
        ),
    )


@require_POST
@owner_required
def confirm_address(request, report):
    """ "Yes, this is my report": the button on the page the emailed link opens.

    Only with the link's token in the address: the browser that holds just
    the ownership cookie may be the one that typed somebody else's address.
    """
    contact = PosterContact.objects.filter(report=report).first()
    if confirmation.link_confirms(
        link_ok=request.owner_token is not None and contact is not None,
        from_first_browser=False,
        pressed_button=True,
    ):
        confirmation.confirm_poster(contact)
        messages.success(
            request, _("Thank you. Your email address is confirmed and the report is yours.")
        )
    return redirect(ownership.owner_url("manage", report.public_id, request.owner_token))


@require_POST
@owner_required
def dismiss_lookalike(request, report):
    """ "Not my animal": the pair is never offered again, whatever happens later.

    The answer is the same whatever ``other`` names (a look-alike, any other
    report, a hidden one or none at all), so the form cannot be used to test
    which report ids exist. Only a report that could ever be offered as a
    look-alike (a found or spotted report of the same species) is recorded.
    """
    other = (
        Report.objects.filter(
            public_id=request.POST.get("other", ""),
            species=report.species,
            report_type__in=matching.counterpart_types(report.report_type),
        ).first()
        if report.report_type == ReportType.LOST
        else None
    )
    if other is not None:
        matching.dismiss(report, other)
    messages.success(request, _("Thank you. We will not show you that report again."))
    return redirect(
        ownership.owner_url("manage", report.public_id, request.owner_token) + "#lookalikes"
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


def _phone_form(contact, data=None):
    """The phone and "show my number" fields, or None without a contact record."""
    if contact is None:
        return None
    number = phones.parse(contact.phone)
    # Shown as people write it; a stored number that cannot be read is shown as it is.
    shown = phones.display(number) if number else contact.phone
    return PhoneFields(data, initial={"phone": shown, "show_phone": contact.phone_public})


def _nearby_form(report, data=None):
    """ "Email me about finds nearby", only for a lost report (alerts/nearby.py)."""
    if report.report_type != ReportType.LOST:
        return None
    return NearbyFindsFields(data, initial={"nearby_finds": nearby.is_on(report)})


def _save_nearby(report, nearby_form) -> None:
    if nearby_form is None:
        return
    if nearby_form.cleaned_data["nearby_finds"]:
        nearby.turn_on(report)
    else:
        nearby.turn_off(report)


def _photo_add_form(request, report):
    """The photos chosen on the edit page, or None when none were chosen."""
    if not request.FILES.getlist("photos"):
        return None
    free_slots = settings.REPORT_MAX_PHOTOS - report.photos.count()
    return PhotoAddForm(request.POST, request.FILES, free_slots=free_slots)


def _add_chosen_photos(request, report, photo_form) -> None:
    """Store the photos chosen with "Save changes", within every photo rule."""
    try:
        added, skipped = services.add_photos(report, photo_form.processed_photos)
    except services.PhotoRuleError:
        messages.error(
            request,
            _("A report can have at most %(n)d photos.") % {"n": settings.REPORT_MAX_PHOTOS},
        )
        return
    if added:
        messages.success(request, _("Photos added."))
    if skipped:
        messages.info(request, _("Photos that were already in the report were skipped."))


@require_http_methods(["GET", "POST"])
@vary_on_headers("User-Agent")  # templates/_in_app_line.html
@owner_required
def edit(request, report):
    """One form: the details and any photos chosen are saved together, so
    neither half is lost when the other is sent."""
    contact = PosterContact.objects.filter(report=report).first()
    photo_form = None
    if request.method == "POST":
        form = ReportDetailsForm(request.POST, instance=report, report_type=report.report_type)
        phone_form = _phone_form(contact, request.POST)
        phone_ok = phone_form is None or phone_form.is_valid()
        nearby_form = _nearby_form(report, request.POST)
        nearby_ok = nearby_form is None or nearby_form.is_valid()
        photo_form = _photo_add_form(request, report)
        photos_ok = photo_form is None or photo_form.is_valid()
        if form.is_valid() and phone_ok and nearby_ok and photos_ok:
            updated = form.save(commit=False)
            form.apply_to(updated)
            # The owner's emails follow the language they last saved in.
            updated.language = get_language()
            # Only the form's own columns: a full save would write back the
            # status this request read, over a moderator's hide meanwhile.
            updated.save(update_fields=[*form.saved_fields(), "language"])
            flag_services.screen_text(updated)
            if phone_form is not None:
                services.save_phone(
                    contact,
                    phone_form.cleaned_data["phone"],
                    phone_form.cleaned_data["show_phone"],
                )
            _save_nearby(updated, nearby_form)
            services.queue_matching(updated)
            messages.success(request, _("Changes saved."))
            if photo_form is not None:
                _add_chosen_photos(request, updated, photo_form)
            return redirect(ownership.owner_url("manage", report.public_id, request.owner_token))
        status = HTTPStatus.BAD_REQUEST
    else:
        form = ReportDetailsForm(instance=report, report_type=report.report_type)
        phone_form = _phone_form(contact)
        nearby_form = _nearby_form(report)
        status = HTTPStatus.OK
    photos = list(report.photos.all())
    return render(
        request,
        "reports/edit.html",
        _ctx(
            request,
            report,
            form=form,
            owner_page=True,  # templates/_in_app_line.html: its address needs the owner's rights
            phone_form=phone_form,
            nearby_form=nearby_form,
            # The phone's and the photos' errors join the summary at the top.
            extra_errors=[
                {"anchor": phone_form[name].id_for_label, "message": message}
                for name in ("phone", "show_phone")
                for message in (phone_form[name].errors if phone_form else [])
            ]
            + [
                {"anchor": "id_add_photos", "message": message}
                for message in (photo_form["photos"].errors if photo_form else [])
            ],
            photo_form=photo_form,
            # A browser never sends chosen files again: after any error they
            # must be chosen anew.
            photos_dropped=photo_form is not None,
            photos=photos,
            photos_required=photo_required(report.report_type, report.is_dead),
            max_photos=settings.REPORT_MAX_PHOTOS,
            free_slots=settings.REPORT_MAX_PHOTOS - len(photos),
            max_mb=settings.PHOTO_MAX_BYTES // BYTES_PER_MB,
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
    """Remove a photo or make one the cover. Posted from the edit page; new
    photos go with "Save changes" (``edit``)."""
    back = ownership.owner_url("edit", report.public_id, request.owner_token) + "#photos"
    action = request.POST.get("action")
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


def resolve_page(request, report, back_url: str, action: str = ""):
    """ "How did the search end?": one tap never resolves a report, because
    the ending is printed on its page, pictures and previews."""
    return render(
        request,
        "reports/resolve.html",
        {
            "label": report.title,
            "outcomes": services.outcomes_for(report.report_type),
            "back_url": back_url,
            "action": action,
        },
    )


@require_http_methods(["GET", "POST"])
@owner_required
def resolve(request, report):
    manage_url = ownership.owner_url("manage", report.public_id, request.owner_token)
    if not services.can_resolve(report):
        return redirect(manage_url)
    outcome = request.POST.get("outcome", "")
    if request.method == "GET" or not outcome:
        return resolve_page(request, report, manage_url)
    if services.resolve_report(report, outcome):
        messages.success(request, services.resolved_message(report))
    return redirect(manage_url)


@require_POST
@owner_required
def reactivate(request, report):
    if services.reactivate_report(report):
        messages.success(request, services.reactivated_message(report))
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
            ip = client_network(request)
            limit, window = settings.LINK_REQUEST_RATE_LIMIT, settings.LINK_REQUEST_RATE_WINDOW
            if not (
                ratelimit.is_limited("link-ip", ip, limit, window)
                or ratelimit.is_limited("link-email", email, LINK_EMAIL_RATE_LIMIT, window)
            ):
                ratelimit.record("link-ip", ip, window)
                ratelimit.record("link-email", email, window)
                # The email is in the language of the page the form was sent from.
                enqueue("reports.send_owner_links_for_email", email=email, language=get_language())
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
    state = (
        nudges.FORGED
        if report is None
        else nudges.check_action_token(token, public_id, action, report.reminder_links_run)
    )
    if state == nudges.FORGED:
        return render(
            request, "reports/no_access.html", {"public_id": public_id}, status=HTTPStatus.FORBIDDEN
        )
    if state == nudges.DEAD:
        # Our own link, but the report was made active again, fresh links
        # were asked for, or it is too old: say so, not "not your report".
        return render(
            request,
            "reports/reminder_link_dead.html",
            {"max_age_days": settings.NUDGE_LINK_MAX_AGE_DAYS},
            status=HTTPStatus.GONE,
        )
    done = ""
    if request.method == "POST":
        # The services decide on the row as it is now and bring ``report`` up
        # to date, so a refusal below says what the report is now.
        if action == nudges.EXTEND:
            done = _extended_message() if services.extend_report(report) else ""
        elif services.resolve_report(report, request.POST.get("outcome", "")):
            done = services.resolved_message(report)
    if report.said_resolved_in_review:
        unchanged = services.resolved_message(report)
    elif report.status == Status.REVIEW:
        unchanged = _("We are checking this report, so nothing was changed.")
    else:
        unchanged = _("This report is no longer active, so nothing was changed.")
    can = services.can_extend if action == nudges.EXTEND else services.can_resolve
    if request.method == "POST" and not done and not can(report):
        done = unchanged
    possible = can(report)
    return render(
        request,
        "reports/reminder_action.html",
        {
            "action": action,
            "done": done,
            "possible": possible,
            "unchanged": unchanged,
            "label": report.title,
            "public_url": (reverse("reports:detail", args=[public_id]) if report.is_public else ""),
            "expiry_days": settings.REPORT_EXPIRY_DAYS,
            "outcomes": services.outcomes_for(report.report_type),
        },
    )
