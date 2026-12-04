"""Who may open a conversation page.

In order of preference:

1. A participant's emailed link: /razgovor/<id>/<token>/ (only a hash of the
   token is stored; every new email rotates it).
2. A signed cookie listing participant ids, set when such a link is opened in
   this browser. It keeps working after the token in older emails is rotated.
3. For the poster only: the report's ownership cookie (reports/ownership.py),
   so the manage page can link to its conversations.

A token or cookie entry belongs to one participant of one conversation, so it
never opens another conversation.

The cookie of the browser that started a conversation (messaging/starters.py)
is not on this list on purpose: it opens nothing.
"""

from django.conf import settings

from reports import ownership

from .models import Conversation, Participant, Role

COOKIE_SALT = "messaging.participants.v1"


def remembered_ids(request) -> list[str]:
    raw = request.get_signed_cookie(
        settings.CONVERSATION_COOKIE_NAME,
        default="",
        salt=COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
    )
    return [item for item in raw.split(",") if item]


def remember(request, response, participant: Participant) -> None:
    ids = [participant.public_id] + [
        i for i in remembered_ids(request) if i != participant.public_id
    ]
    response.set_signed_cookie(
        settings.CONVERSATION_COOKIE_NAME,
        ",".join(ids[: settings.CONVERSATION_COOKIE_MAX_ITEMS]),
        salt=COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=settings.SESSION_COOKIE_SECURE,
    )


def resolve_viewer(
    request, conversation: Conversation, token: str | None
) -> tuple[Participant | None, bool]:
    """Return (participant, opened_with_token)."""
    participants = list(conversation.participants.select_related("contact"))
    if token:
        for participant in participants:
            if participant.token_matches(token):
                return participant, True
    remembered = set(remembered_ids(request))
    for participant in participants:
        if participant.public_id in remembered:
            return participant, False
    report = conversation.report
    if report is not None and ownership.has_cookie_access(request, report.public_id):
        for participant in participants:
            if participant.role == Role.POSTER:
                return participant, False
    return None, False


def may_see_photos(request, conversation: Conversation) -> bool:
    """Whether this request may be served a photo of the conversation.

    The two participants, by the same rights as the conversation page (a
    photo is requested by the page, so by cookie, never with a token), and
    signed-in staff who may read messages in the admin.
    """
    viewer, _via_token = resolve_viewer(request, conversation, None)
    if viewer is not None:
        return True
    user = request.user
    return user.is_active and user.is_staff and user.has_perm("messaging.view_message")
