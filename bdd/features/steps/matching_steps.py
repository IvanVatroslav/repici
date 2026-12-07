"""Steps for look-alikes: what the owner of a lost report is shown, and who is not.

Photos are embedded by the worker in the background, so a step that looks
at the look-alikes reloads the manage page until a visible condition holds:
the "still comparing" notice is gone, or the expected card is there. The
one worker embeds photos one at a time in the order they were queued (other
jobs such as emails go first, but never reorder them), so once the lost
report's own photos have been compared, every report posted before has been.
"""

import re
import time

from behave import given, then, when
from playwright.sync_api import expect
from support import admin, ui
from support import leaks as leak_check
from support.scenario import page, person, remember_report, split_list, visitor

# "five scores in the row"
SCORES_IN_ROW = 5

REGION = "Slični oglasi u blizini"
STILL_COMPARING = "Još uspoređujemo"
NOT_MINE = "Ovo nije moja životinja"
MANAGE_TITLE = "Upravljanje oglasom"
# Embedding takes well under a second per photo on a laptop CPU; the margin
# is for a cold worker (loading the models) and a slow machine.
WAIT_SECONDS = 90
POLL_MS = 400


def _post(context, who, kind, species, photo, **fields):
    someone = person(context, who)
    fields.setdefault("email", someone.email)
    if kind == "lost":
        fields.setdefault("name", "Myšinka")
    posted = ui.post_report(
        someone.page,
        context.photo_dir,
        context.base_url,
        kind=kind,
        species=species,
        poster=someone.name,
        colours=("grey",),
        photos=(photo,),
        **fields,
    )
    return remember_report(context, posted)


def _report_of(context, who):
    # Naming the other poster must not change who "she" or "he" means.
    name = person(context, who).name if who in ("she", "he") else who
    posted = getattr(context, "reports_by_poster", {})
    if name not in posted:
        raise AssertionError(f"{name} has not posted a report in this scenario")
    return posted[name]


@given('{who:Person} has posted a {kind:Kind} {species:Species} report with the photo "{photo:Q}"')
@when('{who:Person} posts a {kind:Kind} {species:Species} report with the photo "{photo:Q}"')
def step_post_with_photo(context, who, kind, species, photo):
    _post(context, who, kind, species, photo)


@given(
    '{who:Person} has posted a lost {species:Species} report named "{name:Q}" '
    'with the photo "{photo:Q}"'
)
def step_post_lost_named(context, who, species, name, photo):
    _post(context, who, "lost", species, photo, name=name)


@given(
    '{who:Person} has posted a lost {species:Species} report named "{name:Q}" '
    'with the photo "{photo:Q}", which the site held'
)
def step_post_lost_named_held(context, who, species, name, photo):
    _post(context, who, "lost", species, photo, name=name, held=True)


@given("these reports with photos were posted:")
def step_post_table(context):
    for row in context.table:
        _post(
            context,
            row["poster"],
            row["kind"],
            row["animal"],
            row["photo"],
            place=row["place"],
            when=row["when"],
        )


@given(
    '{who:Person} has posted a {kind:Kind} {species:Species} report with the photo "{photo:Q}" '
    "and these private details:"
)
def step_post_private(context, who, kind, species, photo):
    details = {row["detail"]: row["value"] for row in context.table}
    lat, lng = (float(v) for v in details["exact pin"].split(","))
    details["exact"] = (lat, lng)
    someone = person(context, who)
    someone.email = details["email"]
    someone.phone = details["phone"]
    context.other_private = details
    _post(
        context,
        who,
        kind,
        species,
        photo,
        email=details["email"],
        phone=details["phone"],
        microchip=details["microchip"],
        exact=(lat, lng),
        area="Trešnjevka",
    )


# --- Looking at the look-alikes -----------------------------------------------------


def _region(p):
    return p.get_by_role("region", name=REGION)


def _card(region, report):
    return region.locator(f'a.card-link[href="/oglas/{report.public_id}/"]')


def _open_manage(context, who):
    p = page(context, who)
    p.goto(_report_of(context, who).manage_url)
    expect(p.get_by_role("heading", level=1)).to_have_text(MANAGE_TITLE)
    return p


