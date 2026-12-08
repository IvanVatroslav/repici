# Repići: working notes for Claude

## Intent (read this first)

The owner, 6 December 2026: "intent je prvenstveno da bude uputa i mjesto za
ljude da se snađu oko nevolja oko ljubimaca i općenito da ljudi pomažu
međusobno, em s donacijama em s utočištima", and "da se pomogne životinjama
što više, to je ideja."

Repići is where a person turns when something goes wrong with a pet, and
where people help each other help animals:

1. Lost or found: the pet gets home.
2. Hurt or poisoned: what to do this minute, and the nearest vet to call
   now, wherever in Croatia the person is.
3. Everyday questions: what cats and dogs may and may not be given, and why.
4. An animal needs a home, for good or for a while: people with room and
   people looking for a place for it find each other.
5. Donations and shelters: people help each other.

It is built for someone in a panic, on a phone, who has never seen the site.
So every page leads to the one thing to press next, every sentence is true
and says how it is known, and a new part is designed with the whole site in
mind, never as a piece on its own.

It is not a business: "nemam namjeru monetizirati ovo ... prvenstveno je
stvarno moja plemenita želja pomoći životinjama." No ads, nothing sold;
donations at most, to pay for the servers if traffic ever needs it. The
site says so itself.

## What exists

Repići ("little tails") is a free website that started with lost pets in
Zagreb, Croatia. Cats come first, dogs are included. People post lost, found or
spotted reports with photos and a map pin, with no accounts, and a finder and
an owner can write to each other through the site without seeing each other's
contact details.

Before changing a part, read what `docs/ARCHITECTURE.md`,
`docs/DECISIONS.md` and `docs/NEXT.md` say about it and its entry in
`docs/HISTORY.md`: search for the part's name and read those sections.
Do not read these files whole unless the task is about the whole file
(together they are over 350,000 characters), and do not open this file
with a tool: it is already in your context. `README.md` has the setup.

## The owner's rules (do not bend these)

1. **Behaviour is tested by BDD against the live app; unit tests are only
   for pure logic** (the owner's change of 4 December 2026, because the BDD
   run took 8 minutes then; since 5 December it runs in 4 shards, which
   took 5.5 to 15 minutes that day on a laptop busy with other suites).
   Anything a person does through the UI is tested
   only by the Gherkin scenarios in `bdd/features/`, run through a real
   browser against the really running app with `make bdd`. Every new
   behaviour ships with a scenario. The owner on 6 December 2026, when the
   suite had 830 scenarios and had run whole four times that day: "prekini
   toliko testova nemrem, ili ih ne runnaj stalno to je previse". Until
   the owner says more, the orchestrator reads that so: one scenario per
   behaviour with its boundaries, never a table of widths, languages or
   values that repeats one behaviour; a change is proven by the feature
   files it touches, run once by whoever made it, and nobody repeats that
   run; the whole suite runs at most once a day, before that day's push to
   `main`, or when the owner asks. The BDD
   steps never import the app's code or read its database. Unit tests
   (`<app>/tests/test_<module>.py`, Django's `SimpleTestCase`, `make test`,
   seconds) are only for functions that take values and return values with
   no browser, no HTTP and no database: link and IBAN rules, phone numbers,
   wording, message safety rules, scoring arithmetic, grid snapping, signed
   tokens. Never use Django's test client for views, never add pytest, and
   never write a unit test that needs the database. Each unit test has a
   one-line docstring saying which intent it protects, and was seen failing
   once against broken code before it was committed.
2. **Ask before assuming.** If it is unclear what a task involves or which
   deliverable is wanted, ask first.
3. **Pick tools on their merits**, not on what the owner already knows.
4. **Say what is true.** Report what was actually run and what was not. The
   containers and CI have never been run; do not describe them as working
   until they have been.
5. **CI runs by hand only, never automatically.** `.github/workflows/` may
   only use `workflow_dispatch`. Never add `push`, `pull_request`, merge,
   `schedule` or any other automatic trigger, to any workflow.

## Commands

