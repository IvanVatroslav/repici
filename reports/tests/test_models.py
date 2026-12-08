"""reports/models.py: a report's status as the clock sees it (no database involved)."""

from datetime import UTC, datetime, timedelta
from unittest import mock

from django.test import SimpleTestCase

from reports.models import Report, Status, hidden_since_ended

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
A_MONTH = timedelta(days=30)


class EffectiveStatusTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(mock.patch("reports.models.timezone.now", return_value=NOW))

    def test_an_active_report_past_its_date_counts_as_expired_at_once(self):
        """The hourly job has not run yet, but the report must already be off public pages."""
        report = Report(status=Status.ACTIVE, expires_at=NOW - timedelta(seconds=1))
        self.assertEqual(report.effective_status, Status.EXPIRED)
        self.assertTrue(report.is_expired)

    def test_the_expiry_moment_itself_is_expired(self):
        """ "Expires at noon" means noon is over the line, the same line the expiry job uses."""
        report = Report(status=Status.ACTIVE, expires_at=NOW)
        self.assertEqual(report.effective_status, Status.EXPIRED)

    def test_an_active_report_before_its_date_is_active(self):
        """One second early is still active."""
        report = Report(status=Status.ACTIVE, expires_at=NOW + timedelta(seconds=1))
        self.assertEqual(report.effective_status, Status.ACTIVE)
        self.assertFalse(report.is_expired)

    def test_a_resolved_or_hidden_report_keeps_its_status_after_the_date(self):
        """ "Home" must not turn into "expired", and a hidden report must stay hidden."""
        for status in (Status.RESOLVED, Status.HIDDEN, Status.REVIEW):
            with self.subTest(status=status):
                report = Report(status=status, expires_at=NOW - A_MONTH)
                self.assertEqual(report.effective_status, status)


class OutcomeTests(SimpleTestCase):
    def test_only_a_lost_report_can_end_home(self):
        """A found or spotted report printed "KOD KUĆE" would say the wrong animal is home."""
        from reports.services import outcomes_for

        self.assertEqual(outcomes_for("lost"), ("home", "died", "closed"))
        self.assertEqual(outcomes_for("found"), ("closed",))
        self.assertEqual(outcomes_for("spotted"), ("closed",))

    def test_an_owner_can_say_the_pet_was_found_no_longer_alive(self):
        """Without it an owner whose pet died could only close the report or call it home."""
        from reports.services import outcomes_for

        self.assertIn("died", outcomes_for("lost"))
        self.assertNotIn("died", outcomes_for("found"))


class PhotoRequiredTests(SimpleTestCase):
    def test_a_found_animal_no_longer_alive_needs_no_photo(self):
        """Nobody must be made to photograph a dead animal to post the report."""
        from reports.models import photo_required

        self.assertTrue(photo_required("found", False))
        self.assertFalse(photo_required("found", True))
        self.assertTrue(photo_required("lost", False))
        self.assertFalse(photo_required("spotted", False))


class HiddenSinceEndedTests(SimpleTestCase):
    def test_hidden_after_its_owner_ended_it_is_for_a_moderator_to_bring_back(self):
        """A report hidden after it ended must not go active again by its owner's button."""
        self.assertTrue(hidden_since_ended(NOW, NOW - timedelta(minutes=1)))
        self.assertTrue(hidden_since_ended(NOW, NOW))

    def test_hidden_while_nobody_had_ended_it_counts_too(self):
        """A moderator resolving a hidden report by hand leaves no ending of the owner's."""
        self.assertTrue(hidden_since_ended(NOW, None))

    def test_hidden_before_its_owner_ended_it_does_not_count(self):
        """A report a moderator put back, which its owner ended later, is the owner's again."""
        self.assertFalse(hidden_since_ended(NOW - timedelta(days=1), NOW))

    def test_never_hidden_never_counts(self):
        """Every honest owner's reactivation depends on this."""
        self.assertFalse(hidden_since_ended(None, NOW))
        self.assertFalse(hidden_since_ended(None, None))
