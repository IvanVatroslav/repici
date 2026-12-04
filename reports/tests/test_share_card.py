"""reports/share_card.py: the description lines on a share image without a photo."""

from django.test import SimpleTestCase

from reports.share_card import ELLIPSIS, INNER, _description_lines, _font, _width

FONT = _font(42, 400)


class DescriptionLinesTests(SimpleTestCase):
    def test_no_description_draws_nothing(self):
        """A blank description leaves no empty lines on the card."""
        self.assertEqual(_description_lines("  \n ", FONT, 4), [])

    def test_a_long_description_stops_at_four_lines_with_an_ellipsis(self):
        """More text than fits ends in "…", and no line is wider than the card."""
        lines = _description_lines("Riđi mačak s bijelim šapama, plašljiv. " * 20, FONT, 4)
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[-1].endswith(ELLIPSIS))
        self.assertTrue(all(_width(line, FONT) <= INNER for line in lines))
