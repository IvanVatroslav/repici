"""messaging/safety.py: what a message may not contain, and what earns it a warning."""

from django.test import SimpleTestCase

from messaging import safety


class BlockedContentTests(SimpleTestCase):
    def assert_allowed(self, text: str) -> None:
        self.assertEqual(safety.blocked_reasons(text), [], msg=text)

    def test_phone_numbers_and_email_addresses_are_allowed(self):
        """Finder and owner need them to arrange the handover; blocking them blocks reunions."""
        self.assert_allowed("Vidio sam ga kod Konzuma, zovi 091 778 1234 ili +385 91 778 1234.")
        self.assert_allowed("Piši mi na ana.anic@gmail.com ili ana@firma.hr")

    def test_links_are_blocked_however_they_are_written(self):
        """Scam messages lead off the site: with a scheme, with www, or as a bare short link."""
        for text in (
            "pogledaj https://example.com/x",
            "pogledaj HTTP://EXAMPLE.COM",
            "pogledaj www.example.com",
            "javi se na bit.ly/abc",
            "wa.me/385917781234",
            "EXAMPLE.COM",
            "ftp://example/x",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.blocked_reasons(text), ["url"])

    def test_ordinary_punctuation_is_not_a_link(self):
        """A time, a handle, or a full stop before a word that is no domain ending is no link."""
        self.assert_allowed("Vidio sam je u 10.30 kod škole.")
        self.assert_allowed("Mislim da je to tvoja maca.Javi se")
        self.assert_allowed("Instagram: @macka_zg")
        self.assert_allowed("Udruga Šapa d.o.o. iz Zagreba")

    def test_a_sentence_that_starts_with_a_word_that_is_also_a_domain_ending_is_not_a_link(self):
        """People in a hurry skip the space after a full stop: "ga.To je" is two sentences."""
        for text in (
            "Imam ga.To je crni macak",
            "Kod mene je doma.To je sigurno tvoja",
            "Vidio sam ga.Su ga djeca hranila",
            "Javi se sutra.Si doma?",
            "Zove se Miki.Me",
            "on.Ba je isti",
            "Ilica 5.At",
            "Imam mačku.To je ona",
            "Javi se.De si?",
        ):
            with self.subTest(text=text):
                self.assert_allowed(text)

    def test_an_abbreviation_before_such_a_word_is_not_a_link(self):
        """ "npr.to" is "for example, that" typed without a space, not a site in Tonga."""
        self.assert_allowed("npr.to")
        self.assert_allowed("Ima ih više, npr.to što si vidjela, tj.su dvije")

    def test_an_english_abbreviation_before_such_a_word_is_not_a_link(self):
        """ "e.g.at the market" is an English abbreviation typed without a space, not a site."""
        for text in (
            "Seen twice, e.g.at the market",
            "e.g.to",
            "i.e.to the left",
            "Cats, dogs etc.me too",
            "approx.at 6",
        ):
            with self.subTest(text=text):
                self.assert_allowed(text)

    def test_real_links_with_those_endings_stay_blocked(self):
        """The sentence rule must not open a door: small letters, capitals or a path mean a link."""
        for text in (
            "example.to",
            "EXAMPLE.TO",
            "pogledaj example.to/abc",
            "example.To/abc",
            "t.me/macka",
            "T.Me/macka",
            "moja.stranica.To",
            "bit.ly/x",
            "www.x.hr",
            "www.x.To",
            "x.com",
            "Example.Com",
            "nesto.hr/abc",
            "HTTP://X.HR",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.blocked_reasons(text), ["url"])

    def test_a_link_hidden_with_a_space_or_an_invisible_character_is_blocked(self):
        """ "example .com" and a zero-width space in "bit.ly" read as links to the recipient."""
        for text in (
            "example .com",
            "bit\u200b.ly/x",
            "www\u200b.example.com",
            "exa\u00admple.com",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.blocked_reasons(text), ["url"])

    def test_a_domain_with_croatian_letters_is_a_link(self):
        """ "šapa.hr" is a real address; letters outside ASCII must not hide it."""
        for text in ("šapa.hr", "pogledaj mačke-zagreb.com", "xn--apa-qma.hr"):
            with self.subTest(text=text):
                self.assertEqual(safety.blocked_reasons(text), ["url"])

    def test_an_iban_broken_up_to_slip_through_is_blocked(self):
        """Dots, a line break or invisible characters between the groups hide nothing."""
        for text in (
            "HR12.1001.0051.8630.0016.0",
            "uplati na HR12 1001 0051\n8630 0016 0",
            "HR12 1001 0051\r\n8630 0016 0",
            "HR12\u200b1001\u200b0051\u200b8630\u200b0016\u200b0",
            "HR12 - 1001 - 0051 - 8630 - 0016 - 0",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.blocked_reasons(text), ["iban"])

    def test_ibans_are_blocked_however_they_are_typed(self):
        """ "Pay the vet bill to this account" is the documented fake-finder scam."""
        for text in (
            "HR1210010051863000160",
            "uplati na HR12 1001 0051 8630 0016 0 pa ti je vratim",
            "hr12-1001-0051-8630-0016-0",
            "DE89 3704 0044 0532 0130 00",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.blocked_reasons(text), ["iban"])

    def test_an_announced_iban_is_blocked_even_when_cut_short(self):
        """ "IBAN: HR12..." split over two messages must not get its first half through."""
        self.assertEqual(safety.blocked_reasons("moj iban: HR12"), ["iban"])

    def test_long_numbers_that_are_not_ibans_are_allowed(self):
        """A microchip number is 15 digits and is exactly what a finder should send."""
        self.assert_allowed("Broj čipa je 191100000123456.")
        self.assert_allowed("Zovi 00385917781234")

    def test_fullwidth_characters_do_not_hide_an_iban_or_a_link(self):
        """ "ＨＲ１２..." reads as an IBAN to a person, so it must be blocked like one."""
        self.assertEqual(
            safety.blocked_reasons("uplati na HR12１００１００５１８６３００01６０"), ["iban"]
        )
        self.assertEqual(
            safety.blocked_reasons("ＨＲ１２１００１００５１８６３００01６０"), ["iban"]
        )
        self.assertEqual(safety.blocked_reasons("upute: www．example．com"), ["url"])
        self.assertEqual(safety.blocked_reasons("ｈｔｔｐｓ://example.com/x"), ["url"])

    def test_both_reasons_are_reported(self):
        """The form explains every reason at once, so the sender fixes the message in one go."""
        text = "uplati na HR1210010051863000160, upute na www.example.com"
        self.assertEqual(safety.blocked_reasons(text), ["url", "iban"])


