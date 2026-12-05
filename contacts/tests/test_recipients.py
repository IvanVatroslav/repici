"""contacts/recipients.py: who gets which rows of the "send me my links" email."""

from django.test import SimpleTestCase

from contacts.recipients import split_by_recipient

KELVIN = "K"
DOTLESS_I = "ı"


def sent(typed: str, rows: list[tuple[str, str]]) -> dict[str, list[str]]:
    return {r.address: r.rows for r in split_by_recipient(typed, rows)}


class SplitByRecipientTests(SimpleTestCase):
    def test_a_dotless_i_in_the_domain_is_another_address(self):
        """An ICU database matches "gmaıl" to "gmail"; the victim's rows must not go to it."""
        rows = [("ana@gmail.com", "victim"), (f"ana@gma{DOTLESS_I}l.com", "attacker")]
        self.assertEqual(
            sent(f"ana@gma{DOTLESS_I}l.com", rows), {f"ana@gma{DOTLESS_I}l.com": ["attacker"]}
        )

    def test_the_kelvin_sign_is_never_grouped_with_a_k(self):
        """Python's lower() folds the Kelvin sign onto "k": each spelling gets only its rows."""
        rows = [("kate@x.hr", "kate"), (f"{KELVIN}ate@x.hr", "kelvin")]
        self.assertEqual(
            sent("kate@x.hr", rows), {"kate@x.hr": ["kate"], f"{KELVIN}ate@x.hr": ["kelvin"]}
        )

    def test_ascii_case_spellings_of_one_address_get_one_email(self):
        """Mixed case in an ASCII address is one person, so one email to the first spelling."""
        rows = [("Ana@X.hr", "first"), ("ana@x.hr", "second")]
        self.assertEqual(sent("ana@x.hr", rows), {"Ana@X.hr": ["first", "second"]})

    def test_non_ascii_spellings_get_one_email_each(self):
        """Beyond ASCII only the exact address is one recipient."""
        rows = [("ana@mačke.hr", "first"), ("Ana@mačke.hr", "second")]
        self.assertEqual(
            sent("ana@mačke.hr", rows), {"ana@mačke.hr": ["first"], "Ana@mačke.hr": ["second"]}
        )

    def test_surrounding_spaces_neither_hide_nor_split_an_address(self):
        """A stored or typed address with spaces around it is still the same address."""
        rows = [(" ana@x.hr ", "spaced"), ("ana@x.hr", "plain")]
        self.assertEqual(sent("  ANA@x.hr ", rows), {"ana@x.hr": ["spaced", "plain"]})

    def test_a_plus_tag_is_the_same_person_but_its_own_recipient(self):
        """ "ana+lost" is Ana's address under normalise_email, and gets only its own rows."""
        rows = [("ana+lost@x.hr", "tagged"), ("ana@x.hr", "plain"), ("ivo@x.hr", "other")]
        self.assertEqual(
            sent("ana@x.hr", rows), {"ana+lost@x.hr": ["tagged"], "ana@x.hr": ["plain"]}
        )

    def test_another_address_gets_nothing(self):
        """Rows of a different address are dropped, whatever the database matched."""
        self.assertEqual(sent("ana@x.hr", [("ivo@x.hr", "other")]), {})
