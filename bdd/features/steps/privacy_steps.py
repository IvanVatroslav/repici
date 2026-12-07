"""Steps that check that private details never reach public pages."""

import os
import re
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urljoin

from behave import given, then, when
from playwright.sync_api import expect
from support import (
    admin,
    alerts,
    curated,
    first_aid,
    marker,
    nearby_finds,
    photos,
    reminders,
    ui,
    web,
)
from support import leaks as leak_check
from support import sharing as share_block
from support.geo import distance_m, public_point
from support.places import PLACES
from support.scenario import (
    PRINTED_CODE_LENGTH,
    page,
    person,
    remember_report,
    report,
    share_image_url,
    split_list,
    visitor,
)

# A report's photo and its thumbnail.
PHOTO_URLS = 2
# A pill of one line is 48 px tall with its border; a wrapped label is taller.
ONE_LINE_PILL_MAX_PX = 50
# The host in a URL split at its slashes: "https:", "", then the host.
URL_HOST_PART = 2
# The radius of the list near Maksimir, in km.
NEAR_MAKSIMIR_KM = 25
# How many leaks a failed check lists.
SHOWN_LEAKS = 5


def _leaks(context, text: str) -> list[str]:
    return leak_check.leaks(context.private, text)


@given("Ana has posted a lost cat report with these private details:")
def step_post_private(context):
    details = {row["detail"]: row["value"] for row in context.table}
    lat, lng = (float(v) for v in details["exact pin"].split(","))
    details["exact"] = (lat, lng)
    context.private = details
    _post_private(context)


@when("Ana posts another lost cat report with the same private details")
def step_post_private_again(context):
    _post_private(context, photo=_another_photo(context.private["photo"]))


@when("Ana posts another lost cat report with the same private details, showing her phone number")
def step_post_private_shown(context):
    _post_private(context, show_phone=True, photo=_another_photo(context.private["photo"]))


def _another_photo(name: str) -> str:
    """Another picture of the same colour with the same GPS: a report with
    the very same photo as a public one is held for a moderator."""
    colour, rest = name.split("-", 1)
    return f"{colour}-again-{rest}"


def _post_private(context, show_phone=False, photo=None):
    details = context.private
    lat, lng = details["exact"]
    ana = person(context, "Ana")
    ana.email = details["email"]
    ana.phone = details["phone"]
    posted = ui.post_report(
        ana.page,
        context.photo_dir,
        context.base_url,
        kind="lost",
        species="cat",
        poster="Ana",
        name="Mrkva",
        email=details["email"],
        phone=details["phone"],
        show_phone=show_phone,
        microchip=details["microchip"],
        secret_mark=details["secret mark"],
        exact=(lat, lng),
        area="Donji grad",
        photos=(photo or details["photo"],),
    )
    remember_report(context, posted)


@when("Ana posts a found cat report with the same private details")
def step_post_private_found(context):
    # A found report has no secret mark; everything else private is the same.
    details = context.private
    ana = person(context, "Ana")
    posted = ui.post_report(
        ana.page,
        context.photo_dir,
        context.base_url,
        kind="found",
        species="cat",
        poster="Ana",
        email=details["email"],
        phone=details["phone"],
        microchip=details["microchip"],
        exact=details["exact"],
        area="Donji grad",
        photos=(_another_photo(details["photo"]),),
    )
    remember_report(context, posted)


ENGLISH = "the English "


