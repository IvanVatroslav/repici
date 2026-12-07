"""Steps for radius alerts: signing up, confirming, the alert emails and the
stop link."""

import os
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import alerts, geo, manage, ui, web
from support.places import PLACES
from support.scenario import page, person, post_as, report, split_list, visitor

# The app's ALERT_MIN_INTERVAL_SECONDS when the environment does not set it.
ALERT_INTERVAL_DEFAULT_S = 3600
# Beyond the alert interval, the time the worker needs to send the alert.
ALERT_WAIT_MARGIN_S = 30
# "exactly 2 alerts in total"
ALERTS_IN_TOTAL = 2
# A pin this far north and east of the middle of its ~150 m square is about
# 92 m from it, and still in the square.
PIN_OFFSET_M = 65
# How far past a point a place must be to cover one point and not the other.
BEYOND_M = 200
# The exact pin is at least this far from the public place.
PIN_DISTANCE_MIN_M = 80
# How many leaks a failed check lists.
SHOWN_LEAKS = 5


def alert_interval() -> int:
    return int(os.environ.get("ALERT_MIN_INTERVAL_SECONDS", ALERT_INTERVAL_DEFAULT_S))


def _point(context, place: str) -> tuple[float, float]:
    """A named place, a "lat, lng" pair, or a point worked out earlier in the scenario."""
    place = place.removeprefix("her home at ")
    if place in PLACES:
        return PLACES[place]
    match = alerts.COORDINATES.match(place)
    if match:
        lat, lng = match.groups()
        return float(lat), float(lng)
    points = getattr(context, "alert_points", {})
    if place in points:
        return points[place]
    raise AssertionError(f"Unknown place {place!r}")


def _sign_up(context, who, animals, radius, place):
    someone = person(context, who)
    p = someone.page
    p.goto(context.base_url + alerts.PATH)
    alerts.fill_and_send(
        p, animals=animals, radius=radius, point=_point(context, place), email=someone.email
    )
    return someone


def _confirm(context, someone):
    email = context.mailbox.wait_until(
        someone.email,
        lambda m: alerts.CONFIRM_SUBJECT in m.subject and alerts.CONFIRM_LINK in m.body,
        "with a link to confirm the alerts",
    )
    ui.goto_checked(someone.page, alerts.confirm_link(email), alerts.CONFIRM_SUBJECT)
    ui.click_and_wait(someone.page, someone.page.get_by_role("button", name=alerts.CONFIRM_BUTTON))
    expect(someone.page.get_by_role("heading", level=1)).to_have_text(alerts.CONFIRMED)


# --- Signing up ---------------------------------------------------------------------


@when("{who:Person} opens the alerts page")
def step_open_alerts(context, who):
    page(context, who).goto(context.base_url + alerts.PATH)


@when("{who:Person} asks for alerts for {animals} within {radius} of {place}")
def step_ask_on_page(context, who, animals, radius, place):
    someone = person(context, who)
    alerts.fill_and_send(
        someone.page,
        animals=animals,
        radius=radius,
        point=_point(context, place),
        email=someone.email,
    )


@given("{who:Person} has asked for alerts for {animals} within {radius} of {place}")
@when("{who:Person} signs up for alerts for {animals} within {radius} of {place}")
def step_sign_up(context, who, animals, radius, place):
    _sign_up(context, who, animals, radius, place)


@when("{names} each sign up for alerts for {animals} within {radius} of {place}")
def step_many_sign_up(context, names, animals, radius, place):
    for name in split_list(names):
        _sign_up(context, name, animals, radius, place)
        expect(page(context, name).get_by_role("heading", level=1)).to_have_text("Provjeri e-mail")


@given("{who:Person} gets alerts for {animals} within {radius} of {place}")
def step_gets_alerts(context, who, animals, radius, place):
    context.subscriber_place = place
    someone = _sign_up(context, who, animals, radius, place)
    _confirm(context, someone)


@when("{who:Person} opens the confirmation link from her email")
@when("{who:Person} opens the confirmation link from his email")
def step_open_confirm(context, who):
    someone = person(context, who)
    email = context.mailbox.wait_for(someone.email, subject=alerts.CONFIRM_SUBJECT)[-1]
    someone.page.goto(alerts.confirm_link(email))


