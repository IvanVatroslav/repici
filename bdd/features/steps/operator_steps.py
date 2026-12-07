"""Steps for the emails to the person who runs the site, and the health address."""

import time

from behave import then, when
from support import marker, web

# Waited beyond the interval, so it has surely passed.
INTERVAL_MARGIN_S = 2

# OPERATOR_EMAIL_INTERVAL_SECONDS in bdd/run.py.
OPERATOR_INTERVAL_SECONDS = 20
HEALTH_PATH = "/stanje-sustava/"
ADMIN_LISTS = {
    "the flags waiting for a decision": "/admin/flags/reportflag/",
    "the reported conversations": "/admin/messaging/conversation/?is_flagged__exact=1",
}


@then("that email links to {which} in the administration")
def step_email_links_admin(context, which):
    wanted = context.base_url + ADMIN_LISTS[which]
    links = context.last_email.links
    assert wanted in links, f"Expected a link to {wanted} in {links}"
    outside = [link for link in links if not link.startswith(context.base_url + "/admin/")]
    assert not outside, f"The email links outside the administration: {outside}"


@when("the interval between emails to the moderator has passed")
def step_interval_passed(context):
    time.sleep(OPERATOR_INTERVAL_SECONDS + INTERVAL_MARGIN_S)
    # The marker's job is queued after the grouped email's job came due, so
    # once the marker has arrived the worker has run that job too.
    marker.wait_for_worker(context)


@when("an uptime checker asks the health address")
def step_ask_health(context):
    context.health_answer = web.get(context.base_url + HEALTH_PATH)


@then('it is answered {status:N} with "{text:Q}", which search engines are asked not to index')
def step_health_answer(context, status, text):
    answer = context.health_answer
    assert (answer.status, answer.text) == (status, text), (answer.status, answer.text)
    assert answer.headers.get("x-robots-tag") == "noindex", answer.headers
