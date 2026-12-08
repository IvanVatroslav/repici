"""places/opening.py: whether a place is open at a given moment."""

from datetime import UTC, date, datetime, time, timedelta

from django.test import SimpleTestCase

from places.opening import (
    CLOSED,
    HOLIDAY_AS_SUNDAY,
    HOLIDAY_CLOSED,
    HOLIDAY_OPEN,
    NO_HOURS,
    OPEN,
    STALE,
    UNKNOWN,
    ZAGREB,
    Hours,
    PlaceHours,
    is_public_holiday,
    open_state,
)

DAYS_IN_A_WEEK = 7
MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY = range(DAYS_IN_A_WEEK)
VALID_DAYS = 60
WEDNESDAY_2_DEC = date(2026, 12, 2)
THURSDAY_3_DEC = date(2026, 12, 3)
FRIDAY_4_DEC = date(2026, 12, 4)
SATURDAY_5_DEC = date(2026, 12, 5)
SUNDAY_6_DEC = date(2026, 12, 6)
CHRISTMAS_EVE = date(2026, 12, 24)
CHRISTMAS = date(2026, 12, 25)  # a Friday
TUESDAY_A_WEEK_BEFORE_EASTER = date(2027, 3, 23)
SPRING_CLOCK_CHANGE = date(2027, 3, 28)
EASTER_MONDAY = date(2027, 3, 29)
TUESDAY_AFTER_EASTER = date(2027, 3, 30)
FAR_FUTURE = date(2030, 1, 1)
# Moments on the server's UTC clock around the clock changes and midnight.
SPRING_STILL_WINTER_TIME = datetime(2027, 3, 28, 0, 30, tzinfo=UTC)
SPRING_ALREADY_SUMMER_TIME = datetime(2027, 3, 28, 1, 15, tzinfo=UTC)
SPRING_AFTER_CLOSING = datetime(2027, 3, 28, 1, 45, tzinfo=UTC)
AUTUMN_BEFORE_OPENING = datetime(2026, 10, 25, 6, 30, tzinfo=UTC)
AUTUMN_AT_OPENING = datetime(2026, 10, 25, 7, 0, tzinfo=UTC)
AUTUMN_DAY_BEFORE = datetime(2026, 10, 24, 6, 30, tzinfo=UTC)
WEDNESDAY_LATE_UTC = datetime(2026, 12, 2, 23, 30, tzinfo=UTC)
WEDNESDAY_MORNING_WITHOUT_ZONE = datetime(2026, 12, 2, 10, 0)


def zagreb(day: date, clock: str) -> datetime:
    return datetime.combine(day, time.fromisoformat(clock), tzinfo=ZAGREB)


def row(weekday: int, opens: str, closes: str) -> Hours:
    return Hours(weekday, time.fromisoformat(opens), time.fromisoformat(closes))


def place(*rows: Hours, round_the_clock=False, holiday_rule=HOLIDAY_AS_SUNDAY, checked=None):
    return PlaceHours(
        is_round_the_clock=round_the_clock,
        holiday_rule=holiday_rule,
        # Checked far in the future by default, so only the tests about old
        # data depend on the date of the check.
        confirmed_on=checked or FAR_FUTURE,
        hours=tuple(rows),
    )


def state_at(a_place: PlaceHours, now: datetime):
    return open_state(a_place, now, valid_days=VALID_DAYS)


class WeekdayTests(SimpleTestCase):
    def test_open_inside_the_row_with_the_time_it_closes(self):
        """The page says "open until 16:00", so both the state and the time must be right."""
        vet = place(row(WEDNESDAY, "08:00", "16:00"))
        state = state_at(vet, zagreb(WEDNESDAY_2_DEC, "10:00"))
        self.assertEqual(state.state, OPEN)
        self.assertEqual(state.closes_at, zagreb(WEDNESDAY_2_DEC, "16:00"))

    def test_closed_after_the_row_and_on_a_day_without_a_row(self):
        """Hours on Wednesday say nothing about Wednesday evening or Thursday."""
        vet = place(row(WEDNESDAY, "08:00", "16:00"))
        self.assertEqual(state_at(vet, zagreb(WEDNESDAY_2_DEC, "17:00")).state, CLOSED)
        self.assertEqual(state_at(vet, zagreb(THURSDAY_3_DEC, "10:00")).state, CLOSED)

    def test_the_opening_minute_is_open_and_the_closing_minute_is_closed(self):
        """Arriving at 16:00 sharp finds a locked door; arriving at 08:00 sharp does not."""
        vet = place(row(WEDNESDAY, "08:00", "16:00"))
        self.assertEqual(state_at(vet, zagreb(WEDNESDAY_2_DEC, "08:00")).state, OPEN)
        self.assertEqual(state_at(vet, zagreb(WEDNESDAY_2_DEC, "07:59")).state, CLOSED)
        self.assertEqual(state_at(vet, zagreb(WEDNESDAY_2_DEC, "16:00")).state, CLOSED)
        self.assertEqual(state_at(vet, zagreb(WEDNESDAY_2_DEC, "15:59")).state, OPEN)


