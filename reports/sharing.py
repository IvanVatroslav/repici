"""What the sharing block, the link preview and the images say: built from a
PublicReport only.

One text per channel (docs/ARCHITECTURE.md, "Sharing"), each to strangers
("vi"), each ending with the report's short address (reports/codes.py), in
the active language: the English texts link to "/en/QD7JM8", and the
address to type stays without a prefix in both (docs/DECISIONS.md, D4):

- T1, a message (WhatsApp, the phone's share sheet, Telegram).
- T2, Viber: never over 200 characters, the link never cut.
- T3, a neighbourhood's Facebook group, on several lines.
- T4, an Instagram caption: the address as text to type, because a link in
  a caption cannot be tapped, and hashtags.
- T5, an email's subject.

Nothing private can reach them: a PublicReport has no email and no exact
place, and its phone (when shown at all) is deliberately not used here.
"""

import unicodedata
from collections.abc import Callable
from urllib.parse import quote

from django.conf import settings
from django.template.defaultfilters import slugify
from django.urls import reverse
from django.utils import dateformat, timezone, translation
from django.utils.safestring import mark_safe
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from core import dates
from core.links import absolute

from . import codes, share_card, wording
from .districts import district_hashtag
from .public import PublicReport, poster_url

CITY = "Zagreb"
ELLIPSIS = "…"
VIBER_LIMIT = 200
TITLE_LIMIT = 60
TITLE_NAME_LIMIT = 30
DESCRIPTION_LIMIT = 110
FILE_NAME_LIMIT = 60
PAGE_DESCRIPTION_LIMIT = 160
# Characters of the preview image's ETag in its address's ?v=.
PREVIEW_VERSION_LENGTH = 8
# A place cut to fit Viber keeps at least this many characters before the ellipsis.
PLACE_KEPT = 8
# The on-screen QR code is drawn at this many pixels a module.
QR_SCREEN_SCALE = 8
# "đ" has no Unicode decomposition, so it is folded by hand.
_FOLD = str.maketrans({"đ": "d", "Đ": "D"})


def cut(text: str, limit: int) -> str:
    """``text`` at most ``limit`` characters, cut at a word with "…" when longer.

    Punctuation left at the cut is dropped, so it never reads ",…"."""
    if len(text) <= limit:
        return text
    head = text[: limit - len(ELLIPSIS)]
    if " " in head.strip():
        head = head.rsplit(" ", 1)[0]
    return head.rstrip(" ,.;:-/·(") + ELLIPSIS


def _plain(text: str) -> str:
    """Without diacritics: "Trešnjevka" as "Tresnjevka"."""
    decomposed = unicodedata.normalize("NFKD", text.translate(_FOLD))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def area(report: PublicReport) -> str:
    """Where, with the city unless the area names it: "Trešnjevka, Zagreb"."""
    if not report.area_name:
        return CITY
    if CITY.lower() in report.area_name.lower():
        return report.area_name
    return f"{report.area_name}, {CITY}"


def area_in_brackets(report: PublicReport) -> str:
    """The same for a heading: "Trešnjevka (Zagreb)"."""
    if not report.area_name:
        return CITY
    if CITY.lower() in report.area_name.lower():
        return report.area_name
    return f"{report.area_name} ({CITY})"


def _moment(report: PublicReport):
    return timezone.localtime(report.event_at)


def _short_date(report: PublicReport) -> str:
    return dates.day(report.event_at)


def _when(report: PublicReport) -> str:
    """ "Zadnji put viđena 4. 12. oko 19:30." (in Zagreb time)."""
    return _("%(event)s %(date)s around %(time)s.") % {
        "event": report.event_label,
        "date": _short_date(report),
        "time": dateformat.format(_moment(report), "G:i"),
    }


def _looks(report: PublicReport) -> str:
    return wording.looks(report.name, report.colour_labels, report.species, report.sex)


def _named(report: PublicReport, name: str | None = None) -> str:
    """ "Nestala mačka Mrkva", or the headline alone for an unnamed animal."""
    name = report.name if name is None else name
    return f"{report.headline} {name}" if name else report.headline


def _type_words(report: PublicReport) -> str:
    """The headline as a text's first words: in capitals, except for an
    animal no longer alive, which is said plainly, never shouted."""
    return report.headline if report.is_dead else report.headline.upper()


