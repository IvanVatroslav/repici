# Third-party notices

## Code adapted from other projects

None. No source code was copied or adapted from other repositories.

Some ideas were reimplemented independently, in our own words and code:

- Anonymous ownership cookie with the owner marker kept out of public
  output: idea from Cstrp/LostPets (MIT). See `reports/ownership.py`.
- Privacy by construction (contact data unreachable from report code): idea
  from j0yen/homeward (MIT OR Apache-2.0). See `contacts/models.py`,
  `reports/public.py`.
- Lost / found / spotted types, a canonical match-pair table and the need for
  permanent ("sticky") dismissals: ideas from the review of
  the-dot-squad/unlostpaws (AGPL-3.0). No code from that project was used.

If code is ever adapted from j0yen/homeward or Cstrp/LostPets, add an
attribution comment at the top of the adapted code and an entry here with the
source path, commit and license text. Do not copy code from AGPL projects or
from repositories without a license.

## Bundled assets

### Leaflet 1.9.4 (`static/vendor/leaflet/`)

BSD 2-Clause License. Copyright (c) 2010-2023, Volodymyr Agafonkin;
Copyright (c) 2010-2011, CloudMade. Full text: `static/vendor/leaflet/LICENSE`.

### Fonts (`static/fonts/`)

Lexend (Copyright 2019 The Lexend Project Authors), variable weight axis,
under the SIL Open Font License 1.1. Taken from the Fontsource npm package
`@fontsource-variable/lexend` 5.3.0, latin and latin-ext subsets, unmodified.
Full text: `static/fonts/OFL-lexend.txt`.

### Font for the share image (`reports/fonts/`)

Lexend (Copyright 2019 The Lexend Project Authors), variable weight axis,
under the SIL Open Font License 1.1, for drawing the share image with Pillow
(which cannot read woff2). `Lexend-wght.ttf` is `ofl/lexend/Lexend[wght].ttf`
from the google/fonts GitHub repository (last changed there in commit
beda156f5a2abc96ec52442f60bb1ab4d122e38d), unmodified, renamed only. Full
text, as shipped with it: `reports/fonts/OFL-lexend.txt`. It is not served to
browsers.

## Python dependencies (installed, not bundled)

Django (BSD-3-Clause), psycopg (LGPL-3.0), pgvector-python (MIT),
dj-database-url (BSD-2-Clause), Pillow (MIT-CMU), django-storages
(BSD-3-Clause), boto3 / botocore (Apache-2.0), WhiteNoise (MIT), gunicorn
(MIT), pillow-heif (BSD-3-Clause), segno (BSD-3-Clause, draws the QR code on
the printable poster). Dev: ruff (MIT).

BDD suite only (`requirements-bdd.txt`, never in the app image): behave
(BSD-2-Clause), Playwright for Python (Apache-2.0), aiosmtpd (Apache-2.0),
atpublic (Apache-2.0), attrs (MIT), parse (MIT), parse-type (MIT),
cucumber-tag-expressions (MIT), cucumber-expressions (MIT), colorama
(BSD-3-Clause), greenlet (MIT and PSF-2.0), six (MIT), waitress (ZPL-2.1,
Windows only, the web server `bdd/run.py` starts there), plus Pillow and
pillow-heif (above) to generate test photos and segno (above) to check the
poster's QR code. The suite drives an installed
Google Chrome (its own license, installed separately) or the Chromium that
`playwright install chromium` downloads (BSD-3-Clause and bundled third-party
licenses). No browser is stored in the repository.

pillow-heif's binary wheels bundle native libraries under their own
licenses: libheif (LGPL-3.0), libde265 (LGPL-3.0) and the x265 HEVC encoder
(GPL-2.0). The site only decodes HEIC, but the encoder ships inside the
wheel. Running the site as a service does not distribute them; publishing a
built container image does, so check the obligations (license texts and
source offers, see `LICENSES_bundled.txt` in the wheel) before publishing an
image.

## Data

Map tiles: © OpenStreetMap contributors, ODbL. Attribution is shown on every
map (`MAP_TILE_ATTRIBUTION`).