def _public_url(context, name: str) -> str:
    """The page's address; "the English report page" is the /en/ twin of "the report page"."""
    if name.startswith(ENGLISH):
        croatian = _public_url(context, "the " + name.removeprefix(ENGLISH))
        return croatian.replace(context.base_url, context.base_url + "/en", 1)
    base = context.base_url
    maksimir = PLACES["Maksimir"]
    return {
        "the home page": f"{base}/",
        "the list of reports": f"{base}/oglasi/",
        "the list of reports near Maksimir": (
            f"{base}/oglasi/?lat={maksimir[0]}&lng={maksimir[1]}&km={NEAR_MAKSIMIR_KM}"
        ),
        "the list including resolved reports": f"{base}/oglasi/?scope=all",
        "the map page": f"{base}/oglasi/karta/",
        "the report page": report(context).url,
        "the contact page": f"{report(context).url}kontakt/",
        "the poster page": f"{report(context).url}plakat/",
        "the image page": f"{report(context).url}slika/",
        "the story image page": f"{report(context).url}slika/prica/",
        "the page the short address opens": (
            f"{base}/{report(context).public_id[:PRINTED_CODE_LENGTH].upper()}"
        ),
        "the privacy page": f"{base}/privatnost/",
        "the about page": f"{base}/o-nama/",
        "the support page": f"{base}/podrzi/",
        "the alerts page": f"{base}{alerts.PATH}",
        "the page after asking for alerts": f"{base}{alerts.PATH}provjeri-email/",
        "the flag page": f"{report(context).url}sumnjiv/",
        "the page after flagging": f"{base}/sumnjiv-oglas/hvala/",
        "the emergency page": f"{base}{curated.EMERGENCY_PATH}",
        "the emergency page for Grad Zagreb": (
            f"{base}{curated.EMERGENCY_PATH}?zupanija=grad-zagreb"
        ),
        "the page of vets and shelters": f"{base}{curated.LIST_PATH}",
        "the page of vets and shelters for Grad Zagreb": (
            f"{base}{curated.LIST_PATH}?zupanija=grad-zagreb"
        ),
        "the sitemap": f"{base}/sitemap.xml",
        "the robots file": f"{base}/robots.txt",
        "the first-aid list": f"{base}{first_aid.LIST_PATH}",
        "the first-aid search for chocolate": f"{base}{first_aid.LIST_PATH}?q=cokolada",
        "the first-aid entry about chocolate": f"{base}{first_aid.entry_path('cokolada')}",
        "the guide list": f"{base}{first_aid.GUIDE_PATH}",
        "the guide search for tuna": f"{base}{first_aid.GUIDE_PATH}?q=tuna",
        "the guide entry about tuna": f"{base}{first_aid.guide_path('probna-tuna')}",
    }[name]


SOURCE_ONLY = ("the sitemap", "the robots file")


@when("a visitor opens {public_page}")
def step_visitor_opens(context, public_page):
    url = _public_url(context, public_page)
    context.checked_url = url
    # Files, not pages: Chromium's own XML viewer would style the sitemap
    # inline, which the site's policy refuses. Only their source is checked.
    context.source_only = public_page in SOURCE_ONLY
    if context.source_only:
        return
    p = visitor(context).page
    p.goto(url)
    if public_page in ("the map page", "the English map page"):
        # Open the report's popup too, so its text is part of the page.
        marker = p.locator("#reports-map .map-dot").first
        marker.click()
        expect(p.locator(".leaflet-popup-content")).to_be_visible()
    context.checked_url = url


@then("none of the private details appear on the page or in its source")
def step_no_leaks_on_page(context):
    if getattr(context, "source_only", False):
        source = web.get(context.checked_url)
        assert source.status == HTTPStatus.OK, f"{context.checked_url} answered {source.status}"
        leaks = _leaks(context, source.text)
        assert not leaks, f"Private details leak in {context.checked_url}: {leaks}"
        return
    p = visitor(context).page
    rendered = p.content() + "\n" + ui.visible_text(p)
    source = web.get(p.url)
    assert source.status == HTTPStatus.OK, f"{p.url} answered {source.status}"
    leaks = {
        "the page as shown": _leaks(context, rendered),
        "the page source": _leaks(context, source.text),
    }
    leaks = {where: what for where, what in leaks.items() if what}
    assert not leaks, f"Private details leak on {p.url}: {leaks}"


@then("none of the private details appear on the page that says the report is being checked")
def step_no_leaks_being_checked(context):
    url = report(context).url
    response = web.get(url)
    assert response.status == HTTPStatus.NOT_FOUND, f"{url} answered {response.status}"
    assert "Oglas na provjeri" in response.text, f"{url} is not the being-checked page"
    leaks = _leaks(context, response.text)
    assert not leaks, f"Private details leak on the being-checked page {url}: {leaks}"


@then('none of the private details appear in the email "{subject:Q}" to Ana')
def step_no_leaks_in_email_to_ana(context, subject):
    email = context.mailbox.wait_for(person(context, "Ana").email, subject=subject)[-1]
    leaks = _leaks(context, email.subject + "\n" + email.body)
    assert not leaks, f"Private details leak in the email {subject!r}: {leaks}"


