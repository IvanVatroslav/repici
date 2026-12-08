"""alerts/nearby.py: who hears about a find nearby, and the daily cap."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from django.test import SimpleTestCase

from alerts.links import nearby_stop_token, nearby_stop_token_ok, unsubscribe_token
from alerts.nearby import (
    DAILY_WINDOW,
    FindFacts,
    LostFacts,
    capped_due,
    count_sent,
    should_hear,
)

LOSS = datetime(2026, 12, 1, 18, 0, tzinfo=UTC)
DAYS_BEFORE = 7
FIND = FindFacts(
    report_type="found",
    species="cat",
    status="active",
    event_at=LOSS + timedelta(days=1),
    poster="finder-hash",
)
LOST = LostFacts(
    species="cat",
    status="active",
    event_at=LOSS,
    owner="owner-hash",
    opted_in=True,
    confirmed=True,
)


class ShouldHearTests(SimpleTestCase):
    def test_a_found_cat_nearby_after_the_loss_is_told(self):
        """The whole point: an owner who asked hears about a find of the same species."""
        self.assertTrue(should_hear(FIND, LOST, DAYS_BEFORE))

    def test_a_sighting_is_told_too(self):
        """Spotted reports are often the first trace of a lost cat."""
        self.assertTrue(should_hear(replace(FIND, report_type="spotted"), LOST, DAYS_BEFORE))

    def test_another_lost_report_is_not_a_find(self):
        """Two lost reports nearby say nothing about either animal."""
        self.assertFalse(should_hear(replace(FIND, report_type="lost"), LOST, DAYS_BEFORE))

    def test_another_species_is_not_told(self):
        """A found dog is no news to the owner of a lost cat."""
        self.assertFalse(should_hear(replace(FIND, species="dog"), LOST, DAYS_BEFORE))

    def test_other_animals_hear_about_other_animals(self):
        """A lost rabbit's owner should hear about a found "other animal" nearby."""
        find, lost = replace(FIND, species="other"), replace(LOST, species="other")
        self.assertTrue(should_hear(find, lost, DAYS_BEFORE))

    def test_a_find_up_to_the_margin_before_the_loss_is_told(self):
        """Owners notice late; a find dated exactly the margin before the loss still counts."""
        find = replace(FIND, event_at=LOSS - timedelta(days=DAYS_BEFORE))
        self.assertTrue(should_hear(find, LOST, DAYS_BEFORE))

    def test_a_find_from_before_the_margin_is_not_told(self):
        """An animal found long before the loss cannot be the lost one."""
        find = replace(FIND, event_at=LOSS - timedelta(days=DAYS_BEFORE, seconds=1))
        self.assertFalse(should_hear(find, LOST, DAYS_BEFORE))

    def test_without_the_tick_nothing_is_told(self):
        """The emails are opt-in only."""
        self.assertFalse(should_hear(FIND, replace(LOST, opted_in=False), DAYS_BEFORE))

    def test_an_unconfirmed_owner_is_not_told(self):
        """Mail goes only to an address whose owner opened the private link."""
        self.assertFalse(should_hear(FIND, replace(LOST, confirmed=False), DAYS_BEFORE))

    def test_a_lost_report_no_longer_active_is_not_told(self):
        """Resolved, expired, hidden and checked reports stop the emails by themselves."""
        for status in ("resolved", "expired", "hidden", "review"):
            with self.subTest(status=status):
                self.assertFalse(should_hear(FIND, replace(LOST, status=status), DAYS_BEFORE))

    def test_a_find_no_longer_active_is_not_told(self):
        """A find hidden by moderators must not be emailed."""
        self.assertFalse(should_hear(replace(FIND, status="hidden"), LOST, DAYS_BEFORE))

    def test_the_owners_own_find_is_not_told(self):
        """Nobody is emailed about a report they posted themselves."""
        find = replace(FIND, poster="owner-hash")
        self.assertFalse(should_hear(find, LOST, DAYS_BEFORE))

    def test_a_find_without_a_contact_is_told(self):
        """A missing contact record is not the owner's address."""
        self.assertTrue(should_hear(replace(FIND, poster=None), LOST, DAYS_BEFORE))


NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
DAILY_LIMIT = 3
WINDOW_OPENED_AGO = timedelta(hours=3)
WINDOW_ENDED_AGO = timedelta(hours=30)


class CappedDueTests(SimpleTestCase):
    def test_below_the_limit_the_email_goes_when_due(self):
        """The cap must not delay the first few emails of a day."""
        self.assertEqual(
            capped_due(NOW, NOW - WINDOW_OPENED_AGO, DAILY_LIMIT - 1, DAILY_LIMIT), NOW
        )

    def test_without_a_window_the_email_goes_when_due(self):
        """The very first email opens the window; nothing to wait for."""
        self.assertEqual(capped_due(NOW, None, 0, DAILY_LIMIT), NOW)

    def test_at_the_limit_the_email_waits_for_the_window_to_end(self):
        """A spammer posting fake finds gets the owner no more than the cap per day."""
        started = NOW - WINDOW_OPENED_AGO
        self.assertEqual(capped_due(NOW, started, DAILY_LIMIT, DAILY_LIMIT), started + DAILY_WINDOW)

    def test_a_later_due_time_is_kept(self):
        """The cap only ever delays."""
        started = NOW - WINDOW_ENDED_AGO
        self.assertEqual(capped_due(NOW, started, DAILY_LIMIT, DAILY_LIMIT), NOW)


class CountSentTests(SimpleTestCase):
    def _subscription(self, started, sent):
        return SimpleNamespace(
            window_started_at=started, sent_in_window=sent, last_notified_at=None
        )

    def test_an_email_inside_the_window_counts_on(self):
        """Without counting, the daily cap would never apply."""
        sent_before = 1
        subscription = self._subscription(NOW - timedelta(hours=1), sent_before)
        count_sent(subscription, NOW)
        self.assertEqual(subscription.sent_in_window, sent_before + 1)
        self.assertEqual(subscription.window_started_at, NOW - timedelta(hours=1))

    def test_an_email_after_the_window_opens_a_new_one(self):
        """Without a fresh window the cap would block the emails for good."""
        subscription = self._subscription(NOW - DAILY_WINDOW, DAILY_LIMIT)
        count_sent(subscription, NOW)
        self.assertEqual((subscription.window_started_at, subscription.sent_in_window), (NOW, 1))


class NearbyStopTokenTests(SimpleTestCase):
    def test_the_token_stops_its_own_emails(self):
        """One link in the email must be enough to stop them."""
        self.assertTrue(nearby_stop_token_ok(nearby_stop_token("sub111"), "sub111"))

    def test_the_token_cannot_stop_another_owners_emails(self):
        """Ids appear in addresses; one owner must not stop another's emails."""
        self.assertFalse(nearby_stop_token_ok(nearby_stop_token("sub111"), "sub222"))

    def test_an_alert_stop_token_is_refused(self):
        """The salt keeps a radius alert's stop link from stopping these emails."""
        self.assertFalse(nearby_stop_token_ok(unsubscribe_token("sub111"), "sub111"))
