"""The contact form on report pages and the conversation pages.

Templates receive only the frozen view objects built here (and the public
report representation from reports/public.py), never model instances, so a
template cannot reach the other participant's email address, the poster's
phone number or the secret mark.
"""

from dataclasses import dataclass, field
from datetime import datetime
from http import HTTPStatus

from django.conf import settings
from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_http_methods

from contacts import confirmation
from core.net import client_network
from reports import ownership
from reports import services as report_services
from reports.models import Report, ReportType, Status
from reports.public import PublicReport, public_queryset, to_public
from reports.views_owner import resolve_page

from . import access, advice, risk, services, starters
from .forms import BLOCKED_CONTENT_MESSAGE, ContactForm, FlagForm, ReplyForm
from .models import ClosedBy, Conversation, Message, Participant, Role


def _neutral_error() -> str:
    return _("Your message could not be sent.")


@require_http_methods(["GET", "POST"])
def contact(request, public_id: str):
    report = Report.objects.publicly_visible().filter(public_id=public_id).first()
    if report is None:
        raise Http404
    is_owner = ownership.has_cookie_access(request, public_id)
    accepting = services.accepts_messages(report)
    status = HTTPStatus.OK
    form = ContactForm()
    if request.method == "POST" and accepting and not is_owner:
        form = ContactForm(request.POST, request.FILES)
        status = HTTPStatus.BAD_REQUEST
        if form.is_valid():
            data = form.cleaned_data
            decoy = starters.decoy(starters.browser_key(request), report.public_id, data["email"])
            try:
                result = services.start_or_continue(
                    report,
                    email=data["email"],
                    first_name=data.get("first_name", ""),
                    body=data["message"],
                    ip=client_network(request),
                    language=get_language() or "hr",
                    decoy=decoy,
                    remembered=frozenset(access.remembered_ids(request)),
                    started=frozenset(starters.started_ids(request)),
                    photo=form.processed_photo,
                )
            except services.RateLimited:
                return render(
                    request, "messaging/rate_limited.html", status=HTTPStatus.TOO_MANY_REQUESTS
                )
            except services.BlockedContent:
                form.add_error("message", BLOCKED_CONTENT_MESSAGE)
            except (services.Blocked, services.Closed):
                form.add_error(None, _neutral_error())
            except services.NotAccepting:
                accepting = False
            else:
                if result.opened_here:
                    # A browser that already holds this conversation: show it.
                    messages.success(request, _("Message sent."))
                    return redirect("messaging:thread", result.conversation.public_id)
                # Every other outcome gets the same page and the same kind of
                # cookie: the real entry if this browser started (or went on
                # with) the conversation, else this browser's decoy
                # (messaging/starters.py).
                response = redirect("messaging:contact_sent")
                starters.remember(request, response, result.sender_id or decoy)
                return response
    return render(
        request,
        "messaging/contact.html",
        {
            "report": to_public(public_queryset().get(pk=report.pk)),
            "form": form,
            "accepting": accepting,
            "is_owner": is_owner,
            "contact_safety": advice.safety_lines(Role.SENDER, report.kind),
        },
        status=status,
    )


@require_GET
def contact_sent(request):
    # The page names no report, so the advice cannot depend on its type.
    return render(request, "messaging/contact_sent.html", {"safety": advice.LINES[advice.UNKNOWN]})


# --- Conversation page -------------------------------------------------------


@dataclass(frozen=True)
class MessageView:
    mine: bool
    author: str
    body: str
    created_at: datetime
    risk: tuple[str, ...]
    show_risk: bool
    via_contact_form_note: bool
    # messaging.risk.warning_signs of the other person's message (a phone
    # number, a chat app, a special tariff); empty for the viewer's own.
    leaving_site: tuple[str, ...]
    # Address of the rights-checked photo view, "" without a photo.
    photo_url: str
    photo_width: int | None
    photo_height: int | None


@dataclass(frozen=True)
class ThreadView:
    conversation_id: str
    is_poster: bool
    is_open: bool
    closed_by: str
    other_label: str
    me_verified: bool
    report: PublicReport | None
    report_gone: bool
    # The other side of a report being checked (flags/), after visitors' flags
    # or the site's own checks: the page warns them (docs/ARCHITECTURE.md).
    report_in_review: bool
    secret_mark: str
    can_resolve: bool
    is_flagged: bool
    # Opened through the emailed link and the viewer's address is not
    # confirmed: the page asks them to (contacts/confirmation.py).
    ask_confirm: bool
    # The poster's side may answer "not my report" (deletes the report).
    can_disown: bool
    # The safety advice for this reader's side (messaging/advice.py).
    safety: tuple
    messages: list[MessageView] = field(default_factory=list)