@then(
    "none of the private details, nor the report's name, description or place, "
    'appear in the email "{subject:Q}" to the moderator'
)
def step_no_leaks_to_operator(context, subject):
    email = context.mailbox.wait_for(person(context, "the moderator").email, subject=subject)[-1]
    text = email.subject + "\n" + email.body
    shown = [ui.DEFAULT_DESCRIPTION[("lost", "cat")], "Mrkva", "Donji grad"]
    leaks = _leaks(context, text) + [detail for detail in shown if detail in text]
    assert not leaks, f"The email {subject!r} to the moderator carries: {leaks}"


@then("none of the private details appear on the page {who:Person} sees")
def step_no_leaks_on_persons_page(context, who):
    # For answers to a form, which have no address of their own to fetch again.
    p = person(context, who).page
    leaks = _leaks(context, p.content() + "\n" + ui.visible_text(p))
    assert not leaks, f"Private details leak on the page {who} sees ({p.url}): {leaks}"


@then("nothing {who:Person}'s share sheet got carries a private detail")
def step_share_sheet_no_leaks(context, who):
    shared = person(context, who).page.evaluate("JSON.stringify(window.bddShares)")
    assert "files" in shared, f"The share sheet got nothing: {shared}"
    leaks = _leaks(context, shared)
    assert not leaks, f"The share sheet got private details: {leaks} in {shared}"


PUBLIC_DETAIL_LABELS = {
    "video link": ui.VIDEO_LABEL,
    "fundraiser link": ui.FUNDRAISER_LABEL,
    "IBAN": ui.IBAN_LABEL,
    "account holder": ui.HOLDER_LABEL,
}


@when("Ana adds these public details to her report:")
def step_add_public_details(context):
    p = person(context, "Ana").page
    p.goto(report(context).manage_url + "uredi/")
    for row in context.table:
        ui.fill(p, PUBLIC_DETAIL_LABELS[row["detail"]], row["value"])
    ui.save_edit(p)


@then("none of the private details appear in what the browser asked other sites for")
def step_no_leaks_outside(context):
    asked = " ".join(url for _kind, url in visitor(context).outside_requests)
    assert asked, "The browser asked no other site for anything, so there is nothing to check"
    leaks = _leaks(context, asked)
    assert not leaks, f"Private details leak in requests to other sites: {leaks}"


@when("a visitor downloads the map data")
def step_geojson(context):
    context.geojson = web.get(context.base_url + "/oglasi/karta.geojson?scope=all")
    assert context.geojson.status == HTTPStatus.OK


@then("none of the private details appear in it")
def step_no_leaks_geojson(context):
    leaks = _leaks(context, context.geojson.text)
    assert not leaks, f"Private details leak in the map data: {leaks}"


@then("the report's public place is within {meters:N} m of the exact pin")
def step_public_near(context, meters):
    context.public_point = public_point(context.base_url, report(context).public_id)
    d = distance_m(context.public_point, context.private["exact"])
    assert d <= meters, f"The public place is {d:.0f} m from the exact pin (limit {meters} m)"


@then("it is not the exact pin")
def step_not_exact(context):
    d = distance_m(context.public_point, context.private["exact"])
    assert d > 1, f"The public place is the exact pin ({d:.2f} m away)"


@then("the circle on the report page is drawn around the same public place")
def step_circle_same(context):
    p = visitor(context).page
    p.goto(report(context).url)
    detail_map = p.locator("#detail-map")
    lat = float(detail_map.get_attribute("data-lat"))
    lng = float(detail_map.get_attribute("data-lng"))
    d = distance_m((lat, lng), context.public_point)
    assert d < 1, f"The report page's circle is {d:.1f} m away from the public place"


@when("a visitor downloads the report's photo and its thumbnail")
def step_download_photos(context):
    urls = report(context).photo_urls
    assert len(urls) == PHOTO_URLS, f"Expected a photo and a thumbnail, got {urls}"
    context.downloads = {}
    for url in urls:
        response = web.get(url)
        assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
        context.downloads[url] = response.body


@then("neither file contains EXIF data or GPS coordinates")
def step_no_exif(context):
    for url, data in context.downloads.items():
        info = photos.describe(data)
        assert info["exif_tags"] == 0 and not info["gps"] and not info["has_exif_block"], (
            f"The served file {url} still carries metadata: {info}"
        )


# --- A photo sent with a message ------------------------------------------------------


