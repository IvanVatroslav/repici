"""reports/matching.py: the arithmetic that orders look-alike candidates."""

from datetime import UTC, datetime, timedelta

from django.test import SimpleTestCase

from reports import matching
from reports.models import Photo, Report

NOON = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
SHA256_HEX_LENGTH = 64
HALF = 0.5
QUARTER = 0.25
# colours 0.5, sex 1.0, size 0.5, collar 0.5
AVERAGE_OF_THE_PARTS = 0.625
TWO_KILOMETRES = 2.0
FOUR_KILOMETRES = 4.0
TWO_WEEKS = timedelta(days=14)
SEVEN_TENTHS = 0.7
ONE_TENTH = 0.1
SIMILARITY_ABOVE_ONE = 1.4
SIMILARITY_BELOW_ZERO = -0.2


def report(**known) -> Report:
    """An unsaved report: everything the poster did not say stays "unknown"."""
    return Report(event_at=NOON, **known)


class CounterpartTests(SimpleTestCase):
    def test_a_lost_report_is_compared_with_found_and_spotted_ones(self):
        """The owner of a lost animal wants to know who found or saw one like it."""
        self.assertEqual(matching.counterpart_types("lost"), ["found", "spotted"])

    def test_found_and_spotted_reports_are_compared_with_lost_ones_only(self):
        """Two sightings of look-alike cats are not a match for anybody."""
        self.assertEqual(matching.counterpart_types("found"), ["lost"])
        self.assertEqual(matching.counterpart_types("spotted"), ["lost"])


class SamePictureTests(SimpleTestCase):
    def test_the_same_upload_is_the_same_picture(self):
        """One photo posted on two reports says nothing about whether two animals look alike."""
        first = Photo(sha256="a" * SHA256_HEX_LENGTH, phash="0000000000000000")
        second = Photo(sha256="a" * SHA256_HEX_LENGTH, phash="ffffffffffffffff")
        self.assertTrue(matching._is_same_picture(first, second))

    def test_a_re_encoded_copy_is_the_same_picture_up_to_four_bits(self):
        """A repost saved again as JPEG changes the bytes but only a few bits of the dHash."""
        original = Photo(sha256="a" * SHA256_HEX_LENGTH, phash="0000000000000000")
        four_bits_off = Photo(sha256="b" * SHA256_HEX_LENGTH, phash="000000000000000f")
        five_bits_off = Photo(sha256="c" * SHA256_HEX_LENGTH, phash="000000000000001f")
        self.assertTrue(matching._is_same_picture(original, four_bits_off))
        self.assertFalse(matching._is_same_picture(original, five_bits_off))


