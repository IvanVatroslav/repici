"""The Ministry of Agriculture's registers of veterinary organisations, read
into draft places (``manage.py convert_vet_registers``, places/data/REGISTER.md).

The registers are six XLSX files of the data.gov.hr dataset "Veterinarstvo"
(Otvorena dozvola: name the source, link the dataset, mark the changes).
They are read here with the standard library only, as untrusted files:
nothing in them is run, their size unpacked is capped, and only files whose
SHA-256 is listed in ``DOWNLOADS`` are read at all, so the day of the
download written into every record is always the day that file came.

Every value is copied as the register wrote it, apart from the changes
listed below, each with a unit test (places/tests/test_registers.py):

* the phone: the first number in the cell that the site accepts, in the
  stored E.164 form; the other numbers go to the note as written. A cell
  with digits that no number accounts for is not read at all;
* the website: the first address in the cell, with "http://" put before a
  bare host name; anything else goes to the note;
* the point: kept only inside the area the site covers, else left out with
  the reason in the note;
* the address: street, house number, postcode and town joined into one line;
* rows that are the same place become one record that names every row.

Nothing is guessed: no hours, never round the clock, no county, phone or
point that the register does not give. The e-mail column is never read.
Pure: bytes and values in, values out; no database, no settings.
"""

import hashlib
import io
import math
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date
from xml.etree import ElementTree

import phonenumbers
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from contacts import phones

from . import counties

DATASET_URL = "https://data.gov.hr/ckan/dataset/upisnik-veterinarskih-sluzbi"
KNOWN_FROM_REGISTER = "register"
KNOWN_FROM_WEBSITE = "website"
ZAGREB = "grad-zagreb"
# A spreadsheet column's letters are a number in base 26, A to Z.
COLUMN_LETTERS = 26


@dataclass(frozen=True)
class Download:
    """One register file as it was downloaded."""

    slug: str
    sha256: str
    size: int
    downloaded_on: date
    # False: read and counted, but no place is made from it (REGISTER.md).
    is_used: bool = True


DAY_OF_DOWNLOAD = date(2026, 12, 6)
# The versions written in the files (REGISTER.md): the credit says how old the data is.
FILE_VERSIONS = (date(2026, 2, 25), date(2026, 2, 26))
# The order is also the order in which rows of one place give the record its
# name, phone and point: clinics and hospitals first, the legal entity last.
DOWNLOADS = {
    "04_2026_upisnik-veterinarskih-klinika.xlsx": Download(
        "klinika",
        "202abda299597770c1c292f18fd9699e3ecee6d4f6491a387ec01dc80723dbab",
        11969,
        DAY_OF_DOWNLOAD,
    ),
    "05_2026_upisnik-veterinarskih-bolnica.xlsx": Download(
        "bolnica",
        "ec2f8a43e5f4bc329c52a304a4e87f86181d96833664301460a01602899f7017",
        11569,
        DAY_OF_DOWNLOAD,
    ),
    "06_2026_upisnik-veterinarskih-ambulanti.xlsx": Download(
        "ambulanta",
        "7cfe7654e8067b7334d1482026a2f9ee75acc025c44047bc961a6a9db7b795f3",
        66330,
        DAY_OF_DOWNLOAD,
    ),
    "02_2026_upisnik-veterinarskih-praksi.xlsx": Download(
        "praksa",
        "0e6551ec79ba70ce35e0d710c1a70e01d71a92a76dbd67fd8eb9f16160183827",
        40645,
        DAY_OF_DOWNLOAD,
    ),
    "03_2026_upisnik-veterinarskih-stanica.xlsx": Download(
        "stanica",
        "55f0f90b3c885f17733c43e552272eac8fd4ea4d6684164e4ef38efe7364dd04",
        21289,
        DAY_OF_DOWNLOAD,
    ),
    # "Službe" are left out: nobody has checked what they are (NEEDS_OWNER.md).
    "01_2026_upisnik-veterinarskih-slubi.xlsx": Download(
        "sluzba",
        "5f9e079de3f12a0fa747ac66d357ca4663706da474d0b7130e7035f31c30a944",
        21020,
        DAY_OF_DOWNLOAD,
        is_used=False,
    ),
}
FILE_ORDER = {name: index for index, name in enumerate(DOWNLOADS)}