@when("Ana downloads the photo in the conversation")
def step_download_message_photo(context):
    p = person(context, "Ana").page
    image = p.locator("article.msg .msg-photo img")
    expect(image).to_have_count(1)
    context.message_photo_url = urljoin(p.url, image.get_attribute("src"))
    response = p.request.get(context.message_photo_url)
    assert response.status == HTTPStatus.OK, f"Ana's own photo link answered {response.status}"
    context.message_photo = response.body()


@then("that file contains no EXIF data or GPS coordinates")
def step_message_photo_no_exif(context):
    info = photos.describe(context.message_photo)
    assert info["exif_tags"] == 0 and not info["gps"] and not info["has_exif_block"], (
        f"The message photo still carries metadata: {info}"
    )


@then("a browser without the conversation's rights cannot download that photo")
def step_stranger_no_photo(context):
    address = context.message_photo_url
    plain = web.get(address)
    assert plain.status == HTTPStatus.NOT_FOUND, (
        f"Without cookies {address} answered {plain.status}"
    )
    in_browser = visitor(context).page.request.get(address)
    assert in_browser.status == HTTPStatus.NOT_FOUND, (
        f"A visitor's browser got {in_browser.status} for {address}"
    )


@then("Marko's browser, which only started the conversation, cannot download that photo")
def step_starter_no_photo(context):
    marko = person(context, "Marko")
    cookies = {cookie["name"] for cookie in marko.browser_context.cookies()}
    assert "started_conversations" in cookies, (
        f"Marko's browser should hold the cookie of the browser that started it; it has {cookies}"
    )
    response = marko.page.request.get(context.message_photo_url)
    assert response.status == HTTPStatus.NOT_FOUND, (
        f"Marko's browser got {response.status} without the link"
    )


@then("the public pages of the report show no photo from a conversation")
def step_public_no_message_photo(context):
    for name in ("the report page", "the contact page", "the poster page", "the list of reports"):
        address = _public_url(context, name)
        source = web.get(address).text
        for private in ("/razgovor/", "private/"):
            assert private not in source, f"{name} ({address}) mentions {private!r}"


@then('the privacy page says "{text:Q}"')
def step_privacy_page_says(context, text):
    main = visitor(context).page.locator("main")
    expect(main).to_contain_text(text)


@then('the privacy page links "{address:Q}" as an email address')
def step_privacy_page_mailto(context, address):
    links = visitor(context).page.locator(f'main a[href="mailto:{address}"]')
    expect(links.first).to_have_text(address)


def _stored_message_photo_names() -> list[str]:
    """The names ("messages/<conversation>/<secret>.jpg") of the message
    photos the app under test has stored, wherever it stored them.

    The one place a step looks at the app's files, and only for their names:
    an outsider who learnt a name must still not get the file, and nothing
    on a page gives the name away. Both the media folder's old "private/"
    place and the private folder are read, so the check also catches a
    regression that puts the photos back under the media folder.
    """
    names = []
    for variable, below in (("MEDIA_ROOT", "private"), ("PRIVATE_MEDIA_ROOT", "")):
        if not os.environ.get(variable):
            raise AssertionError(f"{variable} is not set; this step needs the local suite")
        root = Path(os.environ[variable], below)
        names += [p.relative_to(root).as_posix() for p in root.glob("messages/*/*.jpg")]
    return names


@then("the stored file of that photo cannot be fetched under any media address")
def step_no_media_address(context):
    names = _stored_message_photo_names()
    assert names, "No stored message photo was found"
    private_folder = Path(os.environ["PRIVATE_MEDIA_ROOT"]).name
    for name in names:
        for path in (
            f"private/{name}",
            f"/private/{name}",  # "/media//private/..."
            f"reports/%2e%2e/private/{name}",
            f"x/..%2fprivate/{name}",
            f"Private/{name}",  # a folder's name is not case-sensitive on Windows
            name,
        ):
            address = f"{context.base_url}/media/{path}"
            status = web.get(address).status
            assert status == HTTPStatus.NOT_FOUND, f"{address} answered {status}"
    # Climbing out of the media folder into the private one: Django's file
    # server refuses a path that leaves its folder (400), which is no photo.
    for name in names:
        address = f"{context.base_url}/media/..%2f{private_folder}/{name}"
        status = web.get(address).status
        assert status in (HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND), (
            f"{address} answered {status}"
        )


