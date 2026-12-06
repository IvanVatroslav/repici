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

Figtree (Copyright 2022 The Figtree Project Authors), variable weight axis,
under the SIL Open Font License 1.1. Taken from the Fontsource npm package
`@fontsource-variable/figtree` 5.3.0, latin and latin-ext subsets, unmodified.
Full text: `static/fonts/OFL-figtree.txt`.

### Font for the share image (`reports/fonts/`)

Figtree (Copyright 2022 The Figtree Project Authors), variable weight axis,
under the SIL Open Font License 1.1, for drawing the share image with Pillow
(which cannot read woff2). `Figtree-wght.ttf` is `ofl/figtree/Figtree[wght].ttf`
from the `main` branch of the google/fonts GitHub repository, downloaded on
3 December 2026, unmodified, renamed only. Full text, as shipped with it:
`reports/fonts/OFL-figtree.txt`. It is not served to browsers.

### Home page photo (`static/img/`)

`hero-cat-1600.jpg` and `hero-cat-800.jpg` are "Gaspard the too big cat" by
Elsa Noblet (2017), from Wikimedia Commons, where the file page states
Creative Commons Zero, Public Domain Dedication (read on 3 December 2026):
https://commons.wikimedia.org/wiki/File:Gaspard_the_too_big_cat_(Unsplash).jpg
Mirrored left to right, resized and re-saved as JPEG.

## Model weights (downloaded, never committed)

`make models` downloads these into `.models/` (git-ignored). The URLs, pinned
to a repository revision, and the SHA-256 of each file are in
`adapters/vision.py`; the files are checked on download and on load. They
were read and verified on 2 December 2026.