def _first_line(report: PublicReport) -> str:
    return f"{_type_words(report)}, {area_in_brackets(report)}"


def _details_line(report: PublicReport) -> str:
    looks = _looks(report)
    return f"{looks}. {_when(report)}" if looks else _when(report)


def message_text(report: PublicReport, with_link: bool = True) -> str:
    """T1: "NESTALA MAČKA, Trešnjevka, Zagreb. Mrkva, riđa. Zadnji put viđena
    4. 12. oko 19:30. Ako je vidite, javite se ovdje: https://host/QD7JM8"."""
    parts = [f"{_type_words(report)}, {area(report)}.", _details_line(report)]
    parts.append(wording.group_ask(report.report_type, report.species, report.sex))
    if with_link:
        parts.append(codes.short_url(report.public_id))
    return " ".join(parts)


def viber_text(report: PublicReport) -> str:
    """T2: at most 200 characters, whatever the name; the area is shortened
    first, then the name, and the link is never cut."""
    tail = (
        f"{_short_date(report)} "
        f"{wording.short_ask(report.report_type, report.species, report.sex)} "
        f"{codes.short_url(report.public_id)}"
    )
    where, name = area(report), report.name

    def text() -> str:
        return f"{_named(report, name)}, {where}, {tail}"

    over = len(text()) - VIBER_LIMIT
    if over > 0:
        where = cut(where, max(len(ELLIPSIS) + PLACE_KEPT, len(where) - over))
        over = len(text()) - VIBER_LIMIT
    if over > 0:
        name = cut(name, max(len(ELLIPSIS) + 1, len(name) - over))
    return text()


def group_text(report: PublicReport) -> str:
    """T3, for a Facebook group: several lines and a thank-you."""
    return "\n".join(
        (
            _first_line(report),
            _details_line(report),
            wording.group_text_ask(report.report_type, report.species, report.sex),
            codes.short_url(report.public_id),
            # An animal no longer alive is thanked for quietly, never cheered.
            _("Thanks to everyone who shares.")
            if report.is_dead
            else _("Thanks to everyone who shares!"),
        )
    )


def hashtags(report: PublicReport) -> str:
    """ "#nestalamacka #zagreb #tresnjevka": type and species, city, district."""
    words = [report.headline, CITY, district_hashtag(report.area_name)]
    tags = ["#" + "".join(c for c in _plain(w).lower() if c.isalnum()) for w in words if w]
    return " ".join(dict.fromkeys(tags))


def caption_text(report: PublicReport) -> str:
    """T4, an Instagram caption: the address is text to type, not a link."""
    ask = wording.caption_ask(report.report_type, report.species, report.sex)
    return "\n".join(
        (
            _first_line(report),
            _details_line(report),
            ask
            + " "
            + _(
                "Type the address into your browser "
                "(on Instagram a link in a caption cannot be tapped):"
            ),
            codes.typed_address(report.public_id),
            _("Please share it in your story."),
            hashtags(report),
        )
    )


def email_subject(report: PublicReport) -> str:
    """T5: "Nestala mačka Mrkva, Trešnjevka (Zagreb)"."""
    return f"{_named(report)}, {area_in_brackets(report)}"


def _what(report: PublicReport, name_limit: int = TITLE_NAME_LIMIT) -> str:
    """ "nestala mačka Mrkva", for the middle of a sentence."""
    return _lower_first(_named(report, cut(report.name, name_limit)))


def preview_title(report: PublicReport) -> str:
    """The link preview's title, at most 60 characters; the name is cut at 30."""
    name = cut(report.name, TITLE_NAME_LIMIT)
    if report.ending == "home":
        title = wording.home_title(name, report.species, report.sex)
    elif report.ending == "died":
        title = wording.died_title(name, report.species, report.sex)
    elif report.ending == "closed":
        title = _("The report is closed: %(what)s") % {"what": _what(report)}
    elif report.ending == "expired":
        title = _("Expired report: %(what)s · %(area)s") % {
            "what": _what(report),
            "area": report.area_name or CITY,
        }
    else:
        title = f"{_named(report, name)} · {area(report)}"
    return cut(title, TITLE_LIMIT)


