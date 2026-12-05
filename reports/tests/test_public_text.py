"""reports/public_text.py: what the public free-text fields of a report may not hold."""

from django.test import SimpleTestCase

from reports.public_text import contains_phone, poses_as_site, refused_reasons


class RefusedReasonsTests(SimpleTestCase):
    def test_ordinary_croatian_text_is_published(self):
        """Ages, weights, house numbers, postcodes and dates are how people describe a cat."""
        for text in (
            "",
            "Ima 2 godine i 5 kg, rođena 2022.",
            "Ilica 5",
            "Ul. grada Vukovara 269d, 10000 Zagreb",
            "Nestala 4.12.2026. oko 18:30, kućni broj 12, kat 3, stan 15",
            "Nestala 04. 12. 2026.",
            "Ogrlica 30 cm, šapa ozlijeđena, žuta mrlja na leđima",
            "Udruga Mačji kutak d.o.o.",
            "Mislim da je pobjegla prema parku.Tamo je često",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), [])

    def test_a_link_is_refused(self):
        """A link leads people off the site, where no warning follows them."""
        for text in ("Više na www.example.com", "pogledaj bit.ly/macka", "https://wa.me/38591"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["url"])

    def test_an_iban_is_refused(self):
        """A bank account in the description asks strangers for money with no warning shown."""
        self.assertEqual(refused_reasons("Uplate na HR12 1001 0051 8630 0016 0"), ["iban"])
        self.assertEqual(refused_reasons("IBAN: HR12"), ["iban"])

    def test_the_reviewers_area_field_is_refused(self):
        """The fake report's area, shown on every card, held a phone number."""
        self.assertEqual(refused_reasons("Trešnjevka. NAGRADA! Zovi 095 000 0000"), ["phone"])


class ContainsPhoneTests(SimpleTestCase):
    def test_numbers_written_every_usual_way_are_found(self):
        """A number in a public field skips the tick, the kind check and the confirmed email."""
        for text in (
            "zovi 0911234567",
            "+385 91 778 1234",
            "091/778-1234",
            "tel 091 123 45 67",
            "Zagreb: 01 234 5678",
            "0 9 1 7 7 8 1 2 3 4",
            "060 123 456",
            "+44 20 7946 0958",
            "Zovi ０９１７７８１２３４",
            "091\u200b778\u200b1234",
        ):
            with self.subTest(text=text):
                self.assertTrue(contains_phone(text))

    def test_numbers_that_are_not_phones_are_not_found(self):
        """Only a valid number counts, so a chip-like run or a price is not a phone."""
        for text in (
            "385098765432101",
            "Nagrada 1000 eura",
            "1234 5678",
            "2026-12-04",
            "12/04/2026",
        ):
            with self.subTest(text=text):
                self.assertFalse(contains_phone(text))


class BypassTests(SimpleTestCase):
    """The ways round the rules that a review published as typed (5 December 2026)."""

    def test_an_email_address_is_refused(self):
        """An address in the description lets anyone write off the site, past every warning."""
        self.assertEqual(refused_reasons("Javi se na pero.peric@gmail.com"), ["email"])

    def test_a_user_name_on_another_app_is_refused(self):
        """A user name such as @pero sends people to an app where no warning follows."""
        for text in ("Telegram @pero_trazi_macku", "Instagram: @pero.peric", "Revolut @peroperic"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["handle"])

    def test_numbers_split_by_unusual_separators_are_refused(self):
        """Commas, stars and underscores between the groups hid a number from libphonenumber."""
        for text in ("Zovi 091,778,1234", "Zovi 091*778*1234", "WhatsApp/Viber 091_778_1234"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["phone"])

    def test_a_number_glued_to_a_word_is_refused(self):
        """The letters in mob0917781234 hid the number behind them."""
        self.assertEqual(refused_reasons("mob0917781234"), ["phone"])

    def test_keycap_and_other_script_digits_are_refused(self):
        """Emoji keycaps and Arabic-Indic digits read as a number to a person."""
        for text in (
            "Zovi 0⃣9⃣1⃣7⃣7⃣8⃣1⃣2⃣3⃣4⃣",
            "Zovi 0️⃣9️⃣1️⃣7️⃣7️⃣8️⃣1️⃣2️⃣3️⃣4️⃣",
            "Zovi ٠٩١ ٧٧٨ ١٢٣٤",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["phone"])

    def test_a_dressed_up_dot_is_a_link(self):
        """A dot written as (.), [.] or {.} is read as a link by every person who sees it."""
        for text in ("bit(.)ly/abc", "pogledaj example[.]com", "stranica{.}hr"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["url"])

    def test_a_spelled_out_dot_before_a_common_ending_is_a_link(self):
        """A name, the word for dot and a common ending lead off the site like a link."""
        for text in ("example dot com", "mackice točka hr", "bit dot ly"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["url"])