def other_role(viewer: Participant) -> str:
    return Role.SENDER if viewer.role == Role.POSTER else Role.POSTER


def _other_label(viewer: Participant, other: Participant | None) -> str:
    if viewer.role == Role.SENDER:
        return _("The person who posted the report")
    if other is not None and other.first_name:
        return other.first_name
    return _("The person who wrote to you")


def _photo_url(conversation: Conversation, message: Message) -> str:
    if not message.photo:
        return ""
    return reverse("messaging:message_photo", args=[conversation.public_id, message.pk])


def build_thread_view(
    conversation: Conversation, viewer: Participant, via_token: bool
) -> ThreadView:
    participants = {p.role: p for p in conversation.participants.select_related("contact")}
    other = participants.get(Role.SENDER if viewer.role == Role.POSTER else Role.POSTER)
    other_label = _other_label(viewer, other)
    report = conversation.report
    public = None
    if report is not None and report.is_public:
        public = to_public(public_queryset().get(pk=report.pk))
    is_poster = viewer.role == Role.POSTER
    secret_mark = ""
    if is_poster and report is not None and report.report_type == ReportType.LOST:
        secret_mark = report.secret_mark
    message_views = []
    shown = conversation.messages.exclude(held=True, author_role=other_role(viewer))
    for index, m in enumerate(shown.order_by("created_at", "id")):
        mine = m.author_role == viewer.role
        leaving_site = () if mine else risk.warning_signs(m.body, m.author_role == Role.SENDER)
        message_views.append(
            MessageView(
                mine=mine,
                author=_("You") if mine else other_label,
                body=m.body,
                created_at=m.created_at,
                risk=tuple(m.risk_categories),
                show_risk=bool(m.risk_categories or leaving_site) and not mine,
                via_contact_form_note=m.via_contact_form and index > 0,
                leaving_site=leaving_site,
                photo_url=_photo_url(conversation, m),
                photo_width=m.photo_width,
                photo_height=m.photo_height,
            )
        )
    return ThreadView(
        conversation_id=conversation.public_id,
        is_poster=is_poster,
        is_open=conversation.is_open,
        closed_by=conversation.closed_by,
        other_label=other_label,
        me_verified=viewer.is_verified,
        report=public,
        report_gone=report is None,
        report_in_review=bool(
            not is_poster and report is not None and report.status == Status.REVIEW
        ),
        secret_mark=secret_mark,
        can_resolve=bool(is_poster and report is not None and report_services.can_resolve(report)),
        is_flagged=viewer.role in conversation.reporters,
        ask_confirm=via_token and not viewer.is_verified,
        can_disown=via_token and is_poster and not viewer.is_verified and report is not None,
        safety=advice.safety_lines(viewer.role, report.kind if report else None),
        messages=message_views,
    )


@require_http_methods(["GET", "POST"])
def thread(request, conversation_id: str):
    return _thread(request, conversation_id, None)


@require_http_methods(["GET", "POST"])
def thread_token(request, conversation_id: str, token: str):
    return _thread(request, conversation_id, token)


def _first_browser(request, conversation: Conversation, viewer: Participant) -> bool:
    """Whether this browser posted the report (poster) or started the conversation
    (sender): then opening the emailed link here confirms the address."""
    if viewer.role == Role.SENDER:
        return viewer.public_id in starters.started_ids(request)
    report = conversation.report
    return report is not None and ownership.posted_here(request, report.public_id)


def _thread(request, conversation_id: str, token: str | None):
    conversation = (
        Conversation.objects.select_related("report").filter(public_id=conversation_id).first()
    )
    viewer, via_token = (None, False)
    if conversation is not None:
        viewer, via_token = access.resolve_viewer(request, conversation, token)
    if viewer is None:
        return render(request, "messaging/no_access.html", status=HTTPStatus.FORBIDDEN)
    if confirmation.link_confirms(
        link_ok=via_token,
        from_first_browser=_first_browser(request, conversation, viewer),
        pressed_button=False,
    ):
        confirmation.confirm_participant(viewer)

    reply_form, flag_form, status = ReplyForm(), FlagForm(), HTTPStatus.OK
    if request.method == "POST":
        response = _handle_action(request, conversation, viewer, via_token)
        if isinstance(response, ReplyForm):
            reply_form, status = response, HTTPStatus.BAD_REQUEST
        else:
            if via_token:
                access.remember(request, response, viewer)
            return response

    view = build_thread_view(conversation, viewer, via_token)
    Participant.objects.filter(pk=viewer.pk).update(last_seen_at=timezone.now())
    response = render(
        request,
        "messaging/thread.html",
        {"thread": view, "reply_form": reply_form, "flag_form": flag_form},
        status=status,
    )
    if via_token:
        access.remember(request, response, viewer)
    return response


