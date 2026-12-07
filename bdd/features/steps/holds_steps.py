"""Steps for reports the site itself holds for a moderator (flags/screening.py):
the same photo as another report, or a found or spotted report whose text
asks for money or a code."""

import re
from http import HTTPStatus

from behave import then, when
from playwright.sync_api import expect
from support import ui, web
from support.places import PLACES
from support.scenario import own_report, page, person, remember_report, report

# How long a published report may take to land on its page.
LANDING_WAIT_MS = 15000

# The manage page when the site is checking a report, and the answer after posting one.
CHECKING_NOTICE = "Ovaj oglas provjeravamo prije nego što ga drugi vide."
HELD_ANSWER = "Prije nego što ga drugi vide, pregledat će ga moderator"
# After publishing: the report page, or the manage page of a held report.
LANDED = re.compile(r"/oglas/([a-z0-9]+)/(?:vlasnik/)?$")


def _post(context, who, kind, species, place, **fields):
    """Post through the form and remember the report, wherever the browser lands."""
    someone = person(context, who)
    p = someone.page
    fields.setdefault("description", ui.DEFAULT_DESCRIPTION[(kind, species)])
    fields.setdefault("photos", (ui.default_photo(species),))
    ui.open_form(p, context.base_url, kind)
    ui.fill_complete_form(
        p, context.photo_dir, kind=kind, species=species, place=place, email=someone.email, **fields
    )
    ui.publish(p)
    p.wait_for_url(LANDED, timeout=LANDING_WAIT_MS)
    remember_report(
        context,
        ui.Report(
            public_id=LANDED.search(p.url).group(1),
            base_url=context.base_url,
            kind=kind,
            species=species,
            poster=someone.name,
            area=place,
            email=someone.email,
            exact=PLACES[place],
            photos=list(fields["photos"]),
        ),
    )


# The place comes last: "report in {place}" is another step (common_steps.py).
@when(
    "{who:Person} posts a {kind:Kind} {species:Species} report "
    'with the photo of "{label:Q}" in {place}'
)
def step_post_same_photo(context, who, kind, species, label, place):
    _post(context, who, kind, species, place, photos=(report(context, label).photos[0],))


@when(
    '{who:Person} posts a {kind:Kind} {species:Species} report described as "{text:Q}" in {place}'
)
def step_post_described(context, who, kind, species, text, place):
    _post(context, who, kind, species, place, description=text)


@then("{who:Person} is told the report will be checked before others see it")
def step_told_checked(context, who):
    p = page(context, who)
    expect(p.get_by_text(HELD_ANSWER)).to_be_visible()
    expect(p.get_by_text(CHECKING_NOTICE)).to_be_visible()


@then("{who:Person} is not told which report has the same photo")
def step_not_told_which(context, who):
    someone = person(context, who)
    source = someone.page.content()
    for other in context.reports.values():
        if other.poster != someone.name:
            assert other.public_id not in source, f"The page names the report {other.label!r}"
            assert not other.name or other.name not in source, f"The page says {other.name!r}"


@then('the report "{label:Q}" is not public')
def step_not_public(context, label):
    url = report(context, label).url
    status = web.get(url).status
    assert status == HTTPStatus.NOT_FOUND, (
        f"Expected {url} to be off the public pages, got {status}"
    )


@then('the report "{label:Q}" is public')
def step_public(context, label):
    url = report(context, label).url
    status = web.get(url).status
    assert status == HTTPStatus.OK, f"Expected {url} to be public, got {status}"


@then('the flag gives the reason "{reason:Q}" and names the report "{label:Q}"')
def step_flag_names(context, reason, label):
    row = page(context, "the moderator").locator("#result_list tbody tr").first
    expect(row.locator(".field-reason")).to_have_text(reason)
    expect(row.locator(".field-note")).to_contain_text(report(context, label).public_id)


@when('{who:Person} opens the manage page of "{label:Q}"')
def step_open_manage_of(context, who, label):
    """Straight to the manage page: a held report has no public page to start from."""
    ui.goto_checked(page(context, who), report(context, label).manage_url, "Upravljanje oglasom")


@when('{who:Person} adds the photo of "{label:Q}" on the edit page')
def step_add_photo_of(context, who, label):
    p = page(context, who)
    p.goto(own_report(context, who).manage_url)
    ui.click_and_wait(p, p.get_by_role("link", name="Uredi podatke"))
    ui.add_photos(p, context.photo_dir, [report(context, label).photos[0]])
    # Photos are saved with the details, by the edit form's one button.
    ui.click_and_wait(p, p.get_by_role("button", name="Spremi promjene"))