class HonestTextTests(SimpleTestCase):
    """What a poster honestly writes, which the stricter rules must still publish."""

    def test_a_date_with_a_time_is_published(self):
        """libphonenumber read a date with a time as a phone number and refused the report."""
        for text in (
            "Nestao 05.12.2026 18:30 kod Konzuma",
            "Nestala 02.11.2026 19:15 u dvoristu",
            "Rođen 01.05.2019. 3 kg",
            "Viđen 01.12.2026. 9:30 ujutro kod parka",
            "Nestao 05.12.2026. 7 sati ujutro",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), [])

    def test_the_word_for_dot_is_not_a_dot(self):
        """The word točka is a spot on the fur; only a name, dot and an ending count as a link."""
        for text in ("bijela točka na nosu", "Ima crnu točku iznad oka", "a white dot on the nose"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), [])


class SecondBypassTests(SimpleTestCase):
    """The ways round the rules that a reviewer playing a scammer published (5 December 2026)."""

    def test_a_spaced_dot_or_a_comma_for_the_dot_is_a_link(self):
        """ "mace-zg . com" and "mace-zg,com" led readers to a site as surely as a plain link."""
        for text in ("Više slika: mace-zg . com", "mace-zg (.) com", "mace-zg,com"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["url"])

    def test_endings_the_message_rules_do_not_know_are_links(self):
        """ ".cloud", ".pet" and punycode endings were published as typed."""
        for text in ("mace-zg.cloud", "mace-zg.pet", "mace-zg.xn--p1ai", "bit。ly/abc"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["url"])

    def test_loosely_grouped_and_old_account_numbers_are_refused(self):
        """A space after "HR", commas between groups or the old žiro form skipped the IBAN rule."""
        for text in (
            "Uplata: HR 12 1001 0051 8630 0016 0",
            "Uplata: HR12, 1001, 0051, 8630, 0016, 0",
            "žiro račun 2360000-1101234565",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["iban"])

    def test_a_name_on_a_chat_app_is_refused(self):
        """ "Telegram: nasaomacu" sends readers to a chat where no warning follows them."""
        for text in ("Telegram: nasaomacu", "insta: @nasao.macu.zg", "Viber: pero_91"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["handle"])

    def test_a_number_in_the_area_is_refused(self):
        """The area is shown on every card, so a number hidden there reached the most readers."""
        self.assertEqual(refused_reasons("Trešnjevka. Zovi 091*555*0101"), ["phone"])


class SecondHonestTextTests(SimpleTestCase):
    """Honest sentences close to the new rules, which must still be published."""

    def test_sentences_like_the_new_bypasses_are_published(self):
        """Refusing an honest report is worse than missing a link: the flag link is the backstop."""
        for text in (
            "Zvala me cijelu noć, ne dolazi.",
            "Pas,to je sve što znam.",
            "Viđena kod Arene, pet minuta od tramvaja",
            "Ima pet godina. Pet kila.",
            "Bila je doma.Pet dana je nema.",
            "Viđen u Zagrebu, HR",
            "Nestala u Dubravi. Info na stranici.",
            "Facebook: objavljeno u grupi Izgubljeni ljubimci",
            "Javila se na Instagram: hvala svima!",
            "Ogrlica s natpisom HR 10000 ZG",
            "Crna mačka, 3,5 kg, čip 191100000123456, kastrirana 2021.",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), [])


