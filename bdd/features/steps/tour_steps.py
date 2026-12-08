"""Steps of the screenshot tour (bdd/features/tour.feature, tag @tour)."""

import shutil
from http import HTTPStatus

from behave import then, when
from playwright.sync_api import expect
from support import alerts, ui, web
from support.config import ARTIFACTS
from support.people import DESKTOP, PHONE
from support.places import PLACES
from support.scenario import page, person, share_image_url, visitor

# The height of the tour's screens at another width.
WIDE_SCREEN_HEIGHT = 900

TOUR = ARTIFACTS / "tour"


def _tour_dir():
    """The tour folder, emptied once per run."""
    if not getattr(_tour_dir, "cleared", False):
        shutil.rmtree(TOUR, ignore_errors=True)
        _tour_dir.cleared = True
    TOUR.mkdir(parents=True, exist_ok=True)
    return TOUR


def _shoot(someone, name: str) -> None:
    someone.wait_until_settled()
    someone.page.screenshot(path=str(_tour_dir() / f"{name}.png"), full_page=True)


def _save(someone, name: str) -> None:
    """The page as the person sees it, and the same page at the other of the
    phone and desk widths ("-desk" or "-phone"), so every page is reviewed
    at both."""
    _shoot(someone, name)
    p = someone.page
    usual = p.viewport_size
    other, suffix = (PHONE, "phone") if usual["width"] >= DESKTOP["width"] else (DESKTOP, "desk")
    p.set_viewport_size(other)
    try:
        _shoot(someone, f"{name}-{suffix}")
    finally:
        p.set_viewport_size(usual)


# The home, report, list, contact and privacy pages are opened with the
# "a visitor opens ..." step of privacy_steps.py.


@when("a visitor looks at the form for a {kind:Kind} report")
def step_visitor_form(context, kind):
    ui.open_form(visitor(context).page, context.base_url, kind)


@when("a visitor looks at the map with its places drawn")
def step_visitor_map(context):
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/karta/")
    expect(p.locator("#reports-map .map-dot").first).to_be_visible()


@when('a visitor marks {place} on the alerts page and chooses "{label:Q}"')
def step_visitor_alerts(context, place, label):
    p = visitor(context).page
    p.goto(context.base_url + alerts.PATH)
    ui.choose(p, label)
    ui.set_coordinates(p, *PLACES[place])
    expect(p.locator("#picker-map path").first).to_be_visible()


@when("the moderator opens the list of reports in the administration")
def step_admin_reports(context):
    page(context, "the moderator").goto(context.base_url + "/admin/reports/report/")


@then('the tour saves the share image of "{label:Q}" as "{name:Q}"')
def step_save_share_image(context, label, name):
    """The generated image itself, as served, for a person to look at."""
    url = share_image_url(context, label)
    response = web.get(url)
    assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
    (_tour_dir() / f"{name}.jpg").write_bytes(response.body)


@then('the tour saves "{name:Q}"')
def step_save_visitor(context, name):
    _save(visitor(context), name)


@then('the tour saves {who:Person}\'s page as "{name:Q}"')
def step_save_person(context, who, name):
    _save(person(context, who), name)


@then('the tour saves {who:Person}\'s page as "{name:Q}" at {width:N} px wide')
def step_save_person_wide(context, who, name, width):
    """The same page at another width, for layouts that change with it."""
    someone = person(context, who)
    p = someone.page
    usual = p.viewport_size
    p.set_viewport_size({"width": width, "height": WIDE_SCREEN_HEIGHT})
    try:
        _shoot(someone, name)
    finally:
        p.set_viewport_size(usual)
