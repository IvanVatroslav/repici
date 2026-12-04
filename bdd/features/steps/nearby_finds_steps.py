"""Steps for emails to owners of lost pets about found and spotted reports nearby."""

import os

from behave import given, then, when
from playwright.sync_api import expect
from support import nearby_finds, ui
from support.scenario import page, person, remember_report, report


def grouping_interval() -> int:
    # These emails are grouped by the alerts' interval (alerts/nearby.py).
    return int(os.environ.get("ALERT_MIN_INTERVAL_SECONDS", "3600"))


def _post(context, who, kind, species, **fields):
    someone = person(context, who)
    fields.setdefault("email", someone.email)
    posted = ui.post_report(
        someone.page,
        context.photo_dir,
        context.base_url,
        kind=kind,
        species=species,
        poster=someone.name,
        **fields,
    )
    return remember_report(context, posted)


def _posted_by(context, who):
    name = person(context, who).name
    posted = getattr(context, "reports_by_poster", {})
    if name not in posted:
        raise AssertionError(f"{name} has not posted a report in this scenario")
    return posted[name]


# --- Posting and the opt-in -------------------------------------------------------------


@given(
    '{who:Person} has posted a lost {species:Species} report named "{name:Q}" in {place}, '
    "asking to hear about finds nearby"
)
@given(
    '{who:Person} has posted a lost {species:Species} report named "{name:Q}" at {place}, '
    "asking to hear about finds nearby"
)
def step_posted_asking(context, who, species, name, place):
    _post(context, who, "lost", species, name=name, place=place, nearby_finds=True)


@given(
    '{who:Person} has posted a lost {species:Species} report named "{name:Q}" in {place} '
    "without asking to hear about finds nearby"
)
def step_posted_not_asking(context, who, species, name, place):
    _post(context, who, "lost", species, name=name, place=place)


@given('{who:Person} has opened the private link to "{name:Q}"')
def step_opened_private_link(context, who, name):
    someone = person(context, who)
    fragment = f"/oglas/{report(context, name).public_id}/vlasnik/"
    email = context.mailbox.wait_until(
        someone.email, lambda m: fragment in m.body, f"with a private link to {fragment}"
    )
    ui.goto_checked(someone.page, email.link_containing(fragment), "Upravljanje oglasom")


@then('the form offers "{label:Q}", not ticked')
def step_form_offers(context, label):
    box = page(context, "she").get_by_label(label, exact=True)
    expect(box).to_be_visible()
    expect(box).not_to_be_checked()
    expect(box).not_to_have_attribute("required", "")


@then("the form does not offer to email her about finds nearby")
def step_form_does_not_offer(context):
    expect(page(context, "she").get_by_label(ui.NEARBY_FINDS)).to_have_count(0)


def _set_on_edit_page(context, who, name, wanted: bool):
    p = page(context, who)
    p.goto(report(context, name).manage_url)
    ui.click_and_wait(p, p.get_by_role("link", name="Uredi podatke"))
    ui.set_consent(p, ui.NEARBY_FINDS, wanted)
    ui.save_edit(p)


@when('{who:Person} asks on the edit page of "{name:Q}" to hear about finds nearby')
def step_edit_on(context, who, name):
    _set_on_edit_page(context, who, name, True)


@when('{who:Person} asks on the edit page of "{name:Q}" not to hear about finds nearby')
def step_edit_off(context, who, name):
    _set_on_edit_page(context, who, name, False)


@when(
    "{who:Person} posts a {kind:Kind} {species:Species} report at {place} without naming the area"
)
def step_posts_without_area(context, who, kind, species, place):
    _post(context, who, kind, species, place=place, area="")


@when("{who:Person} posts a {kind:Kind} {species:Species} report from {days:N} days ago in {place}")
def step_posts_days_ago(context, who, kind, species, days, place):
    _post(context, who, kind, species, place=place, when=f"{days} days ago")