```sh
make venv            # create .venv and install dependencies
make bdd-install     # install the BDD suite's dependencies
make models          # download the matching model weights (~460 MB, .models/)
make run             # web server (needs DATABASE_URL)
make worker          # background worker
make test            # unit tests of the pure logic (seconds, no database)
make bdd             # the whole BDD suite, 4 freshly started apps at once
make bdd-quick       # the same without @matching, @short_expiry, @small_limits
make bdd-tour        # phone-size screenshots of the main pages
make lint            # ruff check and format check
make fmt             # ruff: fix what it can, then format
make check           # Django checks and migration check
make messages        # extract translatable strings into locale/hr
make compilemessages # compile the translations
make audit           # pip-audit over the pinned requirements files
make deploy-check    # Django's check --deploy with production-like settings
```

`make bdd` needs Postgres with PostGIS and pgvector already running and a
`DATABASE_URL` that may create the `pet_bdd_1` to `pet_bdd_4` databases
(`pet_bdd` with `BDD_SHARDS=1` or a named feature). It drops and recreates
them on every run.

## Decisions that are settled

- Python, Django, Postgres with PostGIS and pgvector, server-rendered
  templates with a little JavaScript. Everything in containers.
- Every outside service sits behind `adapters/` (storage, email, maps, vision) or
  `jobs/` (the Postgres-backed queue). No vendor SDK calls anywhere else.
- No user accounts. Ownership is an emailed private link plus a signed cookie.
- Email is required on every report. Agreeing to be contacted is required for
  lost and found reports and optional for spotted ones.
- The exact map pin, the poster's email and phone, the microchip number, the
  secret mark and the photo's own GPS are private. The one exception (the
  owner's decision of 4 December 2026): a poster may tick "show my number on
  the report and the poster" (off by default); then, only while the report
  is active and after the poster confirmed their email, the report page offers a `tel:` link and the poster prints the
  number, through `PublicReport.public_phone` (`contacts/disclosure.py`),
  and nowhere else. Public pages get only
  `reports.public.PublicReport` objects and a pin snapped to about 150 m.
  This privacy boundary is the most important property of the codebase. If
  you add a page, an email or a public field, extend `bdd/features/privacy.feature`.
- The UI is Croatian (informal "ti") and English (British), through
  Django's translation system with English source strings. Croatian keeps
  the plain addresses, English is under `/en/`; the address is the
  language (no cookie, no redirect), and the admin and the emails to the
  person who runs the site stay Croatian (`docs/DECISIONS.md`, "Croatian
  and English"). `locale/en` is sparse and kept by hand; builders commit
  `.po` files, never `.mo` files. Code, comments, commits and docs are in
  English.
- The product name comes only from the `SITE_NAME` setting.
- Do not copy code from AGPL projects or from projects with no license. See
  `THIRD_PARTY_NOTICES.md`.

## State of the project

Built and covered by BDD scenarios: posting the three report types, managing
a report without an account, photo upload rules including HEIC, browsing with
filters and a map, contact through the site with scam safeguards, moderation
in the Django admin, expiry and data retention, the poster and share links,
the search plan with reminder emails, and radius alerts (`alerts/`: email
only, double opt-in, grouped, matched on the public point, one-click stop
link). Alerts have only been seen in the BDD mail catcher. Also built (4
December 2026) and hidden until `PLACES_VISIBLE=1` and a place is published: the vets and shelters
pages (`places/`, `/hitno/`, `/veterinari/`, `bdd/features/places.feature`);
the list stays empty until the owner publishes places in the admin, after a
phone call or from the drafts' sources alone (`docs/NEEDS_OWNER.md`).

Also built (2 December 2026, slice 3): the cats-first search plan for lost
cat and dog reports and reminder emails on days 1, 3, 7 and 30 with signed
"still looking" / "home" links that need a confirmation. Reminders go only
to confirmed addresses. Seen only in the BDD suite with delays of seconds.

The look was redone on 3 December 2026 (see "Design" below). It has never
been seen on a real phone.

The suite also runs on native Windows (README, "Run on Windows"): Postgres in
`.pgdata`, tools in `.winenv`, the app under waitress because gunicorn cannot
run there. On 1 December 2026 `make lint`, `make check`, `make bdd` (100
scenarios) and `make bdd-tour` passed that way; on 2 December 2026, after the
review fixes, `make bdd` passed with 147 scenarios (3 tour scenarios skipped)
and `make bdd-tour` passed too; later that day, after the second review,
`make bdd` passed with 161 scenarios (4 tour scenarios skipped, model files
present) and `make bdd-tour` passed with 4. It has not been run on Linux since the
redesign.

Known problems, most important first:

1. The Dockerfile and `docker-compose.yml` have never been run. The CI
   workflow ran twice by accident on push (before it was made manual) and
   failed both times at "Add pgvector to the PostGIS service container";
   lint passed. It has not been fixed or run by hand since. Its
   "Translations compile" and "Django checks" steps set only
   `DJANGO_SECRET_KEY`, so they will fail at settings import: with debug
   off the settings need the four production variables, `CONTACT_EMAIL`,
   `OPERATOR_EMAIL` and `PRIVATE_MEDIA_ROOT`. It has no unit-test step.
2. The privacy page is a draft and needs a legal read.
3. No LICENSE file has been chosen yet.
4. The lost-link form ("Pošalji mi moje poveznice",
   `/izgubljena-poveznica/`) allows 3 requests per hour per address, so
   anyone can make the site send a poster up to 72 link emails a day, and
   every request rotates the address's owner tokens and the tokens of its
   confirmed open conversations, and since 5 December 2026 ends its
   reports' reminder links (older emailed links stop working).
   Lowering the limit is the owner's call.
5. Confirmed alert subscriptions are kept until their stop link is used;
   there is no retention limit for them. The owner's call.
6. The reminder scenarios on the short-expiry instance have a few seconds
   of margin: the owner must confirm within 10 s of posting, and "home" must
   be pressed within 8 s of the first reminder. They have not failed, but a
   very slow machine could make them flaky.
7. Anyone who knows a finder's address and a report they wrote about can,
   through the contact form, rotate the finder's conversation token (links
   in older emails stop working; the cookie and the new email still work)
   and use up the address's daily contact-form allowance. Bounded by the
   daily limits. Logged in `docs/NEEDS_OWNER.md`; the owner's call.

