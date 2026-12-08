"""convert_vet_registers: the Ministry of Agriculture's register rows into draft places.

Every row, name, number and address here is invented; example.test is never
a real host.
"""

import io
import json
import zipfile
from xml.sax.saxutils import escape

from django.test import SimpleTestCase

from places import counties, registers
from places.registers import RegisterRow

CROATIA = (42.3, 13.4, 46.6, 19.5)
AMBULANTE = "06_2026_upisnik-veterinarskih-ambulanti.xlsx"
KLINIKE = "04_2026_upisnik-veterinarskih-klinika.xlsx"
SLUZBE = "01_2026_upisnik-veterinarskih-slubi.xlsx"
ROW_NUMBER = 7
KLINIKA_ROW_NUMBER = 9
THIRD_ROW_NUMBER = 11
# The point of row() as a number pair, and the point of the third row in RecordTests.
POINT = (45.55, 18.69)
THIRD_POINT = (45.56, 18.7)
HEADER = [
    "Br./No.",
    "Naziv",
    "OIB",
    "Ulica",
    "Kućni Broj",
    "Poštanski broj",
    "Grad",
    "Županija",
    "Kontakt telefon",
    "Kontakt mail",
    "Web adresa",
    "Latitude",
    "Longitude",
]


def row(**fields) -> RegisterRow:
    values = {
        "file_name": AMBULANTE,
        "row_number": ROW_NUMBER,
        "number": "101",
        "name": "PROBNA AMBULANTA TEST d.o.o.",
        "oib": "12345678901",
        "active": "",
        "type": "",
        "street": "Izmišljena ulica",
        "house_number": "12",
        "postcode": "31000",
        "town": "Osijek",
        "county": "Osječko-Baranjska",
        "phone": "031/555-0101",
        "website": "",
        "latitude": "45,55",
        "longitude": "18,69",
    }
    values.update(fields)
    return RegisterRow(**values)


def _cell(column: int, row_number: int, text: str) -> str:
    reference = f"{chr(ord('A') + column)}{row_number}"
    return f'<c r="{reference}" t="inlineStr"><is><t>{escape(text)}</t></is></c>'


def workbook(rows: list[list[str]]) -> bytes:
    """A minimal XLSX with one sheet holding ``rows`` from row 1, the first
    cell of the first row as a shared string, the rest inline."""
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    relations = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    xml_rows = []
    for number, values in enumerate(rows, start=1):
        cells = [_cell(column, number, text) for column, text in enumerate(values) if text]
        if number == 1:
            cells[0] = '<c r="A1" t="s"><v>0</v></c>'
        xml_rows.append(f'<row r="{number}">{"".join(cells)}</row>')
    sheet = f'<worksheet xmlns="{main}"><sheetData>{"".join(xml_rows)}</sheetData></worksheet>'
    strings = f'<sst xmlns="{main}"><si><t>{escape(rows[0][0])}</t></si></sst>'
    book = (
        f'<workbook xmlns="{main}" xmlns:r="{relations}"><sheets>'
        '<sheet name="pregled" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    links = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="worksheet"/>'
        "</Relationships>"
    )
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("xl/workbook.xml", book)
        archive.writestr("xl/_rels/workbook.xml.rels", links)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
        archive.writestr("xl/sharedStrings.xml", strings)
    return data.getvalue()


class ReadingTests(SimpleTestCase):
    DATA_ROW = [
        "101",
        "PROBNA AMBULANTA TEST d.o.o.",
        "12345678901",
        "Izmišljena ulica",
        "12",
        "31000",
        "Osijek",
        "Osječko-Baranjska",
        "031/555-0101",
        "netko@example.test",
        "https://ambulanta.example.test/",
        "45,55",
        "18,69",
    ]

    def test_rows_under_the_header_are_read_by_column_name_and_the_email_never(self):
        """Each value lands in its field whatever the column order; the e-mail is never stored."""
        rows = [["", "REPUBLIKA HRVATSKA"], [], HEADER, self.DATA_ROW]
        rows[1] = ["", "VERZIJA/VERSION 26.2.2026."]
        found = registers.register_rows(AMBULANTE, workbook(rows))
        self.assertEqual(len(found), 1)
        # Sheet rows count from 1.
        data_row_number = rows.index(self.DATA_ROW) + 1
        self.assertEqual(
            found[0], row(row_number=data_row_number, website="https://ambulanta.example.test/")
        )
        self.assertNotIn("netko@example.test", repr(found[0]))

    def test_an_unknown_column_stops_the_conversion(self):
        """A column nobody decided about is never silently skipped or misread."""
        header = [*HEADER, "Radno vrijeme"]
        with self.assertRaisesMessage(registers.RegisterError, "unknown column 'Radno vrijeme'"):
            registers.register_rows(AMBULANTE, workbook([header, self.DATA_ROW]))

    def test_a_file_other_than_the_listed_download_is_refused(self):
        """The day of the download written into every record is only ever that file's."""
        with self.assertRaisesMessage(registers.RegisterError, "is not the file downloaded on"):
            registers.check_download(AMBULANTE, workbook([HEADER, self.DATA_ROW]))
        with self.assertRaisesMessage(registers.RegisterError, "not one of the listed"):
            registers.check_download("drugi.xlsx", b"")