@then("none of the private details appear in the reminder")
def step_no_leaks_in_reminder(context):
    email = context.last_email
    assert email is not None and reminders.SUBJECT in email.subject
    leaks = _leaks(context, email.text)
    assert not leaks, f"Private details leak in the reminder email: {leaks}"


@when('a visitor follows the "{which:Q}" link in Ana\'s reminder')
def step_visitor_reminder_link(context, which):
    url = reminders.link(context.last_email, which, report(context).public_id)
    p = visitor(context).page
    ui.goto_checked(p, url, reminders.PAGE_TITLE[which])
    context.checked_url = url


@then("none of the private details appear in the alert")
def step_no_leaks_in_alert(context):
    email = context.last_email
    assert email is not None and alerts.ALERT_SUBJECT in email.subject
    leaks = _leaks(context, email.text)
    assert not leaks, f"Private details leak in the alert email: {leaks}"


def _petra_email(context, subject: str):
    petra = person(context, "Petra")
    return context.mailbox.wait_for(petra.email, subject=subject)[-1]


@when("a visitor follows the link to the report in Petra's alert")
def step_visitor_alert_report(context):
    email = _petra_email(context, alerts.ALERT_SUBJECT)
    url = email.link_containing(f"/oglas/{report(context).public_id}/")
    visitor(context).page.goto(url)
    context.checked_url = url


@when("a visitor follows the stop link in Petra's alert")
def step_visitor_alert_stop(context):
    url = alerts.stop_link(_petra_email(context, alerts.ALERT_SUBJECT))
    ui.goto_checked(visitor(context).page, url, "Zaustaviti obavijesti?")
    context.checked_url = url


@when("a visitor follows the confirmation link in Petra's email")
def step_visitor_alert_confirm(context):
    url = alerts.confirm_link(_petra_email(context, alerts.CONFIRM_SUBJECT))
    ui.goto_checked(visitor(context).page, url, alerts.CONFIRMED)
    context.checked_url = url


# --- The email to the owner of a lost pet about a find nearby ------------------


@then("none of the private details appear in the email about finds nearby")
def step_no_leaks_in_nearby_email(context):
    email = context.last_email
    assert email is not None and nearby_finds.SUBJECT in email.subject
    leaks = _leaks(context, email.text)
    assert not leaks, f"Private details leak in the email about finds nearby: {leaks}"


@when("a visitor follows the stop link in Petra's email about finds nearby")
def step_visitor_nearby_stop(context):
    url = nearby_finds.stop_link(_petra_email(context, nearby_finds.SUBJECT))
    ui.goto_checked(visitor(context).page, url, nearby_finds.STOP_QUESTION)
    context.checked_url = url


@then("nothing Ana was shown or emailed contains Petra's address or the place of her report")
def step_ana_learns_nothing_of_petra(context):
    petra, ana = person(context, "Petra"), person(context, "Ana")
    lat, lng = report(context, "Luna").exact
    values = [petra.email, petra.email.split("@")[0], f"{lat:.6f}", f"{lng:.6f}"]
    values += [f"{lat:.6f}"[:-1], f"{lng:.6f}"[:-1]]
    seen = [*ana.seen, *((f"email {m.subject!r}", m.text) for m in context.mailbox.to(ana.email))]
    leaks = [(where, v) for where, text in seen for v in values if v in text]
    assert not leaks, f"Ana was shown Petra's details: {leaks[:SHOWN_LEAKS]}"


# --- The phone number a poster chose to show ---------------------------------


def _phone_leaks(text: str, details: dict) -> list[str]:
    return [name for name in leak_check.leaks(details, text) if name.startswith("phone")]


def _set_show_phone(context, shown: bool):
    p = person(context, "Ana").page
    p.goto(report(context).manage_url + "uredi/")
    box = p.get_by_label(ui.SHOW_PHONE)
    box.check() if shown else box.uncheck()
    ui.save_edit(p)


@given("Ana chooses to show her phone number on the report")
@when("Ana chooses to show her phone number on the report")
def step_show_phone(context):
    _set_show_phone(context, True)


@when("Ana chooses not to show her phone number on the report")
def step_hide_phone(context):
    _set_show_phone(context, False)