- **RF-DETR Small, ONNX** (`rfdetr-small.onnx`, 114,448,791 bytes),
  detects the cat or dog to crop. From
  https://huggingface.co/open-noodle/rfdetr-small, revision
  2273529e3faaf306659186df6da4333bc2a763dc, file `detection/model.onnx`. The
  model card says it is an unmodified ONNX export of Roboflow's
  COCO-pretrained RF-DETR Small, licence Apache-2.0. Upstream,
  https://github.com/roboflow/rf-detr is Apache-2.0 (its LICENSE file), and
  its README states that RF-DETR Nano, Small, Medium and Large detection
  weights are Apache-2.0 (only Atto, Femto, Pico, XL and 2XL are under
  Roboflow's PML 1.0; none of those is used). Roboflow publishes no ONNX file
  itself; this export is by the open-noodle account (see below).
- **pet-recognition-base, ONNX** (`pet-recognition-base.onnx`, 348,108,213
  bytes), the 512-number embedding of the crop. From
  https://huggingface.co/open-noodle/pet-recognition-base, revision
  fa30eb7785ceb764d5c2840c4585fb89821be385, file `recognition/model.onnx`.
  Licence Apache-2.0 (model card). It is a frozen `facebook/dinov2-base`
  backbone (Apache-2.0 on its Hugging Face card; the DINOv2 GitHub repository
  is Apache-2.0) plus a linear projection that the card says was trained only
  on Dogs-World (CC0) and Cat Individual Images (CC BY), with DogFaceNet
  (CC BY) used for evaluation only.

The open-noodle account publishes these for its photo manager "Gallery"
(https://github.com/open-noodle/gallery), whose code is AGPL-3.0. None of
that code is used here: only the weight files, which are published
separately under Apache-2.0, are downloaded, and the pre- and
post-processing in `adapters/vision.py` was written from the input and
output description on the model cards.

## BDD test photos (`bdd/support/cc0/`)

Four real cat photos for the look-alike scenarios, resized to at most 800
pixels and re-saved as JPEG without metadata. Each photo page on Flickr
states "Public domain", linking to the CC0 1.0 Public Domain Dedication
(read on 2 December 2026):

- `myshinka-1.jpg`: "Myshinka 01", Jaroslav A. Polák (Kojotisko), taken
  28 October 2015, https://www.flickr.com/photos/98796230@N03/22363009999
- `myshinka-2.jpg`: "Canon EOS 30 - Myšinka (cat of my ex-wife) 2",
  Jaroslav A. Polák (Kojotisko), taken 10 January 2014,
  https://www.flickr.com/photos/98796230@N03/11967460974
- `myshinka-3.jpg`: "Myshinka 02", Jaroslav A. Polák (Kojotisko), taken
  28 October 2015, https://www.flickr.com/photos/98796230@N03/22560872871
- `tuffy-1.jpg`: "Miss Tuffy, my cat, 2013 01 28.JPG", Geo Swan
  (booledozer), taken 28 January 2013,
  https://www.flickr.com/photos/55289779@N00/8429982840

## Python dependencies (installed, not bundled)

Django (BSD-3-Clause), psycopg (LGPL-3.0), pgvector-python (MIT),
dj-database-url (BSD-2-Clause), Pillow (MIT-CMU), django-storages
(BSD-3-Clause), boto3 / botocore (Apache-2.0), WhiteNoise (MIT), gunicorn
(MIT), pillow-heif (BSD-3-Clause), segno (BSD-3-Clause, draws the QR code on
the printable poster), onnxruntime (MIT, runs the matching models on the
CPU) with its dependencies flatbuffers (Apache-2.0), protobuf
(BSD-3-Clause), packaging (Apache-2.0 or BSD-2-Clause) and numpy
(BSD-3-Clause, with bundled parts under 0BSD, MIT, Zlib and CC0-1.0, as its
PyPI metadata states), phonenumbers (Apache-2.0), django-localflavor
(BSD-3-Clause) with python-stdnum (LGPL-2.1-or-later), holidays (MIT, the
dates of Croatian public holidays for `places/opening.py`) with
python-dateutil (Apache-2.0 or BSD-3-Clause) and six (MIT). Pinned as
dependencies of the above (licences from the installed packages' metadata,
read on 5 December 2026): asgiref (BSD-3-Clause) and sqlparse (BSD) for
Django, jmespath (MIT), s3transfer (Apache-2.0) and urllib3 (MIT) for boto3.

Security headers and the admin login lockout (added 4 December 2026;
versions, licences and release dates read that day on pypi.org and in the
installed packages' licence files): django-csp 4.0 (BSD-3-Clause, Mozilla,
the Content-Security-Policy header), django-permissions-policy 4.34.0 (MIT,
Adam Johnson, the Permissions-Policy header), django-axes 9.1.0 (MIT,
Django Commons, the lockout).

Dev: ruff (MIT); pip-audit 2.10.1 (Apache-2.0, PyPA, `make audit`) with its
dependencies CacheControl, cyclonedx-python-lib, license-expression,
msgpack, py-serializable, requests, sortedcontainers and pip-api
(Apache-2.0), packaging (above), rich, platformdirs, tomli, tomli-w,
pip-requirements-parser, packageurl-python, filelock, markdown-it-py,
mdurl, pyparsing, charset-normalizer and pip (MIT), boolean.py and Pygments
(BSD-2-Clause), idna (BSD-3-Clause), certifi (MPL-2.0) and defusedxml
(PSF-2.0).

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

Draft places' points (`places/data/drafts.json`): © OpenStreetMap contributors, ODbL, looked up through Nominatim, except the five marked "point from the register" in their note (below).

### Veterinary organisations (`places/data/register-drafts.json`)

Upisnici veterinarskih organizacija (prakse, stanice, klinike, bolnice,
ambulante): Ministarstvo poljoprivrede, šumarstva i ribarstva, preuzeto 6.
12. 2026., pretvoreno i izmijenjeno. Sadrži informacije tijela javne vlasti
u skladu s Otvorenom dozvolom.

- Dataset "Veterinarstvo": https://data.gov.hr/ckan/dataset/upisnik-veterinarskih-sluzbi
- Licence (Otvorena dozvola): https://data.gov.hr/otvorena-dozvola

Converted by `manage.py convert_vet_registers`; the files, their SHA-256 and
every change to the data are in `places/data/REGISTER.md`. The vets pages
show the same credit wherever a place uses the register
(`places/templates/places/_register_credit.html`). The register also gave
points and sources to some of the Zagreb drafts in `places/data/drafts.json`.

### City district boundaries (`reports/data/zagreb_districts.geojson`)

Granice gradskih četvrti: Grad Zagreb, Registar prostornih jedinica (stanje
3. 2. 2025.), pretvoreno u GeoJSON i pojednostavljeno. Sadrži informacije
tijela javne vlasti u skladu s Otvorenom dozvolom.

- Dataset: https://data.gov.hr/ckan/en/dataset/gradske-cetvrti-prostorna-jedinica-mjesne-samouprave-za-podrucje-grada-zagreba
- Licence (Otvorena dozvola): https://data.gov.hr/otvorena-dozvola

Bundled and changed: reprojected from HTRS96/TM to WGS 84, simplified with a
3 m tolerance, attributes reduced to code and name. The steps are in
`reports/data/README.md`. The same credit is shown on the privacy page.
The licence was read on 4 December 2026; the portal's record of the dataset
was last changed on 15 April 2026, the data itself is dated 3 February 2025.