class PhoneTests(SimpleTestCase):
    def test_one_number_is_stored_in_the_sites_form(self):
        """A register's "01/2310-537" becomes the same number the admin would store."""
        cell = registers.phone_cell("01/555-0101")
        self.assertEqual((cell.phone, cell.others), ("+38515550101", ()))

    def test_several_numbers_give_the_first_and_keep_the_rest_as_written(self):
        """The first number is the one to call; the others stay for the owner to see."""
        cell = registers.phone_cell("031/555-0101;  091/555-0102")
        self.assertEqual((cell.phone, cell.others), ("+385315550101", ("091/555-0102",)))

    def test_two_numbers_without_a_separator_are_both_read(self):
        """ "01/555-0101 091/555-0102" is two numbers, not one long one."""
        cell = registers.phone_cell("01/555-0101 091/555-0102")
        self.assertEqual(cell.phone, "+38515550101")
        self.assertEqual(cell.numbers, {"+38515550101", "+385915550102"})

    def test_a_part_with_digits_that_belong_to_no_number_gives_no_number(self):
        """A truncated number is never stored as a guess at what was meant."""
        cell = registers.phone_cell("031/555-0101 091/555")
        self.assertEqual((cell.phone, cell.others), ("", ("031/555-0101 091/555",)))

    def test_an_unreadable_part_does_not_hide_a_readable_one(self):
        """Parts split at ";" are read one by one; the bad one is kept as written."""
        cell = registers.phone_cell("031/555-0101; 5441-995")
        self.assertEqual((cell.phone, cell.others), ("+385315550101", ("5441-995",)))

    def test_a_special_tariff_number_is_never_the_phone(self):
        """A 060 number may cost the caller; the site never offers it to call."""
        cell = registers.phone_cell("060 600 100; 031/555-0101")
        self.assertEqual((cell.phone, cell.others), ("+385315550101", ("060 600 100",)))
        self.assertEqual(registers.phone_cell("060 600 100").phone, "")

    def test_a_number_abroad_is_never_the_phone_of_a_croatian_place(self):
        """Only one unambiguous Croatian number is stored; a foreign one stays as written."""
        cell = registers.phone_cell("+386 1 300 3000; 031/555-0101")
        self.assertEqual((cell.phone, cell.others), ("+385315550101", ("+386 1 300 3000",)))


class PointTests(SimpleTestCase):
    def test_a_decimal_comma_or_point_is_read(self):
        """The registers write both "45,55" and "45.55"."""
        self.assertEqual(registers.point("45,55", "18.69", CROATIA), (POINT, ""))

    def test_a_point_outside_the_area_is_left_out_with_its_reason(self):
        """A longitude of 1.33 is not a vet in Croatia; it is never stored."""
        found, reason = registers.point("46,285961", "1,335758", CROATIA)
        self.assertIsNone(found)
        self.assertIn("outside the area", reason)
        self.assertIn("1,335758", reason)

    def test_an_unreadable_or_half_point_is_left_out_with_its_reason(self):
        """ "18,.09" or one coordinate alone is never stored as a point."""
        self.assertIn("cannot be read", registers.point("45,1", "18,.09", CROATIA)[1])
        self.assertIn("only one coordinate", registers.point("45,1", "", CROATIA)[1])

    def test_no_point_in_the_register_is_no_point_and_no_complaint(self):
        """Most rows have no point; that is not an error to report."""
        self.assertEqual(registers.point("", "", CROATIA), (None, ""))


