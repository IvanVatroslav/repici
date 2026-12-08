# Decisions and why

This records the decisions made before and during the first builds, with the
reasoning, so a new contributor does not have to rediscover them. It
summarises a research review done on 30 November 2026. Figures quoted here
come from that review and should be re-checked before being repeated in
public.

## What the product is for

Help lost pets in Zagreb get home, cats first. Later phases reuse the same
data model: an emergency "my pet is sick, what do I do" page, a found-stray
and foster-home flow, a vet price comparison, and adoption.

The site only introduces people to each other. It never places an animal and
never handles money.

## Lead with the search, not with the AI

The strongest evidence found was about how lost cats are actually recovered:
most are found close to where they went missing (the main study put three
quarters within about 500 m), mostly in the first week, and mostly by people
physically searching. So the features that matter most are a clear
"first 7 days" search plan shown right after posting, alerts to people
nearby, and a poster with a QR code. Photo matching helps only once there are
enough reports, and it should be presented as "look-alikes nearby" for a
person to check, never as "we found your pet".

## Borrow designs, write the code

Nothing existing was worth forking. The most complete open-source lost-pet
platform found is AGPL-licensed, requires accounts and shows contact details
openly. Its design ideas were reused; its code was not. Permissively licensed
projects were used as references for a crop-then-embed matching pipeline and
for posting without accounts. See `THIRD_PARTY_NOTICES.md`.

## Photo matching (built 2 December 2026, not shown to owners yet)

- Detect and crop the animal first, then embed the crop, then search by
  similarity among reports of the same species nearby and close in time.
- Use openly licensed models only. The review's pick was a pet
  re-identification model published under Apache-2.0 with openly licensed
  training data, plus an Apache-2.0 detector. Models trained on
  research-only datasets were ruled out.
- Published accuracy figures come from clean benchmarks. Before showing
  matches to the public, build a small private test set of the same animals
  photographed on different days, including look-alikes, and measure how
  often the right animal is in the top ten.
- Embeddings live in a pgvector column. At this scale plain similarity search
  in Postgres is enough.

What was checked and chosen when building it (2 December 2026):

- **Both named models exist and were used, no substitution.**
  `open-noodle/pet-recognition-base` (Hugging Face) is Apache-2.0 on its
  card; it is a frozen DINOv2-base (Apache-2.0) plus a projection trained on
  Dogs-World (CC0) and Cat Individual Images (CC BY), and it is published
  as ONNX (348 MB, 224 x 224 input, 512-d unit vectors). RF-DETR's code is
  Apache-2.0, and its README says the Nano to Large detection weights are
  Apache-2.0 (the smallest and largest sizes are not, and are not used).
  Roboflow publishes no ONNX file; the one used is open-noodle's export of
  the unmodified COCO weights of RF-DETR Small (114 MB, Apache-2.0 on its
  card). Doing the export ourselves would need PyTorch and the `rfdetr`
  package outside the app; it was not done. Total download about 460 MB,
  within the 500 MB budget. Small rather than Nano: 0.07 s against 0.04 s per
  photo on the development laptop, a difference nobody waits for.
- **The account behind both files also publishes AGPL code** (its "Gallery"
  photo manager). Only the separately published Apache-2.0 weight files are
  used; the pre- and post-processing was written from the model cards.
- **onnxruntime on CPU, numpy, nothing else.** No PyTorch in the app.
- **Matching threshold 0.4** (`MATCH_MIN_VISUAL`), from a small check on
  public-domain photos (four cats, 19 photos, `evaluate_matching`): photo
  pairs of the same cat scored 0.36 to 0.85, different cats -0.18 to 0.53
  (two tabbies were the 0.53). Recall@1 was 1.0 on that tiny set, which
  means little. 0.4 keeps about 90% of same-cat pairs. The owner's
  evaluation set has to settle it.
- **Test photos are real.** Drawn "animals" were tried first: the real model
  could not tell them apart (photos of the same drawing as low as 0.50,
  of different drawings as high as 0.94), and the detector found an animal
  in 2 of 48 of them. The scenarios use
  four public-domain (CC0) Flickr photos instead: one grey cat photographed
  on film in 2014 and digitally in 2015 (pairs 0.65 to 0.76) and a tabby
  (-0.14 to 0.01 against the grey cat).
- **The same picture is not a look-alike.** Pairs with the same upload hash
  or near-identical dHash are skipped: one photo posted twice says nothing
  about two animals.
- **Shown only behind a switch.** `MATCHES_VISIBLE_TO_OWNERS` is off by
  default; only staff see candidates (admin) until the owner's evaluation
  reaches an agreed Recall@10. No emails about matches yet.

## Vets and shelters for emergencies (built 4 December 2026, switched off)

The owner asked for a map of shelters and vets, "active open ones
especially for emergencies".

- **A list staff keep, not OpenStreetMap.** OSM has no tag for emergency
  service, and its opening hours for Zagreb are sparse and old. A wrong
  "open" at night sends someone with an injured animal to a locked door,
  so every place is kept by hand in the admin, checked by phone or (since
  6 December 2026, see below) shown as known only from its own website.
  OSM pins for
  ordinary vets are a later slice: a stored copy brings ODbL duties that
  need a legal read first.
- **Structured hours, not a parser.** Staff enter weekday, opens, closes.
  The `opening_hours` syntax is large, and a parser's mistake would be
  invisible; three fields per row cannot be misread. Past midnight is
  "closes before it opens".
- **Three answers, not two.** Open, closed, or unknown. A phone check (or,
  for a place not phoned, the reading of its website) counts for 60 days
  (`PLACES_CHECK_VALID_DAYS`); after that the page says
  the data is old, never "open", and the admin lists the place first.
- **Holidays by rule.** Each place says what holds on a public holiday:
  Sunday's hours (the default), closed, or open all day. The dates come
  from the `holidays` library (MIT) rather than a table of our own, which
  Easter and Corpus Christi would make wrong within a year.
- **Always "call first".** The page states what our data says and when it
  was checked. It gives no medical advice: no vet has read it.
