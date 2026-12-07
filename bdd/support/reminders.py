"""The reminder emails sent to the poster of a lost report, and their links."""

from .mailbox import Email, Mailbox

# How long a step waits for a reminder email.
REMINDER_WAIT_S = 40

SUBJECT = "potrage"
LINK_PATH = {"still looking": "/podsjetnik/produlji/", "home": "/podsjetnik/rijeseno/"}
PAGE_TITLE = {"still looking": "Još tražiš?", "home": "Ljubimac je kod kuće?"}


def wait(
    mailbox: Mailbox, address: str, count: int = 1, timeout: float = REMINDER_WAIT_S
) -> list[Email]:
    """Wait until ``address`` has at least ``count`` reminders; return them."""
    return mailbox.wait_for(address, subject=SUBJECT, count=count, timeout=timeout)


def link(email: Email, which: str, public_id: str) -> str:
    return email.link_containing(f"/oglas/{public_id}{LINK_PATH[which]}")