class WebsiteTests(SimpleTestCase):
    def test_a_bare_host_gets_http_and_a_note(self):
        """ "www.vef.unizg.hr" becomes a link, and the change is written down."""
        url, note = registers.website("www.ambulanta.example.test")
        self.assertEqual(url, "http://www.ambulanta.example.test")
        self.assertIn('"http://" put before it', note)

    def test_only_the_first_of_several_addresses_is_stored(self):
        """A cell with two sites gives the first; the note keeps the whole cell."""
        url, note = registers.website("https://a.example.test/ ;https://b.example.test/")
        self.assertEqual(url, "https://a.example.test/")
        self.assertIn("https://b.example.test/", note)

    def test_text_that_is_no_address_is_not_stored(self):
        """A website link is never made from text that is not one."""
        self.assertEqual(registers.website("nema")[0], "")


class SamePlaceTests(SimpleTestCase):
    def test_the_same_oib_and_address_are_one_place_whatever_the_case(self):
        """A station's row and its ambulanta's at "TRG X 24" and "Trg X 24" are one place."""
        first = row(number="1", street="Trg Probni")
        second = row(number="2", street="TRG PROBNI", phone="")
        self.assertEqual(registers.same_place_groups([first, second]), [[first, second]])

    def test_the_same_address_and_a_number_in_common_are_one_place(self):
        """A new owner at the same door, with the same phone, is the same place."""
        first = row(number="1", oib="11111111111", phone="031/555-0101")
        second = row(number="2", oib="22222222222", phone="091/555-0102; 031/555-0101")
        self.assertEqual(len(registers.same_place_groups([first, second])), 1)

    def test_the_same_oib_at_another_address_is_another_place(self):
        """One company runs several ambulante; each is its own place."""
        rows = [row(number="1"), row(number="2", house_number="14")]
        self.assertEqual(len(registers.same_place_groups(rows)), len(rows))

    def test_an_oib_of_zero_joins_nothing(self):
        """ "0" is no OIB: two rows with it at one address and no number in common stay two."""
        rows = [row(number="1", oib="0", phone=""), row(number="2", oib="0", phone="")]
        self.assertEqual(len(registers.same_place_groups(rows)), len(rows))


class RecordTests(SimpleTestCase):
    def test_the_rows_of_one_place_make_one_record_that_names_every_row(self):
        """One place once, with every row it came from among its sources and in its note."""
        ambulanta = row(number="5", phone="", latitude="", longitude="")
        klinika = row(
            file_name=KLINIKE,
            row_number=KLINIKA_ROW_NUMBER,
            number="6",
            name="PROBNA KLINIKA TEST",
            phone="031/555-0101; 091/555-0102",
            latitude="46,285961",
            longitude="1,335758",
        )
        third = row(
            number="7", row_number=THIRD_ROW_NUMBER, phone="", latitude="45,56", longitude="18,7"
        )
        record, reason, dropped = registers.record_from([ambulanta, klinika, third], CROATIA)
        self.assertEqual(reason, "")
        self.assertEqual(record["key"], "register-klinika-6")
        self.assertEqual(record["name"], "PROBNA KLINIKA TEST")
        self.assertEqual(record["address"], "Izmišljena ulica 12, 31000 Osijek")
        self.assertEqual(record["county"], "osjecko-baranjska")
        self.assertEqual(record["phone"], "+385315550101")
        self.assertEqual((record["latitude"], record["longitude"]), THIRD_POINT)
        self.assertEqual(
            record["sources"],
            [
                f"{registers.DATASET_URL}#{KLINIKE},row={KLINIKA_ROW_NUMBER}",
                f"{registers.DATASET_URL}#{AMBULANTE},row={ROW_NUMBER}",
                f"{registers.DATASET_URL}#{AMBULANTE},row={THIRD_ROW_NUMBER}",
            ],
        )
        self.assertEqual(len(dropped), 1)
        for label in (klinika.label, ambulanta.label, third.label):
            self.assertIn(f"\n{label}: ", record["source_note"])
        self.assertIn("other numbers in that cell: 091/555-0102", record["source_note"])
        self.assertIn("point left out", record["source_note"])

    def test_a_record_claims_no_hours_no_round_the_clock_and_comes_from_the_register(self):
        """The register gives no hours: nothing may suggest the place is open."""
        record, _reason, _dropped = registers.record_from([row()], CROATIA)
        self.assertEqual(
            (record["hours"], record["is_round_the_clock"], record["holiday_rule"]),
            ([], False, None),
        )
        self.assertEqual(record["known_from"], registers.KNOWN_FROM_REGISTER)
        self.assertEqual(record["source_read_on"], "2026-12-06")

    def test_a_place_without_a_number_to_call_is_left_out(self):
        """A vet nobody can call is no help on an emergency page."""
        record, reason, _dropped = registers.record_from([row(phone="")], CROATIA)
        self.assertIsNone(record)
        self.assertEqual(reason, "no phone number the site accepts")