class PastMidnightTests(SimpleTestCase):
    def test_a_friday_night_row_is_open_on_saturday_at_three(self):
        """A night duty from Friday 20:00 to 08:00 is exactly when emergencies happen."""
        vet = place(row(FRIDAY, "20:00", "08:00"))
        state = state_at(vet, zagreb(SATURDAY_5_DEC, "03:00"))
        self.assertEqual(state.state, OPEN)
        self.assertEqual(state.closes_at, zagreb(SATURDAY_5_DEC, "08:00"))

    def test_a_night_row_does_not_reach_back_into_its_own_morning(self):
        """Friday 20:00 to 08:00 starts on Friday evening; Friday at 03:00 is not part of it."""
        vet = place(row(FRIDAY, "20:00", "08:00"))
        self.assertEqual(state_at(vet, zagreb(FRIDAY_4_DEC, "03:00")).state, CLOSED)
        self.assertEqual(state_at(vet, zagreb(SATURDAY_5_DEC, "08:00")).state, CLOSED)

    def test_a_night_row_beside_the_next_days_own_row(self):
        """Saturday has its own hours too; the gap between the two rows is closed."""
        vet = place(row(FRIDAY, "20:00", "02:00"), row(SATURDAY, "09:00", "13:00"))
        late = state_at(vet, zagreb(SATURDAY_5_DEC, "01:00"))
        self.assertEqual(late.state, OPEN)
        self.assertEqual(late.closes_at, zagreb(SATURDAY_5_DEC, "02:00"))
        self.assertEqual(state_at(vet, zagreb(SATURDAY_5_DEC, "02:00")).state, CLOSED)
        self.assertEqual(state_at(vet, zagreb(SATURDAY_5_DEC, "05:00")).state, CLOSED)
        morning = state_at(vet, zagreb(SATURDAY_5_DEC, "10:00"))
        self.assertEqual(morning.state, OPEN)
        self.assertEqual(morning.closes_at, zagreb(SATURDAY_5_DEC, "13:00"))

    def test_rows_that_meet_at_midnight_close_when_the_last_one_ends(self):
        """ "Open until 00:00" would send someone away from a door that stays open till 06:00."""
        vet = place(row(FRIDAY, "18:00", "00:00"), row(SATURDAY, "00:00", "06:00"))
        state = state_at(vet, zagreb(FRIDAY_4_DEC, "23:00"))
        self.assertEqual(state.closes_at, zagreb(SATURDAY_5_DEC, "06:00"))


class RoundTheClockTests(SimpleTestCase):
    def test_a_round_the_clock_place_is_open_with_no_closing_time(self):
        """A 0-24 clinic needs no rows, and "until ..." would be wrong for it."""
        clinic = place(round_the_clock=True)
        for clock in ("00:00", "03:30", "12:00", "23:59"):
            with self.subTest(clock=clock):
                state = state_at(clinic, zagreb(SUNDAY_6_DEC, clock))
                self.assertEqual(state.state, OPEN)
                self.assertIsNone(state.closes_at)

    def test_a_round_the_clock_place_closed_on_holidays_closes_at_midnight(self):
        """Staff said "0-24, but closed on holidays": Christmas Eve ends at midnight."""
        clinic = place(round_the_clock=True, holiday_rule=HOLIDAY_CLOSED)
        eve = state_at(clinic, zagreb(CHRISTMAS_EVE, "22:00"))
        self.assertEqual(eve.state, OPEN)
        self.assertEqual(eve.closes_at, zagreb(CHRISTMAS, "00:00"))
        self.assertEqual(state_at(clinic, zagreb(CHRISTMAS, "10:00")).state, CLOSED)


