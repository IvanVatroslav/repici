"""When an email address counts as confirmed, and the one place that records it.

A confirmed address is what lets mail flow and a phone go public: the
reminders, the emails about finds nearby and about every new message, the
opted-in phone on the report page and poster (contacts/disclosure.py). It
takes no warning away (messaging/risk.py, ``warning_signs``). All of them read
``PosterContact.email_confirmed_at`` or ``Participant.email_verified_at``,
and only the two functions below write them.

The rule (the owner's decision of 5 December 2026, docs/DECISIONS.md): an
emailed link proves that someone could read the mailbox, not that the
mailbox's owner wanted any of this. Mail gateways open links on their own,
and a person clicks once to see what a strange email is. So a link alone
never confirms. An address is confirmed only when

* the emailed link is opened in the browser that posted the report
  (reports/ownership.py, ``posted_here``) or started the conversation
  (messaging/starters.py), or
* the person presses the confirmation button on the page the link opens
  (a POST with the CSRF token, which no gateway sends).

The callers check which of the two happened (reports/views_owner.py,
messaging/views.py); a button pressed on a page opened without a link
confirms nothing.
"""

from django.utils import timezone

from alerts import nearby
from messaging.models import Participant, Role
from reports import home_count

from .models import PosterContact


def link_confirms(*, link_ok: bool, from_first_browser: bool, pressed_button: bool) -> bool:
    """Whether this request confirms the address its link was sent to."""
    return link_ok and (from_first_browser or pressed_button)


def confirm_poster(contact: PosterContact) -> bool:
    """Record that the poster's address is confirmed. True if it was not before.

    Every path that confirms a poster's address calls this, so anything that
    must happen at that moment belongs here.
    """
    if contact.email_confirmed_at is not None:
        return False
    contact.email_confirmed_at = timezone.now()
    contact.save(update_fields=["email_confirmed_at", "updated_at"])
    nearby.queue_finds_from_before_confirmation(contact.report)
    # A report ended as home before its address was confirmed counts now.
    home_count.settle([contact.report_id])
    return True


def confirm_participant(participant: Participant) -> bool:
    """Confirm the address behind one side of a conversation. True if new.

    The poster's side is the report's contact record (``confirm_poster``);
    the sender's is the participant row.
    """
    if participant.role == Role.POSTER:
        return participant.contact_id is not None and confirm_poster(participant.contact)
    if participant.email_verified_at is not None:
        return False
    participant.email_verified_at = timezone.now()
    participant.save(update_fields=["email_verified_at"])
    return True