class ConvertTests(SimpleTestCase):
    DRAFT = {
        "key": "probni-nacrt",
        "address": "Ul. Izmišljena 12, 31000 Osijek",
        "phone": "+385 31 555 0199",
        "latitude": None,
        "longitude": None,
        "sources": ["https://ambulanta.example.test/"],
        "source_note": "name: from the website",
    }

    def test_a_row_at_a_drafts_address_fills_its_point_and_adds_no_place(self):
        """The register adds to the website draft, never a second copy of the place."""
        zagreb = row(county="Grad Zagreb", postcode="10000", town="Zagreb")
        result, drafts = registers.convert([zagreb], [self.DRAFT], CROATIA)
        self.assertEqual(result.records, [])
        self.assertEqual((drafts[0]["latitude"], drafts[0]["longitude"]), POINT)
        self.assertIn(zagreb.source_url, drafts[0]["sources"])
        self.assertIn("point from the register", drafts[0]["source_note"])
        again, drafts_again = registers.convert([zagreb], drafts, CROATIA)
        self.assertEqual(drafts_again, drafts)

    def test_the_oib_is_written_nowhere(self):
        """A practice's OIB may be its vet's own: no record or draft line holds it."""
        oib = "12345678901"
        elsewhere = row(oib=oib, number="102", street="Druga ulica", phone="031/555-0177")
        zagreb = row(oib=oib, county="Grad Zagreb", postcode="10000", town="Zagreb")
        # A line an earlier run wrote with the OIB is replaced, never kept.
        earlier = f'register: {zagreb.label}: "{zagreb.name}", OIB {oib}, phone "031/555-0101"'
        draft = {**self.DRAFT, "source_note": f"{self.DRAFT['source_note']}\n{earlier}"}
        result, drafts = registers.convert([elsewhere, zagreb], [draft], CROATIA)
        self.assertEqual(len(result.records), 1)
        self.assertEqual(drafts[0]["source_note"].count(f"register: {zagreb.label}: "), 1)
        for written in (*result.records, *drafts):
            text = json.dumps(written, ensure_ascii=False)
            self.assertNotIn(oib, text)
            self.assertNotIn("OIB", text)

    def test_an_address_of_one_draft_and_a_phone_of_another_is_reported(self):
        """A row that could be either of two places is attached to neither and not added."""
        zagreb = row(county="Grad Zagreb", postcode="10000", town="Zagreb", phone="031/555-0188")
        other = {**self.DRAFT, "key": "drugi-nacrt", "address": "Druga 1", "phone": "031/555-0188"}
        result, drafts = registers.convert([zagreb], [self.DRAFT, other], CROATIA)
        self.assertEqual(result.records, [])
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(drafts, [self.DRAFT, other])

    def test_rows_of_the_sluzbe_register_are_read_but_never_made_places(self):
        """Nobody has checked what "službe" are; none is offered as a vet."""
        result, _drafts = registers.convert([row(file_name=SLUZBE)], [], CROATIA)
        self.assertEqual(result.records, [])
        self.assertEqual(result.rows_read, {SLUZBE: 1})


class CountyTests(SimpleTestCase):
    def test_a_county_as_the_register_writes_it_has_its_code(self):
        """ "Osječko-Baranjska" and "Grad Zagreb" are the counties of the choices."""
        self.assertEqual(counties.code_for("Osječko-Baranjska"), "osjecko-baranjska")
        self.assertEqual(counties.code_for("Grad Zagreb"), "grad-zagreb")
        self.assertEqual(counties.code_for("Međimurska županija"), "medimurska")

    def test_text_that_is_no_county_is_refused(self):
        """A county is never guessed from a town or a typo."""
        with self.assertRaises(ValueError):
            counties.code_for("Zagreb")
