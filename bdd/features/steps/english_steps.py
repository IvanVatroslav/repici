"""Steps for english.feature: the English journey and the crawl.

A page "in English" has <html lang="en"> and no Croatian letter in what it
says (english.croatian_on_page): its text, the attributes a person sees or
hears, its data attributes and its preview tags, outside elements marked
lang="hr" and the names from the site's settings. An email "in English" has
every link to the site under /en/ and no Croatian letter but the site's name.
"""

import re
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import english, ui, web
from support.scenario import person, remember_report, report

# The fewest English pages a check must have seen to prove anything.
MIN_PAGES_SEEN = 3
# How much of a page a failed check shows.
SHOWN_TEXT_CHARS = 600

# The fixed English pages a visitor reaches by links from the home page.
FIXED_PAGES = {
    "home page": "/en/",
    "list": "/en/oglasi/",
    "map": "/en/oglasi/karta/",
    "lost form": "/en/prijava/nestao/",
    "found form": "/en/prijava/pronaden/",
    "spotted form": "/en/prijava/viden/",
    "alerts": "/en/obavijesti/",
    '"send me my links"': "/en/izgubljena-poveznica/",
    "about": "/en/o-nama/",
    "support": "/en/podrzi/",
    "privacy": "/en/privatnost/",
    "vets": "/en/veterinari/",
    "emergency page": "/en/hitno/",
}
MONEY_REQUEST = "Calm grey cat, safe with me. Pay 50 euros for its food and I will bring it back."


def _bases(context) -> tuple[str, ...]:
    return (context.base_url, context.cfg.base_url)


def _english_problems(url: str, html: str) -> list[str]:
    language = english.page_language(html)
    problems = [] if language == "en" else [f'<html lang="{language}">']
    return [f"{url}: {problem}" for problem in problems + english.croatian_on_page(html)]


def _assert_english_page(url: str, html: str) -> None:
    problems = _english_problems(url, html)
    assert not problems, "Not English:\n" + "\n".join(problems)


def _manage_url(context) -> str:
    return f"{context.base_url}/en/oglas/{report(context).public_id}/vlasnik/"


# --- The journey ------------------------------------------------------------------------


@then("{who:Person} is on the English page of her published report")
def step_on_published(context, who):
    p = person(context, who).page
    expect(p).to_have_url(f"{context.base_url}/en/oglas/{report(context).public_id}/")
    assert english.is_english(p), f"{p.url} is not an English page"


@then("her manage page shows today's part of the search plan, in English")
def step_plan_today(context):
    p = person(context, "she").page
    plan = p.locator("section.plan")
    expect(plan.locator("h2")).to_have_text("Your search plan")
    expect(plan.locator("h3").first).to_have_text("Today")
    expect(plan.locator("h3").first).to_be_visible()


@when('{who:Person} replies "{text:Q}" from that email')
def step_reply_from_last_email(context, who, text):
    p = person(context, who).page
    p.goto(context.last_email.link_containing("/razgovor/"))
    english.fill(p, "body", text)
    english.submit(p, "form.reply-form")
    ui.wait_for_page_without_error(p)


@when("{who:Person} opens the conversation from that email")
def step_open_conversation_from_last_email(context, who):
    p = person(context, who).page
    p.goto(context.last_email.link_containing("/razgovor/"))
    ui.wait_for_page_without_error(p)


@when("{who:Person} marks her pet as home on the English manage page")
def step_mark_home(context, who):
    p = person(context, who).page
    p.goto(_manage_url(context))
    english.submit(p, 'form[action$="/rijeseno/"]')
    assert english.is_english(p), f"{p.url} is not an English page"
    english.submit(p, 'form:has(input[name="outcome"][value="home"])')


@then('the English report page says "{text:Q}"')
def step_report_page_says(context, text):
    p = person(context, "a stranger").page
    p.goto(f"{context.base_url}/en/oglas/{report(context).public_id}/")
    expect(p.locator("main")).to_contain_text(text)


@then("every English page anyone saw in this scenario is in English")
def step_every_english_page(context):
    seen = {
        url: html
        for someone in context.cast.people.values()
        for url, html in someone.seen
        if english.is_english_address(url, _bases(context))
    }
    assert len(seen) >= MIN_PAGES_SEEN, f"Too few English pages were seen to check: {list(seen)}"
    problems = [problem for url, html in seen.items() for problem in _english_problems(url, html)]
    assert not problems, "Not English:\n" + "\n".join(problems)


@then("every page {who:Person} saw is in Croatian")
def step_every_page_croatian(context, who):
    seen = [
        (url, html) for url, html in person(context, who).seen if url.startswith(_bases(context))
    ]
    assert seen, f"{who} saw no page of the site"
    wrong = [url for url, html in seen if english.page_language(html) != "hr"]
    assert not wrong, f"Pages {who} saw that are not Croatian: {wrong}"


@then("every email {names} received is in English")
def step_every_email_english(context, names):
    problems = []
    for name in names.split(" and "):
        emails = context.mailbox.to(person(context, name).email)
        assert emails, f"{name} received no email"
        for email in emails:
            links = english.site_links(email, _bases(context))
            croatian = english.english_links_missing(links, _bases(context))
            letters = english.croatian_letters(email)
            if not links or croatian or letters:
                problems.append(f"{email.subject!r} to {name}: links {croatian}, letters {letters}")
    assert not problems, "English emails that are not English:\n" + "\n".join(problems)