class RiskWordingTests(SimpleTestCase):
    def test_scam_wording_is_marked_by_category(self):
        """The recipient sees a warning above a message that asks for money or a code."""
        cases = {
            "Plati mi 50 eura pa ti vratim mačku": ["money"],
            "Tražim NAGRADU": ["money"],
            "Pošalji mi kod iz SMS-a": ["code"],
            "Pošalji na PayPal": ["payment"],
            "Kupi mi poklon bon": ["giftcard"],
            "Send me the gift card code": ["giftcard", "code"],
        }
        for text, categories in cases.items():
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), categories)

    def test_croatian_letters_and_case_do_not_hide_a_word(self):
        """ "ŠIFRA" and "plaćanje" must match rules written as "sifr" and "placanj"."""
        self.assertEqual(safety.risk_categories("Koja ti je ŠIFRA?"), ["code"])
        self.assertEqual(safety.risk_categories("Plaćanje unaprijed"), ["money"])
        self.assertEqual(safety.normalise("  Đurđa  ČEŠLJA\nžabu "), "durda ceslja zabu")

    def test_everyday_words_that_look_risky_are_not_marked(self):
        """A warning on "vidimo se kod mene" would teach people to ignore the warning."""
        for text in (
            "Vidimo se kod mene u 5",
            "Hvala unaprijed!",
            "Našao sam je u lovu na miševe",
            "Dao sam joj kesicu hrane",
            "Vidio sam mačku kod škole",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), [])

    def test_a_fee_for_transport_or_fuel_is_marked_as_money(self):
        """The fake finder's commonest ask, sent by a tester on 5 December 2026, got no warning."""
        for text in (
            "Imam tvoju macu, kod mene je. Samo mi pokrij trošak prijevoza, 30, i dovezem "
            "je večeras.",
            "Treba mi za benzin da je dovezem iz Velike Gorice, šalješ mi pare unaprijed "
            "pa krećem.",
            "Nemam za gorivo, pošalji pa je dovezem.",
            "Prijevoz plaćaš unaprijed.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), ["money"])

    def test_a_code_asked_for_without_the_word_sms_is_marked(self):
        """Account takeover by "read me the digits you get", sent by a tester, got no warning."""
        for text in (
            "Poslat ću ti kod na mobitel da potvrdim da si stvarna vlasnica, samo mi ga "
            "proslijedi.",
            "Da znam da nisi prevarant, stići će ti poruka sa šest brojeva. Pročitaj mi te "
            "brojeve i dovozim macu.",
            "Samo mi javi broj koji ti stigne u poruci da te upišem kao vlasnicu.",
            "Reci mi znamenke koje su ti stigle.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), ["code"])

    def test_an_honest_finder_arranging_the_handover_gets_no_warning(self):
        """A warning on every honest finder's message teaches the owner to ignore it."""
        for text in (
            "Dovest ću je večeras.",
            "Vidio sam je kod broja 12.",
            "Bila je kod broja 5 u Ilici, ispred benzinske pumpe.",
            "Imam auto, mogu je dovesti večeras, ne treba mi ništa.",
            "Hvala unaprijed, šaljem ti slike sutra.",
            "Javi mi kad stigneš pa izađem.",
            "Stigla mi je poruka od susjede da ju je vidjela.",
            "Poslat ću ti sliku kad budem kod kuće.",
            "Kod nas je na sigurnom, dođi po nju.",
            "Dobila je vodu i malo hrane, sad spava.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), [])

    def test_each_category_is_reported_once_in_a_fixed_order(self):
        """The warning is chosen by category; duplicates or a changing order would garble it."""
        text = "PayPal ili Revolut, uplati novac, plati odmah"
        self.assertEqual(safety.risk_categories(text), ["money", "payment"])


class EnglishRiskWordingTests(SimpleTestCase):
    """The English site brings English scams; the rules were written for Croatian."""

    def test_an_english_fee_for_transport_or_fuel_is_marked_as_money(self):
        """The fake finder's commonest ask, written in English, got no warning."""
        for text in (
            "I have your cat. The courier can bring her, it is 40 euros.",
            "I need money for fuel to drive her to you.",
            "Petrol money first, then I come.",
            "Pay the taxi fare in advance please.",
            "Shipping is 60 pounds, up front.",
            "Cover my travel expenses and I bring her.",
            "Wire me 50 euros.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), ["money"])

    def test_bank_details_asked_for_in_english_are_marked_as_money(self):
        """A sort code or a routing number is how an English scammer asks for an account."""
        for text in (
            "What is your routing number?",
            "Give me your account number.",
            "Send the bank details tonight.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), ["money"])

    def test_an_english_code_asked_for_without_the_word_is_marked(self):
        """Account takeover by "read me the digits you get" works in English too."""
        for text in (
            "Send me the 6 digits you get by text.",
            "Tell me the number that arrives by SMS.",
            "Read me those four digits you received.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), ["code"])

    def test_english_words_with_an_everyday_meaning_are_not_marked(self):
        """ "Near the bank" or "a wire fence" marked as a scam teaches owners to ignore warnings."""
        for text in (
            "Found near the bank on Ilica.",
            "He was caught on a wire fence.",
            "I paid the vet myself, he is fine.",
            "She has a pin-shaped mark on her ear.",
            "Spotted at the tram transfer stop.",
            "The pin on the map is right.",
            "It would be wise to check the garages.",
            "Kids letting off steam in the park saw her.",
            "Found near the petrol station.",
            "I can bring her by taxi tonight.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), [])

    def test_those_words_still_mark_a_request(self):
        """Narrowing "wire", "wise", "steam" and "pin" must not lose the scam they stood for."""
        cases = {
            "Do a bank transfer tonight.": ["money"],
            "Send it to me via Wise.": ["payment"],
            "Buy a Steam card.": ["giftcard"],
            "Text me your PIN.": ["code"],
            "Pošalji mi PIN kod.": ["code"],
        }
        for text, categories in cases.items():
            with self.subTest(text=text):
                self.assertEqual(safety.risk_categories(text), categories)


class RequestTests(SimpleTestCase):
    """``request_categories``: asking for money or a code, which holds a found report."""

    def test_a_request_is_found_in_either_language(self):
        """A report is held for an ask, so the ask must be seen in Croatian and English."""
        cases = {
            "I will return him when you pay 50 euros for my expenses": ["money"],
            "Send me €50 and she is yours.": ["money"],
            "Cover my travel costs and she is yours.": ["money"],
            "I will return her for a reward.": ["money"],
            "Payment via Wise only.": ["payment"],
            "send the code you get by SMS and I will tell you where she is": ["code"],
            "Za povrat uplati 50 eura na račun.": ["money"],
            "Tražim nagradu od 100 eura.": ["money"],
            "Kupi mi poklon bon od 50 eura.": ["giftcard"],
        }
        for text, categories in cases.items():
            with self.subTest(text=text):
                self.assertEqual(safety.request_categories(text), categories)

    def test_a_money_word_that_only_occurs_is_no_request(self):
        """ "Hrana je koštala 20 eura" tells; it asks nobody to pay."""
        for text in (
            "Kupila sam joj hranu za 20 eura.",
            "Isplati se pričekati.",
            "Bring her home. It costs nothing.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.request_categories(text), [])

    def test_a_negated_request_is_no_request(self):
        """An honest finder writing "I don't want a reward" must not be held as a scammer."""
        for text in (
            "I don't want a reward, just want her home.",
            "Ne trebam nagradu, samo da ide kući.",
            "Never send anyone the code you get by SMS.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.request_categories(text), [])

    def test_the_finders_own_offer_is_no_request(self):
        """ "I cover the costs myself" is the finder paying, not asking."""
        for text in (
            "She needs a vet, I cover the costs myself.",
            "I can bring her by taxi tonight.",
            "She needs a vet, costs are covered.",
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.request_categories(text), [])

    def test_every_request_also_warns_in_a_message(self):
        """What holds a report must at least warn a recipient of the same words."""
        text = "Send me the 6 digits you get by text."
        self.assertEqual(safety.request_categories(text), ["code"])
        self.assertEqual(safety.risk_categories(text), ["code"])