# Rows that are one of the Zagreb drafts (places/data/drafts.json) although
# neither their address nor any phone number matches the draft: the review
# of 6 December 2026 matched them by name and street ("Kozarčeva 38" is
# "Ul. Josipa Kozarca 38", "Kraljevićeva 20" is "Ulica Miroslava Kraljevića 20").
SAME_PLACE_AS_DRAFT = {
    ("02_2026_upisnik-veterinarskih-praksi.xlsx", "389"): "vet-iva",
    ("02_2026_upisnik-veterinarskih-praksi.xlsx", "504"): "lunimirvet",
}
# What else is known about a row, from the review of 6 December 2026.
ROW_NOTES = {
    ("04_2026_upisnik-veterinarskih-klinika.xlsx", "710"): (
        "The review of the Zagreb drafts (6 December 2026) found that "
        "klinika-kreszinger.com redirects to https://vetti-buba.hr/ and that Buba's "
        'home page says the Kreszinger team joined Buba "Od 1. srpnja": this '
        "clinic may no longer be at this address. Ask before publishing."
    ),
}

MAX_UNPACKED_BYTES = 20_000_000
SPREADSHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS = {"m": SPREADSHEET}
RELATIONSHIP_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
PACKAGE = {"r": "http://schemas.openxmlformats.org/package/2006/relationships"}
CELL_REFERENCE = re.compile(r"^([A-Z]{1,3})(\d+)\Z")

# The header of each column, folded, and the field it fills. "Kontakt mail"
# is known and never read: the site does not store e-mail addresses.
COLUMNS = {
    "br./no.": "number",
    "br.no.": "number",
    "br.": "number",
    "naziv": "name",
    "oib": "oib",
    "aktivna": "active",
    "vrsta organizacije": "type",
    "ulica": "street",
    "kucni broj": "house_number",
    "postanski broj": "postcode",
    "grad": "town",
    "zupanija": "county",
    "kontakt telefon": "phone",
    "web adresa": "website",
    "latitude": "latitude",
    "longitude": "longitude",
}
IGNORED_COLUMNS = {"kontakt mail", "ovlastena"}
REQUIRED_FIELDS = {"number", "name", "oib", "street", "house_number", "postcode", "town"}
REQUIRED_FIELDS |= {"county", "phone", "website", "latitude", "longitude"}

# Words of an address that people write or leave out ("Ul. Jurja Šižgorića",
# "Jelkovečka cesta 2"), dropped before two addresses are compared.
ADDRESS_FILLER = {"ul", "ulica", "cesta"}
OIB_DIGITS = 11
WEBSITE_MAX_LENGTH = 200
WEBSITE_SEPARATORS = re.compile(r"[\s;,]+")
WRITTEN_NUMBER_SEPARATORS = re.compile(r"[;,\n]")
BARE_HOST = re.compile(r"^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?\Z", re.IGNORECASE)


class RegisterError(ValueError):
    """A register file that cannot be read as the converter expects."""


@dataclass(frozen=True)
class RegisterRow:
    """One row of a register, every value as written (the e-mail left out)."""

    file_name: str
    row_number: int
    number: str
    name: str
    oib: str
    active: str
    type: str
    street: str
    house_number: str
    postcode: str
    town: str
    county: str
    phone: str
    website: str
    latitude: str
    longitude: str

    @property
    def reference(self) -> tuple[str, str]:
        return (self.file_name, self.number)

    @property
    def source_url(self) -> str:
        """The dataset page, with the file and the row after "#"."""
        return f"{DATASET_URL}#{self.file_name},row={self.row_number}"

    @property
    def label(self) -> str:
        return f"{self.file_name} row {self.row_number} (Br. {self.number})"