class HolidayTests(SimpleTestCase):
    def week(self, holiday_rule: str) -> PlaceHours:
        """Weekdays 08:00 to 16:00, Sunday 10:00 to 12:00."""
        weekdays = [row(day, "08:00", "16:00") for day in range(MONDAY, SATURDAY)]
        return place(*weekdays, row(SUNDAY, "10:00", "12:00"), holiday_rule=holiday_rule)

    def test_the_library_knows_croatian_holidays(self):
        """Every holiday rule rests on this list; an empty one would silently mean "no holidays"."""
        self.assertTrue(is_public_holiday(CHRISTMAS))
        self.assertTrue(is_public_holiday(EASTER_MONDAY))
        self.assertFalse(is_public_holiday(WEDNESDAY_2_DEC))

    def test_same_as_sunday_uses_sundays_rows(self):
        """Christmas on a Friday and Easter Monday keep Sunday hours, not weekday hours."""
        vet = self.week(HOLIDAY_AS_SUNDAY)
        for holiday in (CHRISTMAS, EASTER_MONDAY):
            with self.subTest(holiday=holiday):
                state = state_at(vet, zagreb(holiday, "11:00"))
                self.assertEqual(state.state, OPEN)
                self.assertEqual(state.closes_at, zagreb(holiday, "12:00"))
                self.assertEqual(state_at(vet, zagreb(holiday, "14:00")).state, CLOSED)

    def test_closed_on_holidays_ignores_the_weekdays_rows(self):
        """A Friday row must not open the door on Christmas Day."""
        vet = self.week(HOLIDAY_CLOSED)
        for holiday in (CHRISTMAS, EASTER_MONDAY):
            with self.subTest(holiday=holiday):
                self.assertEqual(state_at(vet, zagreb(holiday, "11:00")).state, CLOSED)

    def test_open_on_holidays_is_open_the_whole_day(self):
        """Some clinics run a duty on holidays even though they close at 16:00 otherwise."""
        vet = self.week(HOLIDAY_OPEN)
        for holiday in (CHRISTMAS, EASTER_MONDAY):
            for clock in ("03:00", "11:00", "23:00"):
                with self.subTest(holiday=holiday, clock=clock):
                    self.assertEqual(state_at(vet, zagreb(holiday, clock)).state, OPEN)

    def test_a_whole_day_holiday_ends_at_midnight(self):
        """The day after Easter Monday is an ordinary Tuesday that opens at 08:00."""
        vet = self.week(HOLIDAY_OPEN)
        state = state_at(vet, zagreb(EASTER_MONDAY, "23:00"))
        self.assertEqual(state.closes_at, zagreb(TUESDAY_AFTER_EASTER, "00:00"))
        self.assertEqual(state_at(vet, zagreb(TUESDAY_AFTER_EASTER, "03:00")).state, CLOSED)

    def test_a_holiday_night_row_runs_into_the_next_morning(self):
        """Easter Monday keeps Sunday's night duty, which ends on Tuesday at 06:00."""
        vet = place(row(SUNDAY, "20:00", "06:00"), row(MONDAY, "08:00", "16:00"))
        state = state_at(vet, zagreb(TUESDAY_AFTER_EASTER, "03:00"))
        self.assertEqual(state.state, OPEN)
        self.assertEqual(state.closes_at, zagreb(TUESDAY_AFTER_EASTER, "06:00"))

    def test_a_night_row_that_never_started_on_a_closed_holiday_does_not_spill_over(self):
        """Closed on Easter Monday means Monday's night duty did not begin, so Tuesday 03:00
        is closed."""
        vet = place(row(MONDAY, "20:00", "06:00"), holiday_rule=HOLIDAY_CLOSED)
        self.assertEqual(state_at(vet, zagreb(TUESDAY_AFTER_EASTER, "03:00")).state, CLOSED)
        # An ordinary Monday night does run into Tuesday.
        self.assertEqual(state_at(vet, zagreb(TUESDAY_A_WEEK_BEFORE_EASTER, "03:00")).state, OPEN)


