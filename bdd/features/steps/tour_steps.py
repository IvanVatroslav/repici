"""Steps of the screenshot tour (bdd/features/tour.feature, tag @tour)."""

import shutil

from behave import then, when
from playwright.sync_api import expect
from support import alerts, ui
from support.config import ARTIFACTS
from support.places import PLACES
from support.scenario import page, visitor

TOUR = ARTIFACTS / "tour"


def _save(p, name: str) -> None:
    if not getattr(_save, "cleared", False):
        shutil.rmtree(TOUR, ignore_errors=True)
        _save.cleared = True
    TOUR.mkdir(parents=True, exist_ok=True)
    p.wait_for_load_state("networkidle")
    p.screenshot(path=str(TOUR / f"{name}.png"), full_page=True)


# The home, report, list, contact and privacy pages are opened with the
# "a visitor opens ..." step of privacy_steps.py.


@when("a visitor looks at the form for a {kind:Kind} report")
def step_visitor_form(context, kind):
    ui.open_form(visitor(context).page, context.base_url, kind)


@when("a visitor looks at the map with its places drawn")
def step_visitor_map(context):
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/karta/")
    expect(p.locator("#reports-map path.leaflet-interactive").first).to_be_visible()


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


@then('the tour saves "{name:Q}"')
def step_save_visitor(context, name):
    _save(visitor(context).page, name)


@then('the tour saves {who:Person}\'s page as "{name:Q}"')
def step_save_person(context, who, name):
    _save(page(context, who), name)
