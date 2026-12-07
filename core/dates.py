"""Dates as people read them, in the page's language (docs/DECISIONS.md, "Dates").

Each format is a translated msgid, so a language picks its own: the msgid is
the English format ("4 Dec 2026"), the Croatian catalogue gives the
Croatian one ("4. 12. 2026."). Never a bare number order in English, where
"4. 12." could be read either way. Times are 24-hour in both languages.
A datetime is shown in the site's time zone (Europe/Zagreb).
"""

from datetime import date, datetime

from django.utils import dateformat, timezone
from django.utils.translation import pgettext

TIME_FORMAT = "H:i"
SECONDS_PER_MINUTE = 60
SECONDS_PER_HOUR = 60 * SECONDS_PER_MINUTE
SECONDS_PER_DAY = 24 * SECONDS_PER_HOUR


def _local(value: date | datetime) -> date | datetime:
    if isinstance(value, datetime) and timezone.is_aware(value):
        return timezone.localtime(value)
    return value


def day(value: date | datetime) -> str:
    """The day and month: "4 Dec", in Croatian "4. 12."."""
    return dateformat.format(_local(value), pgettext("date format: day and month", "j M"))


def full_date(value: date | datetime) -> str:
    """The whole date: "4 Dec 2026", in Croatian "4. 12. 2026."."""
    return dateformat.format(_local(value), pgettext("date format: whole date", "j M Y"))


def full_date_before_stop(value: date | datetime) -> str:
    """The whole date where a sentence's full stop follows it: "4 Dec 2026",
    in Croatian "4. 12. 2026" (the stop completes the date)."""
    return dateformat.format(
        _local(value), pgettext("date format: whole date before a full stop", "j M Y")
    )


def date_and_time(value: datetime) -> str:
    """The whole date and the time: "4 Dec 2026, 19:11", in Croatian "4. 12. 2026. 19:11"."""
    return dateformat.format(
        _local(value), pgettext("date format: whole date and time", "j M Y, H:i")
    )


def day_at_time(value: datetime) -> str:
    """The day and the time: "4 Dec at 19:11", in Croatian "4. 12. u 19:11"."""
    local = _local(value)
    at = pgettext("a date at a time", "at")
    return f"{day(local)} {at} {dateformat.format(local, TIME_FORMAT)}"


# Every format msgid, for the catalogue check (core/tests/test_catalogues.py).
FORMAT_MSGIDS = [
    ("date format: day and month", "j M"),
    ("date format: whole date", "j M Y"),
    ("date format: whole date before a full stop", "j M Y"),
    ("date format: whole date and time", "j M Y, H:i"),
]
