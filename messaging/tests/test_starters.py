"""messaging/starters.py: what the "this browser started it" cookie holds."""

from django.test import SimpleTestCase

from messaging import starters
from messaging.models import CONVERSATION_ID_LENGTH
from reports.models import PUBLIC_ID_ALPHABET


class MergedTests(SimpleTestCase):
    def test_the_first_entry_makes_a_list_of_one(self):
        """An empty cookie is the common case: a finder's first message."""
        self.assertEqual(starters.merged([], "aaa"), ["aaa"])

    def test_an_entry_already_there_is_not_added_twice(self):
        """Writing again must not grow the cookie, or its size would count messages."""
        self.assertEqual(starters.merged(["bbb", "aaa"], "aaa"), ["aaa", "bbb"])

    def test_the_oldest_entry_falls_off_at_the_limit(self):
        """A cookie over 4 kB is dropped by browsers, losing every conversation at once."""
        self.assertEqual(starters.merged(["b", "c", "d"], "a", limit=3), ["a", "b", "c"])


class DecoyTests(SimpleTestCase):
    def test_a_decoy_has_the_shape_of_a_participant_id(self):
        """A decoy that looked different would tell the form's answers apart."""
        entry = starters.decoy("abc234", "ana@example.test")
        self.assertEqual(len(entry), CONVERSATION_ID_LENGTH)
        self.assertLessEqual(set(entry), set(PUBLIC_ID_ALPHABET))

    def test_the_same_report_and_address_give_the_same_decoy(self):
        """A new decoy per try would grow the cookie where a real entry would not."""
        self.assertEqual(
            starters.decoy("abc234", "Ana+x@Example.test"),
            starters.decoy("abc234", "ana@example.test"),
        )

    def test_another_report_or_address_gives_another_decoy(self):
        """One shared decoy would be recognisable as "nothing was started"."""
        entry = starters.decoy("abc234", "ana@example.test")
        self.assertNotEqual(entry, starters.decoy("xyz789", "ana@example.test"))
        self.assertNotEqual(entry, starters.decoy("abc234", "iva@example.test"))