@then('the distance is "{label:Q}"')
def step_distance(context, label):
    select = page(context, "she").get_by_label("Koliko daleko od tog mjesta")
    chosen = select.evaluate("s => s.options[s.selectedIndex].text")
    assert chosen == label, f"Expected the distance {label!r}, it is {chosen!r}"


@when("{who:Person} remembers the page")
def step_remember_page(context, who):
    context.remembered_text = page(context, who).locator("main").inner_text()


@then("the page is the same as the one {who:Person} remembered")
def step_same_page(context, who):
    shown = page(context, who).locator("main").inner_text()
    assert shown == context.remembered_text, (
        f"The pages differ:\n{context.remembered_text}\n---\n{shown}"
    )


@when("the daily clean-up runs with unconfirmed alerts kept for {days:N} days")
def step_cleanup_alerts(context, days):
    manage.run(
        context.cfg.manage, "run_worker", "--once", env={"ALERT_UNCONFIRMED_DAYS": str(days)}
    )


# --- Posting while people have alerts ---------------------------------------------


@when('{who:Person} posts a {kind:Kind} {species:Species} report named "{name:Q}" in {place}')
def step_posts_named(context, who, kind, species, name, place):
    post_as(context, who, kind, species, name=name, place=place)


# --- Alert emails --------------------------------------------------------------------


def _alerts_to(context, someone):
    return [m for m in context.mailbox.to(someone.email) if alerts.ALERT_SUBJECT in m.subject]


@then('{who:Person} receives an alert about "{text:Q}"')
@then('{who:Person} receives an alert containing "{text:Q}"')
def step_receives_alert(context, who, text):
    someone = person(context, who)
    context.last_email = context.mailbox.wait_until(
        someone.email,
        lambda m: alerts.ALERT_SUBJECT in m.subject and text in m.body,
        f"{alerts.ALERT_SUBJECT!r} containing {text!r}",
        timeout=alert_interval() + ALERT_WAIT_MARGIN_S,
    )


@then("{who:Person} has received no alert")
def step_no_alert(context, who):
    someone = person(context, who)
    got = _alerts_to(context, someone)
    assert not got, f"{someone.name} should have received no alert, got {[m.body for m in got]}"


@then('the alert says "{text:Q}"')
def step_alert_says(context, text):
    assert text in context.last_email.body, (
        f"The alert should say {text!r}; it says:\n{context.last_email.body}"
    )


@then('the alert does not contain "{text:Q}"')
def step_alert_not(context, text):
    assert text not in context.last_email.text, f"The alert should not contain {text!r}"


@then('the alert\'s link opens the report page of "{name:Q}"')
def step_alert_link_opens(context, name):
    link = context.last_email.link_containing(f"/oglas/{report(context, name).public_id}/")
    p = visitor(context).page
    p.goto(link)
    expect(p.get_by_role("heading", level=1)).to_have_text(name)


@then('{who:Person} then receives one alert with both "{one:Q}" and "{two:Q}"')
def step_grouped_alert(context, who, one, two):
    someone = person(context, who)
    email = context.mailbox.wait_until(
        someone.email,
        lambda m: alerts.ALERT_SUBJECT in m.subject and one in m.body and two in m.body,
        f"{alerts.ALERT_SUBJECT!r} containing both {one!r} and {two!r}",
        timeout=alert_interval() + ALERT_WAIT_MARGIN_S,
    )
    got = _alerts_to(context, someone)
    assert len(got) == ALERTS_IN_TOTAL, f"Expected exactly 2 alerts in total, got {len(got)}"
    context.first_alert, context.last_email = got[0], email


@then("it arrived no sooner than the alert interval after the first one")
def step_alert_gap(context):
    gap = context.last_email.received_at - context.first_alert.received_at
    assert gap >= alert_interval() - 1, (
        f"The grouped alert came {gap:.1f} s after the first; the interval is {alert_interval()} s"
    )


@when("{who:Person} opens the stop link from the alert")
def step_open_stop(context, who):
    someone = person(context, who)
    email = _alerts_to(context, someone)[-1]
    someone.page.goto(alerts.stop_link(email))


