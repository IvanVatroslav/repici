"""A marker email: proof that the worker has sent every email that was due.

The worker runs due jobs in the order they became due (jobs/queue.py), one
at a time. So once an email queued now has arrived, every email that was
due before it has been sent too, and "X has received no email" means the
app did not send it, not that the worker had not got to it yet. Emails the
app deliberately delays (a grouping interval, a retry after a refused
delivery) are not covered: they were not due yet.

The marker is an alert sign-up, the one public form that queues an email
and nothing else that a scenario can see: the subscription stays
unconfirmed, and unconfirmed subscriptions get no alerts. It comes from a
browser and a connection of its own (X-Forwarded-For, like flags.feature),
so it uses up none of the scenario's limits, and goes to an address of its
own, so no scenario counts its email.
"""

from . import connections
from .alerts import CONFIRM_SUBJECT, PATH, fill_and_send
from .people import Person

ADDRESS = "bdd-marker-{n}@example.test"
# Documentation addresses (RFC 5737), one per marker, away from the shared
# 198.51.100.1 and the 203.0.113.x that connections.new_address hands out.
NETWORK = "198.51.100.{n}"
FIRST_HOST = 200
POINT = (45.8131, 15.9772)  # central Zagreb
# The worker polls every 0.3 s; an email queued behind a running photo
# embedding can wait a few seconds more.
TIMEOUT_SECONDS = 30


def wait_for_worker(context) -> None:
    """Queue a marker email and wait until it has arrived."""
    number = getattr(context, "markers_sent", 0) + 1
    context.markers_sent = number
    address = ADDRESS.format(n=number)
    marker = Person(name="the marker", email=address, first_name="")
    page = context.cast.new_browser(marker)
    try:
        connections.move(marker, NETWORK.format(n=FIRST_HOST + number))
        page.goto(context.cfg.base_url + PATH)
        fill_and_send(page, animals="cats", radius="500 m", point=POINT, email=address)
        context.mailbox.wait_for(address, subject=CONFIRM_SUBJECT, timeout=TIMEOUT_SECONDS)
    finally:
        marker.browser_context.close()
    assert not marker.csp_violations, (
        f"The alert sign-up page broke the Content-Security-Policy: {marker.csp_violations}"
    )