- **Google Maps for directions.** A plain link, so nothing loads from
  Google before the click. Alternatives: an OpenStreetMap link, or a `geo:`
  URI (opens the phone's own maps app, but does nothing on most desktops).
- **Off until checked.** `PLACES_VISIBLE` stays off until the owner has
  published places in the admin and a vet has read the wording.
- **Drafts from each place's own website, published in the admin** (the
  owner's decisions of 6 December 2026). Zagreb's vets first, then all of
  Croatia, are collected from each place's official website with every
  fact's source and the day it was read, and loaded unpublished by
  `load_places`. The file can never publish a place or claim a phone call.
  The owner publishes in the admin, and a place may be public in one of
  two ways, each said truthfully on the page: phoned ("Provjereno
  telefonom: <date>"), or known only from its website ("Prema njihovoj
  stranici, pročitano <date> Nazovi prije dolaska."). A phone check, where
  one exists, is the line shown; for a place not phoned, the 60 days
  before its hours count as old run from the day the sources were read.
  The source addresses and the note stay in the admin. Alternatives:
  publish only after a call (the rule until then, which kept the list
  empty), or load from OpenStreetMap (ODbL duties, older hours).
- **All of Croatia from the Ministry's registers** (6 December 2026, the
  owner allowed the download). The Ministry of Agriculture publishes its
  registers of veterinary organisations on data.gov.hr under the Otvorena
  dozvola; they name 677 rows with county, address and, for most, a phone,
  but no hours (`places/data/REGISTER.md`). A converter of our own turns
  them into drafts, because no installed library reads XLSX and the files
  are small and fixed (their SHA-256 is checked). A third public line says
  what such a place is known from: "Prema Upisniku Ministarstva
  poljoprivrede, preuzeto <date> Nazovi prije dolaska."; a place also read
  on its own website keeps the website line, the stronger of the two
  checks that happened. Names and addresses stay as the register wrote
  them, which the credit says. "Službe" are left out until someone checks
  what they are. Each place gets its county, so staff can work through
  the list county by county, and "Objavi odabrana mjesta" publishes many
  at once, only those that pass the same checks as a save by hand. The
  OIB is read only to match rows and stored nowhere (data minimisation: a
  practice's OIB may be its vet's own, and the repository is public).
  Alternatives: phone every place before loading it (months of calls
  before anyone outside Zagreb is helped), or show the register's places
  without publishing each one (no person would have looked at any of them).
- **A loader, not a data migration**, for the reasons of `load_first_aid`:
  it only adds what is missing, so a draft the owner deleted does not
  come back and an edited one is never overwritten.
- **An area of their own.** Places may be anywhere in `PLACES_AREA_BBOX`
  (Croatia by default), separate from `SERVICE_AREA_BBOX` for report pins,
  so the two can differ. Both defaults are the same rough box today; it
  also takes in parts of Slovenia, Hungary, Serbia and Bosnia and
  Herzegovina (Sarajevo is inside it).
- **No empty shell** (5 December 2026, after the owner opened an empty
  `/hitno/` and asked where the map was). A page with nothing to show does
  not exist: while no vet is published (since 6 December 2026 `/hitno/`
  lists vets only, so a shelter alone does not count), the pages answer 404 as if
  switched off and every link to them goes too. Decided once, in
  `places.public.places_shown()`, which the views, the sitemap and the
  context processor use, never in each template. Alternative: an empty
  page with a note, which is the dead end the owner rejected. The same
  rule holds for first aid since 6 December 2026
  (`firstaid.public.section_shown()`, per language, because an entry may
  exist only in Croatian). Before it, with `FIRST_AID_VISIBLE` on and
  nothing published, visitors got a search box over "No entry has been
  read by a vet yet."

## Hitno: the nearest vet to call (6 December 2026)

Job 2 of the intent: "the nearest vet to call now, wherever in Croatia the
person is". With hundreds of places from the registers, one list of every
place was about 25,000 px tall on a phone. The owner decided: all of
Croatia; a place may be public before anyone phoned it, with the true line
saying how it is known; "Hitno" in the header on every page. The
orchestrator decided the rest:

- **`/hitno/` is the one page, vets only.** Shelters stay on
  `/veterinari/`. Without a county it offers the counties that have a
  published vet (Grad Zagreb first, then by name, each with its count)
  and, with JavaScript, "Pronađi najbliže veterinare". With `?zupanija=`
  it lists that county's vets, five at a time (`?broj=`, "Prikaži još"),
  which works without JavaScript and without a position. A list only one
  longer than the places shown is shown whole, on the county lists and in
  the nearest list alike: "Prikaži još" never hides a single place (the
  design review of 6 December 2026 saw a county of six show five and a
  button for the sixth). Under the places stands the "Otvoreno i
  zatvoreno računamo za" line they need, then the call-first tile; the
  register's credit ends the page. A county with no
  vet is never offered; typed by hand it says so (200); an unknown code
  means no county.
- **The position stays in the browser.** `static/js/nearest-vets.js`
  fetches the same map data for everyone (`/veterinari/karta.geojson`,
  `max-age=60`) and works out the distances itself, in a straight line
  ("km zračnom linijom", never by road). The position is never in an
  address, a request, a cookie, storage or the page; `privacy.feature`
  checks all five. The browser asks only after a press, or at once if the
  visitor allowed it before. Refused, too slow (8 s) or impossible: one
  sentence and the counties. Alternative: send the position and sort on
  the server, as the reports' "U mojoj blizini" does; rejected, because
  the address would carry where a person is.
- **Order.** The nearest places that are open by our data and at most
  30 km away in a straight line come first (at most three, under
  "Najbliži otvoreni, prema našim podacima"), then the nearest others;
  closed places come last inside each group shown at once (the first
  five, then ten per "Prikaži još"), so a closed place next door never
  falls behind one far away. With no open place that near the list is
  plain distance order under "Najbliži veterinari", and the filled
  "Nazovi" is the nearest place's; the nearest place known open anywhere
  is then shown once, after the first five and before "Prikaži još",
  under "Najbliži otvoreni, prema našim podacima", with an outlined
  "Nazovi". The first-aid tile follows the same order with its three
  places and leaves the far one to "Više veterinara". 30 km is a guess
  (`NEAR_OPEN_KM` in the script): from Gospić a Zagreb clinic 144 km away
  was first and the practice 0.5 km away third. Places from the
  registers have no hours, so in most of Croatia the list is distance
  order. Alternative: strict distance, which may put a closed vet first.
- **The page's order.** The places come first, so the first "Nazovi" is
  on a phone's first screen: on `/hitno/` the nearest block stands right
  under the h1 (the button, then the results in its place), then the
  call-first tile and the "Otvoreno i zatvoreno računamo za" line, then
  the counties. Without the script the counties come right after the h1,
  then the tile; with `?zupanija=` the county's places, then the tile.
  The script moves the tile and the line before the counties, so the
  page without it needs no second template. Measured with the register's
  Zagreb vets: the filled "Nazovi" ends at 444 px on a 375x667 phone and
  at 444 to 468 px at 320 px wide, about 524 px with a three-line name.
- **Ready lines from the server.** The map data carries each place's
  state line and how it is known ("knownLine") in the address's language;
  the script words nothing about a place itself.
- **No advice and no 112 line**: no vet has read the page.
- **The first-aid tile** offers the same block, from the same script and
  data: a link to `/hitno/` that, with JavaScript, shows the three nearest
  vets in the tile, compact (name, distance, "Nazovi"), so the entry's own
  steps stay near the top; the full cards are on `/hitno/`.
- **The header item** (the orchestrator's decision J, 6 December 2026):
  "Hitno" / "Urgent" is the last item, plain, while the vets pages are
  shown. With four items the header no longer fits a phone, so while
  "Hitno" is there "Karta" is in the header from 48rem only (the list
  page's own switch leads to the map); without "Hitno" (no published vet)
  "Karta" stays at every width, so a phone never loses it for nothing.
  The breakpoints moved by the rule "measured need plus at
  least 12 px": the site's name from 22.5rem (needs 347 px, was 340 px),
  the first item's full label from 25rem (needs 388 px). Rejected: hiding
  the site's name on phones, and a "Karta" that comes and goes by width
  band. The English label is "Urgent", shorter than "Emergency", so the
  reserved width stays that of "Hitno" / "Urgent" in bold.
- **The footer and the home page's quiet link** to `/hitno/` are gone:
  the header is on every page (the home page keeps a link in the line
  under its buttons, "Najbliži veterinari" since 6 December 2026: the page
  does not know who is on duty). The footer's sentence says "Besplatna,
  nekomercijalna stranica za ljubimce u nevolji.", no longer "lost and
  found animals in Zagreb". `/veterinari/` lists rows only for a chosen
  county, as `/hitno/` does, a few at a time with the same paging (Grad
  Zagreb was 57 places, a 20,392 px page on a 375 px phone); the map keeps
  every point.

## First aid (built 5 December 2026, switched off)

The owner asked for a page for people in a panic: first aid for their pet,
always sending them to a vet, and the common poisons (chocolate for dogs,
minoxidil for cats), with content we control and build over time, fast to
search and to link. A chatbot or a sentence-understanding box is in the
backlog, not here.

- **Checked before it is public, and said how** (changed on 6 December
  2026). At first an entry was published only with the date a vet read
  it. The owner, 6 December 2026: "mogu pisati informacije pogotovo
  provjerene, ali ne piši da je veterinar pregledao kada nije." Now an
  entry (first aid and the food guide alike) is published with its
  sources and either the date a vet read it or the date someone who did
  not write it compared every shown line with its sources
  (`sources_checked_on`; `clean()` and a check constraint). The page says
  only what happened: "Veterinar je ovo pročitao <date>." with a vet's
  date, otherwise "Sastavljeno iz navedenih izvora. Veterinar ovo nije
  pročitao." A data file may carry the source check, never a vet's
  reading; that is entered in the admin. `FIRST_AID_VISIBLE` stays off
  until the owner switches it on (`docs/NEEDS_OWNER.md`, "First aid").
- **A source reads as its address** (7 December 2026). The host alone
  showed "pdsa.org.uk" three times in one entry. Each source is now its
  host and the address's last path part, taken from the address alone.
  Page titles would read better but are new text in the data that
  someone would have to check against each page; the owner's rule is
  that nothing unchecked goes on a page.
- **The food guide is part of the same app** (6 December 2026). The
  owner asked for "što da što ne" for cats and dogs, with the why. It
  shares first aid's way to be public, its admin manner, its public
  dataclass boundary, its loader and its search, so it lives in
  `firstaid/` as `GuideEntry` beside `FirstAidEntry` (one abstract base,
  `CuratedText`) rather than in a new app. One search answers from both,
  because a person does not know which part holds the answer; the chip on
  each result (urgency or verdict; a prevention entry has none) says which. A phrase that says the pet
  already ate it favours first aid, one that asks whether it may have it
  favours the guide (`firstaid/search.py`). The two lists link to each
  other once: the guide above its search ("Je li već pojeo nešto
  opasno?"), because a person whose pet already ate it needs first aid
  first, and first aid at its foot, after the line that it is not
  treatment, because there the panic comes first. A guide entry links its "if it has already
  eaten it" first-aid entries and a first-aid entry the guide entries that
  point to it, each only while published in that language.
- **Loading corrected drafts again.** `--replace-drafts` replaces only
  entries that are unpublished and still as a file added them
  (`loaded_from_file`, cleared by any save in the admin), so a reviewer's
  corrections reach the database without touching anything a person
  changed or published.
- **Entries in the database, kept in the admin**, like the places list:
  the owner and a vet edit text without a deploy. Drafts come from a data
  file in the repository through `load_first_aid`, which only adds what is
  missing. A data migration was the other way; it would bring a deleted
  draft back into every new database.
- **Every line rests on a page** (changed on 6 December 2026). The
  drafts began from two research notes and were then rewritten line by
  line against the pages themselves (UK and US sources; none of them
  Croatian practice). Each record's `claims` name the field, the line and
  the page it rests on; the pages' own words behind each claim are kept
  outside the repository, because they are other people's text. Where no
  page read says it, or the sources disagree, the sentence is left out of
  the public text and listed in the entry's note for the vet. No doses,
  no phone numbers, no clinic names, no brands.
- **Sources that forbid automated tools are not used** (6 December 2026).
  The drafts were written by an AI builder, and the sites' terms were read
  only afterwards. The owner chose to ask the sources for permission and
  to show nothing until they answer. Withdrawing the sources below was the
  orchestrator's step, told to the owner that day, not the owner's choice.
  vcahospitals.com, merckvetmanual.com and msdvetmanual.com, aspca.org and
  esccap.org forbid robots, automated tools or AI adaptation without
  written permission, so no line rests on them and their pages are not
  requested again. The owner asks the sources that stay for permission
  (`docs/NEEDS_OWNER.md` says how far that is). A line no staying page
  carries comes out.
- **One page per entry, a list with a search.** Each entry has its own
  address to link and share; the list is read top to bottom by a person in
  a panic, so a vet to call and the three rules every source agrees on
  (do not make it vomit, no human medicine, do not wait and see) come
  before the search.
- **Search in Python, not in Postgres.** The brief preferred `unaccent`
  and `pg_trgm`. Both can be created on the local Postgres 16 under
  `.winenv/pgsql` (`pg_available_extensions` lists unaccent 1.1 and
  pg_trgm 1.6; the BDD databases are created by the superuser `pet`), and
  the `postgis/postgis:16-3.5` image is built on the official Postgres
  image, which ships both as contrib extensions (known, not run: Docker has
  never run here). Chosen anyway: a few dozen published entries are loaded
  whole for the list page, so matching them in memory costs nothing; the
  parts that make the search forgiving (dropping filler words, the animal
  named, Croatian endings, "đ" typed as "dj") are code in either case; and
  pure functions let the table of 83 phrases run as a unit test in a
  second (owner's rule 1) instead of 83 page loads. Standard library
  (`unicodedata`, `difflib`), no new dependency and no new extension.
  Revisit if entries reach the hundreds.
- **A safe food never stands above first aid for a symptom** (the design
  review of 6 December 2026: "dog is vomiting" showed "Cat grass" first).
  A person typing a symptom may be in an emergency, so a food the guide
  allows is held under every first-aid entry of the kind "emergency" the
  phrase found, however well it matched. Not left out: "mačka povraća
  travu" still finds cat grass, after the vet. Foods the guide forbids
  keep their score, because a forbidden food may be the cause.
- **A search is not indexed.** The list and each entry are open to search
  engines and in the sitemap in both languages; `?q=` says noindex like a
  filtered list of reports. An entry without English text is not offered
  in English at all.
- **Nothing typed is kept.** The phrase is only in the address; no access
  log is written by the app.
- **Drafts on the real pages, for staff only** (the owner's decision of 6
  December 2026). The owner must see the drafts as a visitor would, without
  one false sentence on any page. Staff with the admin's view permission
  see drafts on `/prva-pomoc/` under the staff band, with no "read by a
  vet" line, never cached and never indexed. Alternatives: a preview inside
  the admin (a second template to keep in step with the real one), or
  publishing to a test instance (a vet's date would have to be invented).

## Video and fundraiser links (built 4 December 2026)

The owner asked for a video (an Instagram reel, for example) and a link to
a fundraiser that runs elsewhere, with no spending and no AI service.

- **Links only.** The site never hosts a video and never handles money.
- **Never fetched.** Checking is by fixed rules on the text of the address
  (`reports/links.py`): https, a fixed list of hosts, known path shapes.
  The server never requests a link: no cost, no way to make the server call
  another machine, no oEmbed API (Instagram's needs an access token).
- **A fixed list.** Instagram, TikTok, YouTube and Facebook for videos.
  Anything else is refused with a message naming the accepted sites. Short
  links that only the provider can resolve are refused (TikTok `vm.`) or
  shown as a plain link (Facebook `fb.watch` and `/share/`), never resolved.
- **Tracking codes dropped.** The stored address is rebuilt from the parts
  that identify the video (`?igsh=`, `?si=`, `utm_...` go).
- **Click to load.** The provider's player is put in the page only when the
  visitor presses the button, because these players set trackers (EU
  consent). Without JavaScript the button is a link to the provider.
- **Embed addresses and how they were confirmed** (4 December 2026):
  - YouTube `https://www.youtube-nocookie.com/embed/<id>`: YouTube Help,
    "Turn on privacy-enhanced mode" (support.google.com/youtube/answer/171780),
    which also says embedders must send an HTTP Referer (error 153 without);
    the Required Minimum Functionality page recommends
    `strict-origin-when-cross-origin`, which the iframe sets.
  - TikTok `https://www.tiktok.com/player/v1/<id>`: TikTok's "Embed Player"
    documentation (developers.tiktok.com/doc/embed-player). Not the
    `embed/v2` address, which is undocumented.
  - Instagram `https://www.instagram.com/<reel|p|tv>/<code>/embed/`: not in
    Meta's documentation (which offers oEmbed with a token, or embed.js); a
    live request for the owner's example reel returned an embed page with
    the reel. It may change without notice.
  - Facebook `https://www.facebook.com/plugins/video.php?href=...&show_text=false`:
    the current Embedded Video Player page documents the JavaScript SDK
    version, not this iframe address; a live request answered with the
    player page (for that test video, "video not available"). Whether it
    plays reels was not confirmed, so reels are shown as plain links.
  The BDD suite blocks every outside request and checks only that the
  right address is requested after the press and nothing before it. What
  was seen playing by hand is under "Security headers and lockout from
  libraries" below; TikTok's player has never been seen playing here.
- **Fundraising off by default.** `FUNDRAISING=0` until the owner decides
  how fundraiser links and IBANs are checked: a host list cannot tell an
  honest collection from a scam on the same platform, and nothing can tell
  whose account an IBAN is. When on, only lost and found reports get the
  fields, only hosts in `FUNDRAISER_HOSTS` (default 4fund.com and
  gofundme.com, which both carry Croatian animal fundraisers) are accepted,
  and everything is shown only on active reports with a warning. A
  fundraiser is never embedded, and nothing of it is on cards, the poster,
  the share image or in emails.
- **IBAN, because that is how people in Croatia ask for donations** (the
  owner, 4 December 2026). Croatian IBANs only (`HR` and 19 digits, mod-97
  check by django-localflavor's `IBANValidator`, no network), with the account
  holder's name required alongside. No payment barcode (HUB-3 / PDF417),
  which would need a new library. Rules on publicly collecting donations and
  on publishing a named person's IBAN have not been checked
  (`docs/NEEDS_OWNER.md`).

## Security headers and lockout from libraries (built 4 December 2026)

The owner asked for maintained, well-known libraries in place of custom
code wherever one exists. Versions, licences and release dates were read on
pypi.org on 4 December 2026.

- **django-csp 4.0** (Mozilla, BSD-3-Clause, released April 2025) for the
  Content-Security-Policy. It is the usual choice on Django 5.2; Django 6.0
  has a policy header built in, so this dependency goes away with the move
  to the next LTS. One policy for the whole site, the admin included: after
  the exact pin became a text field there, Django 5.2's admin needed
  nothing wider (walked through in `security.feature`). The alternative,
  letting the admin load OpenLayers from a CDN and run inline scripts, would
  have weakened the most privileged pages.
- **`data:` and `blob:` images are allowed.** Leaflet stops a tile's
  download by swapping in an empty `data:` image, and the photo preview is
  a `blob:`. Both are images only; scripts and styles stay `'self'`.
- **django-permissions-policy 4.34.0** (Adam Johnson, MIT, September 2026).
  A feature given to a player by the iframe's `allow` attribute must also
  be allowed for that origin in the header, so the four player origins are
  listed for autoplay, encrypted media, full screen and picture-in-picture.
- **django-axes 9.1.0** (Django Commons, MIT, November 2026), database
  handler. Locked by user name and address together: by address alone,
  moderators behind one router lock each other out; by name alone, anyone
  can lock a moderator out. The cost: an attacker with many addresses gets
  five tries from each. The address comes from the rate limiter's
  `client_ip`, so both read `NUM_PROXIES` the same way.
- **The security variables are required in production**, like the secret
  key: a deployment that forgot `DJANGO_SSL_REDIRECT` used to start without
  the redirect. HSTS for subdomains and preload stay off unless set, since
  both reach beyond this host and are hard to undo.
- **pip-audit 2.10.1** (PyPA, Apache-2.0) as `make audit`, a dev tool only.
- **Facebook's player is sandboxed, TikTok's is not.** In headless Chrome
  on 4 December 2026, on a report page with the headers above, a YouTube
  video and a Facebook video played inside the sandboxed frame. TikTok's
  player answered "rate limited" (HTTP 429) on every try, sandboxed or not,
  so nothing was learned and it stays without a sandbox.
- **Kept as they are**: the Postgres-backed rate limiter (django-ratelimit
  does not support the database cache and would bring back the fixed
  `incr()` bug), signing, image handling, the honeypot, environment
  parsing and the job queue (moving to procrastinate is a later task).
- **Map tiles send the site's origin as their referrer** (5 December
  2026). OpenStreetMap's tile policy
  (https://operations.osmfoundation.org/policies/tiles/, read that day)
  requires a valid Referer from web pages, forbids a Referrer-Policy that
  stops it, and may block referer-stripping traffic without notice; the
  site's `same-origin` policy sent none. Only the tile images get
  `strict-origin-when-cross-origin` (Leaflet's `referrerPolicy` option),
  as the video frame already did; the site-wide policy stays. Not `origin`:
  that would also send the origin from an HTTPS page to an HTTP tile
  server. Not `unsafe-url` or a looser site-wide policy: the path can hold
  a report's id or a private link. A self-hosted tile server on the site's
  own origin would see the full address, which it sees anyway.

## Privacy fixes after the security review (5 December 2026)

A security and privacy review of the 4 December work found data that was
never deleted, ways round the rules on report text, private photos the
media route could be tricked into serving, and two kinds of stored visitor
data the privacy page did not admit. The owner's decisions:

- **The retention clock never stops.** A report ends on the earliest of the
  day it was resolved, the day its date passed and the day it went off
  public pages (hidden by a moderator, or being checked after flags; the
  new `Report.taken_down_at`). Conversations, messages and their photos,
  the contact record, the microchip number and secret mark, and flags are
  deleted on their schedules counted from that day, whatever the status
  (`reports/retention.py`, one rule used by every clean-up). Before, the
  filters named only resolved, active and expired reports, so everything
  about a hidden or checked report was kept for ever, against the privacy
  page's promise. A report that is not public has no archive entry to
  keep, so its own photos go with its contact record. A report still being
  checked when its flags are deleted becomes hidden: the moderators' list
  is a list of flags, so it would otherwise wait for a decision nobody
  could find, and putting it back on public pages unchecked was not an
  option.
- **Report text is held to stricter rules than messages.** Its public
  fields now also refuse email addresses and "@name" user names, and look
  for phone numbers after reading ",", "*" and "_" as spaces, keycap and
  other digits as plain digits and a letter glued to a number as apart,
  and with dates (with or without a time) blanked out, so "Nestao
  05.12.2026 18:30" passes. Links are looked for after reading "(.)",
  "[.]" and "{.}" as a dot, and "name dot com" counts only before com, hr,
  net, org, ly or me, so "bijela točka na nosu" passes. After a reviewer
  played a scammer, they also refuse a spaced dot or a comma for the dot
  before a few endings that are no Croatian word, more endings, loosely
  grouped and old-form account numbers, and "app: name". Where a rule
  could refuse an honest sentence it is narrowed, because an honest report
  refused is worse than a miss and the flag link is the backstop. Messages
  between two people keep their own rules: they may carry an address or a
  number.
- **Private message photos live outside `MEDIA_ROOT`.** A second storage,
  `STORAGES["private"]` from `adapters/storage.py`: a folder of its own on
  the filesystem (`PRIVATE_MEDIA_ROOT`), a separate private bucket on S3
  (`S3_PRIVATE_BUCKET`, required with S3, sent without the public
  `Cache-Control`). The media route's guard against `private/` was beaten
  by double slashes, encoded dots and, on Windows, a capital letter;
  nothing the route can serve now holds a private photo, so the guard is
  gone. The photo is still served only by the conversation's own view.
- **Admin sign-in attempts are kept for `AXES_LOG_RETENTION_DAYS` (30).**
  django-axes stores only what the lockout needs (`AXES_DISABLE_ACCESS_LOG`;
  its failure log stays off), and the worker deletes older attempt rows
  every hour with axes' own `reset_logs` and `reset_failure_logs` and a
  delete of `AccessAttempt` by age (axes has no command for that). Before,
  the rows (raw address, browser, user name) were never deleted, and
  strangers could add rows by trying new user names. The privacy page now
  says so, and also mentions the short-lived counters of the rate limiter,
  the four cookies, what moderators can see, which emails an unconfirmed
  address gets and that a disguised link can still pass in a message.
- **The phone after confirmation proves a mailbox, not the number.** The
  claim that confirmation stops a stranger's number being published was
  wrong and is corrected; the real options are in `docs/NEEDS_OWNER.md`.

## Contact and scams

Documented scams against owners of lost pets include fake finders asking for
money, requests to read back an SMS code, and fake transport or vet fees. So:
contact goes through the site, neither side sees the other's address, links
and bank account numbers are blocked in messages, a warning is always shown,
risky wording gets an extra warning, and the owner can keep one identifying
detail private (the "secret mark") to test a finder with.

The owner chose on 4 December 2026 to let a poster show their phone number
on the report page and the poster, opt-in and off by default, with a plain
warning that anyone, scammers included, can then call. The poster exists so
that a neighbour at a lamp post can act at once, and a number to call is the
quickest way. It is shown nowhere else (no cards, lists, map data, share
image, previews or emails) and disappears when the report ends.

### An emailed link alone no longer confirms an address (5 December 2026)

A security review showed that one GET of any emailed link confirmed the
address: a stranger could post a lost report under someone else's address
with a phone number and "show my number", and the victim's mail gateway
(which opens links on its own) or one curious click published the phone and
started reminders, emails about finds nearby and message emails to a person
who never posted. The owner decided: an address counts as confirmed only
when the link is opened in the browser that posted the report or wrote the
first message (a cookie that only the posting form or the contact form
sets), or when the person presses the button on the page the link opens (a
POST with the CSRF token, as the reminder and stop links already work).
The page asks "Je li ovo tvoj oglas?" ("Da, ovo je moj oglas", and quietly
"Nije moj oglas", which deletes the report after a confirmation step); a
finder's page asks "Je li prva poruka u ovom razgovoru tvoja?" ("Da, poruka
je moja", no "not mine": an unconfirmed sender gets nothing anyway).
Rejected: keeping the ownership cookie as the proof of the posting browser,
because opening the link sets it too, so a gateway that keeps cookies would
confirm on its second visit. Cost: an owner who reads the email on another
device presses one more button. `docs/ARCHITECTURE.md`, "Confirming an
address".

### The contact form's decoys differ per browser (5 December 2026)

The review showed two oracles in the contact form: the decoy cookie entry
was the same in every browser for an address that posted the report or had
already written (a new conversation's entry differed), and one browser's
sixth send was refused for the poster's address but never for a fresh one,
because decoy paths spent the daily allowance and a starter's later sends
did not. The owner decided: a random key per browser, kept in the same
signed cookie, goes into the decoy's HMAC, and a browser that holds a decoy
is treated like one that holds a real entry for every limit and answer (its
later sends spend only an hourly counter like the per-conversation one, and
send no further fresh link). What still differs: what the site emails and
the work of storing a message, which the sender of the form does not see,
and the per-address daily counter, which the address's own first messages
spend too (`docs/NEEDS_OWNER.md`).

### Hiding a report closes its conversations (5 December 2026)

After a moderator hid a scam report, its poster could still reply and the
site emailed the pet owner. The owner decided: every path that hides a
report closes its open conversations as closed by a moderator. While a
report waits for a moderator after flags ("Na provjeri"), its conversations
stay open (the report may be honest), but the other side's page and every
new-message email to them say that it is being checked (since 5 December
2026 without saying that visitors marked it, as the site holds reports too)
and repeat the money and code warning; keeping the report ends the notice.
Putting a hidden report back does not reopen its conversations; nothing
reopens a closed conversation (listed in `docs/NEEDS_OWNER.md`).

### Warnings depend on the message and its author (5 December 2026)

Changes the owner's rule of 4 December 2026 ("warn on first messages", that
is, on messages of senders who have not confirmed their address). A tester
playing a scammer confirmed his address with one click and every warning
went, also from messages already shown as risky; honest finders, who cannot
confirm before they write, carried "nepotvrđena adresa". The owner's work
order of 5 December decided, and the builder wrote it in: a phone number or
a chat app in a message from the person who wrote to the poster always gets
the "Oprezno" box, worded as advice ("most people who do this mean well");
a special-tariff number (060, 064 and the like) warns whoever writes it;
the poster's own number earns nothing; the label "nepotvrđena adresa" and
the sentence "Ta je osoba potvrdila svoju e-mail adresu" are gone. The
email carries the same lines as the page. Rejected: keeping the label for
unconfirmed senders, because it accuses the honest and a scammer sheds it
in one click. Logged in `docs/NEEDS_OWNER.md` as decided for the owner,
theirs to reverse.

### The site holds reports for a moderator (5 December 2026)

The tester posted twenty copies of a fake "found" report with an owner's own
photo in two minutes, and found reports that asked for money, codes, or
spoke as the site's moderators. The owner decided: a report whose photo has
the sha256 or perceptual hash of a photo on another active report, and a
found or spotted report whose public text has the message rules' money or
code wording, go to "Na provjeri" with a flag the site writes itself, in
the moderators' existing list, with its reason in plain words. Lost reports
are exempt from the money rule because an owner may offer a reward. Text
that poses as the site or its moderators is refused at the form in every
public field of every type. The poster is told only that the report is
being checked, never which report or which words, so the answer teaches a
scammer nothing. Rejected: refusing the same photo at the form, because an
owner reposting her own photo after a mistake would be stopped and the
answer would tell a scammer the photo is known. Cost: when a scammer posts
the copy first, it is the owner's real report that waits for a moderator
(`docs/NEEDS_OWNER.md`).

### Text rules read English too (5 December 2026)

The English version means English reports and messages, and the rules that
read them were written for Croatian. Decided for the English slice (D10,
D11 of its work order), the owner's to reverse:

- **Phones.** Croatia stays the default region. A number of any country is
  accepted in the phone field and recognised in report text and messages
  when it is written with "+" or "00" and its country code. Numbers in
  another country's national form, without the code, are not guessed at.
- **Holds need a request.** A found or spotted report goes to "Na provjeri"
  for its text only when the text asks somebody to pay, send or transfer
  money, buy a gift card or pass on a code, in Croatian or English
  (`REQUEST_RULES`), never for a noun that only occurs: "Found near the
  bank" or "I paid the vet myself" must stay public. The message warnings
  stay broader, because a warning costs a box, a hold hides a report. A
  negation in the clause and the finder's own offer ("I cover the costs
  myself") hold nothing. Rejected: keeping one keyword list for both,
  because the English nouns "bank", "wire", "transfer", "pin" and "paid"
  would hold honest reports.

### Spam to one report is limited, grouped and held (5 December 2026)

One connection started 26 conversations about one report from 26 invented
addresses in ten seconds; the owner got 26 emails, and reporting a
conversation did not stop its sender. The owner decided: at most
`CONTACT_START_REPORT_LIMIT` (3) new conversations per report per network a
day, answered with the same "too many" page as the other contact limits;
new-message emails to a report's poster grouped per report per
`MESSAGE_NOTIFY_INTERVAL_SECONDS`, like other grouped emails; after one side
reports a conversation, the other side's new messages are held (not shown,
not emailed) until a moderator clears the report, which passes them on.
The writer is not told a message is held, so a scammer does not learn he
was reported.

### Ids in addresses are checked by path converters (5 December 2026)

A NUL byte in an id (`/oglas/%00/`) reached Postgres and gave a 500. The
owner decided on registered path converters with the exact alphabet and
length the code generates, in every app's `urls.py`, so a malformed id is a
404 before any query.

## Flagging a report (built 4 December 2026)

A reviewer posted a fake "found" report (someone else's photo, a stranger's
phone, scam text). It went to the top of the home page and no visitor could
tell a moderator. The owner approved a flag link and automatic hiding.

- **"Sumnjiv oglas? Javi nam", not "Prijavi oglas".** "Prijava" already
  means posting a report and signing up for alerts on this site.
- **No account, no email.** A reason (three choices), an optional note of
  at most 500 characters, the honeypot. Asking who is flagging would stop
  most people.
- **Who flagged is a keyed hash of their network** (`flags/network.py`):
  HMAC-SHA256 with the site's secret over the IPv4 address, or the /48 of
  an IPv6 address (the /64 until 5 December 2026, then the /56, the /48
  since the fifth security review; see "The visitor's address" below). A flag stores no raw address, and a plain hash of an
  IPv4 address can be undone by trying all of them. (django-axes does store
  the address of every admin sign-in attempt.) The hash is emptied when a
  moderator decides the flag.
- **Three networks hide a report** (`FLAGS_TO_HIDE`, `flags/decision.py`).
  A scam must leave the home page at night too, when no moderator is
  looking. The report gets the status "being checked" (`review`): off every
  public page like a hidden one, but its poster is told plainly that it is
  being checked and not deleted. A separate status, and not "hidden" with a
  reason, because every rule that asks "is it active" (alerts, reminders,
  look-alikes, the phone number) then leaves it out without a change, and
  a moderator's decision stays a different thing from visitors' suspicion.
- **The flag is itself a weapon**: three people can take down an honest
  report. What limits that: the same network counts once; one network can
  flag one report once a day and `FLAG_IP_LIMIT` reports a day; the report
  is not deleted and its poster sees why; a moderator restores it with one
  action ("Odbaci dojave i zadrži oglase"), which marks its flags as
  dismissed; **a report a moderator has kept is never hidden by flags
  again**, later flags only appear in the moderators' list. A group that
  wants a report gone gets one try and a moderator's attention.
- **Known weakness**: three networks are cheap for someone determined
  (home, phone, work), and people behind one mobile address count as one.
  The number is a setting; a moderator who looks at the list regularly is
  the real protection in both directions.
- **Moderators hear about flags from the admin only**, the same way as
  about reported conversations: the list and (since 5 December 2026) a
  count on the admin's front page. No email was sent until 5 December
  2026; now `OPERATOR_EMAIL` gets one when a report goes to "being
  checked" (see "Telling the person who runs the site").
- **Retention** follows the other records: flags go `FLAG_RETENTION_DAYS`
  (90) after the report is resolved, expires or (since 5 December 2026)
  goes off public pages, and with the report when it is deleted.

## Limits per connection (raised 4 December 2026)

Croatian mobile operators put many customers behind one address, and a
shelter office or a school shares one, so the old ceilings (5 reports an
hour, 10 new conversations a day) would have blocked honest people. The
owner approved raising them and leaning on the limits per email address
and per report, which stay as they were.

| Setting | Was | Now | Why this number |
|---|---|---|---|
| `POST_RATE_LIMIT` (reports per hour) | 5 | 20 | A shelter may enter a litter or a day's intake at once; a flood is still stopped. (This row used to add "every report needs photos": false, sightings need none. Since 5 December 2026 each address is held to `POST_EMAIL_DAILY_LIMIT`, see below.) |
| `CONTACT_START_IP_LIMIT` (new conversations per day) | 10 | 60 | Many phones share an address; each sender address is still held to 5 a day. |
| `LINK_REQUEST_RATE_LIMIT` (lost-link requests per hour) | 5 | 20 | Each address is still held to 3 an hour, which is what protects an inbox. |
| `ALERT_SIGNUP_IP_LIMIT` (alert sign-ups per day) | 10 | 30 | Each address is still held to 3 a day and must confirm by email. |
| `FLAG_IP_LIMIT` (flags per day, new) | | 20 | Enough for someone who reads the whole list; one report can be flagged once a day per network anyway. |

All of them depend on `NUM_PROXIES` being right. Behind a reverse proxy
with `NUM_PROXIES=0` every visitor has the proxy's address: the limits then
apply to everybody together, and flags never come from three networks.
Since 5 December 2026 a wrong value is noticed ("The visitor's address"
below).

## The visitor's address, limits and uploads (5 December 2026)

A security review on 5 December 2026 confirmed these by running them; the
owner's coordinator decided the fixes.

- **At most `POST_EMAIL_DAILY_LIMIT` (5) reports a day per email address**,
  on any connection, checked before the report is created and before any
  email, with the same "too many" page as the connection limit (so the page
  never says which limit was hit). Every report emails its address, and one
  connection had sent 21 "your report is published" emails to one address
  in minutes with sightings, which need no photo. The address is normalised
  as for the other limits (`normalise_email`).
- **A connection is the IPv4 address, or the /64 of an IPv6 address**, for
  every limiter and the admin lockout (`core.net.client_network`). One
  phone or home line has a whole /64 and can use a new address for every
  request, so counting full IPv6 addresses made every limit "per
  connection" and the lockout void. **Flags count IPv6 by /48** (by /56
  until the fifth security review, below): one customer may hold a whole
  /48 and must not count as many flagging networks. Wider for flags than
  for limits because a false "same network" only costs a flag there, while
  for limits it would block neighbours.
- **A wrong `NUM_PROXIES` is noticed, in both directions.** With
  `NUM_PROXIES` above 0, a request whose `X-Forwarded-For` has fewer
  entries than `NUM_PROXIES`, or whose chosen entry is not an address, is
  answered 400 and logged as an error naming `NUM_PROXIES`
  (`django.security.ClientAddressError`; a `SuspiciousOperation`, which
  Django itself turns into 400 and an error log). With 0 the header is
  ignored, and a missing `REMOTE_ADDR` (a unix socket) is the same error,
  no longer a shared bucket "unknown". The refusal happens where the
  address is needed (a limiter, a flag, the lockout, the admin's front
  page), not for every request, so public pages and health checks need no
  address. With debug off, an address that is loopback or private logs one
  error per process saying `NUM_PROXIES` is probably too low (Python counts
  the documentation ranges as private, so the BDD suite logs it once).
  Moderators see "Adresa s koje te stranica vidi" on the admin's front page
  to check the setting after deploying (README, "Deploying behind a
  proxy"). **Standard library, not django-ipware**: python-ipware's strict
  proxy-count mode refuses a header with *more* entries than the count too
  (a visitor's own header in front of the proxy's entry is normal and
  harmless), and it answers "no address" without saying why, so the error
  log could not name what was wrong (its README on GitHub, read on 5
  December 2026: strict means "exactly that many", failure is
  `(None, False)`). `ipaddress` does the parsing; the rule
  is ten lines in `core/net.py`.
- **Limiter keys are an HMAC** (`salted_hmac` with the salt
  `core.ratelimit.v1`) of the scope and identifier, no longer a truncated
  SHA-256 of the address, which anyone with the cache table could undo for
  IPv4 by trying every address.
- **Uploads.** (a) Every POST that carries files to a view that takes
  them (posting, editing, the contact form, a reply; since review 5 only
  after the CSRF check, see below) counts against `UPLOAD_POST_RATE_LIMIT`
  (60 an hour) per connection before any photo is decoded, refused forms
  included (`core.uploads.UploadRateLimitMiddleware`); before, a form
  refused for another reason was never counted, and a 6 kB palette PNG of
  7070 by 7070 pixels costs half a second of CPU. JPEGs are decoded reduced
  through Pillow's `draft` (a 7000 by 7000 JPEG: 0.17 s instead of 0.5 s on
  the development laptop). (b) `core.uploads.PhotoSizeLimitHandler`, first
  in `FILE_UPLOAD_HANDLERS`, stops passing a file on once it passes
  `PHOTO_MAX_BYTES`, so at most that much of each file reaches memory or
  disk (a 300 MB "photo" used to be written whole). The brief named
  Django's `StopUpload`; it was not used, because it ends the whole parse:
  every field after the photo would be lost and the form could not give its
  "too large" sentence. The handler hands the form an empty stand-in with
  the size reached, and `reports/images.py` answers as before.
  `DATA_UPLOAD_MAX_NUMBER_FILES` is `REPORT_MAX_PHOTOS + 1`, so one photo
  too many still gets the form's sentence. The proxy should cap the body
  (README). (c) The stored photo, its thumbnail and message photos are
  saved after `img.info` is emptied: a JPEG's comment (COM) segment used to
  survive into the public file.

Emails one connection can cause, after these changes, with the defaults
(per hour / per day). "One address" is a victim's inbox; "strangers" is
every address together.

| Through | To one address | To strangers |
|---|---|---|
| Posting ("your report is published") | 5 / 5 | 20 / 480 |
| Lost-link form (only to addresses that posted) | 3 / 72 | 20 / 480 |
| Alert sign-up confirmation | 3 / 3 | 30 / 30 |
| Contact form, link to the sender's address | 5 / 5 | 60 / 60 |
| Contact form, first message to a poster | 60 / 60 | 60 / 60 |
| Later messages, per conversation (`MESSAGE_NOTIFY_INTERVAL_SECONDS`) | 6 / 144 | the same per conversation |
| Nearby-finds emails to the owner of a lost report | 1 / 3 | 1 / 3 per lost report |

Before the change one connection could send about 620 emails a day to one
address (480 of them through posting); now the first rows add up to about
85 to one address (5 + 72 + 3 + 5), plus what conversations cause. The
lost-link limit (item 4 of the known problems) and the notifications of
running conversations were not changed here.

## Messages: notice, second message, photo, warnings (4 December 2026)

Four more decisions of 4 December 2026, after a user review:

- **One notice to an unconfirmed poster.** A poster who never opened the
  first email used to hear about no message at all. Now the first message
  about a report sends that address one short email: someone wrote, here is
  the link. It carries nothing of the message and nothing about the sender,
  because the address may be mistyped, and it is sent once per report, ever.
  Everything else still waits until the address is confirmed. This replaces
  the earlier rule that an unconfirmed address gets only the first email.
- **The browser that started a conversation may add to it.** A second
  message written before the emailed link was opened used to be dropped,
  with a wrong explanation. That browser now holds a signed cookie that lets
  the contact form add its messages, and nothing else: reading the
  conversation, the poster's replies and photos still needs the emailed
  link, because typing an address does not prove it is yours
  (`docs/ARCHITECTURE.md`, "Contact through the site").
- **One photo per message.** The site tells finders to take a photo and
  owners to ask for one taken today; without a place for it people left for
  WhatsApp in the first message. One, not several, to keep a conversation
  light and moderation possible. Private to the two people and moderators,
  served only through a view that checks rights, never by email.
- **The address is the signal, not the words.** A list of scam words loses
  to the next wording. What a scammer cannot easily fake is a confirmed
  address, so every message from an unconfirmed sender is labelled, and one
  that gives a phone number or asks to move to a chat app gets a warning.
  The same words from a confirmed sender get none: owners and finders do
  exchange numbers. Names that pose as an office (a vet, a shelter, the
  police, an association, the site itself) are refused, because nobody on
  the site is verified as one. (Replaced on 5 December 2026: the label is
  gone and the warning goes by the message and its author, see "Warnings
  depend on the message and its author".)

## Report text and the confirmed phone (4 December 2026)

After a review showed a fake report that published a stranger's number and
an account number, the owner approved two more rules on 4 December 2026.
The ticked number appears only once the poster has confirmed their address
(since 5 December 2026 by the rules in "An emailed link alone no longer
confirms an address"). That proves a working mailbox, not whose number
it is: a throwaway address has a mailbox too (corrected on 5 December 2026,
see "Privacy fixes after the security review"). And the report's own
public text (name, description, area, the donation holder's name) refuses
what messages refuse, links and IBANs, plus phone numbers, which would
otherwise skip the tick and the confirmation, and since 5 December email
addresses and "@name" user names (`reports/public_text.py`, through the
message rules and libphonenumber's matcher). Existing reports were not
rewritten.

## Words that agree with the animal

Croatian adjectives take the gender of the noun, so "Nestao" under a female
cat reads wrong. Every label that names what happened ("Nestala mačka",
"Pronađen pas", "Zadnji put viđena") comes from `reports/wording.py`
through the translation system: a cat is "mačka" unless its sex is male
("mačak"), a dog is "pas", anything else "životinja". Sentences that speak
to the reader in the past tense use "-o/la" ("objavio/la"), because the
site does not know who is reading. Photos are optional for sightings (often
a glimpse with no time for a picture) and stay required for lost and found
reports.

## The district from the pin (built 4 December 2026)

A reviewer found that most reports said only "Zagreb", because "Kvart ili
ulica" is optional, and a share without a district is scrolled past in a
city-wide group. The owner approved filling the area from the pin with a
static boundary file and no outside service.

- **The 17 gradske četvrti, under their official names** ("Trešnjevka -
  sjever"), the owner's choice. Mjesni odbori are much smaller, and a small unit next to
  the 150 m circle says more about where the pin is; neighbourhood names
  (Jarun, Vrbani) have no official boundaries.
- **The City of Zagreb's own file, not OpenStreetMap.** It is the official
  source, and its licence (Otvorena dozvola) asks only for a credit, the
  date and a link. OpenStreetMap's ODbL has a share-alike clause for
  derived databases, which a bundled, simplified extract may trigger.
- **From the snapped public point, never the exact pin**, so the district
  cannot tell which side of a boundary the pin is on. A pin near a boundary
  may therefore show the neighbouring district. That is the price of the
  150 m rounding, and the circle on the map shows the same place.
- **Computed, not stored.** `PublicReport.area_name` is built on every read
  from what the poster typed and the district. No column, no migration, no
  backfill, and a newer boundary file changes every report at once. A
  PostGIS table with a loading command was the alternative: more moving
  parts (a deploy step, a data migration) for 17 polygons, and nothing
  queries by district yet. If a "filter by district" is ever wanted, store
  it then.
- **The poster's words come first.** What they typed is kept and the
  district is added after it, unless they already named it; if the district
  only completes what they typed ("Dubrava"), the district is shown alone.
- **Simplified to 3 m** over the whole coverage at once, so neighbours
  still share their edges (`reports/data/README.md`).

## Telling owners about finds nearby (built 4 December 2026)

A reviewer's top idea for more reunions: the owner of a lost pet is the
most motivated searcher, but had to sign up for alerts separately. The
owner approved "Tell owners of nearby finds": an opt-in on the lost report.

- **An opt-in, off by default, on the lost form and the edit page.** One
  optional checkbox; no field became required.
- **Beside the report, in `alerts/`** (`NearbyFindsSubscription`), not a
  column on `PosterContact` or `Report`: the alerts app already owns
  "email me about reports near a point", its grouping and its stop links,
  and the row keeps its own grouping state and stop-link id. It stores no
  address or place, so contact retention and edits of the pin apply
  without a copy.
- **Email only, and no claim of a match.** Look-alikes stay behind
  `MATCHES_VISIBLE_TO_OWNERS`; this email says "u blizini je prijavljena"
  and "pogledaj je li to tvoj ljubimac".
- **No model, the same building blocks.** Public points on both sides
  (`ReportQuerySet.near`, as the list's distance filter), the look-alike
  window's margin (`MATCH_DAYS_BEFORE`), the alerts' grouping. One new
  radius, `NEARBY_FINDS_RADIUS_M` (2 km): wider than the cat alert default
  (500 m) because a lost cat's owner wants every lead, the two snapped
  points add up to about 200 m of error, and dogs travel further.
- **Confirmed owners only.** Like reminders: an owner who never opened the
  private link gets nothing from this feature.
- **A daily cap** (`NEARBY_FINDS_DAILY_LIMIT`, 3) on top of the hourly
  grouping, against someone posting fake finds near a known lost report.
  Finds over the cap wait for the next window; none are dropped.

## Sharing in layers (built 5 December 2026)

The owner: sharing must be trivial from any app, with fallbacks down to
copy and paste. A sharing audit wrote a layered design; how it works is in
`docs/ARCHITECTURE.md`, "Sharing". The coordinator settled its open points
on 5 December 2026; each is the owner's to reverse (`docs/NEEDS_OWNER.md`).

- **Short address at the top level**, `host/KOD`: six characters printed in
  capitals, looked up by prefix of the public id, case ignored. No
  migration and nothing stored. A prefix such as `host/o/KOD` was not
  taken: the whole typed address is the domain plus seven characters.
- **How a report ended is stored** (`Report.outcome`, part 2): a lost
  report ends "Kod kuće je" or "Zatvori oglas", a found or spotted one only
  closes, and no button resolves in one press. Reports resolved before
  the field existed were read as home when lost, so the migration stores
  "home" for them and "closed" for the rest.
- **A resolved report can be made active again** while its contact record
  is kept, with its conversations, links and printed code (the
  coordinator's decision of 5 December 2026, problem U9 of the user
  review). Not while it is being checked.
- **Not built: links to ordinary Facebook and Instagram posts, and wording
  for posting on someone else's behalf** (the design's items 14 to 17). A
  linked post can show a phone number that the site's own text rules
  refuse, and the wording needs the lawyer's read.
- **A `?v=` cache version on the preview image address**, from its ETag. It
  identifies nobody; apps that keep a picture by its address fetch it again
  after an edit or "home".
- **No paste button** (clipboard-read permission), **no installable web app
  with a share target** (Android only, after installing), **no QR code on
  the 4:5 picture** (not seen on a phone).
- **Instagram in part 1**, ahead of the design's order, because the owner
  named it: the 9:16 story picture, the caption with the address to type,
  the Link-sticker steps, and the short address printed on every picture.
  A link in an Instagram caption cannot be tapped, so the typed address is
  the way from Instagram to the page.
- **No SMS and no Messenger button.** Both are reached through the phone's
  share sheet; `sms:` with a body and no number is undocumented, and
  Messenger's send dialog needs an app id and does not work on phones.
- **Compression for Facebook's crawler is the proxy's job**, not the app's
  (README, deployment notes).
- **Part 2** (5 December 2026): the "open in your browser" line by
  User-Agent on the posting form, the edit page and the two image pages;
  an expired lost report links to posting a sighting, its contact form
  stays closed; an outlined "Podijeli" pill in the report's first screen;
  the QR code on screen; after a report ends, "Javi i tamo gdje si
  dijelio/la" as the manage page's main action, with reactivation
  outlined under it. The resolve button is neutral ("Označi kao
  riješeno") because it only opens the choice of ending.

## Grouped emails, the worker and reports being checked (5 December 2026)

A review of the 4 December work found these; the owner decided each fix.

- **No row lock across an email send; look again after it.** The message
  notification held its row lock while talking to the mail server, so a
  message written during the send found the email "pending", was not
  scheduled, and was never emailed until a third one came (alerts had the
  same shape with two workers). Now the job moves the due time ahead while
  it sends, clears it once the send is recorded, and then schedules
  anything newer than what it sent. Holding the lock longer, or claiming
  with a wait instead of `IS NULL`, would block the person posting the
  message for as long as the mail server takes.
- **One grouped-email implementation** (`jobs/grouped.py`) for message
  notifications, alerts and finds nearby; the scheduling had been written
  twice.
- **A job whose worker died uses up an attempt.** After `max_attempts`
  such deaths it is failed and logged as an error, so one photo that runs
  the worker out of memory cannot rerun every 15 minutes for ever.
- **Periodic tasks also run between jobs**, so a backlog of photos to
  embed cannot hold up expiry, retention or the email sweeps. Their clock
  stays per process; every periodic task was checked to be safe twice at
  once, which is cheaper than a shared schedule table.
- **"Home" works while a report is being checked**, from the manage page,
  the conversation page and the reminder link: an owner whose pet came
  home must be able to say so. It only records `resolved_at`: the report
  stays `review` and off every public page until a moderator decides,
  because a flagged poster must not be able to put a report back on the
  site. A moderator's "keep" then makes it resolved, "hide" hides it.
  `resolved_at` was enough, so there is no new field; the clean-ups count
  from it like any resolved report (`reports/retention.py`). "Still
  looking" says the report is being checked instead of "no longer
  active".
- **Finds nearby posted before the owner confirmed are emailed when they
  confirm** (`contacts/confirmation.py` calls
  `alerts.nearby.queue_finds_from_before_confirmation`), counting from when
  the box was ticked. Before, a find posted in that gap was never emailed.

## The moderators' admin (5 December 2026)

A reviewer played the moderator (U16 to U18); the owner decided each fix.

- **"Aktivan" saved on the report's page is the keep decision.** The page
  calls `flags.services.keep_reports`, the code path of the list's action,
  so its flags are dismissed and a report whose owner said "home" while it
  was checked becomes resolved. Before, a fourth flag put it back to "Na
  provjeri". Saving "Riješen" or "Istekao" on a checked report still only
  changes the status (`docs/NEEDS_OWNER.md`).
- **Hiding asks first**, on a page laid out like the admin's own delete
  confirmation, from both lists. Not asked: setting "Sakriven" on the
  report's page, which already takes a choice and a save.
- **Staff open the report page in any status**, with the public data only
  (`staff_preview_queryset`) and a red band; the permission is the
  admin's own `reports.view_report`. The poster and the share images have
  no staff view.
- **The poster's address is searched whole, case ignored**, through the
  existing `lower(email)` index: a moderator has an address from a
  complaint, and partial matching would need another index and would show
  strangers' reports for "gmail". The address is shown in no list.
- **"Ista fotografija kao" is one query per row** (50 rows a page); fine
  for the admin, nothing public uses it. It shows the relation of the
  site's "same photo" flag (`flags/screening.py`), but every twin in any
  status, so reports posted before that rule are covered; uniform photos
  (`BLANK_PHASH`) are not matched on their look, as there.
- **The SMS-code message showed "RISK CATEGORIES: -" because of the rules**,
  not the admin: the admin and the page both read the categories stored
  when the message was written, so the page had no category for it either.
  The scam safeguards' rules now catch such sentences ("Dobit ćeš SMS s
  kodom, javi mi ga" is "code"); messages stored before keep their empty
  value. The admin also shows the signs the page checks live and never
  stores (a phone number or app from the person who wrote, a
  special-tariff number), through the page's own call.
- **Django's own Croatian admin sentences are overridden** in our
  catalogue with forms where the model's name stays in the nominative
  after a colon, because "Izbrišite odabrane oglasi" cannot be fixed with
  a name alone. django-axes' model and field names are translated the same
  way; its app title "Axes" is not marked for translation and stays.
- **The admin has no models' sidebar** (8 December 2026): beside it and
  the filters a list had about 630 px at 1280 px and cut its last
  columns. The front page, the breadcrumb's first link, lists the same
  models. The vets list heads its phone-check date "Zadnji poziv" (the
  field's name made the column too wide); the reports list still scrolls
  sideways at 1280 px (11 columns). Filter titles read "Filtriraj:
  status" (the nominative after a colon, as above), and a list counts
  "3 rezultata", not Django's "3 oglasi". On a phone a list scrolls
  sideways, Django's own way.

## After a user review: checked reports, links back, advice by role (5 December 2026)

The owner's decisions on the review's group G.

- **A report being checked says so, and only that.** Its page (and its
  short address) answers 404 with "Ovaj oglas privremeno provjeravamo":
  a neighbour who scans the poster must not read "removed" and stop
  looking, and the page shows nothing a moderator has not looked at yet.
  The poster and the share image stay a plain 404.
- **The owner hears of moderation by email**, at a confirmed address only,
  without who flagged or how many. The "being checked" email is sent where
  the status is set, so a future automatic cause sends it too.
- **The thank-you page for a flag no longer says that several flags take a
  report down**: it told an attacker how to do it.
- **Advice by role.** "Never pay" is for the person looking for their own
  animal; a finder told "never pay" reads suspicion and learns nothing. The
  poster of a found report is told how to check a claimant.
- **One form on the edit page.** Two save buttons each threw away the
  other half.
- **"Pošalji mi moje poveznice" brings conversations back too**, only
  where the address is confirmed: an unconfirmed address may have been
  typed by somebody else.
- **`CONTACT_EMAIL` is required in production**, like the proxy and HTTPS
  variables: every "do not reply" email and the deletion route for people
  without a private link need somewhere to write.

## The fifth security review: flags, holds, hidden photos (5 December 2026)

A reviewer attacked a running copy over HTTP; the owner's coordinator
decided the fixes.

- **Flags and new conversations about one report count an IPv6 visitor by
  /48.** Fifteen flags from one /48 took five reports down in about a
  second, and eight /64s of one /48 started eight conversations about one
  report past a limit of three. The other limits per connection stay at the
  /64 (`core.net.WIDE_IPV6_PREFIX`, `LIMIT_IPV6_PREFIX`).
- **Visitors' flags take at most `FLAG_HOLDS_PER_HOUR` (10) reports an hour
  off public pages, site-wide.** Even counted by /48, someone with many
  networks could take the whole site down overnight. Past the ceiling flags
  are kept and listed and the reports stay up until a moderator looks. The
  count is read from the reports (status and `taken_down_at`), not kept in
  memory or the cache, so every process agrees and a restart forgets
  nothing. The site's own holds are not counted: they are rare and each
  has its own cause. Cost: on a bad night ten honest reports can still go
  down before the ceiling, and the eleventh scam stays up until a moderator
  looks. The ceiling itself is only logged; each report that goes to
  "being checked" is emailed to `OPERATOR_EMAIL` (since 5 December 2026).
- **A conversation's first report is never overwritten, and reporting back
  holds both sides.** A reported writer pressed "report" himself: his
  messages went through again and the owner's report was erased. Now the
  other side's report is recorded beside the first, both sides' messages
  wait, and the moderator sees both reasons. Cost: an owner who reports
  back is held too until a moderator looks; holding only the first-reported
  side would let whoever reports first decide who is silenced.
- **A hidden report's photos move to new names.** A photo's address kept
  working after a moderator hid the report. Renaming (copy, point the row,
  delete the old) rather than a private store for hidden reports keeps one
  public store and one way to serve photos. A report being checked keeps
  its names, so one a moderator keeps is back at once.
## Security review 5: links, same photos, uploads, oracles, names (5 December 2026)

A reviewer attacked a running copy over HTTP; the coordinator decided each
finding.

- **Links go only to their own stored address.** The lost-link email took
  every report and conversation the database matched without case and sent
  them all to the newest row's address. Where the database compares by
  Unicode rules, "gmaıl.com" (dotless i) matched "gmail.com", and the
  look-alike got the victim's owner link. Now the database match is only a
  first net: rows stay when their stored address is the typed one under
  `normalise_email`, and each stored address gets one email with its own
  rows (`contacts/recipients.py`). The grouping key is the exact stored
  address, or its lower case only when the address is ASCII, because
  Python's `lower()` folds the Kelvin sign onto "k" and Django's validator
  lets "İ", "ı", "ſ" and the Kelvin sign through. The other lossy
  comparisons (`email_hash` for limits, the blocklist, the conversation's
  sender key, writing to your own report, alert subscriptions) decide only
  whether to count, refuse or skip; none chooses a recipient.
- **Only active reports count for the same photo.** Resolved and expired
  reports counted, so an owner who reposted her photo after resolving was
  held. No exemption for the same email address: the address on a new
  report is typed and unproven, so anyone who knows an owner's address
  could copy her photo unheld. Cost: one person with two active reports
  that share a photo has the second held until a moderator looks.
- **Only posts a view takes count as uploads.** Sixty one-byte posts with
  no token to an address that does not exist used up the upload hour for
  everyone behind that address. The middleware now counts in
  `process_view`, after the CSRF check, and only for the views in
  `core.uploads.FILE_VIEWS`. The size cap of the upload handler stays
  where it was. The admin is no longer counted: it needs a staff sign-in.
- **More office names are refused.** "Veterina Zagreb", "Vet Ana", "Dr vet
  med Horvat" and "Skl. za životinje" passed. The stems are now "veterin",
  and "vet", "dr" and "skl" as whole words. Honest names checked in the
  unit tests: Iveta, Svetlana, Veton, Drago, Dragica, Andrea. "Vet" alone,
  accepted before as a possible nickname, is now refused.
- **Two oracles closed.** The manage address without a valid link or
  cookie answered 403 for a report in any status and 404 for none, so an
  outsider could tell a hidden report from a deleted one; now it answers
  the 403 "no access" page for every well-formed id, which helps people
  with an old link. The short address answered "being checked" for any
  start of a checked report's id from four letters, so the id could be
  walked letter by letter (131 requests); now only the six printed letters
  and the complete id (the QR code holds it) say so.

## About and support pages (built 5 December 2026)

The owner asked for a page saying what the site is for and that it stays
free, and for a page for donations towards the hosting and his costs.

- **The promise is narrow.** The about page promises that everything needed
  to get a pet home (posting, the list and map, messages, alerts, the
  poster and share images) is free and stays free, with no ads, and that
  anything added later that costs money will be an extra. It does not
  write "forever" as a guarantee and promises nothing about data: it links
  to the privacy page. The wording is the owner's to confirm
  (`docs/NEEDS_OWNER.md`).
- **"One person", no name.** Until the owner decides otherwise. Since 6
  December 2026 the about page speaks as that person, in the first person
  singular and from the owner's own words of that day: why the site exists,
  no intention to make money from it, donations only if the costs outgrow
  one person. The Croatian uses only present tense and future forms that do
  not show the owner's gender.
- **The support page is hidden until configured.** Which donation route is
  legal and sensible for a private person in Croatia is not settled, so
  without `DONATION_URL` or the pair `DONATION_IBAN` and
  `DONATION_RECIPIENT` the page is a 404 and nothing links to it, as with
  `PLACES_VISIBLE`. The values are checked at start-up
  (`core/site_donation.py`): a bad address or IBAN stops the start rather
  than showing a reader a broken way to pay. Any country's IBAN is
  accepted, because a payment service may give the owner a foreign one;
  reports keep their Croatian-only rule.
- **It says it is not a charity.** The money goes to a private person, who
  can give no receipt for tax purposes; a reader must know that before
  giving. The page also says a donation buys nothing, and that the site
  never asks for money in a message, an email or a report, which is what
  the scam rules (`messaging/safety.py`, `reports/public_text.py`) assume.
- **Donations pay for the servers only.** Since 6 December 2026 the page
  says donations pay only for the server, the domain and sending email,
  not the time of the person who runs it, after the owner's intent (no
  business; donations at most pay for the servers).
- **Separate from `FUNDRAISING`.** That switch is for fundraisers on
  reports; the support page neither reads nor changes it.

## Telling the person who runs the site (built 5 December 2026)

Approved by the owner on 5 December 2026 (`docs/NEXT.md`). Backups are not
part of it: they wait for the choice of server.

- **One address, `OPERATOR_EMAIL`**, required with debug off like
  `CONTACT_EMAIL` (it may be the same). One address because one person runs
  the site; with debug on and none set nothing is sent, so a laptop needs
  no mailbox.
- **"Čeka te odluka" is grouped and counted at send time.** A report going
  to "being checked" (every cause, through `put_in_review`), a reported
  conversation and a held message queue it; at most one per
  `OPERATOR_EMAIL_INTERVAL_SECONDS` (15 minutes) through the same
  `jobs/grouped.py` as the other grouped emails. It counts with the
  admin front page's own function, so the two never disagree, and sends
  nothing when a moderator already decided. The first email goes out at
  once, like the other grouped emails: a waiting report is off the site.
  The setting is named in seconds like `MESSAGE_NOTIFY_INTERVAL_SECONDS`.
- **Numbers and links only.** A mailbox is outside the site's retention and
  its access control, so the email names no report, person, address,
  message or photo. The moderator reads the details in the admin.
- **Error alerts through a small logging handler of our own, not Django's
  `AdminEmailHandler`.** That handler puts the log message in the subject
  (for a request, "Internal Server Error: " and the path, which in an owner
  link holds the token) and its reporter writes the request's GET, POST,
  cookies, headers and every frame's local variables into the body; its
  filtering hides only names that look like secrets. A restricted reporter
  would have to override most of it, and the subject would still need a
  new handler. Ours (`operations/error_alerts.py`) builds the email from
  the route name, the exception's class and the traceback's file, line and
  function names, sends it through `adapters/email.py` like every email,
  and limits it to one per error an hour with `core/ratelimit.py`. The
  message is left out because database errors quote the values they were
  given.
- **Jobs and periodic tasks opt in.** Only records with an exception from
  `django.request`, and records that carry `alert_source` (a job that
  failed for good or whose worker died five times, a periodic task that
  raised), are emailed. Other `logger.error` calls stay in the log: they
  were written for the log and some name ids.
- **A database that is down sends no alert**: the limiter counts in the
  database cache, and an email per request while it is down would flood
  the mailbox. The health address answers 503 "database" instead, for an
  outside uptime checker.
- **The health address reads a heartbeat row.** The worker's periodic-task
  clock lives in its process, so the periodic task
  `operations.record_heartbeat` writes the time every minute; 10 minutes
  without it is "worker". `/stanje-sustava/` has a hyphen, so it can never
  be a report's short code, and is not rate-limited because nothing about
  the request is read and the answer is one word.
## Search engines and the count of pets home (built 5 December 2026)

Approved by the owner on 5 December 2026 (`docs/NEXT.md`); the details
below were decided by the orchestrator and wait for the owner
(`docs/NEEDS_OWNER.md`).

- **Only active reports are open to search engines.** Being found is what
  a public report is for. A resolved or expired report's page says
  noindex; hidden and checked reports already answer 404. `/sitemap.xml`
  (`django.contrib.sitemaps`) lists the fixed public pages and every
  active report with its last change, from the list's own query and
  public columns only, with addresses from `SITE_URL`.
- **Closed by default, with the `X-Robots-Tag` header.** Every response
  says `noindex` unless its view opened it (`core/search_engines.py`).
  A header and not a meta tag, because it also covers the share images,
  the poster, error pages and any page added later without touching a
  template; Google treats both the same ("They have the same effect",
  https://developers.google.com/search/docs/crawling-indexing/block-indexing).
  The few meta tags that said noindex before were removed, so there is one
  way for the whole site.
- **robots.txt blocks only `/admin/`.** Google's same page: a page blocked
  in robots.txt is never fetched, so its noindex is never seen and its
  address can still be listed. So the noindex pages stay crawlable.
- **A filtered list is noindex, not canonical.** An open page is open only
  at its plain address with GET (`is_open_address`): `/oglasi/?type=lost`,
  a later page and a form's answer say noindex. A canonical link is only a
  hint and would need one per page; noindex is one rule. Links on those
  pages are still followed, and the sitemap names every active report.
- **The count is what the poster said.** The about page and, under the
  latest reports, the home page say how many pets "have come back home, as
  their owners said when closing their reports": the site never claims it
  brought an animal home. A lost or found report counts while it is
  resolved as home by a poster whose address is confirmed and moderation
  never hid it; reactivation or a hide takes it out. Only lost reports can
  end "home" today (`reports.services.outcomes_for`).
- **A tally that survives retention.** One row per month with a number
  (`HomeTally`, no report id, nothing personal), and the month on the
  report (`Report.home_counted_in`) so it counts once and leaves the right
  month. `reports.home_count.settle` runs inside `change_status`,
  `put_in_review`, the moderator's keep and hide, the flags' clean-up, an
  admin save and the poster's confirmation. Shown from
  `HOME_COUNT_SHOWN_FROM` (5), so the first days do not say "1".

## Croatian and English (5 December 2026)

The owner decided on 5 December 2026: the whole site in Croatian and
English, with a language switch. The rules below are the orchestrator's
and wait for the owner (`docs/NEEDS_OWNER.md`). Built: the addresses, the
switch, alternates, dates, the catalogues, the
emails, sharing, the English copy of every page and the English journey
with its crawl (`docs/ARCHITECTURE.md`, "Languages").

- **Addresses (D1).** Croatian stays at today's addresses, so every link,
  QR code and short code keeps working. English lives under `/en/`. The
  admin, the media route and the addresses for machines (health, sitemap,
  robots) stay outside the prefix. Path words are not translated.
- **The address is the language (D2).** No language cookie, no redirect,
  no `set_language` view. Every page has a switch to the same page in the
  other language, `hreflang` alternates, a canonical for its own language
  and a language-aware `og:locale`.
- **One switch, in the header (D3; the owner's decision of 5 December
  2026, evening).** The other language is offered in one place only: the
  header's far right, on every screen width, as its code ("EN", "HR")
  named for a screen reader by the language's own name. This replaces the
  first build, which offered it three times: a link in the header from
  48rem, one in the footer, and a "suggestion line" under the header for
  a browser whose Accept-Language preferred the other language (with
  `Vary: Accept-Language` on every answer). The owner rejected the
  repetition as unprofessional; the footer's link and the suggestion line
  are gone, and Accept-Language changes nothing on a page.
- **One printed address (D4).** QR codes and the typed short address never
  carry a prefix and open the Croatian page, whose header switch leads an
  English reader to the English one. `/en/<code>` opens the English page. That is
  the clickable link in an English share text (`codes.short_url` follows
  the active language); the English poster and images print the address
  without a prefix, like the Croatian ones.
- **Sharing (D6).** The people who may see the animal read Croatian. A
  Croatian page's share block is as before. An English page's (the report
  page, after posting, the manage page and a resolved report's "Tell the
  places where you shared it") offers first the Croatian set, under "In
  Croatian", its picture, poster and text labels marked "(in Croatian)",
  its texts `lang="hr"`, the share sheet's button the page's filled one;
  then the English set folded in a `<details>` "In English", the same
  layers with an outlined button, the `/en/` link, the English poster and
  pictures, and no second QR code (it would be the same code). Folded, so
  the block is not twice as long on a phone. `reports.sharing.offered`
  builds the Croatian set under `translation.override`. The poster, the
  images and the link preview follow their address's language. The
  English set's picture is fetched for the share sheet when the folded
  "In English" line comes into view, like the first set's.
- **Emails (D5).** In the recipient's stored language: `Report.language`
  for the owner, `AlertSubscription.language`, `Participant.language` for
  the person who wrote (the poster's side of a conversation reads the
  report's). No migration. `Report.language` is the language of the page
  where the owner posted, then of the page where they last saved the edit
  page. "Send me my links" uses the language of the page the form was sent
  from, whatever the reports were posted in. Every email to a visitor is
  built and sent inside one `translation.override`
  (`adapters.email.send_in_language`), so an English email's links are
  `/en/` addresses and its public objects and labels are English; Croatian
  emails did not change. English email wording is fixed in `locale/en`
  (a paragraph after "Hello," starts with a capital letter in English).
- **Not translated (D7).** What people write, district names, place names,
  the places' staff notes.
- **English copy (D8).** Fixes go in a sparse
  `locale/en/LC_MESSAGES/django.po`, never by changing msgids. British
  English. English that takes its gender from Croatian grammar gets
  neutral wording: the share texts, the share image and the poster say
  "this pet" and "it" ("Seen this pet? Get in touch:", "Please do not
  chase it."), never "him" or "her" from the Croatian noun; the colour
  list drops Croatian's "colour:" ("Rex, black, white"); the share
  image's green band says "BACK HOME". The pages' English (slice E,
  `locale/en` "Slice E: pages") says "email", never "e-mail"; "text
  message", never "SMS"; "premium-rate number" for a special tariff; "pet
  passport" for the Croatian "knjižica"; examples a British reader knows
  (`name@example.com`, a foreign number with "+44"), and the map's dots
  read L, F and S. Where the English msgid lists less than the rules check
  (the chat apps), the English text says "such as". A Croatian page does
  not change by one character.
- **Croatian on purpose (D16).** On an English page, text that is Croatian
  on purpose carries `lang="hr"`: the Croatian share set's texts, the
  switch to Croatian. District and place
  names do not: they are names, like "Maksimir" in an English sentence.
- **The English privacy page (D17)** says what the Croatian one says,
  section for section, and adds one line at its top, in English only: it
  is a translation, and where the two differ the Croatian text applies.
- **The failure page (D18).** `templates/500.html` takes the language the
  request's address activated, through the catalogues (files, no database,
  session or context processor); a failure before that is in Croatian.
- **Dates (D9).** One helper (`core/dates.py`) whose format strings are
  translated msgids: Croatian exactly as before, English with the month's
  name ("4 Dec 2026", "4 Dec at 19:11"), never a bare "4. 12.", which
  reads either way. 24-hour times in both. The share image's
  `LAYOUT_VERSION` was bumped.
- **Catalogues (D12).** Builders commit `.po` files, never a `.mo` file;
  the person who merges compiles and commits them. `make messages` writes
  Croatian only and already ran with `--no-location`, so line numbers never
  churned and no `--add-location=file` was needed. `make compilemessages`
  compiles both languages and runs before `make run`, `make test` and
  every BDD target; the Dockerfile compiles both.
- **Tests (D13).** One `english.feature` journey and one crawl over the
  `/en/` pages and English emails (`bdd/support/english.py`:
  `croatian_on_page`, `crawl`), `languages.feature` for
  the addresses and the switch, one unit test over the catalogues, and
  `/en/` twins in the privacy address list. The Croatian suite stays as it
  is.
- **Admin (D14)** stays Croatian whatever the browser asks for, and so do
  the emails to the person who runs the site.
- **Where the switch is (D15).** Replaced by D3's one switch in the
  header (the owner's decision of 5 December 2026, evening). It was a link
  in the footer of every page and in the header from 48rem, with the
  suggestion line for phones, where the header was thought to be full.

## An animal found dead (5 December 2026)

Approved item 4 (`docs/NEXT.md`). Decided for the owner; open questions in
`docs/NEEDS_OWNER.md`. How it works: `docs/ARCHITECTURE.md`, "Animals no
longer alive".

- **A tick, not a report type.** A dead animal is still found or seen: the
  list's filters, alerts, finds nearby, matching, flags and retention need
  no new branch. One column, `is_dead`, on found and spotted reports only.
- **Plain words.** "Pronađena uginula mačka", "Cat found dead": an owner
  must understand at once; a euphemism ("preminula", "nije više s nama")
  could be missed, a graphic word would hurt. "Uginuo/la" is the usual
  Croatian word for an animal. Never in capitals, never with "!", never the
  upbeat lines of a live find.
- **No photo unless asked for.** A neighbour scrolling the home page, a
  group sharing a post or a poster on a lamp post would otherwise show a
  dead animal to people who did not choose to see it. The report page
  folds its photos behind one press, with no script, because the photo of
  a collar or a marking is what lets an owner recognise their pet. No
  poster at all.
- **The owner's own ending** "found, but no longer alive" (`died`): before
  it, an owner whose pet died could only "close" the report, and its
  pictures said only "closed". It is never counted as home. The band is
  the plain grey one, and the share update starts "Novost:" without
  capitals.
- **Kept as they are**: the asks in share texts ("Je li vaša? Javite se:"),
  the map's coloured dot and letter, and the subject lines (which name the
  species, or the headline in plain letters).
- **Unticking** makes an ordinary report again even without a photo: the
  poster chose to post without one, and asking for one then would lose
  the report's edits.

## The report links in the header only (6 December 2026)

The owner's decision of 6 December 2026: the footer's first group,
"Oglasi" (Objavi oglas, Svi oglasi, Karta), repeated the header's three
links on every page, and the owner refuses the same link in two places
(one place per function, like the one language switch). The footer keeps
two groups, "Pomoć" and "O stranici". Alternative: keep the group for a
visitor who scrolled to the bottom; rejected by the owner as clutter, the
header being on every page at every width from 320 px.

## Hosting plan (nothing is deployed yet)

The app is containers plus Postgres, so it can run anywhere. The planned
near-zero-cost setup, all in the EU:

1. Web app on a scale-to-zero container service.
2. Managed Postgres with PostGIS and pgvector on a free tier that sleeps when
   idle.
3. Photos in S3-compatible object storage pinned to the EU.
4. The photo-matching worker on the owner's always-on home machine, pulling
   jobs from the queue so no ports are open.
5. A transactional email provider, not chosen yet.

The fallback is one EU server running the same containers. Free tiers change,
so check current limits before setting any of this up.

## Build order

1. Lost, found and spotted reports with contact through the site (built).
2. A design pass and the form shortening (done 1 December 2026).
3. Poster and share image, radius alerts, the 7-day search plan and nudges
   (built 2 December 2026).
4. A static emergency page with phone-verified 24/7 clinics and a red-flag
   checklist, no AI (the pages are built and switched off, with an empty
   list and no checklist; 4 December 2026).
5. The matching worker and "look-alikes nearby" (built 2 December 2026,
   not shown to owners yet).
6. Found-stray flow and foster signup.
7. A triage questionnaire, only after a veterinarian has reviewed it.
8. Vet prices, clinic-published prices only.
9. Adoption, built around what rescue associations need.

Built outside this list: video and fundraiser links, flags, emails about
finds nearby and the district from the pin (4 December 2026).

Partners are contacted after there is something to show, not before.

## Constraints from Croatian law that shape features

- A person who finds an animal has a duty to report it to the shelter within
  a few days, and free-roaming cats are meant to be sterilised and returned.
  The found-stray flow has to send people to the city shelter's line first.
- Diagnosis and prescribing are reserved for licensed veterinarians. The
  emergency page must stay at "how urgent is this" and "which clinic is
  open", never a diagnosis or a dose.

## Open questions that need a Croatian lawyer before those features launch

1. Whether an online triage guide counts as veterinary activity.
2. Whether clinic prices may be republished, and prices taken from invoices.
3. What consent and retention rules apply to passing adopter or foster
   details to rescue associations.
4. A read of the privacy page.

## Name and domain

The name is Repići. On 1 December 2026 the .hr registry search showed
`repici.hr` as not registered. The registry's rules on who may hold a name
directly under .hr, and the price, have not been checked.