@then("the alert gives mail apps its stop link")
def step_list_unsubscribe(context):
    email = context.last_email
    header = email.headers.get("list-unsubscribe", "")
    assert header == f"<{alerts.stop_link(email)}>", (
        f"Expected a List-Unsubscribe header with the stop link, got {header!r}"
    )
    # No one-click claim (RFC 8058): the stop page asks for a button press.
    assert "list-unsubscribe-post" not in email.headers, email.headers


@when("{who:Person} opens the stop link that her mail app offers")
def step_open_header_stop(context, who):
    someone = person(context, who)
    header = _alerts_to(context, someone)[-1].headers["list-unsubscribe"]
    someone.page.goto(header.strip("<>"))


# --- The public point decides, not the exact pin ---------------------------------------


@given('Ana has posted a lost cat report named "{name:Q}" to learn where its map square is')
def step_learn_square(context, name):
    posted = post_as(context, "Ana", "lost", "cat", name=name, place="Trešnjevka")
    public = geo.public_point(context.base_url, posted.public_id)
    # A pin about 92 m from the middle of the same ~150 m square: the public
    # place of a report there is the same middle point.
    exact = geo.moved(public, PIN_OFFSET_M, PIN_OFFSET_M)
    context.alert_points = {
        "the public place": public,
        "the exact pin": exact,
        "a place that covers the public place but not the exact pin": geo.beyond(
            exact, public, BEYOND_M
        ),
        "a place that covers the exact pin but not the public place": geo.beyond(
            public, exact, BEYOND_M
        ),
    }


@when('Ana posts a lost cat report named "{name:Q}" at the exact pin')
def step_post_at_pin(context, name):
    post_as(context, "Ana", "lost", "cat", name=name, exact=context.alert_points["the exact pin"])


@then("its public place is the middle of that square")
def step_same_public(context):
    public = geo.public_point(context.base_url, report(context).public_id)
    d = geo.distance_m(public, context.alert_points["the public place"])
    assert d < 1, f"The report's public place is {d:.1f} m from the expected one"
    d = geo.distance_m(public, context.alert_points["the exact pin"])
    assert d > PIN_DISTANCE_MIN_M, f"The public place is only {d:.1f} m from the exact pin"


# --- A subscriber's own details --------------------------------------------------------


def _subscriber_strings(context, who) -> list[str]:
    someone = person(context, who)
    lat, lng = _point(context, context.subscriber_place)
    return [
        someone.email,
        someone.email.split("@")[0],
        f"{lat:.6f}",
        f"{lng:.6f}",
        f"{lat:.6f}"[:-1],
        f"{lng:.6f}"[:-1],
    ]


@then("nothing Ana was shown or emailed contains Petra's address or her home")
def step_ana_never_sees_petra(context):
    ana = person(context, "Ana")
    ana.page.goto(report(context).url)
    ana.page.goto(report(context).manage_url)
    seen = [*ana.seen, (report(context).manage_url, ana.page.content())]
    seen += [(f"email {m.subject!r}", m.text) for m in context.mailbox.to(ana.email)]
    values = _subscriber_strings(context, "Petra")
    leaks = [(where, v) for where, text in seen for v in values if v in text]
    assert not leaks, f"Ana was shown Petra's details: {leaks[:SHOWN_LEAKS]}"


@then("no public page or map data contains Petra's address or her home")
def step_public_never_has_petra(context):
    base = context.base_url
    urls = [
        f"{base}/",
        f"{base}/oglasi/",
        f"{base}/oglasi/?scope=all",
        f"{base}/oglasi/karta/",
        f"{base}/oglasi/karta.geojson?scope=all",
        report(context).url,
        f"{report(context).url}kontakt/",
        f"{report(context).url}plakat/",
        f"{base}{alerts.PATH}",
    ]
    values = _subscriber_strings(context, "Petra")
    leaks = []
    for url in urls:
        response = web.get(url)
        assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
        leaks += [(url, v) for v in values if v in response.text]
    assert not leaks, f"Petra's details appear publicly: {leaks[:SHOWN_LEAKS]}"