@when('{who:Person} opens the English form for a {kind:Kind} report with "Add more details" open')
def step_open_form(context, who, kind):
    p = person(context, who).page
    p.goto(f"{context.base_url}{english.PREFIX}/prijava/{english.TYPE_SLUG[kind]}/")
    p.locator("details.more-details summary").click()
    expect(p.locator("details.more-details")).to_have_attribute("open", "")


@when("{who:Person} opens the English privacy page")
def step_open_privacy(context, who):
    p = person(context, who).page
    p.goto(f"{context.base_url}{english.PREFIX}/privatnost/")
    ui.wait_for_page_without_error(p)


# --- The crawl --------------------------------------------------------------------------


@given("{who:Person} has posted these reports on the English site:")
def step_posted_english(context, who):
    someone = person(context, who)
    context.english_reports = []
    for row in context.table:
        posted = english.post_report(
            someone.page,
            context.photo_dir,
            context.base_url,
            kind=row["kind"],
            species=row["animal"],
            poster=someone.name,
            email=someone.email,
            name=row["name"],
        )
        context.english_reports.append(remember_report(context, posted))


@when(
    "a visitor whose browser prefers English follows every link of the English site "
    "from its home page"
)
def step_crawl(context):
    context.crawled = english.crawl(context.base_url, [f"{english.PREFIX}/"])


@then(
    'the crawl reached the English home page, list, map, the three forms, alerts, "send me my '
    "links\", about, support, privacy, the vets and the emergency page, each report's page and "
    "pictures, and the lost report's poster"
)
def step_crawl_reached(context):
    reached = {re.sub(r"^https?://[^/]+", "", url).split("?")[0] for url in context.crawled}
    wanted = dict(FIXED_PAGES)
    for posted in context.english_reports:
        page = f"/en/oglas/{posted.public_id}/"
        wanted[f"{posted.kind} report"] = page
        wanted[f"{posted.kind} report's picture"] = page + "slika/"
        wanted[f"{posted.kind} report's story picture"] = page + "slika/prica/"
        if posted.kind == "lost":
            wanted["lost report's poster"] = page + "plakat/"
    missing = {name: path for name, path in wanted.items() if path not in reached}
    assert not missing, f"The crawl did not reach {missing}; it reached {sorted(reached)}"


@then("every page the crawl reached is in English")
def step_crawled_english(context):
    problems = [
        problem
        for url, response in context.crawled.items()
        for problem in _english_problems(url, response.text)
    ]
    assert not problems, "Not English:\n" + "\n".join(problems)


@then(
    'the English map marks lost, found and spotted reports with the letters "{lost:Q}", '
    '"{found:Q}" and "{spotted:Q}"'
)
def step_map_letters(context, lost, found, spotted):
    """The dots and the legend take their letters from the map's data
    attributes (js/reports-map.js); Croatian's N, P and V mean nothing in English."""
    html = next(r.text for url, r in context.crawled.items() if "/en/oglasi/karta/" in url)
    for kind, letter in (("lost", lost), ("found", found), ("spotted", spotted)):
        assert f'data-letter-{kind}="{letter}"' in html, f"The map's {kind} letter is not {letter}"
        assert re.search(rf"legend-{kind}\"[^>]*>{letter}<", html), f"The legend's {kind} letter"


@then('the English "page not found", "no access" and "form expired" pages are in English')
def step_error_pages(context):
    base = context.base_url
    pages = {
        "page not found": (
            web.get(f"{base}/en/nema-ove-stranice/", english.ENGLISH_BROWSER),
            HTTPStatus.NOT_FOUND,
        ),
        "no access": (web.get(_manage_url(context), english.ENGLISH_BROWSER), HTTPStatus.FORBIDDEN),
        "form expired": (
            web.post_without_token(f"{base}/en/izgubljena-poveznica/", english.ENGLISH_BROWSER),
            HTTPStatus.FORBIDDEN,
        ),
    }
    for name, (response, status) in pages.items():
        assert response.status == status, f"The {name} page answered {response.status}"
        _assert_english_page(name, response.text)


@when("{who:Person} posts a found cat report on the English site whose text asks for money")
def step_post_held(context, who):
    someone = person(context, who)
    posted = english.post_report(
        someone.page,
        context.photo_dir,
        context.base_url,
        kind="found",
        species="cat",
        poster=someone.name,
        email=someone.email,
        description=MONEY_REQUEST,
        held=True,
    )
    remember_report(context, posted)


@then("the English page of that report says it is being checked, in English")
def step_being_checked(context):
    url = f"{context.base_url}/en/oglas/{report(context).public_id}/"
    response = web.get(url, english.ENGLISH_BROWSER)
    assert response.status == HTTPStatus.NOT_FOUND, f"{url} answered {response.status}"
    assert "Report being checked" in response.text, response.text[:SHOWN_TEXT_CHARS]
    _assert_english_page(url, response.text)
