"""messaging/models.py: when two typed email addresses count as one sender."""

from django.test import SimpleTestCase

from messaging.models import email_hash, normalise_email


class NormaliseEmailTests(SimpleTestCase):
    def test_case_and_spaces_do_not_make_a_new_sender(self):
        """ "Ana@X.hr " is the same inbox; counted apart it would double every limit."""
        self.assertEqual(normalise_email("  Ana.Anic@Firma.HR "), "ana.anic@firma.hr")

    def test_a_plus_tag_is_dropped(self):
        """ "ana+1@" and "ana+2@" reach one inbox; counted apart, limits and blocks are dodged."""
        self.assertEqual(normalise_email("ana+macka@firma.hr"), "ana@firma.hr")
        self.assertEqual(normalise_email("ana+a+b@firma.hr"), "ana@firma.hr")

    def test_gmail_ignores_dots_and_googlemail_is_gmail(self):
        """Gmail delivers "a.n.a@" and "ana@" to one person, under both of its domains."""
        self.assertEqual(normalise_email("A.na.Anic+x@GMail.com"), "anaanic@gmail.com")
        self.assertEqual(normalise_email("ana.anic@googlemail.com"), "anaanic@gmail.com")

    def test_dots_matter_everywhere_else(self):
        """On other providers "ana.anic" and "anaanic" are two people."""
        self.assertEqual(normalise_email("ana.anic@firma.hr"), "ana.anic@firma.hr")

    def test_text_that_is_not_an_address_is_only_lower_cased(self):
        """The function is also called on unvalidated input and must not raise."""
        self.assertEqual(normalise_email("Nije Adresa"), "nije adresa")
        self.assertEqual(normalise_email(""), "")
        self.assertEqual(normalise_email(None), "")

    def test_the_hash_is_the_same_for_every_spelling_of_one_address(self):
        """Blocklist and "same sender" checks compare hashes, never stored addresses."""
        self.assertEqual(
            email_hash("Ana.Anic+macka@gmail.com"), email_hash("anaanic@googlemail.com")
        )
        self.assertNotEqual(email_hash("ana@firma.hr"), email_hash("ana@druga-firma.hr"))
