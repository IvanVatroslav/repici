"""Whether a curated place is open at a given moment. Pure: values in, a value out.

The answer is only as good as the last confirmation of the hours (a phone
call to the place, or for a place not phoned the reading of its own
website), so it has three values, not two. UNKNOWN is the honest one when nobody entered hours,
or when the hours were checked too long ago to tell a worried person "open".

Rules:

* Everything is read on the clock in Zagreb, as on the sign on the door,
  also on the two days a year the clock changes.
* A row opens at ``opens`` (included) and closes at ``closes`` (excluded).
  ``closes`` earlier than ``opens`` means the row runs past midnight into
  the next day.
* A row belongs to the day it starts on. A Friday night row is still open
  on Saturday at 03:00, whatever Saturday's own rows say.
* On a Croatian public holiday the place's holiday rule replaces that day's
  rows: Sunday's rows, no rows at all, or the whole day.
* A place marked round the clock has the whole day, every day, except a
  holiday on which its rule says closed.

No opening-hours text is parsed anywhere: staff enter weekday, opens, closes.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import cache
from zoneinfo import ZoneInfo

import holidays

ZAGREB = ZoneInfo("Europe/Zagreb")
HOLIDAY_COUNTRY = "HR"

OPEN = "open"
CLOSED = "closed"
UNKNOWN = "unknown"

# Why the state is UNKNOWN, so a page can say what to do about it.
NO_HOURS = "no_hours"
STALE = "stale"

# What a place does on a public holiday (CuratedPlace.holiday_rule).
HOLIDAY_AS_SUNDAY = "sunday"
HOLIDAY_CLOSED = "closed"
HOLIDAY_OPEN = "open"

SUNDAY = 6
ONE_DAY = timedelta(days=1)
# How far ahead the closing time is looked for; past this the place counts
# as open without an end (round the clock).
LOOK_AHEAD_DAYS = 7


@dataclass(frozen=True)
class Hours:
    """One row of opening hours. ``weekday`` is 0 for Monday to 6 for Sunday."""

    weekday: int
    opens: time
    closes: time


@dataclass(frozen=True)
class PlaceHours:
    """What open_state needs to know about a place."""

    is_round_the_clock: bool
    holiday_rule: str
    # The day the hours were last confirmed: the phone check, or the day the
    # sources were read for a place nobody phoned.
    confirmed_on: date
    hours: tuple[Hours, ...] = ()


@dataclass(frozen=True)
class OpenState:
    state: str
    # When it closes, on the clock in Zagreb. Only when OPEN, and None then
    # if no closing time is in sight (round the clock).
    closes_at: datetime | None = None
    # NO_HOURS or STALE when the state is UNKNOWN, "" otherwise.
    reason: str = ""

    @property
    def is_open(self) -> bool:
        return self.state == OPEN


@cache
def _public_holidays(year: int) -> frozenset[date]:
    # Kept per year for the life of the process: the list of a year's
    # holidays does not change while the app runs.
    return frozenset(holidays.country_holidays(HOLIDAY_COUNTRY, years=year).keys())


def is_public_holiday(day: date) -> bool:
    return day in _public_holidays(day.year)


def _day_rows(place: PlaceHours, day: date) -> list[tuple[time, time]] | None:
    """The (opens, closes) rows that start on ``day``; None means the whole day."""
    weekday = day.weekday()
    if is_public_holiday(day):
        if place.holiday_rule == HOLIDAY_CLOSED:
            return []
        if place.holiday_rule == HOLIDAY_OPEN:
            return None
        weekday = SUNDAY
    if place.is_round_the_clock:
        return None
    return [(row.opens, row.closes) for row in place.hours if row.weekday == weekday]


def _spans(place: PlaceHours, day: date) -> list[tuple[datetime, datetime]]:
    """The spans that start on ``day``, as wall-clock moments (no time zone)."""
    midnight = datetime.combine(day, time.min)
    rows = _day_rows(place, day)
    if rows is None:
        return [(midnight, midnight + ONE_DAY)]
    spans = []
    for opens, closes in rows:
        start = datetime.combine(day, opens)
        end = datetime.combine(day, closes)
        # Closing at or before the opening time is on the next day.
        spans.append((start, end if end > start else end + ONE_DAY))
    return spans


def _span_end(place: PlaceHours, moment: datetime) -> datetime | None:
    """When the span that holds ``moment`` ends, or None if none holds it."""
    day = moment.date()
    for start, end in _spans(place, day - ONE_DAY) + _spans(place, day):
        if start <= moment < end:
            return end
    return None


def _closing_time(place: PlaceHours, moment: datetime) -> datetime | None:
    """When a place that is open at ``moment`` next closes, following spans
    that meet end to start (one day's 24:00 and the next day's 00:00)."""
    horizon = moment + timedelta(days=LOOK_AHEAD_DAYS)
    end = _span_end(place, moment)
    while end is not None and end <= horizon:
        following = _span_end(place, end)
        # "Not later" cannot happen with the spans above; it is checked so
        # that a mistake there could never keep a request in this loop.
        if following is None or following <= end:
            return end
        end = following
    return None


def _has_hours(place: PlaceHours) -> bool:
    return place.is_round_the_clock or bool(place.hours)


def open_state(place: PlaceHours, now: datetime, *, valid_days: int) -> OpenState:
    """Whether ``place`` is open at ``now`` (any time zone, but never without one).

    ``valid_days`` is how long a confirmation counts (PLACES_CHECK_VALID_DAYS),
    from ``place.confirmed_on``: older data never says OPEN or CLOSED.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("open_state needs a datetime with a time zone, got a naive one")
    # The wall clock in Zagreb, without the zone: rows are wall-clock times,
    # and comparing them this way stays right across a clock change.
    local = now.astimezone(ZAGREB).replace(tzinfo=None)
    if (local.date() - place.confirmed_on).days > valid_days:
        return OpenState(UNKNOWN, reason=STALE)
    if not _has_hours(place):
        return OpenState(UNKNOWN, reason=NO_HOURS)
    if _span_end(place, local) is None:
        return OpenState(CLOSED)
    closes = _closing_time(place, local)
    return OpenState(OPEN, closes_at=closes.replace(tzinfo=ZAGREB) if closes else None)