def _reload_until(context, who, done, what: str):
    """Open the manage page again and again until ``done(region)`` is true."""
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        p = _open_manage(context, who)
        region = _region(p)
        expect(region).to_be_visible()
        if done(region):
            return region
        if time.monotonic() > deadline:
            raise AssertionError(
                f"After {WAIT_SECONDS} s, {what}. The section says:\n{region.inner_text()}"
            )
        p.wait_for_timeout(POLL_MS)


@when("{who:Person} opens the look-alikes on the manage page of her report")
def step_open_lookalikes(context, who):
    context.lookalikes = _reload_until(
        context,
        who,
        lambda region: STILL_COMPARING not in region.inner_text(),
        "the photos are still being compared",
    )


@then("{who:Person} sees {other:Person}'s report among the look-alikes")
@then("{who:Person} sees {other:Person}'s report among her look-alikes")
def step_sees_lookalike(context, who, other):
    report = _report_of(context, other)
    _reload_until(
        context,
        who,
        lambda region: _card(region, report).count() == 1,
        f"{other}'s report is not among the look-alikes",
    )


@then("{who:Person} sees the reports of {others} among the look-alikes")
def step_sees_lookalikes(context, who, others):
    for other in split_list(others):
        step_sees_lookalike(context, who, other)


@then("{who:Person} does not see {other:Person}'s report among the look-alikes")
def step_not_sees_lookalike(context, who, other):
    region = _region(page(context, who))
    assert STILL_COMPARING not in region.inner_text()
    expect(_card(region, _report_of(context, other))).to_have_count(0)


@then("{who:Person} does not see the reports of {others} among the look-alikes")
def step_not_sees_lookalikes(context, who, others):
    for other in split_list(others):
        step_not_sees_lookalike(context, who, other)


@when("{who:Person} says {other:Person}'s report is not her animal")
def step_not_mine(context, who, other):
    p = page(context, who)
    other_id = _report_of(context, other).public_id
    item = p.locator(".lookalike").filter(has=p.locator(f'a.card-link[href="/oglas/{other_id}/"]'))
    ui.click_and_wait(p, item.get_by_role("button", name=NOT_MINE))


@when('{who:Person} sends "not my animal" for the report id "{other_id:Q}" instead')
def step_not_mine_forged(context, who, other_id):
    """The form as a curious owner could change it: another id in its hidden field."""
    p = page(context, who)
    form = p.locator(".lookalike form").first
    form.locator('input[name="other"]').evaluate("(el, id) => { el.value = id; }", other_id)
    ui.click_and_wait(p, form.get_by_role("button", name=NOT_MINE))


# --- Changing the reports -------------------------------------------------------------


@when("{who:Person} marks his report as resolved")
@when("{who:Person} marks her report as resolved")
def step_resolve(context, who):
    p = _open_manage(context, who)
    ui.click_and_wait(p, p.get_by_role("button", name="Označi oglas kao riješen"))
    # Every type of report can end this way; only a lost one also "home".
    ui.click_and_wait(p, p.get_by_role("button", name="Zatvori oglas"))
    expect(p.locator(".messages")).to_contain_text("Oglas je zatvoren.")


@when("{who:Person} deletes his report")
@when("{who:Person} deletes her report")
def step_delete(context, who):
    p = _open_manage(context, who)
    ui.click_and_wait(p, p.get_by_role("link", name="Obriši oglas i moje podatke"))
    ui.click_and_wait(p, p.get_by_role("button", name="Da, obriši sve"))


@when("the moderator hides {other:Person}'s report")
def step_hide(context, other):
    # Reports here are told apart by who posted them, not by label (several
    # found cats have none), so this names the poster; the work is shared.
    public_id = _report_of(context, other).public_id
    admin.hide_report(page(context, "the moderator"), context.base_url, public_id)


# --- The switch --------------------------------------------------------------------------