@require_GET
def message_photo(request, conversation_id: str, message_id: int):
    """A message's photo, only for the two people in the conversation and moderators.

    The stored file has no address of its own (it is in the private storage,
    see ``message_photo_path``); the bytes pass through here, after the
    same check as the conversation page. No rights and no such photo answer
    alike, so the address cannot be used to test which conversations exist.
    """
    conversation = (
        Conversation.objects.select_related("report").filter(public_id=conversation_id).first()
    )
    if conversation is None or not access.may_see_photos(request, conversation):
        raise Http404
    message = conversation.messages.filter(pk=message_id).exclude(photo="").first()
    if message is None:
        raise Http404
    viewer, _via_token = access.resolve_viewer(request, conversation, None)
    if message.held and viewer is not None and viewer.role != message.author_role:
        raise Http404  # held for a moderator: the one who reported it does not see it
    try:
        stored = message.photo.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    response = FileResponse(stored, content_type="image/jpeg")
    # Private: no shared cache may keep it, and the browser asks again each
    # time, so a closed or deleted conversation stops showing its photos.
    response["Cache-Control"] = "private, no-store"
    return response


def _handle_action(request, conversation: Conversation, viewer: Participant, via_token: bool):
    """Run a POSTed action. Returns a response, or an invalid ReplyForm to re-render."""
    action = request.POST.get("action")
    here = redirect(request.path)
    if action == "confirm_address":
        # The button on the page the emailed link opens; without the link it
        # confirms nothing (contacts/confirmation.py).
        if confirmation.link_confirms(
            link_ok=via_token, from_first_browser=False, pressed_button=True
        ):
            confirmation.confirm_participant(viewer)
            messages.success(request, _("Thank you. Your email address is confirmed."))
        return here
    if action in ("not_mine", "not_mine_delete"):
        return _not_mine(request, conversation, viewer, via_token, action == "not_mine_delete")
    if action == "reply":
        form = ReplyForm(request.POST, request.FILES)
        if not form.is_valid():
            return form
        try:
            services.post_reply(
                conversation, viewer, form.cleaned_data["body"], photo=form.processed_photo
            )
        except services.Closed:
            messages.error(request, _("This conversation is closed. No new messages can be sent."))
        except services.RateLimited:
            messages.error(
                request, _("Too many messages in a short time. Please wait a while and try again.")
            )
        except services.BlockedContent:
            form.add_error("body", BLOCKED_CONTENT_MESSAGE)
            return form
        except services.Blocked:
            messages.error(request, _neutral_error())
        else:
            messages.success(request, _("Message sent."))
        return here
    if action == "close":
        services.close(
            conversation, ClosedBy.POSTER if viewer.role == Role.POSTER else ClosedBy.SENDER
        )
        messages.success(request, _("The conversation is closed. No new messages can be sent."))
        return here
    if action == "flag":
        form = FlagForm(request.POST)
        reason = form.cleaned_data.get("reason", "") if form.is_valid() else ""
        conversation.flag(viewer.role, reason)
        messages.success(request, _("Thank you. A moderator will look at this conversation."))
        return here
    if action == "resolve" and viewer.role == Role.POSTER:
        report = conversation.report
        if report is None or not report_services.can_resolve(report):
            return here
        outcome = request.POST.get("outcome", "")
        if not outcome:
            return resolve_page(request, report, request.path, action="resolve")
        if report_services.resolve_report(report, outcome):
            messages.success(request, report_services.resolved_message(report))
        return here
    return here


def _not_mine(request, conversation, viewer, via_token: bool, confirmed: bool):
    """ "Not my report", for the poster's side opened through the emailed link
    while the address is unconfirmed: a confirmation page, then the report is
    deleted, so no more mail goes out for it."""
    report = conversation.report
    if not (via_token and viewer.role == Role.POSTER and not viewer.is_verified and report):
        return redirect(request.path)
    if not confirmed:
        return render(
            request, "messaging/not_mine.html", {"message_days": settings.MESSAGE_RETENTION_DAYS}
        )
    public_id = report.public_id
    report.delete_with_files()
    messages.success(request, _("The report is deleted. We will not write to you about it again."))
    response = redirect("reports:home")
    ownership.forget(request, response, public_id)
    return response