def _closed_description(report: PublicReport) -> str:
    return _("The report about %(what)s (%(area)s) is closed. Thanks to everyone who shared.") % {
        "what": wording.about(report.kind, report.species, report.sex),
        "area": area(report),
    }


def _died_description(report: PublicReport) -> str:
    return _("%(died)s (%(area)s). Thank you to everyone who shared and searched.") % {
        "died": report.died_title,
        "area": area(report),
    }


def _home_description(report: PublicReport) -> str:
    return _("%(home)s (%(area)s). Thanks to everyone who shared and searched!") % {
        "home": wording.home_title(report.name, report.species, report.sex),
        "area": area(report),
    }


def update_text(report: PublicReport, with_link: bool = True) -> str:
    """For the places the owner shared in: the report ended, stop sharing.
    "NOVOST: Mrkva je kod kuće! (nestala mačka, Trešnjevka, Zagreb) ..."."""
    if report.ending == "home":
        text = _(
            "UPDATE: %(home)s! (%(what)s, %(area)s) Thanks to everyone who shared "
            "and searched, there is no need to share it any more."
        ) % {
            "home": wording.home_title(report.name, report.species, report.sex),
            "what": _lower_first(report.headline),
            "area": area(report),
        }
    elif report.ending == "died":
        # Quiet: no capitals, no exclamation.
        text = _(
            "News: %(died)s (%(what)s, %(area)s). Thank you to everyone who shared "
            "and searched, there is no need to share it any more."
        ) % {
            "died": report.died_title,
            "what": _lower_first(report.headline),
            "area": area(report),
        }
    elif report.ending == "closed":
        text = _(
            "UPDATE: the report is closed (%(what)s, %(area)s). Thanks to everyone "
            "who shared, there is no need to share it any more."
        ) % {"what": _what(report), "area": area(report)}
    else:
        raise ValueError(f"Report {report.public_id} has not ended: {report.status}")
    return f"{text} {codes.short_url(report.public_id)}" if with_link else text


def update_context(report: PublicReport) -> dict:
    """Template context for reports/_share_update.html: the same ways to
    share as an active report, carrying T6 and the picture with its band."""
    text = update_text(report)
    short = codes.short_url(report.public_id)
    return {
        "update_text": text,
        "update_text_without_link": update_text(report, with_link=False),
        "update_short_url": short,
        "update_title": preview_title(report),
        "update_image_url": reverse("reports:share_image", args=[report.public_id]),
        "update_image_file_name": file_name(report),
        "whatsapp_url": "https://wa.me/?text=" + quote(text, safe=""),
        "viber_url": "viber://forward?text=" + quote(text, safe=""),
        "facebook_url": "https://www.facebook.com/sharer/sharer.php?u="
        + quote(absolute(report.url), safe=""),
    }


def preview_description(report: PublicReport) -> str:
    """The link preview's description, at most 110 characters."""
    if report.ending == "home":
        return cut(_home_description(report), DESCRIPTION_LIMIT)
    if report.ending == "died":
        return cut(_died_description(report), DESCRIPTION_LIMIT)
    if report.ending == "closed":
        return cut(_closed_description(report), DESCRIPTION_LIMIT)
    if report.ending == "expired":
        return _("The report expired on %(date)s and may be out of date.") % {
            "date": dates.full_date(report.expires_at)
        }
    ask = wording.short_ask(report.report_type, report.species, report.sex).rstrip(":") + "."
    colours = wording.looks("", report.colour_labels, report.species, report.sex)
    text = " ".join(part for part in (colours + "." if colours else "", _when(report), ask) if part)
    if len(text) > DESCRIPTION_LIMIT:
        text = f"{_when(report)} {ask}"
    return cut(text, DESCRIPTION_LIMIT)


def page_description(report: PublicReport) -> str:
    """The page's own description for search engines."""
    if report.ending:
        return preview_description(report)
    ask = wording.short_ask(report.report_type, report.species, report.sex).rstrip(":") + "."
    return cut(
        f"{_named(report)}, {area(report)}. {report.event_label} {_short_date(report)}. {ask}",
        PAGE_DESCRIPTION_LIMIT,
    )


