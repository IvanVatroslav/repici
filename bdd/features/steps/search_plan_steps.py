"""Steps for the search plan shown to the owner of a lost pet, and for the
reminder emails with their "still looking" and "home" links."""

from behave import then, when
from playwright.sync_api import expect
from support import reminders, ui
from support.scenario import page, person, report, visitor

# What tells the plans apart, as the owner reads them.
CAT_PLAN = ("Tvoj plan potrage", "Danas", "2. i 3. dan", "Od 4. do 7. dana", "podrume", "Dumovec")
DOG_PLAN = ("Tvoj plan potrage", "Danas", "Ne trči za psom", "Dumovec")
CAT_ONLY = "podrume"
# The cat plan's steps for days 2 and 3 (first reminder), and what is not in them.
CAT_DAYS_2_3 = ("Nazovi sklonište Dumovec", "Nastavi tražiti noću", "očita čip")
CAT_LATER_STEP = "humanu klopku"
DOG_LATER = ("Svakih nekoliko dana ponovno nazovi sklonište Dumovec", "miriše na dom")


def _plan(p):
    return p.locator(".plan")


@then("{who:Person} sees the cat search plan")
def step_cat_plan(context, who):
    plan = _plan(page(context, who))
    expect(plan).to_be_visible()
    for text in CAT_PLAN:
        expect(plan).to_contain_text(text)


@then("{who:Person} sees the dog search plan")
def step_dog_plan(context, who):
    plan = _plan(page(context, who))
    expect(plan).to_be_visible()
    for text in DOG_PLAN:
        expect(plan).to_contain_text(text)
    expect(plan).not_to_contain_text(CAT_ONLY)


@then("{who:Person} sees no search plan")
def step_no_plan(context, who):
    p = page(context, who)
    expect(p.get_by_role("heading", level=1)).to_be_visible()
    expect(_plan(p)).to_have_count(0)
    assert "Tvoj plan potrage" not in ui.visible_text(p), f"{p.url} shows a search plan"


@then("the plan links to the poster of her report")
def step_plan_poster(context):
    p = page(context, "she")
    poster = f"/oglas/{report(context).public_id}/plakat/"
    links = _plan(p).locator(f'a[href="{poster}"]')
    assert links.count() >= 1, f"The plan has no link to {poster}"


@then("a visitor of the report page sees no search plan")
def step_visitor_no_plan(context):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.get_by_role("heading", level=1)).to_be_visible()
    expect(_plan(p)).to_have_count(0)


# --- Reminder emails ------------------------------------------------------------


@when("{who:Person} receives the first reminder")
def step_first_reminder(context, who):
    someone = person(context, who)
    context.last_email = reminders.wait(context.mailbox, someone.email)[0]


@then("{who:Person} receives {n:N} reminders")
def step_n_reminders(context, who, n):
    someone = person(context, who)
    context.last_email = reminders.wait(context.mailbox, someone.email, count=n)[-1]


@then("the reminder has the steps for days 2 and 3 of the cat plan")
def step_reminder_cat(context):
    body = context.last_email.body
    missing = [text for text in CAT_DAYS_2_3 if text not in body]
    assert not missing, f"The reminder lacks {missing}:\n{body}"
    poster = f"/oglas/{report(context).public_id}/plakat/"
    assert poster in body, f"The reminder has no link to the poster {poster}:\n{body}"
    assert CAT_LATER_STEP not in body, f"The first reminder already has later steps:\n{body}"


@then("the reminder has the steps of the dog plan")
def step_reminder_dog(context):
    body = context.last_email.body
    missing = [text for text in DOG_LATER if text not in body]
    assert not missing, f"The reminder lacks {missing}:\n{body}"
    assert CAT_ONLY not in body and CAT_LATER_STEP not in body, f"Cat steps in:\n{body}"


@then('it has a "still looking" link and a "home" link')
def step_reminder_links(context):
    for which in reminders.LINK_PATH:
        reminders.link(context.last_email, which, report(context).public_id)


@when('{who:Person} opens the "{which:Q}" link from the reminder')
def step_open_reminder_link(context, who, which):
    someone = person(context, who)
    email = reminders.wait(context.mailbox, someone.email)[-1]
    url = reminders.link(email, which, report(context).public_id)
    ui.goto_checked(someone.page, url, reminders.PAGE_TITLE[which])


@when('{who:Person} opens a made-up "{which:Q}" link for the report')
def step_made_up_link(context, who, which):
    path = reminders.LINK_PATH[which]
    page(context, who).goto(f"{report(context).url.rstrip('/')}{path}izmisljeni-potpis-123/")


@then('the search plan shows "{title:Q}" and folds the other days under "{summary:Q}"')
def step_plan_stage(context, title, summary):
    plan = page(context, "she").locator("section.plan")
    shown = [h.inner_text() for h in plan.locator("h3").all() if h.is_visible()]
    assert shown == [title], f"The plan shows the parts {shown}"
    folded = plan.locator("details").filter(has_text=summary)
    expect(folded).to_have_count(1)
    assert not folded.evaluate("d => d.open"), f'"{summary}" should be folded'


@then("the messages come {where} the search plan")
def step_messages_order(context, where):
    before = page(context, "she").evaluate(
        "() => !!(document.querySelector('#messages').compareDocumentPosition("
        "document.querySelector('section.plan')) & Node.DOCUMENT_POSITION_FOLLOWING)"
    )
    assert before == (where == "before"), f"The messages do not come {where} the plan"