class EnglishTextTests(SimpleTestCase):
    """English reports, which the rules written for Croatian misread (5 December 2026)."""

    def test_a_foreign_number_with_its_country_code_is_refused(self):
        """A visitor's own number in the text skips the phone field's rules like a Croatian one."""
        for text in (
            "Text me on +44 7911 123456",
            "Call 0049 151 23456789",
            "Ring +1 212 555 0123 any time",
            "Zovi +386 41 123 456",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["phone"])

    def test_an_account_number_announced_in_english_is_refused(self):
        """A sort code or a routing number asks strangers for money as an IBAN does."""
        for text in (
            "Sort code 12-34-56, account 12345678",
            "Routing number: 121000358",
            "Account no. 12345678",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["iban"])

    def test_an_english_name_on_a_chat_app_is_refused(self):
        """ "Discord: lostcat_zg" sends readers to a chat where no warning follows them."""
        for text in ("Discord: lostcat_zg", "WeChat: li.wei88"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["handle"])

    def test_ordinary_english_text_is_published(self):
        """Abbreviations, dates, times, house and chip numbers are how people describe a cat."""
        for text in (
            "Lost on 04/12/2026 at 18:30 near house 12, microchip 941000012345678",
            "Lost 4 Dec 2026, 18:30, flat 3, 2nd floor",
            "Approx. 4 kg, e.g.Today she was seen at St. Mark's Square",
            "Seen twice, i.e.Help is needed near Ilica 5",
            "Black cat, 3 years old, white paws etc.",
            "My account of what happened: she ran off at 7.",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), [])

    def test_english_text_that_speaks_as_the_site_is_refused(self):
        """ "Official notice: verified by the team" vouches for a report nobody checked."""
        for text in (
            "OFFICIAL NOTICE: this report was verified by the team.",
            "Verified by the site moderators",
            "Message from the administrators",
            "Site staff confirm this is the owner.",
            "Message from the admin team",
        ):
            with self.subTest(text=text):
                self.assertTrue(poses_as_site(text, "Repići"))

    def test_an_english_owners_own_words_are_published(self):
        """Refusing ordinary English descriptions would stop owners at the form."""
        for text in (
            "The building site staff fed her for a week.",
            "Notice for neighbours: please check your garages.",
            "Our football team saw her near the pitch.",
            "She is very official looking, with a white collar.",
        ):
            with self.subTest(text=text):
                self.assertFalse(poses_as_site(text, "Repići"))


class PosesAsSiteTests(SimpleTestCase):
    def test_text_that_speaks_as_the_site_is_refused(self):
        """A fake notice "from the site" on a report vouches for a report nobody checked."""
        for text in (
            "SLUŽBENA OBAVIJEST Repića: ovaj je oglas provjerio moderator.",
            "Službena obavijest",
            "Oglas je provjerila moderacija.",
            "Administrator stranice",
            "REPIĆI",
            "Rеpići podrška",  # a Cyrillic "е"
            "Tim Repićima zahvaljuje",
        ):
            with self.subTest(text=text):
                self.assertTrue(poses_as_site(text, "Repići"))

    def test_an_owners_own_words_are_published(self):
        """Refusing ordinary descriptions would stop owners at the form."""
        for text in (
            "",
            "Crna mačka s bijelom šapom, jako plaha.",
            "Obavijest za susjede: pazite na garaže.",
            "Nestala kod obitelji Repić u Dubravi.",
            "Modra ogrlica, moderno ime Mici.",
        ):
            with self.subTest(text=text):
                self.assertFalse(poses_as_site(text, "Repići"))

    def test_the_word_for_a_little_tail_is_a_description(self):
        """ "Repići" means "little tails": a cat's short tail is not the site's name."""
        for text in ("Mačak s kratkim repićem.", "Bez repića je, rođen tako.", "dva mala repića"):
            with self.subTest(text=text):
                self.assertFalse(poses_as_site(text, "Repići"))
