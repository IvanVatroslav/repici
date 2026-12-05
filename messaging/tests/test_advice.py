"""messaging/advice.py: which safety advice each side of a report reads."""

from django.test import SimpleTestCase

from messaging import advice


class SafetyLinesTests(SimpleTestCase):
    def test_only_owners_are_told_never_to_pay(self):
        """A finder told "never pay" reads that we suspect them, and learns nothing useful."""
        owners = [("poster", "lost"), ("sender", "found"), ("sender", "spotted")]
        others = [("poster", "found"), ("poster", "spotted"), ("sender", "lost"), ("sender", None)]
        for role, report_type in owners:
            with self.subTest(role=role, report_type=report_type):
                self.assertIn(advice.NEVER_PAY, advice.safety_lines(role, report_type))
        for role, report_type in others:
            with self.subTest(role=role, report_type=report_type):
                self.assertNotIn(advice.NEVER_PAY, advice.safety_lines(role, report_type))

    def test_the_finder_with_the_animal_is_told_to_check_a_claimant(self):
        """The person holding a found animal is the one who can hand it to a fake owner."""
        self.assertEqual(
            advice.safety_lines("poster", "found"),
            (advice.CHECK_CLAIMANT, advice.NO_MONEY, advice.NO_SMS_CODES),
        )

    def test_everybody_is_warned_about_sms_codes(self):
        """Account takeover by an SMS code works on anybody, whichever side they are on."""
        for lines in advice.LINES.values():
            with self.subTest(lines=lines):
                self.assertIn(advice.NO_SMS_CODES, lines)

    def test_nobody_is_told_to_photograph_or_hand_over_an_animal_no_longer_alive(self):
        """A fresh photo or a handover of a dead animal is impossible and cruel to read."""
        living = {advice.FRESH_PHOTO, advice.CHECK_CLAIMANT, advice.NEVER_PAY, advice.NO_MONEY}
        for role in ("poster", "sender"):
            for report_kind in ("found_dead", "spotted_dead"):
                with self.subTest(role=role, report_kind=report_kind):
                    lines = advice.safety_lines(role, report_kind)
                    self.assertFalse(living & set(lines))
                    self.assertIn(advice.NO_SMS_CODES, lines)
        self.assertIn(advice.NEVER_PAY_FOR_NEWS, advice.safety_lines("sender", "found_dead"))

    def test_an_unknown_role_or_type_fails_loudly(self):
        """A silent default would show somebody the wrong side's advice."""
        with self.assertRaises(ValueError):
            advice.safety_lines("moderator", "lost")
        with self.assertRaises(KeyError):
            advice.safety_lines("poster", "stolen")