@then('the report page offers to call "{number:Q}"')
def step_offers_call(context, number):
    p = visitor(context).page
    call = p.get_by_role("link", name=f"Nazovi {number}")
    expect(call).to_have_count(1)
    href = call.get_attribute("href")
    digits = "385" + "".join(c for c in number if c.isdigit())[1:]
    assert href.startswith("tel:+") and set(href.removeprefix("tel:+")) <= set("0123456789-"), href
    assert href.removeprefix("tel:+").replace("-", "") == digits, href


@then('under the title "{call:Q}" stands beside "{write:Q}", each on one line')
def step_actions_call(context, call, write):
    # The visitor's actions under the title: the filled "Napiši poruku", then
    # the small pills; they may wrap as whole pills, never inside a label.
    actions = visitor(context).page.locator(".detail-actions")
    call_link = actions.get_by_role("link", name=call, exact=True)
    write_link = actions.get_by_role("link", name=write, exact=True)
    expect(call_link).to_have_attribute("href", re.compile(r"^tel:\+"))
    call_box, write_box = call_link.bounding_box(), write_link.bounding_box()
    assert call_box["x"] > write_box["x"] or call_box["y"] > write_box["y"], (
        f"{call!r} should come after {write!r}: {call_box}, {write_box}"
    )
    assert (
        call_box["height"] <= ONE_LINE_PILL_MAX_PX and write_box["height"] <= ONE_LINE_PILL_MAX_PX
    ), f"A label wraps: {call_box}, {write_box}"


@then('the report page does not offer to call "{number:Q}"')
def step_no_call(context, number):
    p = visitor(context).page
    expect(p.locator("main")).to_be_visible()
    expect(p.locator('a[href^="tel:"]')).to_have_count(0)
    assert number not in web.get(p.url).text, f"{number} is in the source of {p.url}"


@then('the poster says "{text:Q}"')
def step_poster_says(context, text):
    expect(visitor(context).page.locator(".poster")).to_contain_text(text)


@then('the poster does not say "{text:Q}"')
def step_poster_does_not_say(context, text):
    p = visitor(context).page
    expect(p.locator(".poster")).to_be_visible()
    assert text not in web.get(p.url).text, f"{text} is in the source of {p.url}"


@then("nothing private but the phone number appears on the page or in its source")
def step_no_leaks_but_phone(context):
    p = visitor(context).page
    source = web.get(p.url)
    assert source.status == HTTPStatus.OK, f"{p.url} answered {source.status}"
    text = " ".join([p.content(), ui.visible_text(p), source.text])
    leaks = [name for name in _leaks(context, text) if not name.startswith("phone")]
    assert not leaks, f"Private details leak on {p.url}: {leaks}"


OTHER_PUBLIC_PAGES = [
    "the home page",
    "the list of reports",
    "the list of reports near Maksimir",
    "the list including resolved reports",
    "the map page",
    "the contact page",
    "the privacy page",
    "the about page",
    "the support page",
    "the alerts page",
]


@then(
    "the phone number is on no other public page, not in the map data and not in the sharing texts"
)
def step_phone_nowhere_else(context):
    found = {}
    for name in OTHER_PUBLIC_PAGES:
        url = _public_url(context, name)
        found[name] = _phone_leaks(web.get(url).text, context.private)
    geojson = web.get(context.base_url + "/oglasi/karta.geojson?scope=all").text
    found["the map data"] = _phone_leaks(geojson, context.private)
    # On the report page itself: the link preview and everything shared from it.
    p = visitor(context).page
    p.goto(report(context).url)
    shared = {
        "the link preview": " ".join(
            p.locator("meta").evaluate_all("ms => ms.map(m => m.content || '')")
        ),
        "the page title": p.title(),
        **share_block.texts(p),
    }
    for name, text in shared.items():
        found[name] = _phone_leaks(text, context.private)
    found = {where: what for where, what in found.items() if what}
    assert not found, f"The phone number shows up where it should not: {found}"


@then("the phone number is on no public page and not on the poster")
def step_phone_nowhere(context):
    found = {}
    for name in [*OTHER_PUBLIC_PAGES, "the report page", "the poster page"]:
        found[name] = _phone_leaks(web.get(_public_url(context, name)).text, context.private)
    geojson = web.get(context.base_url + "/oglasi/karta.geojson?scope=all").text
    found["the map data"] = _phone_leaks(geojson, context.private)
    found = {where: what for where, what in found.items() if what}
    assert not found, f"The phone number is still shown: {found}"


# --- Vets and shelters ------------------------------------------------------------