@dataclass(frozen=True)
class PhoneCell:
    # The first number the site accepts, E.164; "" when there is none.
    phone: str
    # Every number found in the cell, E.164, for comparing places.
    numbers: frozenset[str]
    # The other numbers, as written.
    others: tuple[str, ...]


@dataclass
class Conversion:
    """What a conversion made, and everything it left out and why."""

    records: list[dict] = field(default_factory=list)
    rows_read: dict[str, int] = field(default_factory=dict)
    dropped: list[tuple[str, str]] = field(default_factory=list)
    merged_rows: int = 0
    points_dropped: list[str] = field(default_factory=list)
    drafts_matched: dict[str, list[str]] = field(default_factory=dict)
    conflicts: list[str] = field(default_factory=list)


# --- Reading the files ---------------------------------------------------------


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_download(file_name: str, data: bytes) -> Download:
    """The listed download this file is, or RegisterError: a file whose
    bytes differ is another download and needs its own entry and date."""
    download = DOWNLOADS.get(file_name)
    if download is None:
        raise RegisterError(f"{file_name} is not one of the listed register files")
    if len(data) != download.size or sha256(data) != download.sha256:
        raise RegisterError(
            f"{file_name} is not the file downloaded on {download.downloaded_on}: "
            "its size or SHA-256 differs (list the new download in places/registers.py)"
        )
    return download


def _column_index(letters: str) -> int:
    index = 0
    for letter in letters:
        index = index * COLUMN_LETTERS + ord(letter) - ord("A") + 1
    return index - 1


def _text_of(element) -> str:
    """The text of a string item: its own <t> and those of its runs, never
    the phonetic hints (<rPh>)."""
    parts = [t.text or "" for t in element.findall("m:t", NS)]
    parts += [t.text or "" for t in element.findall("m:r/m:t", NS)]
    return "".join(parts)


def _parse(xml: bytes) -> ElementTree.Element:
    # The command checks each file's SHA-256 against DOWNLOADS before this;
    # ElementTree resolves no external entity, and expat from 2.4.1 refuses
    # entity expansion attacks. defusedxml is not a dependency of the app.
    return ElementTree.fromstring(xml)  # noqa: S314 (see the comment above)


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = _parse(archive.read("xl/sharedStrings.xml"))
    return [_text_of(item) for item in root.findall("m:si", NS)]


