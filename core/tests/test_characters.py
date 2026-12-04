"""core/characters.py: plain digits and invisible characters."""

from django.test import SimpleTestCase

from core.characters import is_ascii_digits, without_format_characters


class AsciiDigitsTests(SimpleTestCase):
    def test_only_the_digits_0_to_9_count(self):
        """A chip reader or a bank knows no other digits, whatever Unicode calls a digit."""
        self.assertTrue(is_ascii_digits("0123456789"))
        for text in ("", "１２３", "١٢٣", "12³", "12 3", "12a", "-12", "1.2"):
            with self.subTest(text=text):
                self.assertFalse(is_ascii_digits(text))


class FormatCharactersTests(SimpleTestCase):
    def test_invisible_formatting_characters_are_dropped(self):
        """A zero-width space inside "HR12" hides it from a pattern but not from a reader."""
        self.assertEqual(without_format_characters("HR\u200b12\u200d\u2060\ufeff\u00ad"), "HR12")
        self.assertEqual(without_format_characters("Ana \u202eAnić"), "Ana Anić")

    def test_visible_text_and_line_breaks_are_kept(self):
        """Only category Cf goes: a line break is a control character and stays."""
        self.assertEqual(without_format_characters("Šapa d.o.o.\n  2"), "Šapa d.o.o.\n  2")
        self.assertEqual(without_format_characters(""), "")
