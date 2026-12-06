# The Ministry of Agriculture's registers of veterinary organisations

`register-drafts.json` is written by `manage.py convert_vet_registers
<folder>` (`places/registers.py`) from six XLSX files. The same run adds the
register as a further source to the Zagreb drafts in `drafts.json` that are
register rows. The XLSX files are not committed.

## Source

- Dataset: "Veterinarstvo", data.gov.hr,
  https://data.gov.hr/ckan/dataset/upisnik-veterinarskih-sluzbi
- Publisher: Ministarstvo poljoprivrede, šumarstva i ribarstva (the files'
  own heading).
- Licence: Otvorena dozvola (Open Licence of the Republic of Croatia). Its
  conditions: name the source, link the dataset, mark the changes. The vets
  pages do all three wherever a place uses the register
  (`places/templates/places/_register_credit.html`), and so does
  `THIRD_PARTY_NOTICES.md`.
- Downloaded on 2026-12-06. The versions written in the files: 25.2.2026
  (prakse, ambulante) and 26.2.2026 (službe, stanice, klinike, bolnice).

| File | Bytes | SHA-256 | Used |
| --- | --- | --- | --- |
| `01_2026_upisnik-veterinarskih-slubi.xlsx` | 21020 | `5f9e079de3f12a0fa747ac66d357ca4663706da474d0b7130e7035f31c30a944` | no |
| `02_2026_upisnik-veterinarskih-praksi.xlsx` | 40645 | `0e6551ec79ba70ce35e0d710c1a70e01d71a92a76dbd67fd8eb9f16160183827` | yes |
| `03_2026_upisnik-veterinarskih-stanica.xlsx` | 21289 | `55f0f90b3c885f17733c43e552272eac8fd4ea4d6684164e4ef38efe7364dd04` | yes |
| `04_2026_upisnik-veterinarskih-klinika.xlsx` | 11969 | `202abda299597770c1c292f18fd9699e3ecee6d4f6491a387ec01dc80723dbab` | yes |
| `05_2026_upisnik-veterinarskih-bolnica.xlsx` | 11569 | `ec2f8a43e5f4bc329c52a304a4e87f86181d96833664301460a01602899f7017` | yes |
| `06_2026_upisnik-veterinarskih-ambulanti.xlsx` | 66330 | `7cfe7654e8067b7334d1482026a2f9ee75acc025c44047bc961a6a9db7b795f3` | yes |

The converter refuses a file whose size or SHA-256 differs from this table
(`places/registers.py`, `DOWNLOADS`): a new download gets its own entry and
date. Rows read: službe 70, prakse 178, stanice 56, klinike 4, bolnice 3,
ambulante 366 (677).

## What the converter changes

Everything else is copied as the register wrote it, capitals included.

- Left out: the whole "službe" register (nobody has checked what these
  are); rows whose phone cell has no Croatian number the site accepts (35);
  practices the register marks "Aktivna: Ne" (none in this download).
- The e-mail column is never read. The OIB is read to match rows and is
  stored nowhere: a practice's OIB may be its vet's own. The file, the row
  and the register's "Br." are the provenance.
- Address: street and house number, then postcode and town, joined as
  "Street 1, 10000 Town".
- Phone: the cell is split at ";", "," and line breaks, each part read with
  libphonenumber (`contacts/phones.py`). The phone is the first Croatian
  number the site accepts, in its stored form (E.164); every other number
  stays in `source_note` as written. A part with digits that belong to no
  number gives no number. A 060 or other special-tariff number is never the
  phone.
- Point: a decimal comma is read as a point. A point outside
  `PLACES_AREA_BBOX` or one that cannot be read is left out, with the
  reason in `source_note` (2: a longitude of 1.335758, and "18,.0974...").
- Website: the first address of the cell; "http://" put before a bare host
  name; text that is not a web address is not stored. Each change is in
  `source_note`.
- County: the register's text as one of the 21 choices
  (`places/counties.py`); text that is no county stops the conversion.
- One place once: rows at the same address (postcode and street, compared
  without case, diacritics, punctuation, "ul", "ulica" and "cesta") with
  the same OIB or a phone number in common are one record. The first row
  (klinike, bolnice, ambulante, prakse, stanice, then row order) gives the
  name and address; the first that has them gives the phone, the website
  and the point. 545 rows made 464 records; 81 rows were merged.
- A row that is one of the 21 Zagreb drafts (same street and house number,
  or a phone number in common; two by the review's match of name and
  street) is not added again: the draft gains the row as a source and a
  `register:` line in its note, and a null point is filled from the row,
  marked "point from the register". 26 rows matched 19 drafts; 5 drafts got
  their point this way. One row whose address is one draft's and whose
  phone is another's was neither added nor attached (prakse row 166, Br.
  863).
- The file holds one place per line; its keys are "register-<register>-<Br.>".
- Every record: unpublished, no hours, never round the clock, `kind`
  "vet", `known_from` "register", `sources` the dataset page with the file
  and row after "#", `source_read_on` the day of the download, and a note
  that names every row it came from.