class ClockTests(SimpleTestCase):
    def test_the_spring_clock_change(self):
        """On 28 March 2027 the clock jumps from 02:00 to 03:00; hours follow the new clock."""
        vet = place(row(SUNDAY, "01:00", "03:30"))
        # 00:30 UTC is 01:30 in Zagreb (still winter time): open.
        self.assertEqual(state_at(vet, SPRING_STILL_WINTER_TIME).state, OPEN)
        # 01:15 UTC is already 03:15 summer time: open, and it closes at 03:30.
        after = state_at(vet, SPRING_ALREADY_SUMMER_TIME)
        self.assertEqual(after.state, OPEN)
        self.assertEqual(after.closes_at, zagreb(SPRING_CLOCK_CHANGE, "03:30"))
        # 01:45 UTC is 03:45 summer time (02:45 on the old clock): closed.
        self.assertEqual(state_at(vet, SPRING_AFTER_CLOSING).state, CLOSED)

    def test_the_autumn_clock_change(self):
        """On 25 October 2026 the clock goes back an hour; 06:30 UTC is 07:30, before opening."""
        vet = place(row(SUNDAY, "08:00", "16:00"))
        self.assertEqual(state_at(vet, AUTUMN_BEFORE_OPENING).state, CLOSED)
        self.assertEqual(state_at(vet, AUTUMN_AT_OPENING).state, OPEN)
        # The day before, on summer time, 06:30 UTC was 08:30: open.
        saturday = place(row(SATURDAY, "08:00", "16:00"))
        self.assertEqual(state_at(saturday, AUTUMN_DAY_BEFORE).state, OPEN)

    def test_a_utc_moment_is_read_on_the_zagreb_clock(self):
        """The server's clock is UTC: 23:30 on Wednesday in December is Thursday 00:30 here."""
        now = WEDNESDAY_LATE_UTC
        thursday = place(row(THURSDAY, "00:00", "01:00"))
        self.assertEqual(state_at(thursday, now).state, OPEN)
        wednesday = place(row(WEDNESDAY, "23:00", "23:45"))
        self.assertEqual(state_at(wednesday, now).state, CLOSED)

    def test_a_moment_without_a_time_zone_is_refused(self):
        """A naive time could be UTC or local; guessing would be an hour or two wrong."""
        vet = place(row(WEDNESDAY, "08:00", "16:00"))
        with self.assertRaises(ValueError):
            state_at(vet, WEDNESDAY_MORNING_WITHOUT_ZONE)


class UnknownTests(SimpleTestCase):
    NOW = zagreb(WEDNESDAY_2_DEC, "10:00")

    def test_a_check_older_than_the_limit_never_says_open(self):
        """Hours phoned in 61 days ago may have changed: not even a 0-24 clinic counts as open."""
        checked = self.NOW.date() - timedelta(days=VALID_DAYS + 1)
        for stale in (
            place(round_the_clock=True, checked=checked),
            place(row(WEDNESDAY, "08:00", "16:00"), checked=checked),
            place(row(THURSDAY, "08:00", "16:00"), checked=checked),
        ):
            with self.subTest(place=stale):
                state = state_at(stale, self.NOW)
                self.assertEqual(state.state, UNKNOWN)
                self.assertEqual(state.reason, STALE)
                self.assertIsNone(state.closes_at)

    def test_a_check_exactly_as_old_as_the_limit_still_counts(self):
        """The limit is "older than 60 days", so day 60 itself is still good."""
        checked = self.NOW.date() - timedelta(days=VALID_DAYS)
        vet = place(row(WEDNESDAY, "08:00", "16:00"), checked=checked)
        self.assertEqual(state_at(vet, self.NOW).state, OPEN)

    def test_the_age_of_a_check_is_counted_on_the_zagreb_calendar(self):
        """At 23:30 UTC it is already tomorrow in Zagreb, so the check is a day older."""
        late = WEDNESDAY_LATE_UTC
        checked = THURSDAY_3_DEC - timedelta(days=VALID_DAYS + 1)
        clinic = place(round_the_clock=True, checked=checked)
        self.assertEqual(state_at(clinic, late).reason, STALE)

    def test_no_hours_is_unknown_not_closed(self):
        """Nobody entered hours: "closed" would be a guess that keeps people from calling."""
        state = state_at(place(), self.NOW)
        self.assertEqual(state.state, UNKNOWN)
        self.assertEqual(state.reason, NO_HOURS)