def image_alt(report: PublicReport) -> str:
    what = _lower_first(_named(report))
    if report.cover:
        return _("Photo: %(what)s") % {"what": what}
    return _("Picture: %(what)s") % {"what": what}


def file_name(report: PublicReport, kind: str = share_card.POST) -> str:
    """A download name from public details: "nestala-macka-mrkva-tresnjevka.jpg"."""
    words = [report.headline, report.name, report.area_name]
    if kind != share_card.POST:
        words.append(share_card.FILE_SUFFIXES[kind])
    slug = slugify(_plain(" ".join(w for w in words if w)))[:FILE_NAME_LIMIT].rstrip("-")
    return f"{slug or report.public_id}.jpg"


def preview_image(report: PublicReport) -> str:
    """The preview image's full address with a cache version: apps that keep
    a picture by its address fetch it again after an edit or "home"."""
    version = share_card.etag(report, share_card.PREVIEW).strip('"')[:PREVIEW_VERSION_LENGTH]
    return absolute(reverse("reports:preview_image", args=[report.public_id])) + f"?v={version}"


def offered(page_set: dict, build_local: Callable[[], dict]) -> tuple[dict, dict | None]:
    """The sets of texts, links and pictures a share block offers, first and
    second (docs/DECISIONS.md, D6). The people who may see the animal read
    Croatian, so a Croatian page offers its own set alone, and an English page
    offers first the Croatian set, built by ``build_local`` under Croatian,
    then its own English one."""
    if get_language() == settings.LANGUAGE_CODE:
        return page_set, None
    with translation.override(settings.LANGUAGE_CODE):
        local = build_local()
    return local, page_set


def share_context(report: PublicReport) -> dict:
    """Template context for reports/_share.html and the report page's head."""
    short = codes.short_url(report.public_id)
    message = message_text(report)
    message_without_link = message_text(report, with_link=False)
    viber = viber_text(report)
    group = group_text(report)
    subject = email_subject(report)
    poster = poster_url(report.public_id, report.status, report.report_type, is_dead=report.is_dead)
    public_id = report.public_id
    return {
        "share_url": absolute(report.url),
        "short_url": short,
        "typed_address": codes.typed_address(public_id),
        "message_text": message,
        "message_text_without_link": message_without_link,
        "viber_text": viber,
        "group_text": group,
        "caption_text": caption_text(report),
        "whatsapp_url": "https://wa.me/?text=" + quote(message, safe=""),
        "viber_url": "viber://forward?text=" + quote(viber, safe=""),
        "facebook_url": "https://www.facebook.com/sharer/sharer.php?u="
        + quote(absolute(report.url), safe=""),
        "telegram_url": "https://t.me/share/url?url="
        + quote(short, safe="")
        + "&text="
        + quote(message_without_link, safe=""),
        "email_url": "mailto:?subject="
        + quote(subject, safe="")
        + "&body="
        + quote(group, safe=""),
        "image_url": reverse("reports:share_image", args=[public_id]),
        "story_url": reverse("reports:story_image", args=[public_id]),
        "image_page_url": reverse("reports:image_page", args=[public_id]),
        "story_page_url": reverse("reports:story_page", args=[public_id]),
        "image_file_name": file_name(report),
        "story_file_name": file_name(report, share_card.STORY),
        # Shown on screen for a neighbour's camera, sightings included. Our own
        # address drawn by segno: no user text reaches this markup. Drawn on
        # white at 8 px a module, about 260 px wide, so it needs no stylesheet.
        "qr_svg": mark_safe(  # noqa: S308
            codes.qr_code(public_id).svg_inline(
                border=codes.QR_QUIET_ZONE, scale=QR_SCREEN_SCALE, light="#fff"
            )
        ),
        # The block's first sentence: for an animal no longer alive, sharing
        # does not raise "the chances", it tells the owner sooner.
        "is_dead": report.is_dead,
        "can_poster": bool(poster),
        "poster_url": poster,
        "preview_title": preview_title(report),
        "preview_description": preview_description(report),
        "page_description": page_description(report),
        "preview_image": preview_image(report),
        "preview_image_width": share_card.SIZES[share_card.PREVIEW][0],
        "preview_image_height": share_card.SIZES[share_card.PREVIEW][1],
        "preview_image_alt": image_alt(report),
    }
