"""core/no_break.py: "e-mail" never breaks at its hyphen on a page."""

from django.test import SimpleTestCase

from core.no_break import wrap_email_word


class WrapEmailWordTests(SimpleTestCase):
    def test_the_word_in_text_is_wrapped_with_its_ending_after_the_span(self):
        """A phone must not end a line with "e-", and "e-mailom" keeps its ending."""
        self.assertEqual(
            wrap_email_word("<p>Javit ćemo ti e-mailom.</p>"),
            '<p>Javit ćemo ti <span class="no-break">e-mail</span>om.</p>',
        )

    def test_capitals_are_kept(self):
        """The capital in "E-mail" at a sentence's start is wrapped as written."""
        self.assertEqual(
            wrap_email_word("<p>E-mail adresa</p>"),
            '<p><span class="no-break">E-mail</span> adresa</p>',
        )

    def test_attributes_are_left_alone(self):
        """A span in an attribute would show in a label or break a link."""
        html = '<a href="/e-mail/" title="e-mail" aria-label="Tvoj e-mail">x</a>'
        self.assertEqual(wrap_email_word(html), html)

    def test_form_values_script_and_title_are_left_alone(self):
        """A span there would be sent with a form, run as code or shown in the tab."""
        html = (
            "<title>Provjeri e-mail</title><textarea>moj e-mail</textarea>"
            '<script>var a = "e-mail";</script><select><option>e-mail</option></select>'
        )
        self.assertEqual(wrap_email_word(html), html)

    def test_an_address_is_left_alone(self):
        """An address is not the word: wrapping it would hide it from a search of the page."""
        html = "<p>moj-e-mail@primjer.hr, ana@e-mail.hr</p>"
        self.assertEqual(wrap_email_word(html), html)

    def test_running_twice_wraps_once(self):
        """A page passed through twice must not nest spans."""
        once = wrap_email_word("<p>e-mail</p>")
        self.assertEqual(wrap_email_word(once), once)

    def test_a_page_without_the_word_is_unchanged(self):
        """Pages without the word pass through as they are."""
        html = "<p>Kod kuće je &amp; sretan.</p>"
        self.assertEqual(wrap_email_word(html), html)

    def test_text_after_entities_and_on_later_lines_is_found(self):
        """The positions must stay right after entities and line breaks."""
        self.assertEqual(
            wrap_email_word("<ul>\n<li>A &amp; B</li>\n<li>Piši &amp; e-mail</li></ul>"),
            '<ul>\n<li>A &amp; B</li>\n<li>Piši &amp; <span class="no-break">e-mail</span></li></ul>',
        )