class AttributeScoreTests(SimpleTestCase):
    def test_nothing_to_compare_is_neutral(self):
        """A poster who said nothing must not rank below one who said something different."""
        self.assertEqual(matching.attribute_score(report(), report()), matching.NEUTRAL_SCORE)

    def test_what_only_one_poster_said_is_left_out(self):
        """A finder often cannot tell the sex: "unknown" is not a disagreement."""
        owner = report(sex="female", size="small", coat_pattern="tabby", has_collar=True)
        finder = report(colours=["grey"])
        self.assertEqual(matching.attribute_score(owner, finder), matching.NEUTRAL_SCORE)

    def test_colours_score_by_how_many_are_shared(self):
        """One person says "grey and white", another "grey": half right, not wrong."""
        self.assertEqual(
            matching.attribute_score(report(colours=["grey", "white"]), report(colours=["grey"])),
            HALF,
        )
        self.assertEqual(
            matching.attribute_score(report(colours=["grey"]), report(colours=["black"])), 0.0
        )

    def test_sex_agrees_or_not(self):
        """A male and a female are different animals, when both posters were sure."""
        self.assertEqual(matching.attribute_score(report(sex="male"), report(sex="male")), 1.0)
        self.assertEqual(matching.attribute_score(report(sex="male"), report(sex="female")), 0.0)

    def test_sizes_one_step_apart_half_agree(self):
        """ "Small" and "medium" are two people's guesses at one animal; small and large are not."""
        small, medium, large = report(size="small"), report(size="medium"), report(size="large")
        self.assertEqual(matching.attribute_score(small, small), 1.0)
        self.assertEqual(matching.attribute_score(small, medium), HALF)
        self.assertEqual(matching.attribute_score(large, small), 0.0)

    def test_a_missing_collar_only_halves_the_part(self):
        """A collar can come off, so "had one" against "has none" is not a contradiction."""
        self.assertEqual(
            matching.attribute_score(report(has_collar=True), report(has_collar=False)), HALF
        )
        self.assertEqual(
            matching.attribute_score(report(has_collar=False), report(has_collar=False)), 1.0
        )

    def test_coat_pattern_agrees_or_not(self):
        """A tabby is not a solid-coloured cat."""
        tabby = report(coat_pattern="tabby")
        self.assertEqual(matching.attribute_score(tabby, report(coat_pattern="tabby")), 1.0)
        self.assertEqual(matching.attribute_score(tabby, report(coat_pattern="solid")), 0.0)

    def test_the_score_is_the_average_of_the_parts_both_gave(self):
        """Each attribute counts the same; one mismatch among four does not sink a pair."""
        owner = report(colours=["grey", "white"], sex="female", size="small", has_collar=True)
        finder = report(colours=["grey"], sex="female", size="medium", has_collar=False)
        self.assertEqual(matching.attribute_score(owner, finder), AVERAGE_OF_THE_PARTS)


class DistanceAndTimeTests(SimpleTestCase):
    def test_place_score_halves_every_two_kilometres(self):
        """Most lost cats are found within a few hundred metres, so nearness counts fast."""
        self.assertEqual(matching.geo_score(0.0), 1.0)
        self.assertEqual(matching.geo_score(TWO_KILOMETRES), HALF)
        self.assertEqual(matching.geo_score(FOUR_KILOMETRES), QUARTER)

    def test_time_score_halves_every_two_weeks_in_either_order(self):
        """A sighting may come before the owner posts or weeks after; only the gap counts."""
        lost = report()
        seen_later = Report(event_at=NOON + TWO_WEEKS)
        seen_same_hour = Report(event_at=NOON)
        self.assertEqual(matching.time_score(lost, seen_same_hour), 1.0)
        self.assertEqual(matching.time_score(lost, seen_later), HALF)
        self.assertEqual(matching.time_score(seen_later, lost), HALF)


class FuseTests(SimpleTestCase):
    def test_a_perfect_pair_scores_one(self):
        """The weights add up to one, so scores stay comparable with the 0..1 threshold."""
        self.assertAlmostEqual(matching.fuse(1.0, 1.0, 1.0, 1.0), 1.0)
        self.assertEqual(matching.fuse(0.0, 0.0, 0.0, 0.0), 0.0)

    def test_looks_weigh_seven_tenths(self):
        """The photo is the evidence; attributes, place and time only order look-alikes."""
        self.assertAlmostEqual(matching.fuse(1.0, 0.0, 0.0, 0.0), SEVEN_TENTHS)
        self.assertAlmostEqual(matching.fuse(0.0, 1.0, 0.0, 0.0), ONE_TENTH)
        self.assertAlmostEqual(matching.fuse(0.0, 0.0, 1.0, 0.0), ONE_TENTH)
        self.assertAlmostEqual(matching.fuse(0.0, 0.0, 0.0, 1.0), ONE_TENTH)

    def test_similarity_outside_zero_to_one_is_clipped(self):
        """Cosine similarity can be negative or, by rounding, just above one."""
        self.assertAlmostEqual(matching.fuse(SIMILARITY_ABOVE_ONE, 0.0, 0.0, 0.0), SEVEN_TENTHS)
        self.assertEqual(matching.fuse(SIMILARITY_BELOW_ZERO, 0.0, 0.0, 0.0), 0.0)
