"""core/env.py: reading settings from the environment, loudly when a value is wrong."""

import os
from contextlib import contextmanager
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from core.env import env_bool, env_float, env_int, env_list

NAME = "REPICI_UNIT_TEST_VALUE"
WHOLE_NUMBER = 42
FRACTION = 0.0003
DEFAULT_NUMBER = 7
OTHER_DEFAULT_NUMBER = 60
FRACTIONAL_DEFAULT = 1.5


@contextmanager
def environment(value: str | None):
    """The real environment with NAME set to ``value`` (None: not set), restored after."""
    with mock.patch.dict(os.environ):
        os.environ.pop(NAME, None)
        if value is not None:
            os.environ[NAME] = value
        yield


class EnvBoolTests(SimpleTestCase):
    def test_the_usual_spellings_of_yes_and_no(self):
        """Operators write FUNDRAISING=1, =true or =On; all must mean the same."""
        for spelling in ("1", "true", "YES", " On "):
            with self.subTest(spelling=spelling), environment(spelling):
                self.assertIs(env_bool(NAME, False), True)
        for spelling in ("0", "false", "No", "off", ""):
            with self.subTest(spelling=spelling), environment(spelling):
                self.assertIs(env_bool(NAME, True), False)

    def test_an_unreadable_value_stops_the_start(self):
        """ "FUNDRAISING=maybe" read as off (or on) would be a switch nobody knowingly set."""
        with environment("maybe"), self.assertRaisesMessage(ImproperlyConfigured, NAME):
            env_bool(NAME, False)

    def test_an_unset_variable_gives_the_default(self):
        """Only a variable that is not set at all falls back to the documented default."""
        with environment(None):
            self.assertIs(env_bool(NAME, True), True)


class EnvNumberTests(SimpleTestCase):
    def test_numbers_are_read(self):
        """REPORT_EXPIRY_DAYS=0.0003 (the test instance) and whole numbers both work."""
        with environment(str(WHOLE_NUMBER)):
            self.assertEqual(env_int(NAME, DEFAULT_NUMBER), WHOLE_NUMBER)
        with environment(str(FRACTION)):
            self.assertEqual(env_float(NAME, OTHER_DEFAULT_NUMBER), FRACTION)

    def test_an_empty_value_gives_the_default(self):
        """ ".env.example" lists variables as "NAME=": copied unchanged, that means default."""
        with environment("  "):
            self.assertEqual(env_int(NAME, DEFAULT_NUMBER), DEFAULT_NUMBER)
            self.assertEqual(env_float(NAME, FRACTIONAL_DEFAULT), FRACTIONAL_DEFAULT)

    def test_text_where_a_number_belongs_stops_the_start(self):
        """A rate limit of "five" must fail at start, naming the variable, not at the first hit."""
        with environment("five"):
            with self.assertRaisesMessage(ImproperlyConfigured, NAME):
                env_int(NAME, DEFAULT_NUMBER)
            with self.assertRaisesMessage(ImproperlyConfigured, NAME):
                env_float(NAME, DEFAULT_NUMBER)


class EnvListTests(SimpleTestCase):
    def test_a_comma_list_is_split_and_tidied(self):
        """ "4fund.com, gofundme.com," with a space and a trailing comma is two hosts."""
        with environment("4fund.com, gofundme.com,"):
            self.assertEqual(env_list(NAME), ["4fund.com", "gofundme.com"])

    def test_an_empty_value_is_an_empty_list_not_the_default(self):
        """ "FUNDRAISER_HOSTS=" is how an operator says "no hosts at all"."""
        with environment(""):
            self.assertEqual(env_list(NAME, ["4fund.com"]), [])
        with environment(None):
            self.assertEqual(env_list(NAME, ["4fund.com"]), ["4fund.com"])