@when("{who:Person} opens the manage page of her report where look-alikes are switched off")
def step_open_switched_off(context, who):
    off = context.cfg.short_expiry_url
    assert off, "This needs the second app instance (BDD_SHORT_EXPIRY_URL)"
    report = _report_of(context, who)
    p = page(context, who)
    p.goto(f"{off}/oglas/{report.public_id}/vlasnik/")
    expect(p.get_by_role("heading", level=1)).to_have_text(MANAGE_TITLE)


@then("{who:Person} sees no look-alikes section")
def step_no_section(context, who):
    p = page(context, who)
    expect(_region(p)).to_have_count(0)
    assert REGION not in ui.visible_text(p)
    assert NOT_MINE not in p.content()


# --- Privacy -----------------------------------------------------------------------------


@then("none of Marko's private details appear among the look-alikes, as shown or in the source")
def step_no_leaks(context):
    p = page(context, "Ana")
    region = _region(p)
    shown = region.inner_text() + "\n" + region.inner_html()
    leaks = leak_check.leaks(context.other_private, shown)
    assert not leaks, f"Marko's private details appear among Ana's look-alikes: {leaks}"
    marko = _report_of(context, "Marko")
    assert _card(region, marko).count() == 1


def _mentions_pairing(html: str, other_public_id: str) -> list[str]:
    found = []
    for needle in (REGION, NOT_MINE, "slični", "Slični", f"/oglas/{other_public_id}/"):
        if needle in html:
            found.append(needle)
    return found


@then("Marko's manage page and report page do not mention Ana's report or look-alikes")
def step_marko_pages(context):
    ana_report = _report_of(context, "Ana")
    marko_report = _report_of(context, "Marko")
    p = page(context, "Marko")
    for url in (marko_report.manage_url, marko_report.url):
        p.goto(url)
        found = _mentions_pairing(p.content(), ana_report.public_id)
        assert not found, f"Marko's page {url} gives the pairing away: {found}"


@then("a visitor of either report page sees nothing about look-alikes or the other report")
def step_visitor_pages(context):
    ana_report = _report_of(context, "Ana")
    marko_report = _report_of(context, "Marko")
    p = visitor(context).page
    for shown, other in ((ana_report, marko_report), (marko_report, ana_report)):
        p.goto(shown.url)
        found = _mentions_pairing(p.content(), other.public_id)
        assert not found, f"The public page {shown.url} gives the pairing away: {found}"


@then("none of Marko's emails mention Ana's report")
def step_marko_emails(context):
    marko = person(context, "Marko")
    # The "report published" email is the one Marko is sure to get; wait for
    # it, then look at everything he was sent.
    context.mailbox.wait_for(marko.email, subject="Još jedan korak: potvrdi e-mail za svoj oglas")
    ana_id = _report_of(context, "Ana").public_id
    for email in context.mailbox.to(marko.email):
        assert ana_id not in email.text, f"Marko's email {email.subject!r} mentions Ana's report"
        assert not re.search(r"[Ss]lični", email.text), (
            f"Marko's email {email.subject!r} talks about look-alikes"
        )


# --- Administration ----------------------------------------------------------------------


@when("the moderator opens the look-alike candidates in the administration")
def step_admin_candidates(context):
    p = page(context, "the moderator")
    p.goto(context.base_url + "/admin/reports/matchcandidate/")


@then("the moderator sees the pair of Ana's and Marko's reports with its scores")
def step_admin_pair(context):
    p = page(context, "the moderator")
    ana_id = _report_of(context, "Ana").public_id
    marko_id = _report_of(context, "Marko").public_id
    row = p.locator("#result_list tbody tr").filter(has_text=ana_id).filter(has_text=marko_id)
    expect(row).to_have_count(1)
    scores = re.findall(r"\b[01]\.\d{3}\b", row.inner_text())
    assert len(scores) >= SCORES_IN_ROW, (
        f"Expected five scores in the row, it shows: {row.inner_text()}"
    )


@when("{who:Person} scrolls to the look-alikes")
def step_scroll(context, who):
    """Cards load their photos lazily, as a phone does when they come into view."""
    p = page(context, who)
    region = _region(p)
    region.scroll_into_view_if_needed()
    for img in region.locator("img.card-img").all():
        img.scroll_into_view_if_needed()
        expect(img).to_have_js_property("complete", True)