def _only_sheet(archive: zipfile.ZipFile) -> str:
    book = _parse(archive.read("xl/workbook.xml"))
    sheets = book.findall("m:sheets/m:sheet", NS)
    if len(sheets) != 1:
        raise RegisterError(f"expected one sheet, found {len(sheets)}")
    relations = _parse(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {
        relation.get("Id"): relation.get("Target")
        for relation in relations.findall("r:Relationship", PACKAGE)
    }
    target = targets[sheets[0].get(RELATIONSHIP_ID)]
    return target.lstrip("/") if target.startswith("/") else f"xl/{target}"


def _cell_text(cell, strings: list[str]) -> str:
    kind = cell.get("t", "n")
    if kind == "inlineStr":
        inline = cell.find("m:is", NS)
        return _text_of(inline) if inline is not None else ""
    value = cell.find("m:v", NS)
    if value is None or value.text is None:
        return ""
    if kind == "s":
        return strings[int(value.text)]
    return value.text


def read_cells(data: bytes) -> list[tuple[int, dict[int, str]]]:
    """Every non-empty row of the workbook's one sheet: (row number, {column
    index: text}), each text stripped."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(member.file_size for member in archive.infolist()) > MAX_UNPACKED_BYTES:
            raise RegisterError("the file unpacks to more than the converter reads")
        strings = _shared_strings(archive)
        root = _parse(archive.read(_only_sheet(archive)))
    rows = []
    for row in root.iter(f"{{{SPREADSHEET}}}row"):
        cells = {}
        for cell in row.findall("m:c", NS):
            match = CELL_REFERENCE.match(cell.get("r") or "")
            if match is None:
                raise RegisterError(f"a cell without a reference in row {row.get('r')}")
            text = _cell_text(cell, strings).strip()
            if text:
                cells[_column_index(match.group(1))] = text
        if cells:
            rows.append((int(row.get("r")), cells))
    return rows


def _header_fields(cells: dict[int, str]) -> dict[int, str]:
    by_column = {}
    for column, text in cells.items():
        header = counties.fold(" ".join(text.split()))
        if header in IGNORED_COLUMNS:
            continue
        if header not in COLUMNS:
            raise RegisterError(f"unknown column {text!r}")
        by_column[column] = COLUMNS[header]
    missing = REQUIRED_FIELDS - set(by_column.values())
    if missing:
        raise RegisterError(f"missing columns: {', '.join(sorted(missing))}")
    return by_column


def _is_header(cells: dict[int, str]) -> bool:
    texts = [counties.fold(text) for text in cells.values()]
    return bool(texts) and texts[0].startswith("br") and "naziv" in texts


def register_rows(file_name: str, data: bytes) -> list[RegisterRow]:
    """The data rows of one register file, below its header row."""
    rows = read_cells(data)
    starts = [index for index, (_number, cells) in enumerate(rows) if _is_header(cells)]
    if len(starts) != 1:
        raise RegisterError(f"{file_name}: expected one header row, found {len(starts)}")
    header = _header_fields(rows[starts[0]][1])
    found = []
    for row_number, cells in rows[starts[0] + 1 :]:
        values = dict.fromkeys(COLUMNS.values(), "")
        for column, text in cells.items():
            if column in header:
                values[header[column]] = text
        found.append(RegisterRow(file_name=file_name, row_number=row_number, **values))
    return found


# --- Values ---------------------------------------------------------------------


def _numbers_in(part: str) -> list[str] | None:
    """The numbers written in one part of a cell, as written; None when a
    digit of the part belongs to none of them ("01/3883-403 091/633-8896"
    is two numbers, "051/703-060 091/603" cannot be read)."""
    matches = list(
        phonenumbers.PhoneNumberMatcher(
            part, phones.DEFAULT_REGION, leniency=phonenumbers.Leniency.VALID
        )
    )
    leftover = part
    for match in reversed(matches):
        leftover = leftover[: match.start] + leftover[match.end :]
    if any(character.isdigit() for character in leftover):
        return None
    return [match.raw_string for match in matches]


def _croatian_e164(written: str) -> str:
    """The stored form of a number the site accepts that is Croatian, else ""."""
    number = phones.parse(written)
    if number is None or phonenumbers.region_code_for_number(number) != phones.DEFAULT_REGION:
        return ""
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def phone_cell(written: str) -> PhoneCell:
    """The numbers of a "Kontakt telefon" cell, split at ";" and ",". The
    phone is the first Croatian number the site accepts (contacts.phones);
    every other part of the cell is kept as written. A part with digits that
    belong to no number gives no number at all."""
    found = []
    for part in (part.strip() for part in WRITTEN_NUMBER_SEPARATORS.split(written)):
        if part:
            numbers = _numbers_in(part)
            found += [(number, _croatian_e164(number)) for number in numbers or []]
            if numbers is None:
                found.append((part, ""))
    phone = next((stored for _written, stored in found if stored), "")
    first = next((index for index, (_w, stored) in enumerate(found) if stored), None)
    others = tuple(text for index, (text, _s) in enumerate(found) if index != first)
    return PhoneCell(phone, frozenset(stored for _w, stored in found if stored), others)


def coordinate(written: str) -> float | None:
    """A coordinate written with a decimal point or a decimal comma; None
    when it is not one number."""
    text = written.strip()
    if "," in text and "." in text:
        return None
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def point(latitude: str, longitude: str, bbox) -> tuple[tuple[float, float] | None, str]:
    """(latitude, longitude) inside ``bbox`` (south, west, north, east), or
    None with the reason. No point and no reason when the register gives none."""
    if not latitude and not longitude:
        return None, ""
    written = f"latitude {latitude or '(empty)'}, longitude {longitude or '(empty)'}"
    if not latitude or not longitude:
        return None, f"only one coordinate in the register ({written})"
    values = coordinate(latitude), coordinate(longitude)
    if None in values:
        return None, f"the coordinates cannot be read ({written})"
    south, west, north, east = bbox
    if not (south <= values[0] <= north and west <= values[1] <= east):
        return None, f"the point is outside the area this site covers ({written})"
    return values, ""


def website(written: str) -> tuple[str, str]:
    """(the address to store, a note). The first address of the cell, with
    "http://" before a bare host name; "" and the reason when it is not a
    web address the site can link."""
    parts = [part for part in WEBSITE_SEPARATORS.split(written.strip()) if part]
    if not parts:
        return "", ""
    first = parts[0]
    notes = []
    if not first.lower().startswith(("http://", "https://")) and BARE_HOST.match(first):
        first = f"http://{first}"
        notes.append('"http://" put before it')
    try:
        URLValidator(schemes=["http", "https"])(first)
    except ValidationError:
        return "", f"website as written: {written!r}, not a web address the site can link"
    if len(first) > WEBSITE_MAX_LENGTH:
        return "", f"website as written: {written!r}, longer than the site stores"
    if len(parts) > 1:
        notes.append("only the first address stored")
    note = f"website as written: {written!r}, {', '.join(notes)}" if notes else ""
    return first, note


def address(row: RegisterRow) -> str:
    """Street and house number, then postcode and town: "Riječka 10, 10000 Zagreb"."""
    street = " ".join(part for part in (row.street, row.house_number) if part)
    town = " ".join(part for part in (row.postcode, row.town) if part)
    return ", ".join(part for part in (street, town) if part)


def street_key(text: str) -> str:
    """A street and house number as compared: folded, without punctuation
    and without the words people write or leave out ("Ul.", "ulica", "cesta")."""
    words = re.sub(r"[^a-z0-9]+", " ", counties.fold(text)).split()
    return " ".join(word for word in words if word not in ADDRESS_FILLER)


def address_key(row: RegisterRow) -> tuple[str, str]:
    """Where a row is: its postcode (or town) and its street key."""
    return (
        street_key(row.postcode or row.town),
        street_key(f"{row.street} {row.house_number}"),
    )


def is_oib(text: str) -> bool:
    return len(text) == OIB_DIGITS and text.isdigit()


# --- Rows into places ------------------------------------------------------------


def _find(parents: list[int], index: int) -> int:
    while parents[index] != index:
        parents[index] = parents[parents[index]]
        index = parents[index]
    return index


def same_place_groups(rows: list[RegisterRow]) -> list[list[RegisterRow]]:
    """Rows that are one place, together: the same OIB and address, or the
    same address and a phone number in common. In register order."""
    parents = list(range(len(rows)))
    numbers = [phone_cell(row.phone).numbers for row in rows]
    for first in range(len(rows)):
        for second in range(first + 1, len(rows)):
            a, b = rows[first], rows[second]
            if address_key(a) != address_key(b) or not address_key(a)[1]:
                continue
            same_oib = is_oib(a.oib) and a.oib == b.oib
            if same_oib or numbers[first] & numbers[second]:
                parents[_find(parents, second)] = _find(parents, first)
    groups: dict[int, list[RegisterRow]] = {}
    for index, row in enumerate(rows):
        groups.setdefault(_find(parents, index), []).append(row)
    return list(groups.values())


def draft_for(group: list[RegisterRow], drafts: list[dict]) -> tuple[str | None, str]:
    """(the key of the Zagreb draft this place is, or None; a conflict to
    report, or ""). The same street and house number, or a phone number in
    common; an address that points to one draft and numbers that point to
    another is reported, never resolved."""
    for row in group:
        if row.reference in SAME_PLACE_AS_DRAFT:
            return SAME_PLACE_AS_DRAFT[row.reference], ""
    # The Zagreb drafts are all in the City of Zagreb.
    if any(counties.code_for(row.county) != ZAGREB for row in group):
        return None, ""
    streets = {street_key(f"{row.street} {row.house_number}") for row in group}
    numbers = frozenset().union(*(phone_cell(row.phone).numbers for row in group))
    by_address = [d["key"] for d in drafts if street_key(d["address"].split(",")[0]) in streets]
    by_phone = [d["key"] for d in drafts if _croatian_e164(d["phone"]) in numbers]
    labels = ", ".join(row.label for row in group)
    if len(by_address) > 1:
        return None, f"{labels}: the address is that of several drafts ({', '.join(by_address)})"
    if by_address:
        if by_phone and by_address[0] not in by_phone:
            return None, (
                f"{labels}: the address is that of {by_address[0]}, "
                f"a phone number that of {', '.join(by_phone)}"
            )
        return by_address[0], ""
    if len(by_phone) > 1:
        return None, f"{labels}: a phone number is that of several drafts ({', '.join(by_phone)})"
    return (by_phone[0], "") if by_phone else (None, "")


def _row_line(row: RegisterRow) -> str:
    # No OIB: it is read only to match rows. A practice's OIB may be its vet's
    # own, and the data files are in a public repository (REGISTER.md).
    details = [f'"{row.name}"', f'address "{address(row)}"']
    if row.type:
        details.append(f'type "{row.type}"')
    if row.active:
        details.append(f'active "{row.active}"')
    details.append(f'phone "{row.phone or "(empty)"}"')
    note = ROW_NOTES.get(row.reference)
    return f"{row.label}: {', '.join(details)}" + (f". {note}" if note else "")


def record_from(group: list[RegisterRow], bbox) -> tuple[dict | None, str, list[str]]:
    """(one draft record from the rows of one place, or None; why not; the
    points left out). The first row in DOWNLOADS order gives the name and
    the address; the first that has them gives the phone, website and point."""
    rows = sorted(group, key=lambda row: (FILE_ORDER[row.file_name], row.row_number))
    first = rows[0]
    if not first.name:
        return None, "no name", []
    if not address(first):
        return None, "no address", []
    county_codes = {counties.code_for(row.county) for row in rows if row.county}
    if not county_codes:
        return None, "no county", []
    if len(county_codes) > 1:
        return None, f"rows in different counties ({', '.join(sorted(county_codes))})", []
    phone_rows = [(row, phone_cell(row.phone)) for row in rows]
    phone_row, cell = next(((row, cell) for row, cell in phone_rows if cell.phone), (None, None))
    if phone_row is None:
        return None, "no phone number the site accepts", []
    lines = [
        "Known only from the register: the Ministry of Agriculture's register of "
        'veterinary organisations, data.gov.hr dataset "Veterinarstvo", downloaded '
        f"{DOWNLOADS[first.file_name].downloaded_on.isoformat()}. Nobody has phoned this "
        "place or read its own website."
    ]
    lines += [_row_line(row) for row in rows]
    lines.append(f'phone: from {phone_row.label}, as written "{phone_row.phone}"')
    if cell.others:
        lines.append(f"other numbers in that cell: {'; '.join(cell.others)}")
    chosen_point, dropped = None, []
    for row in rows:
        found, reason = point(row.latitude, row.longitude, bbox)
        if reason:
            dropped.append(f"{row.label}: {reason}")
        elif found and chosen_point is None:
            chosen_point = found
            lines.append(f"point: from {row.label}")
    lines += [f"point left out, {reason}" for reason in dropped]
    if chosen_point is None:
        lines.append("point: none; enter it in the admin before publishing")
    chosen_website = ""
    for row in rows:
        found, note = website(row.website)
        if note:
            lines.append(f"{row.label}: {note}")
        if found and not chosen_website:
            chosen_website = found
    lines.append("hours: the register gives none")
    record = {
        # "register-" rather than "upisnik-": gitleaks reads "upisnik-bolnica-383"
        # after "key" as a generic API key, and the commit hook refuses it.
        "key": f"register-{DOWNLOADS[first.file_name].slug}-{first.number or first.row_number}",
        "name": first.name,
        "kind": "vet",
        "address": address(first),
        "county": county_codes.pop(),
        "latitude": chosen_point[0] if chosen_point else None,
        "longitude": chosen_point[1] if chosen_point else None,
        "phone": cell.phone,
        "website": chosen_website,
        "is_round_the_clock": False,
        "holiday_rule": None,
        "hours": [],
        "sources": [row.source_url for row in rows],
        "source_read_on": DOWNLOADS[first.file_name].downloaded_on.isoformat(),
        "source_note": "\n".join(lines),
        "known_from": KNOWN_FROM_REGISTER,
    }
    return record, "", dropped


def add_register_to_draft(draft: dict, group: list[RegisterRow], bbox) -> dict:
    """The Zagreb draft with these rows as a further source; its null point
    filled from them, said in its note. Running it twice changes nothing."""
    rows = sorted(group, key=lambda row: (FILE_ORDER[row.file_name], row.row_number))
    updated = dict(draft)
    updated["sources"] = list(draft["sources"])
    for row in rows:
        if row.source_url not in updated["sources"]:
            updated["sources"].append(row.source_url)
    note_lines = draft["source_note"].split("\n")
    for row in rows:
        # A row's line written by an earlier run is replaced, not kept beside
        # the new one (the runs before 6 December 2026 evening wrote the OIB).
        line = f"register: {_row_line(row)}"
        earlier = [
            i for i, kept in enumerate(note_lines) if kept.startswith(f"register: {row.label}: ")
        ]
        if earlier:
            note_lines[earlier[0]] = line
            note_lines = [kept for i, kept in enumerate(note_lines) if i not in earlier[1:]]
        else:
            note_lines.append(line)
    if draft["latitude"] is None and draft["longitude"] is None:
        for row in rows:
            found, _reason = point(row.latitude, row.longitude, bbox)
            if found:
                updated["latitude"], updated["longitude"] = found
                note_lines.append(
                    f'point from the register: {row.label}, given for "{address(row)}"'
                )
                break
    updated["source_note"] = "\n".join(note_lines)
    return updated


def convert(rows: list[RegisterRow], drafts: list[dict], bbox) -> tuple[Conversion, list[dict]]:
    """Register rows into draft records, and the Zagreb drafts with the
    register added where a row is one of them. Inactive practices are left
    out (the register's own "Aktivna: Ne")."""
    result = Conversion()
    for row in rows:
        result.rows_read[row.file_name] = result.rows_read.get(row.file_name, 0) + 1
    used = []
    for row in rows:
        if not DOWNLOADS[row.file_name].is_used:
            result.dropped.append((row.label, "a register the converter leaves out (službe)"))
        elif counties.fold(row.active) == "ne":
            result.dropped.append((row.label, 'not active ("Aktivna: Ne")'))
        else:
            used.append(row)
    drafts_by_key = {draft["key"]: dict(draft) for draft in drafts}
    for group in same_place_groups(used):
        result.merged_rows += len(group) - 1
        key, conflict = draft_for(group, drafts)
        if conflict:
            result.conflicts.append(conflict)
            continue
        if key is not None:
            drafts_by_key[key] = add_register_to_draft(drafts_by_key[key], group, bbox)
            result.drafts_matched.setdefault(key, []).extend(row.label for row in group)
            continue
        record, reason, dropped_points = record_from(group, bbox)
        result.points_dropped.extend(dropped_points)
        if record is None:
            result.dropped.extend((row.label, reason) for row in group)
            continue
        result.records.append(record)
    keys = [record["key"] for record in result.records]
    if len(keys) != len(set(keys)):
        raise RegisterError("two records got the same key")
    return result, [drafts_by_key[draft["key"]] for draft in drafts]
