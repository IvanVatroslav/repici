"""What the sharing buttons share: built from a PublicReport only.

One short text serves the link preview, WhatsApp and the "copy the text for
Facebook groups" button, so every place says the same thing in the same
words, for example: "NESTALA MAČKA, Trešnjevka. Mrvica, siva. Zadnji put
viđena 4. 12. oko 9:30. Ako je vidite, javite se ovdje: <link>". Nothing
private can reach it: a PublicReport has no email, no exact place, and its
phone (when shown at all) is deliberately not used here.
"""

from urllib.parse import quote

from django.utils import dateformat, timezone
from django.utils.translation import gettext as _

from core.links import absolute

from . import wording
from .public import PublicReport, poster_url


def share_text(report: PublicReport) -> str:
    """What and where, the animal and when: the link preview's description."""
    first = report.headline.upper()
    if report.area_name:
        first += f", {report.area_name}"
    parts = [first + "."]
    looks = wording.looks(report.name, report.colour_labels, report.species, report.sex)
    if looks:
        parts.append(looks + ".")
    moment = timezone.localtime(report.event_at)
    parts.append(
        _("%(event)s %(date)s around %(time)s.")
        % {
            "event": report.event_label,
            "date": dateformat.format(moment, "j. n."),
            "time": dateformat.format(moment, "G:i"),
        }
    )
    return " ".join(parts)


def share_context(report: PublicReport) -> dict:
    """Template context for reports/_share.html."""
    url = absolute(report.url)
    text = share_text(report)
    message = f"{text} {wording.group_ask(report.report_type, report.species, report.sex)} {url}"
    poster = poster_url(report.public_id, report.status, report.report_type)
    return {
        "share_url": url,
        "share_text": text,
        "group_text": message,
        "whatsapp_url": "https://wa.me/?text=" + quote(message, safe=""),
        "facebook_url": "https://www.facebook.com/sharer/sharer.php?u=" + quote(url, safe=""),
        "can_poster": bool(poster),
        "poster_url": poster,
    }