The dated record of every change (what changed, what was run and with
what result, what nobody has seen yet) is in `docs/HISTORY.md`. Read the
entry of the part you are changing, not the whole file, and add new
entries there, never here. This file is loaded into every request of
every agent, so every line here is paid for on every step (on 7 December
2026 the record was 1,178 lines, about three quarters of this file).

No next slice is chosen; what each built slice left open is in
`docs/NEXT.md`.

## Design

The look follows Petco Love Lost (petcolove.org/lost), which the owner picked
as the reference on 3 December 2026 after rejecting "butter and plum" as
generic. Only the manner is borrowed, measured from their pages: our name,
photos, colours and typeface are our own. Read Anthropic's `frontend-design`
skill before changing the look; the owner asked for it. The design fixes of
5 December 2026 were made without it, because it is not installed in the
environment that made them.

- White page. A real photograph fills the first screen of the home page and
  fades into the page through a mask on the photo itself (`static/img/hero-cat-*.jpg`,
  CC0, see `THIRD_PARTY_NOTICES.md`); the words sit beside it only on a desk.
- The header has a small violet mark, a tapered tail curling forward
  (`static/img/mark.svg`; the favicon `static/img/favicon.svg` is the same
  tail in white on a violet rounded square) before `SITE_NAME`, and marks
  the section you are in (`aria-current`, violet, bold, underlined). At its
  far right, behind a thin divider and in the navigation's manner, is the
  site's one language switch, "EN" or "HR" (heard as "English" or
  "Hrvatski"), on every screen. The items are "Objavi oglas", "Oglasi",
  "Karta" and, while the vets pages are shown, "Hitno" ("Urgent" in
  English; the page itself is "Hitno: veterinari"). While "Hitno" is in
  the header, "Karta" is there from 48rem only (on a phone the list page's
  own list and map switch leads to the map); without it, "Karta" stays at
  every width. The header is one line inside its side
  margins at every width from 320 px up, the brand on the page content's
  left edge and the switch's code on its right edge. Measured on a page of
  each item and one of none, in both languages (6 December 2026), with
  "Hitno" (the larger need; with "Karta" instead each step needs about
  10 px less: 336, 377 and 425 px, and 480 px on a desk): the
  phone header needs 436 px with the larger brand, so it starts at 30rem
  (480 px); below that the brand is a size smaller and the links closer
  (7 px each side). Below 25rem (400 px; the full label needs 388 px) the
  first item shows "Objavi" ("Post") instead of "Objavi oglas" ("Post a
  report"); the short form is only seen, the link's name and what a screen
  reader hears stay the full label. The site's name is shown from 22.5rem
  (360 px; it needs 347 px); only below that is the brand its mark alone.
  From 48rem, with "Karta" and "Hitno", the header needs 555 px. One set
  of breakpoints serves both states. Labels are centred in their
  reserved boxes, which gives the more even gaps: at least 14 px between
  the words, none more than twice another, 16 px after the name. The
  breakpoints are the measured needs plus at least 12 px, never single
  test widths. Nothing else offers the
  other language (the owner's decision of 5 December 2026, evening). The
  footer is a thin line, the mark, one sentence ("Besplatna,
  nekomercijalna stranica za ljubimce u nevolji.", in two lines' room)
  and a labelled `nav` of
  two groups: "Pomoć" (Prva pomoć i
  otrovi when the first-aid section is shown, Što smije, a što ne when
  the food guide is shown, Obavijesti e-mailom,
  Pošalji mi moje poveznice) and "O stranici" (O nama, Podrži stranicu
  when set up, Privatnost, Piši nam); each list is named by its label, not
  a heading. Posting, the reports and the map are in the header only,
  never in the footer (the owner's decision of 6 December 2026), and so
  is "Hitno". The
  groups stand one under the other below 32rem (two columns would break
  the longest links on a phone), side by side from 32rem, and beside the
  brand block on a desk.
  The chrome does not move between languages or between pages: pressing
  the switch changes only the words. Each header item reserves the wider
  of its two labels in bold, the current item's weight (the shown label in
  `data-label`, the other language's in `data-twin`, above the shown one
  at no height and hidden), so the header is identical on every page; the
  switch has one fixed width (its tap target is 44px wide, drawn by a
  layer that moves nothing), the footer's groups
  sit in fixed tracks (`minmax(0, 1fr) 14rem` from 32rem, `14rem 14rem`
  from 48rem), its sentence keeps two lines, and "Piši nam" has its label
  on one line and the address (a setting) under it, in "O stranici",
  which has the whole column on a phone and a `14rem` track from 32rem:
  an address of up to 30 characters is never broken, a longer one breaks
  inside its track.
  `languages.feature` sweeps 320 to 480 px in 10 px steps plus common
  phones, in a phone-like browser, and 600 to 1280 px, on the home, list,
  map and emergency pages, with "Hitno" and without it.
- One violet for every action: one filled button per page or form, every
  other action outlined. Deep indigo headings. At most one lavender tile per
  page, for what most needs setting apart (the next step or search plan, the
  "open the emailed link" step on the manage page while it is open, the
  secret-mark reminder in a conversation); everything else is plain sections
  separated by thin lines, and notices (success, warning, the error summary,
  the resolved and expired bands) are outlined: white, a thin line and a
  4px left rule in their colour. A tile's heading is an h2 of 20/28.
  Destructive actions come last, in a quiet grey outline; on the delete and
  "not my report" confirmations "Odustani" is the filled button. Nothing is
  green but the "Pronađen" chip and success notices ("Kod kuće je" is an
  outlined button). In a conversation your own messages are the stronger
  tint with a violet left rule, not filled violet; the page opens at the
  newest message, and the safety advice sits under the messages, open with
  the first message and folded after. On the manage page the search plan
  shows only today's part ("Cijeli plan" folds the rest; the owner's own
  view of the report page uses the same partial the same way), and unread
  messages come before it. Right after posting and on the manage page of an
  active report the share sheet's "Podijeli" is the filled button (none
  without a share sheet); on the public report page it is "Napiši poruku",
  with an outlined "Podijeli" pill beside it that jumps to the share
  block. On a resolved report's manage page "Podijeli novost" in "Javi i
  tamo gdje si dijelio/la" is the filled button and reactivation is
  outlined under it.
  On a phone a form's filled
  button runs the full width. On /hitno/ the places (or the button that
  finds them) come right under the h1 and the lavender tile after them,
  so the first "Nazovi" is on a phone's first screen; the home page's
  line under its buttons links "Najbliži veterinari", never vets "on
  duty". On /hitno/ and /veterinari/ only the first
  place's "Nazovi" is filled.
- The share block is short: the share sheet's button, the WhatsApp, Viber
  and Facebook pills (16/24 bold like every other button; side by side
  from a 25rem block, where each label keeps 12px on each side, one under
  the other below it) and "Kopiraj poveznicu"; on the poster's own
  pages also "Kopiraj tekst za grupu" and the poster. Everything else is
  under one fold, "Više načina dijeljenja", so every layer keeps a
  next-best path. Every page shows the same rows in the same order, each
  way once ("Kopiraj poveznicu" is not repeated in the Instagram fold);
  every row of a list keeps an icon's room, so all their words start on
  one line, and every copy row has the copy icon; the rows are 48 px tall
  and stand without gaps, and the group steps are help text with 16 px
  above them, inside their row: a lead line and a numbered list. The share sheet's "Podijeli" is as wide as the app
  pills under it (the block's width, at most 32rem), and two folds share
  one rule. On the manage page the actions under it end at the same
  edge (32rem). The image page's two formats ("Objava (4:5)", "Priča
  (9:16)") are choice chips in two equal tracks on one row at every
  width. On the report page the video and the fundraiser are sections
  set apart alike (a thin line, 32px above, 24px inside; right after the
  share block its last fold's rule is the section's, so one rule stands
  between them), and the video's button is as wide as "Podijeli". The report page asks "Je li ovo tvoja životinja?" once
  (the tile), the contact section is headed "Napiši poruku", and the safety
  advice stands once, at the form.
- Links come in three styles and disclosures in one (`site.css`, after
  `.help`): a link in a sentence (violet, underlined), `.link-action` for
  an action on its own line (bold violet, 48px tall, "Kopiraj poveznicu",
  "Natrag na oglase", "Pogledaj oglas" under a conversation's title),
  `.link-quiet` (grey, small: "Sumnjiv oglas? Javi nam", "Što spremamo
  i koliko dugo"), and every `<summary>` 16px bold violet, its title
  included, with a chevron that turns when open. Every space between or
  around a page's parts (sections, tiles, cards, lists, form rows) is 8,
  16, 24, 32 or 48px through `--space-*`; only the inside of small
  components (button and chip padding, borders, icon gaps) has its own
  values. A page ends 32px above the footer. Form labels are 500.
- No page is an empty shell: a page with nothing to show does not exist
  and nothing links to it (`places.public.places_shown()`,
  `firstaid.public.section_shown()`).
- The home page's three choices stand one under the other at every width
  (a pill never wraps); on a desk the words start at the top and the intro
  keeps two lines, so the heading and buttons sit still between languages.
- Forms: a tick box sits on the fields' left edge with its label, help and
  links in one column beside it; every radio and tick pill on the site
  (the animal, colours, sex, size, age, collar, coat pattern, the alerts'
  animals, the vets filters) is one system of equal tracks, two to a row
  from 320px and three from 30rem, each chip filling its track, the box
  unseen under the chip and the label 14/20 semibold chosen or not
  ("Riđa / narančasta" takes two lines inside the chip below about
  370px); the flag form's reasons, which are sentences, stand one to a
  row; the vets page's three kinds have three tracks of their own; the
  date and the time stand side by side at every width in
  shared rows (label, field, help), so a two-line label moves neither
  field. The share block's WhatsApp, Viber and Facebook are one row of
  equal tracks where the block is at least 23rem wide, else one under the
  other; the report page's action row has fixed tracks (the small pills
  6rem), so nothing in it moves between languages.
- Round is for things you press: buttons and chips are pills, 48px tall,
  bold. Tiles, cards, photos and fields have an 8px corner. The small
  chips and badges (a card's type, a first-aid urgency, a food guide
  verdict) are one height:
  each has a 1px border, transparent unless the chip colours it. A help
  line under a button, or under the map's legend, stands 8px under it.
  "Kopiraj IBAN" stands on its own line 8px under the number, at every
  width. On the manage page the conversations span the column like the
  tile (their words keep the reading width), and so does the rule above
  "Obriši oglas i moje podatke", so the page has two right edges: the
  share block with the actions, and every ruled, bordered or tinted block.
- Type is Figtree (SIL OFL, self-hosted in `static/fonts/`; the share image
  uses the TTF in `reports/fonts/`): 16/24 regular for reading, bold for
  headings and values, h1 28px on a phone and 36px from 48rem up. At or
  under 24px only 12, 14, 16, 20 and 24px (custom properties in `site.css`);
  small text is 14/20; h2 is 24/32 on a page and 20/28 inside a tile or box.
- A report is its photo first. On cards the type ("Nestao", "Pronađen",
  "Viđen") is a small chip on the photo, filled in its type's colour; without
  a photo the card shows the place large, at most three lines, on the soft
  tint. Cards and the report page give the date the same way ("prije 2
  sata · 4. 12. u 19:11"). Every date (a card, a message with its author,
  the line under the report's title, the manage page's conversations with
  their count; `.date-parts`, `templates/_when.html`) breaks only between
  its parts, never inside one, and no line starts or ends with a dot; the
  dot shows wherever the parts share a line. On the report page every photo is shown whole in
  its frame, never cropped; the photos are a swipeable strip on a phone
  ("1 / 3") and a grid from 48rem; on a desk the photos and, under them, the
  contact form are the left column (the owner's own view: the short
  "Poruke", then sharing and the rest, beside the search plan). On the manage page the look-alikes
  stand one under the other on a phone, so "Ovo nije moja životinja"
  keeps one line under its card.
  Titles say what happened to which animal, or its name, never the place;
  when (how long ago first) and where (a link to the map) sit right under
  the title, in the heading colour. The type chip shows only when the title
  is a name, the status only when it is not "Aktivan".
- Selected chips and radio pills are tinted (lavender, a 2px violet
  border; every chip is semibold whether chosen or not, so a chosen one
  does not grow, and every chip has the same violet border on hover),
  never filled:
  the one filled thing on a page is its main button. On the type chips the
  arrow keys only move the focus; Space, Enter or a tap shows the result.
  Rules that need `:has()` sit inside `@supports selector(:has(*))`.
- Pages without a photo (forms, manage, alerts) are one centred reading
  column on a desk (`block wrap` in `templates/base.html`).
- Reading text stops at 34rem (about 68 characters of Figtree), help text
  at 30rem. Map tiles are greyed so the
  coloured places stand out. Places on the reports map are 30px dots, 44px
  to tap, with a
  white ring and the type's letter (N, P, V), because the three colours are
  about equally dark; the legend repeats them. Leaflet's popup, zoom
  buttons (44px) and credit are redrawn in the site's manner and its
  controls are in Croatian (`static/js/map-base.js`); a popup opened with
  the keyboard takes the focus, Escape gives it back. The list and map
  switch sits right under the h1 on both pages. On a phone the map is 56%
  of the screen, fitted to its places. The list and the map share one
  filter layout (`reports/_filters.html`): the four type chips in four
  fixed tracks (one row at every width, the same place in both languages;
  English says "All"), then the other filters and their outlined
  "Primijeni" folded under "Filtri" on a phone and a column on a desk, "U
  blizini mjesta" as one fieldset (the place, the distance, the button).
  The count of results sits beside the list's switch; "Javi mi kad se
  nešto pojavi u blizini" sits after the results. On a card the place is
  one line with an ellipsis and the date never breaks inside a value.
- Every form lists all its errors at the top as links to their fields
  (`reports/_error_summary.html`, focused after a failed send), and a sent
  form's button is disabled and says "Šaljem..." (`static/js/submit-once.js`).
- The place picker's pin is our own violet pin (`static/img/pin.svg`); the
  picker is 260px tall on a phone so a thumb can scroll past it. The
  first tap at city zoom zooms in to the street and says "Pomakni oznaku ako
  nije točno."; a missing place is said above the map, outlined in red.
- The earlier bans on gradients and on a type label on the photo no longer
  hold: the hero fade and the chips are part of the reference. Still out:
  drop shadows, glassmorphism, glow, a coloured header bar.

All styles are in `static/css/site.css`; the comment at its top explains the
idea. Checked on 3 December 2026 in the desktop app's browser at phone and
desk width, and after the 4 and 5 December 2026 design fixes in headless
Chrome at 375, 768 and 1280 px; never on a real phone. Inline `style=`
attributes, inline scripts and `on...=` handlers are kept out of the
templates because the Content-Security-Policy refuses them.

The posting form shows the required fields, the place's optional name, the
consents and, on lost reports, the nearby-finds checkbox; every other
optional field and the phone are behind "Dodaj više detalja". The report
page leaves out any field the poster did not know.

Known small things: the native date field shows the browser's own language
(English in the headless test browser, Croatian on a Croatian phone). The
file picker's own button is hidden behind "Odaberi fotografije" where the
browser has `:has()`; older browsers show the native one.