def _internal_of_places(context, shown: str) -> list[str]:
    """What of the places' internal data is in a text: who checked them, and
    anything of a place that is not published."""
    internal = []
    for place in context.places.values():
        internal.append(place.checked_by)
        if not place.is_published:
            internal += [place.name, place.address, place.phone]
    return sorted({value for value in internal if value in shown})


@when("a visitor downloads the map data of vets and shelters")
def step_places_geojson(context):
    context.geojson = web.get(context.base_url + curated.GEOJSON_PATH)
    assert context.geojson.status == HTTPStatus.OK, (
        f"The map data answered {context.geojson.status}"
    )


@then(
    'the page and its source name "{name:Q}" but neither who checked it nor the unpublished place'
)
def step_places_page_internal(context, name):
    p = visitor(context).page
    shown = "\n".join([p.content(), ui.visible_text(p), web.get(p.url).text])
    assert name in shown, f"{p.url} does not name {name!r}, so the check proves nothing"
    found = _internal_of_places(context, shown)
    assert not found, f"Internal data of places is on {p.url}: {found}"


@then('the map data names "{name:Q}" but neither who checked it nor the unpublished place')
def step_places_data_internal(context, name):
    shown = context.geojson.text
    # The map data is JSON, where letters such as "š" may be written as escapes.
    decoded = str(context.geojson.json())
    assert name in decoded, f"The map data does not name {name!r}"
    found = _internal_of_places(context, shown + decoded)
    assert not found, f"Internal data of places is in the map data: {found}"


@then("the map data has only these keys: {keys}")
def step_places_data_keys(context, keys):
    found = sorted(context.geojson.json())
    assert found == sorted(split_list(keys)), f"The map data has the keys {found}"


@then("each place in the map data has only these properties: {names}")
def step_places_data_properties(context, names):
    features = context.geojson.json()["features"]
    assert features, "The map data has no place, so the check proves nothing"
    allowed = sorted(split_list(names))
    for feature in features:
        parts = sorted(feature)
        assert parts == ["geometry", "properties", "type"], f"A place has {parts}"
        found = sorted(feature["properties"])
        assert found == allowed, f"A place in the map data has the properties {found}"


def _where_places_came_from(context, shown: str) -> list[str]:
    """What of the drafts' internal origin is in a text: their sources (the
    addresses and their host), what the sources say (a register row's line
    among it) and the file's key. The register's own host is left out: its
    licence asks the page to link the dataset."""
    internal = []
    for place in context.places.values():
        assert place.sources and place.source_note, (
            f"{place.name!r} has no sources, so the check proves nothing"
        )
        hosts = [
            source.split("/")[URL_HOST_PART]
            for source in place.sources
            if not source.startswith(curated.REGISTER_DATASET_URL + "#")
        ]
        internal += [*place.sources, *hosts, place.source_note, place.key]
    return sorted({value for value in internal if value and value in shown})


@then('the page and its source name "{name:Q}" but nothing of where it was collected from')
def step_places_page_origin(context, name):
    p = visitor(context).page
    shown = "\n".join([p.content(), ui.visible_text(p), web.get(p.url).text])
    assert name in shown, f"{p.url} does not name {name!r}, so the check proves nothing"
    found = _where_places_came_from(context, shown)
    assert not found, f"Where a place was collected from is on {p.url}: {found}"


@then('the map data names "{name:Q}" but nothing of where it was collected from')
def step_places_data_origin(context, name):
    decoded = str(context.geojson.json())
    assert name in decoded, f"The map data does not name {name!r}"
    found = _where_places_came_from(context, context.geojson.text + decoded)
    assert not found, f"Where a place was collected from is in the map data: {found}"


@then("no email to {who:Person} carries the address of {others}")
def step_no_address_to(context, who, others):
    _no_addresses(context, [who], split_list(others.replace(" or ", ",")))


@then("no email to {names} carries the address of {who:Person} or of the other")
def step_no_address_of_each_other(context, names, who):
    recipients = split_list(names.replace(" or ", ","))
    for recipient in recipients:
        others = [who] + [n for n in recipients if n != recipient]
        _no_addresses(context, [recipient], others)


def _no_addresses(context, recipients, others) -> None:
    addresses = [person(context, name).email for name in others]
    for name in recipients:
        emails = context.mailbox.to(person(context, name).email)
        assert emails, f"{name} got no email, so the check proves nothing"
        for email in emails:
            text = email.subject + email.body + " ".join(email.links)
            leaked = [a for a in addresses if a in text]
            assert not leaked, f"An email to {name} ({email.subject!r}) carries {leaked}"


