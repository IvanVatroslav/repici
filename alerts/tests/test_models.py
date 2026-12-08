"""alerts/models.py: which subscriptions a report concerns and how a radius is written."""

from django.test import SimpleTestCase

from alerts.models import SpeciesFilter, radius_label

SMALLEST_RADIUS_METRES = 250
JUST_UNDER_A_KILOMETRE_METRES = 999
ONE_KILOMETRE_METRES = 1000
FIVE_KILOMETRES_METRES = 5000
ONE_AND_A_HALF_KILOMETRES_METRES = 1500


class SpeciesFilterTests(SimpleTestCase):
    def test_a_cat_report_goes_to_cat_and_both_subscriptions(self):
        """Someone who asked for dogs only must not get an email about a cat."""
        self.assertEqual(SpeciesFilter.matching("cat"), ["cats", "both"])
        self.assertEqual(SpeciesFilter.matching("dog"), ["dogs", "both"])

    def test_other_animals_alert_nobody(self):
        """The sign-up offers cats and dogs only, so nobody agreed to hear about a parrot."""
        self.assertEqual(SpeciesFilter.matching("other"), [])


class RadiusLabelTests(SimpleTestCase):
    def test_below_a_kilometre_is_written_in_metres(self):
        """ "0,25 km" reads worse than "250 m" for a distance you walk."""
        self.assertEqual(radius_label(SMALLEST_RADIUS_METRES), "250 m")
        self.assertEqual(radius_label(JUST_UNDER_A_KILOMETRE_METRES), "999 m")

    def test_whole_kilometres_have_no_decimals(self):
        """ "1 km", not "1,0 km"."""
        self.assertEqual(radius_label(ONE_KILOMETRE_METRES), "1 km")
        self.assertEqual(radius_label(FIVE_KILOMETRES_METRES), "5 km")

    def test_part_kilometres_use_a_decimal_comma(self):
        """Croatian writes "1,5 km"; "1.5 km" reads as a typo or a thousands separator."""
        self.assertEqual(radius_label(ONE_AND_A_HALF_KILOMETRES_METRES), "1,5 km")