# --- The emails ---------------------------------------------------------------------------


def _emails_to(context, someone):
    return [m for m in context.mailbox.to(someone.email) if nearby_finds.SUBJECT in m.subject]


def _links_to(email, posted) -> bool:
    return f"/oglas/{posted.public_id}/" in email.body


@then("the email links to the report {who:Person} posted")
def step_links_to(context, who):
    posted = _posted_by(context, who)
    assert _links_to(context.last_email, posted), (
        f"The email should link to {posted.url}; it says:\n{context.last_email.body}"
    )


@then("it does not link to the report {who:Person} posted")
@then("the email does not link to the report {who:Person} posted")
def step_does_not_link_to(context, who):
    posted = _posted_by(context, who)
    assert not _links_to(context.last_email, posted), (
        f"The email should not link to {posted.url}; it says:\n{context.last_email.body}"
    )


@then('the email says "{text:Q}"')
def step_email_says(context, text):
    assert text in context.last_email.text, (
        f"The email should say {text!r}; it says:\n{context.last_email.text}"
    )


@then('the email names "{name:Q}" as {who:Person}\'s report')
def step_email_names_report(context, name, who):
    assert f"„{name}”" in context.last_email.body, (
        f"The email should name the report „{name}”; it says:\n{context.last_email.body}"
    )


@then("the email gives mail apps its stop link")
def step_list_unsubscribe(context):
    email = context.last_email
    header = email.headers.get("list-unsubscribe", "")
    assert header == f"<{nearby_finds.stop_link(email)}>", (
        f"Expected a List-Unsubscribe header with the stop link, got {header!r}"
    )


@then("{who:Person} has received no email about finds nearby")
def step_none(context, who):
    got = _emails_to(context, person(context, who))
    assert not got, f"Expected no email about finds nearby, got {[m.body for m in got]}"


@then("{who:Person} has received exactly {n:N} email about finds nearby")
@then("{who:Person} has received exactly {n:N} emails about finds nearby")
def step_exactly(context, who, n):
    got = _emails_to(context, person(context, who))
    assert len(got) == n, f"Expected {n} email(s) about finds nearby, got {len(got)}"


@then(
    "{who:Person} receives an email about finds nearby linking to the report {other:Person} posted"
)
def step_receives_linking(context, who, other):
    someone, posted = person(context, who), _posted_by(context, other)
    context.last_email = context.mailbox.wait_until(
        someone.email,
        lambda m: nearby_finds.SUBJECT in m.subject and _links_to(m, posted),
        f"about finds nearby linking to {posted.url}",
        timeout=grouping_interval() + 30,
    )


@then(
    "{who:Person} then receives one email about finds nearby linking to the reports "
    "{one:Person} and {two:Person} posted"
)
def step_grouped(context, who, one, two):
    someone = person(context, who)
    first, second = _posted_by(context, one), _posted_by(context, two)

    def has_both(m):
        return nearby_finds.SUBJECT in m.subject and _links_to(m, first) and _links_to(m, second)

    email = context.mailbox.wait_until(
        someone.email,
        has_both,
        f"about finds nearby linking to both {first.url} and {second.url}",
        timeout=grouping_interval() + 30,
    )
    got = _emails_to(context, someone)
    assert len(got) == 2, f"Expected exactly 2 emails about finds nearby, got {len(got)}"
    context.first_nearby_email, context.last_email = got[0], email


@then("it arrived no sooner than the grouping interval after the first one")
def step_gap(context):
    gap = context.last_email.received_at - context.first_nearby_email.received_at
    assert gap >= grouping_interval() - 1, (
        f"The grouped email came {gap:.1f} s after the first; the interval is "
        f"{grouping_interval()} s"
    )


@when("{who:Person} opens the stop link from the email about finds nearby")
def step_open_stop(context, who):
    someone = person(context, who)
    someone.page.goto(nearby_finds.stop_link(_emails_to(context, someone)[-1]))