# --- The photos of a hidden report ----------------------------------------------------

PUT_BACK = "Vrati odabrane sakrivene oglase i oglase na provjeri te odbaci njihove dojave"


def _gallery_urls(p) -> list[str]:
    return [
        urljoin(p.url, src)
        for img in p.locator(".gallery img").all()
        for src in (img.get_attribute("src"), ui.thumbnail_url(img))
    ]


@then("{who:Person} sees the report's photos load")
def step_photos_load(context, who):
    p = person(context, who).page
    images = p.locator(".gallery img")
    expect(images.first).to_be_visible()
    for img in images.all():
        loaded = img.evaluate("img => img.complete && img.naturalWidth > 0")
        assert loaded, f"The photo {img.get_attribute('src')} did not load"


@when('{who:Person} puts the report "{label:Q}" back on the public pages')
def step_put_back(context, who, label):
    p = person(context, who).page
    p.goto(context.base_url + "/admin/reports/report/")
    admin.run_action(p, report(context, label).public_id, PUT_BACK)


@then('a visitor sees the photos of "{label:Q}" load from new addresses')
def step_photos_new_addresses(context, label):
    noted = report(context, label).photo_urls
    p = visitor(context).page
    p.goto(report(context, label).url)
    urls = _gallery_urls(p)
    assert len(urls) == len(noted), f"Expected {len(noted)} photo addresses, got {urls}"
    for url in urls:
        assert url not in noted, f"{url} is an address handed out before the report was hidden"
        status = web.get(url).status
        assert status == HTTPStatus.OK, f"{url} answered {status}"


@then("the report's share image is the same picture as before")
def step_share_image_same(context):
    response = web.get(share_image_url(context))
    assert response.status == HTTPStatus.OK, f"The share image answered {response.status}"
    assert response.body == context.share_image.body, "The share image is not the one drawn before"


# --- "Send me my links" and look-alike addresses ---------------------------------


def _mailbox_address(address: str) -> str:
    """How the mail server sees an address: the domain in its ASCII (IDNA) form."""
    local, _at, domain = address.rpartition("@")
    return f"{local}@{domain.encode('idna').decode('ascii')}"


# Browsers rewrite the domain of an email field to ASCII (IDNA) before
# sending; a script posting the form does not.
SEND_EMAIL_AS_TYPED = """
document.addEventListener("DOMContentLoaded", () => {
  for (const field of document.querySelectorAll('input[type="email"]')) field.type = "text";
});
"""


@given("{who:Person}'s browser sends email addresses as typed")
def step_send_as_typed(context, who):
    page(context, who).add_init_script(SEND_EMAIL_AS_TYPED)


@given('{who:Person} has posted a lost cat report named "{name:Q}" with the address "{address:Q}"')
def step_posted_with_address(context, who, name, address):
    someone = person(context, who)
    posted = ui.post_report(
        someone.page,
        context.photo_dir,
        context.base_url,
        kind="lost",
        species="cat",
        poster=someone.name,
        name=name,
        email=address,
    )
    remember_report(context, posted)


@then(
    '"{address:Q}" receives two emails "{subject:Q}", one naming only "{first:Q}" '
    'and one naming only "{second:Q}"'
)
def step_two_link_emails(context, address, subject, first, second):
    # The mailbox compares addresses without case, so the two spellings are
    # told apart by what each email lists.
    address = _mailbox_address(address)
    context.mailbox.wait_for(address, subject=subject, count=len((first, second)))
    marker.wait_for_worker(context)
    emails = [m for m in context.mailbox.to(address) if subject in m.subject]
    named = sorted((first in m.body, second in m.body) for m in emails)
    assert named == [(False, True), (True, False)], (
        f"Expected one email naming only {first!r} and one naming only {second!r}, "
        f"got {[m.body for m in emails]}"
    )


@then('no email "{subject:Q}" went to "{address:Q}"')
def step_no_email_to(context, subject, address):
    marker.wait_for_worker(context)
    emails = [m for m in context.mailbox.to(_mailbox_address(address)) if subject in m.subject]
    assert not emails, f"{address} should not have received {subject!r}: {[m.body for m in emails]}"
