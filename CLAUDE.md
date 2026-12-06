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

Read `README.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md` and
`docs/NEXT.md` before changing anything.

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

Reviewed again on 2 December 2026 (the commits after `1dc6a87`): expired
rate-limit rows are now deleted hourly by the worker (the database cache
never deleted them, and every cache write counts the table); photo
embedding waits until no other job is due, and (since 5 December 2026)
periodic tasks also run between jobs, so a backlog delays an email or a
periodic task by at most the one photo being embedded; without the model files an embedding job ends at once with one log
line per process instead of five failing attempts per photo; "not my
animal" gives the same answer for any report id; the poster page has a
`<main>` landmark and is checked to print on one A4 page.

Hardened on 2 December 2026 after a review of that day's code (see the
commits after `0a0c0ed`): rate-limit counters no longer vanish five minutes
after their second hit (the database cache's `incr()` reset their lifetime,
so a paced attacker was never limited) and their windows now open at the
first hit instead of at the top of the clock hour or UTC midnight (the
"limited per hour" scenario failed when it straddled the hour); the contact
form applies the same limits to a first message, a fresh link and writing
to your own report, so a "too many" page no longer reveals who posted a
report or who wrote about it; the alert confirmation and the finder's first
link are sent again when the mail server refuses them the first time; alert
emails carry `List-Unsubscribe`; share images are cached per process.

Fixed on 2 December 2026, not yet reviewed by the owner: the contact form no
longer adds a message to an existing conversation from a browser that has
neither opened nor (since 4 December 2026) started it. It emails the address
a fresh link instead, which is also how
a finder who lost the first email and the cookie gets back in
(`docs/ARCHITECTURE.md`, "Starting").

Added on 2 December 2026, also not yet reviewed: a printable poster with a QR
code and sharing links on the report page (`bdd/features/sharing.feature`).
Never printed on paper, the code never scanned with a real phone. Then the
1080x1350 share image `/oglas/<id>/slika.jpg` (`reports/share_card.py`,
Pillow, drawn from `PublicReport` only, Figtree TTF in `reports/fonts/`): the
report page's `og:image` and a download link on active reports. Seen only as
files saved by `make bdd-tour`, never posted to a social network.

On 2 December 2026 `make lint`, `make check`, `make bdd` (142 scenarios) and
`make bdd-tour` passed on native Windows with the share image.

Added on 2 December 2026 (slice 5), not yet reviewed: look-alike matching.
The worker crops each photo with RF-DETR Small and embeds it with
open-noodle pet-recognition-base (both Apache-2.0, ONNX on CPU through
onnxruntime, weights downloaded by `make models`, never committed), and
`reports/matching.py` writes `MatchCandidate` rows. Owners of lost reports
see "Slični oglasi u blizini" only with `MATCHES_VISIBLE_TO_OWNERS=1`, which
is off by default until the owner's evaluation set is good enough; staff
see candidates in the admin. `bdd/features/matching.feature` uses four
public-domain cat photos (`bdd/support/cc0/`) and the real models. Run only
on the Windows laptop, never in the container; threshold and weights are
guesses from 19 photos (`docs/NEEDS_OWNER.md`).

Added on 4 December 2026 (slice 6, branch `report-links`), not yet
reviewed: one optional video link per report (Instagram, TikTok, YouTube,
Facebook; `reports/links.py`, fixed rules, tracking codes dropped, never
fetched), whose player loads only when the visitor presses the button
(`static/js/video-embed.js`); and, behind `FUNDRAISING` (off by default),
a fundraiser link (4fund.com, gofundme.com) and a Croatian IBAN with the
holder's name (`reports/donations.py`, mod-97) on lost and found reports,
shown with a warning. `bdd/features/links.feature` plus a privacy scenario.
`make lint`, `make check`, `make bdd` (188 passed, 4 skipped) and
`make bdd-tour` passed on native Windows that day. No player has been seen
playing a real video (the suite blocks every outside request), the new
blocks have not been looked at on a screen, and the legal questions about
publishing IBANs are open (`docs/NEEDS_OWNER.md`).

Fixed on 4 December 2026 (branch `review-fixes`, after three reviews), not
yet reviewed by the owner: the opt-in public phone (report page and poster
only), photos optional for sightings, labels that agree with the animal's
grammatical gender (`reports/wording.py`), a clear "open the emailed link to
hear about messages" step after posting, the finder's "Što sada?" box,
error summaries that list every error as a link, sharing first after
posting and on the manage page with a text for Facebook groups, prefilled
date and time, the Instagram player's height, and Django 5.2.20. Owner
items are in `docs/NEEDS_OWNER.md`. After these, `make lint`, `make check` and `make bdd`
(209 scenarios, 4 tour scenarios skipped) passed on native Windows;
`make bdd-tour` was not run.

Added on 4 December 2026 (same branch), not yet reviewed by the owner:
security headers and an admin login lockout from maintained libraries
(`docs/ARCHITECTURE.md`, "Security headers and lockout"). django-csp sends a
strict Content-Security-Policy on every page, the admin included (no inline
script or style, no eval); django-permissions-policy denies every browser
feature the site does not use; django-axes locks the admin sign-in after 5
wrong passwords for 15 minutes. With `DJANGO_DEBUG=0` the settings refuse
to load without `DJANGO_BEHIND_TLS_PROXY`, `DJANGO_SSL_REDIRECT`,
`DJANGO_HSTS_SECONDS` and `NUM_PROXIES`. New `make audit` (pip-audit) and
`make deploy-check` (`check --deploy`). Facebook's player is sandboxed
now. Never add an inline script, handler or style to a template: every
scenario fails when a page breaks the policy (`bdd/features/environment.py`).
That day, on native Windows: `make lint`, `make check`, `make bdd` (234
passed, 4 skipped), `make bdd-tour` (4), `make audit` (no known
vulnerabilities) and `make deploy-check` (clean, with the HSTS preload
warning silenced) passed. Seen by hand in headless Chrome: a YouTube and a
Facebook video playing in the sandboxed frame under the headers. Never
seen: TikTok's player playing (TikTok answered "rate limited"), the headers
behind a real proxy or HTTPS, the S3 photo host in the policy, any browser
but Chrome, the Dockerfile's changed build step. The CI workflow does not
set the four variables and will fail until it does (known problem 1).

Added on 4 December 2026 (after a user review), not yet reviewed by the
owner: visitors can flag a report ("Sumnjiv oglas? Javi nam", `flags/`).
Open flags from `FLAGS_TO_HIDE` (3) different networks give the report the
new status `review` ("Na provjeri"): off every public page until a
moderator hides it or keeps it in the admin list "Dojave o sumnjivim
oglasima"; a kept report is never hidden by flags again. A flag stores a
keyed hash of the visitor's network, never an address. Moderators see
flags in that list and (since 5 December 2026) as a count on the admin's
front page; `OPERATOR_EMAIL` is emailed the counts (see below). Limits per connection were raised (reports 20 an
hour, new conversations 60 a day, `docs/DECISIONS.md`); they and the flag
count need `NUM_PROXIES` to be right. `make test` (193), `make lint`,
`make check`, `make bdd` (231 passed, 4 tour scenarios skipped) and
`make bdd-tour` passed on native Windows that day. Seen only in the BDD
suite and one phone-size screenshot of the form; the admin list has not
been looked at on a screen. Owner items are in `docs/NEEDS_OWNER.md`.

Added on 4 December 2026 (four owner decisions after a user review), not
yet reviewed: an unconfirmed poster gets one email, without any of the
message, when the first message about a report arrives
(`FirstMessageNotice`); the browser that started a conversation can add
messages through the contact form but cannot read it
(`messaging/starters.py`); one optional photo per message, private, served
only by `/razgovor/<id>/slika/<message>/` after a rights check, stored under
a secret name in the same storage as public photos (a private storage
since 5 December 2026, see below); messages from an
unconfirmed sender are labelled "nepotvrđena adresa" and get a warning when
they give a phone number or name a chat app (changed on 5 December 2026,
see below: no label, the warning for every sender), and names that pose as an
office are refused (`messaging/risk.py`). That day `make test` (189),
`make lint`, `make check`, `make bdd` (234 passed, 4 tour scenarios skipped)
and `make bdd-tour` (4) passed on native Windows. Seen only by the suite's
headless browser and mail catcher: never on a screen or a phone, never with
S3 storage, and no test shows a photo's file is gone from storage after its
conversation is deleted. Owner items are in `docs/NEEDS_OWNER.md`.

Added on 4 December 2026 after a fake-report review, not yet reviewed by
the owner: the report's public text (name, description, area, donation
holder) refuses links, IBANs and phone numbers (`reports/public_text.py`),
and a ticked phone shows only after the poster confirmed their email
(`contacts/disclosure.py`). `make test` (204), `make lint`, `make check`,
`make bdd` (239 passed, 4 skipped) and `make bdd-tour` (4) passed on
native Windows. The new manage-page and posting sentences were checked
only by the suite, not looked at on a screen.

Added on 4 December 2026, not yet reviewed: the city district from the pin.
A report in Zagreb names the gradska četvrt of its public point wherever
its area is shown, after what the poster typed (`reports/districts.py`,
boundaries in `reports/data/`, the City of Zagreb's file under Otvorena
dozvola; computed in `to_public`, nothing stored, no migration). The
district never comes from the exact pin (`docs/ARCHITECTURE.md`, "Where a
report is"; a scenario in `privacy.feature`). `make test` (187), `make
lint`, `make check`, `make bdd` (230 passed, 4 tour scenarios skipped) and
`make bdd-tour` (4) passed on native Windows that day. Seen only in two
tour pictures (a card and a share image); owner items are in
`docs/NEEDS_OWNER.md`.

Added on 4 December 2026 (branch `worktree-agent-a97fce8276a6598eb`, on
`review-fixes`), not yet reviewed: owners of lost reports can tick "Javi mi e-mailom kad
netko u blizini prijavi pronađenu ili viđenu životinju iste vrste" on the
lost form or the edit page (optional, off by default). Once their address
is confirmed, found and spotted reports of the same species within
`NEARBY_FINDS_RADIUS_M` (2 km, public points on both sides) and dated at
most `MATCH_DAYS_BEFORE` before the loss are emailed, grouped like alerts
and capped at `NEARBY_FINDS_DAILY_LIMIT` (3) a day, with a signed stop link
(`alerts/nearby.py`, `bdd/features/nearby_finds.feature`, a privacy
scenario). The email never claims it is the same animal. `make test` (294),
`make lint`, `make check`, `make bdd` (326 passed, 5 skipped) and
`make bdd-tour` (5) passed on native Windows. Seen only in the BDD mail
catcher with a 15-second grouping interval; the new checkbox has not been
looked at on a screen.

Fixed on 4 December 2026 after a design, a user and an engineering review
(branch of `review-fixes`), not yet reviewed by the owner: our own pin on
the place picker, a zoom to the street on the first tap, errors at the map;
the report page's order, photo strip and desk columns; titles without the
place (`reports/wording.py`); tinted chips that submit on a tap; lettered
map dots; no-photo cards and share images; one reading column; the manage
page's single email tile; the 404 and "too many" pages; a redrawn mark and
favicon; and a native speaker's Croatian corrections ("e-mail" everywhere,
neuter choices, "vi" on the poster). After merging the nearby-finds emails,
`make test` (301), `make lint`, `make check` and `make bdd-tour` (5) passed
on native Windows; `make bdd` had 333 passed, 1 failed, 5 skipped, and the
one failure (a test step counting a pill as a tile) was fixed and that
scenario passed alone; the whole suite was not run again. Looked at in
headless Chrome at 375, 768 and 1280 px, never on a real phone. Owner
items are in `docs/NEEDS_OWNER.md`.

Changed on 5 December 2026 (branch `worktree-agent-a774481fcd4aefbf8`),
not yet reviewed: the BDD runner only, no application behaviour. `make bdd`
runs in 4 shards (`BDD_SHARDS`, `bdd/shards.py`), resets the data through
one helper process (`reset_data --listen`) instead of a new process per
scenario, prints the slowest steps and scenarios, and has a quick target,
`make bdd-quick`; "does not see" now waits for a loaded page that is not a
server error, and "has received no email" for a marker email first. Run on
native Windows only, never on Linux, on a laptop busy with other suites:
the old runner took 26 minutes (334 passed, 5 skipped), the new one 6
minutes with the same 334 scenarios passed and the same 5 skipped, and
failed with a non-zero exit code when the report page was made to show the
poster's email. After merging `review-fixes` at `b5f91c5`: `make bdd` 344
passed, 5 skipped in 5.5 minutes; `BDD_SHARDS=1` the same in 15 minutes;
`make test`, `make lint` and `make bdd-tour` (5) passed. The SIGTERM path that stops shards on Linux and the CI
workflow with shards have never run.
Fixed on 6 December 2026 (test tooling only, not yet reviewed by the
owner): the data reset deleted the row of a job queued during the reset
and claimed by the worker, which crashed the worker at the job's final
save and failed every later email scenario of its shard. `reset_data` now
never deletes a running job and undoes and repeats the reset when one
started meanwhile; `bdd/run.py` stops behave with one `FAILED:` line when
the web, worker, mail catcher or reset helper exits during the run. Seen
with a two-connection scratch script (the job deleted before, kept after),
`make test` (574), `make lint`, `make check`, contact and operator
(`BDD_SHARDS=1`, 82 passed, 1 failed: `contact.feature:170`, the
"Šaljem..." button, which then passed alone) and a worker killed by hand
in one and in two shards; the whole suite was not run, and the race was
never seen inside a BDD run after the fix.

Fixed on 5 December 2026 after a security review (branch
`worktree-agent-a438b3a84569a2695`), not yet reviewed by the owner: an
emailed link alone no longer confirms an address. Only the link opened in
the browser that posted the report or wrote the first message (new
`posted_reports` cookie; the starter cookie), or the button on the page a
link opens ("Je li ovo tvoj oglas?", "Je li prva poruka u ovom razgovoru
tvoja?"), confirms, all through `contacts/confirmation.py`; "Nije moj
oglas" deletes the report. The contact form's decoy cookie entry differs
per browser and a browser holding one meets the same limits as a starter
writing again. Every path that hides a report closes its conversations as
closed by a moderator; while a report is "Na provjeri" the person who wrote
is warned on the page and in emails. Ids in addresses go through path
converters (`core/converters.py`), so a NUL byte is a 404. Merged into
`review-fixes` at `4353535`, where `make bdd` (374 passed, 5 skipped, four
shards) and `make bdd-tour` (5) passed on native Windows. Seen only by the
suite's headless browser and mail catcher: never on a screen or a phone,
never with a real mail gateway. Owner items are in `docs/NEEDS_OWNER.md`.

Fixed on 5 December 2026 after a security review (branch
`worktree-agent-a6393c8040dc19dd5`, on `review-fixes`), not yet reviewed by
the owner: at most `POST_EMAIL_DAILY_LIMIT` (5) reports a day per email
address; every limiter and the admin lockout count the visitor's IPv4
address or IPv6 /64, flags the /56 (`core/net.py`); a request that does not
fit `NUM_PROXIES` is answered 400 and logged where its address is needed,
a loopback or private address logs once that `NUM_PROXIES` is probably too
low, and the admin's front page shows "Adresa s koje te stranica vidi";
limiter keys are an HMAC; forms with files count against
`UPLOAD_POST_RATE_LIMIT` (60 an hour) before any decoding, a file stops
being kept past `PHOTO_MAX_BYTES` (`core/uploads.py`), JPEGs decode reduced,
and a JPEG's comment no longer reaches stored photos. `.env.example` leaves
the four production variables commented out. Every BDD browser now sends
`X-Forwarded-For` (`bdd/support/connections.py`). That day, on native
Windows: `make test` (318), `make lint`, `make check`, `make bdd` (344
passed, 5 tour scenarios skipped) and `make bdd-tour` (5) passed. Never
seen: the app behind a real proxy, IPv6 traffic other than headers the
suite wrote, the admin's address block on a screen, a body cap at a proxy.
Owner items are in `docs/NEEDS_OWNER.md`.

Fixed on 5 December 2026 after a design and accessibility review (first
batch), not yet reviewed by the owner: whole photos on the report page,
the filled "Napiši poruku", a shorter list top on a phone, no-photo cards
clamped to three lines, type chips that keep the focus under the arrow
keys, an own Croatian page for a failed CSRF check (`templates/403_csrf.html`),
a shorter reports map fitted to its places, buttons that say "Šaljem..."
while a form is sent, one error summary on all five forms, a type scale of
five sizes, outlined notices, Leaflet's controls in Croatian with our own
pin, border and credit, a keyboard-friendly map popup, larger targets, a
quieter delete page and edit-page photo grid, and a shorter "Provjeri
e-mail" page. Second batch: the page after posting is headed "Oglas je
objavljen" with the email step in bold; the conversation opens at the
newest message with the safety advice under it; own messages are tinted;
the manage page shows today's part of the search plan and puts unread
messages first; an expired report says when it expired; the "not my
report" page and "Ljubimac je doma" follow the button rules.
After merging `review-fixes` at `eb464e6`, `make test` (352), `make lint`,
`make check`, `make bdd` (414 passed, 5 skipped, 4 shards) and
`make bdd-tour` (5) passed on native Windows. Looked at in headless Chrome at 375, 768
and 1280 px, never on a real phone. Owner items are in `docs/NEEDS_OWNER.md`.

Fixed on 5 December 2026 after a review of the 4 December work, not yet
reviewed by the owner: a message written while the email about the
previous one was being sent was never emailed. Now no row lock is held
across a send, and the job schedules what arrived meanwhile, in one
grouped-email implementation for messages, alerts and finds nearby
(`jobs/grouped.py`). A job whose worker died is failed once it has used
its attempts, and periodic tasks also run between jobs
(`docs/ARCHITECTURE.md`, "Background jobs"). An owner can mark a report
that is being checked as resolved; it stays off public pages until a
moderator keeps it (then resolved) or hides it. Finds nearby posted
before the owner confirmed are emailed when they confirm. New scenarios
cover reports being checked (poster, contact form, flag form, alerts,
reminders, finds nearby, "home" while being checked) and the nearby-finds
daily cap. After merging `review-fixes` at `220315e`, on native Windows:
`make test` (351), `make lint`, `make check`, `make bdd` (403 passed, 5
tour scenarios skipped, 4 shards) and `make bdd-tour` (5) passed.
The message race was seen only with the BDD mail catcher holding an
email; the alert race needs two workers and was never run; the worker
changes were seen only in scratch runs, never with a real backlog.

Fixed on 5 December 2026 after a security and privacy review (branch
`worktree-agent-aa7345abbe5514365`), not yet reviewed by the owner: the
retention clock never stops (`reports/retention.py`, new
`Report.taken_down_at`): conversations, message photos, contact records,
photos of reports off public pages and flags go on the same schedule
whatever the status, counted from resolved, expired or taken off public
pages, whichever is first. Message photos live outside `MEDIA_ROOT`
(`PRIVATE_MEDIA_ROOT`, or `S3_PRIVATE_BUCKET` with S3; the media route's
`private/` guard is gone). Report text also refuses email addresses,
"@name" and "app: name", spaced or comma dots, more endings, loose and
old-form account numbers, and numbers dressed with ",", "*", "_" or
keycaps, while dates with a time pass. The worker deletes admin sign-in
attempts after `AXES_LOG_RETENTION_DAYS` (30) and axes no longer logs
sign-ins. The privacy page admits sign-in records, limit counters,
cookies and what moderators see. After merging `review-fixes` at
`4353535`: `make test` (347), `make lint`, `make check`, `make bdd` (391
passed, 5 skipped, four shards) and `make bdd-tour` (5, run one commit
before a runner fix that does not touch it) passed on native Windows.
Never seen: S3 with a private bucket, the
retention on real dates (only with 0 days in the suite), any page on a
real phone.

Changed on 5 December 2026 (branch `worktree-agent-ae857478c4a6feb57`,
sharing part 1), not yet reviewed by the owner: a short report code and
address typed from images and posters, one ready text per channel, a
layered share block (the phone's share sheet, WhatsApp, Viber, Facebook,
group text, Instagram steps, copy fallbacks), post, story and preview
images, preview tags, a status band on resolved and expired reports, a
not-found page with the find box, and public pages that answer HEAD
like GET. After merging `review-fixes` at `eb464e6`: `make test` (372),
`make lint`, `make check`, `make bdd` (439 passed, 5 skipped, four
shards) and `make bdd-tour` (5) passed on native Windows. Looked at in
headless Chrome at 375, 768 and 1280 px; never on a real phone, never
posted to a social network, the poster never printed on paper.

Fixed on 5 December 2026 after a tester played a scammer and a spammer
(branch `worktree-agent-ac063543f18dcb522`), not yet reviewed by the owner:
the message rules warn on transport and fuel fees and on SMS codes asked
for without the word (`messaging/safety.py`); the "Oprezno" box goes by
what a message says and who wrote it, not by a confirmed address, and
"nepotvrđena adresa" is gone (`messaging/risk.py`, `warning_signs`, decided
for the owner); more office names and names mixing alphabets are refused;
public text that names the site or speaks for its moderators is refused
(`reports/public_text.py`); a report with another active report's photo, or
a found or spotted report whose text asks for money or a code, is held "Na
provjeri" by a flag the site writes itself (`flags/screening.py`); at most
`CONTACT_START_REPORT_LIMIT` (3) new conversations per report per
connection a day; a poster's new-message emails are grouped per report
(`PosterDigest`); after one side reports a conversation, the other side's
messages wait for a moderator. That day on native Windows, after merging
`review-fixes` at `eb464e6`: `make test` (368), `make lint` and `make
check` passed; the whole suite in four shards had 422 passed, 5 skipped and
13 failed, all of `matching.feature` because that run lacked the model
files, and `matching.feature` then passed alone (13) after one scenario
fix; every new scenario was seen failing against deliberately broken code.
`make bdd-tour` (5) passed. Seen only by the suite's
headless browser and mail catcher, never on a screen or a phone. Owner
items are in `docs/NEEDS_OWNER.md`.

Fixed on 5 December 2026 after a user review of the owner's and the
finder's paths (merged into `review-fixes` at `6c7d6a6`), not yet reviewed
by the owner: a report being checked answers its full and its short
address with its own 404 page, "Ovaj oglas privremeno provjeravamo"
(`reports/templates/reports/being_checked.html`), showing nothing of the
report; a confirmed owner is emailed when the report goes to review, is
hidden or is kept (`reports.services.tell_owner`), never with who flagged
or an owner link; `CONTACT_EMAIL`, required with debug off, is shown in the
footer, on the privacy page, on the manage page of a hidden or checked
report and in every "do not reply" email; "Pošalji mi moje poveznice" also
sends fresh links to the address's confirmed open conversations; the
safety advice is chosen by the reader's side of the report
(`messaging/advice.py`); the edit page saves the details and new photos in
one form; and small texts (the contact box of a poster who cannot be
written to, a line on the home page pointing to the vets (since 6
December 2026 "Najbliži veterinari") when `PLACES_VISIBLE` is on, plain bullets in the finder's "Što sada?"). The
builder's own full run had 1 failure, the share image's race that the
design merge later fixed, and did not run the tour. On `6c7d6a6`, native
Windows, four shards: `make bdd` 488 passed, 1 failed (a video-player row
in `links.feature` timing out at `networkidle`), 5 skipped, and `make
bdd-tour` (5) passed; `f7253e8` fixed that step, and `links.feature` with
`security.feature` then passed (57 of 57) twice; the whole suite was not
run on `f7253e8`. No scenario covers the plain bullets in "Što sada?", and
they were never looked at on a screen.

Fixed on 5 December 2026 after a reviewer played the moderator (U16 to
U18; branch `worktree-agent-a73ada3739448ee90`), not yet reviewed by the
owner: "Aktivan" saved on a report's page is the keep decision (flags
dismissed, the owner's "kept" email); hiding asks first; staff open a
hidden or checked report's page under a red band, visitors still get a
404; the front page counts reports with open flags (the site's own
included) and reported conversations; "Ista fotografija kao" in the
report list; the poster's address searched whole; a message's
"Upozorenja na stranici"; Croatian names for every model and field and
for Django's own admin sentences. After merging `review-fixes` at
`6c7d6a6` on native Windows: `make test` (393), `make lint` and `make
check` passed; `make bdd` had 501 passed, 1 failed, 5 skipped, twice, the
failure both times `sharing.feature:172`, which passed when run alone.
Seen only by the suite's headless browser: no moderator has used the
admin on a screen. Owner items are in `docs/NEEDS_OWNER.md`.

Runs of the merged `review-fixes` on 5 December 2026, on native Windows in
a private checkout, four shards, the laptop busy with other suites: `make
bdd` passed with 0 failed and 5 tour scenarios skipped at `4353535` (374),
`220315e` (391), `eb464e6` (403), `f7881ae` (439), `ed52553` (471),
`e46d5ee` (502), `5f98069` (515), `ae1e00e` (524), `47a7869` (525),
`a365262` (531), `69514b1` (536) and `2779dff` (544, with every fix of
security review 5, the BDD helper clean-up and the share image fix), each
in 432 to 873 s; `make bdd-tour` (5) passed at each. At `2779dff` `make
test` (423), `make lint` and `make check` ("No changes detected") passed
too. Later that day, the same way and with no other suite on the laptop:
`3ec3150` (568 passed, 0 failed, 6 skipped, 660 s; the about and support
pages, the tiles' referrer, the operator emails, the sitemap and the count
of pets home) and `ab3092e` (574, 701 s; the text rules that read
English), with `make bdd-tour` (6) at both. At `ab3092e` `make test`
(473), `make lint` and `make check` passed too. Then `0293dd2` (599
passed, 0 failed, 6 skipped, 679 s; English under `/en/`, the switch and
the dates), while two builders worked in their own worktrees, with
`make bdd-tour` (6), `make test` (485), `make lint` and `make check`.
Then `2de9236` (617 passed, 0 failed, 6 skipped, 664 s; English emails
and sharing), while one builder worked in its own worktree, with `make
bdd-tour` (6); `make test` (492), `make lint` and `make check` passed two
commits earlier, at `01f2e4a`, before a change to the Makefile's compile
step and to this file. Then `317d2cc` (620 passed, 0 failed, 7 skipped,
546 s; the English copy, journey and crawl), while two builders worked in
their own worktrees, with `make bdd-tour` (7); `make test` (492), `make
lint` and `make check` passed at `1680e11`, two docs commits earlier.
Then `c1c86c0` (627 passed, 0 failed, 7 skipped, 794 s; one language
switch in the header and the footer in three groups), while two builders
ran their own suites, with `make bdd-tour` (7), `make test` (487), `make
lint` and `make check`. Then `034e128` (671 passed, 0 failed, 9 skipped,
641 s; reports of an animal found dead, the first-aid section, the header
that keeps the site's name from 340 px and the footer that does not move
between languages), while one builder worked in its own worktree, with
`make bdd-tour` (9), `make test` (513), `make lint` and `make check`.
Then `10cce6f` (719 passed, 0 failed, 9 skipped, 657 s; the design
review's layout fixes and their second round: no empty shell, the short
share block, one filter layout, one chip system on the forms, the level
date row and the fixed action row), while one builder worked in its own
worktree, with `make bdd-tour` (9), `make test` (514), `make lint` and
`make check`. Then `0d01d40` (740 passed, 0 failed, 9 skipped, 741 s; the
third design round: one chip system for every pill, a header that is the
same on every page, the share block as one system, outlined status bands,
the 404's switch and code hint), while one builder worked in its own
worktree, with `make bdd-tour` (9), `make test` (517), `make lint` and
`make check`. Then `401b459` (740 passed, 0 failed, 9 skipped, 701 s; the
image page's format pills in two tracks and the look-alike cards one per
row on phones), while a design reviewer ran its own instance, with `make
bdd-tour` (9), `make test` (517), `make lint` and `make check`. Then
`5612fc4` (751 passed, 0 failed, 9 skipped, 723 s; the fourth design
round: one spacing scale, 16px folds and share pills, the switch's 44px
tap area, the group steps as a list), while one builder worked in its own
worktree, with `make bdd-tour` (9), `make test` (517), `make lint` and
`make check`. Then `9d171e3` (752 passed, 0 failed, 9 skipped, 717 s;
dates outside cards that break only between their parts), while a design
reviewer ran its own instance, with `make bdd-tour` (9), `make test`
(517), `make lint` and `make check`. Then `78b1739` (758 passed, 0
failed, 9 skipped, 766 s; the third reviewer's five fixes: help 8px under
buttons, the IBAN's own line, one chip height, the manage page's
conversations at the column's edge, date dots), while one builder worked
in its own worktree, with `make bdd-tour` (9), `make test` (517), `make
lint` and `make check`. Then `bb36f21` (762 passed, 0 failed, 9 skipped,
717 s; one rule after the share block and the manage page's delete rule
at the column's edge), with no other suite on the laptop, with `make
bdd-tour` (9), `make test` (517), `make lint` and `make check`. On 6
December 2026: `07692b4` (776 passed, 0 failed, 9 skipped, 792 s; the
footer without the report links, no empty first-aid section, the staff's
draft view, draft places with their sources and the 21 Zagreb drafts),
while two builders worked in their own worktrees, with `make bdd-tour`
(9), `make test` (529), `make lint` and `make check`. Then `b576648`
(777 passed, 0 failed, 9 skipped, 961 s; the about page in the owner's
own words and the support page's donations for the servers only), while
three builders worked in their own worktrees, with `make bdd-tour` (9),
`make test` (529), `make lint` and `make check`. Then `0602205` (819
passed, 0 failed, 10 skipped, 960 s; vets from the Ministry's registers,
the food guide's pages and source-checked publishing, and the data reset
that never deletes a running job), while two builders worked in their own
worktrees, with `make bdd-tour` (10), `make test` (574), `make lint` and
`make check`. Then `bf317c2` (819 passed, 0 failed, 10 skipped, 999 s; the
first-aid drafts without the withdrawn sources), while one builder ran
its own suites, with `make bdd-tour` (10), `make test` (574), `make lint`
and `make check`. A run of `0388b19` before that reset fix was stopped by
hand: shards 1 to 3 passed (611 scenarios), and shard 4's worker died
after the reset deleted the job it was running. An earlier run of
`e0aa500`, while three builders' suites shared the laptop, had 437 passed
and 116 failed: every failure was a 10-second browser timeout, none an
assertion, and the same code passed inside `3ec3150`.

Changed on 5 December 2026 (branch `worktree-agent-ae857478c4a6feb57`,
sharing part 2), not yet reviewed by the owner: inside an app's own
browser (`core/in_app.py`, by User-Agent) the posting form, the edit page
and the image pages say how to open them in the browser, with `Vary:
User-Agent`; the QR codes hold the full address in capitals at level Q,
and "Pokaži QR kod" shows one on the report page, sightings included;
the resolve button reads "Označi oglas kao riješen" and opens the choice of
ending; a resolved report's manage page leads with "Javi i tamo gdje si
dijelio/la" (`_share_update.html`) and offers reactivation; an outlined
"Podijeli" pill beside "Napiši poruku"; an expired lost report links to
posting a sighting; `0008_report_outcome` follows `0007_verbose_names`.
After merging `review-fixes` at `b65a39f`, on native Windows: `make test`
(400), `make lint`, `make check` ("No changes detected"), `make bdd` (524
passed, 5 skipped, four shards, 480 s) and `make bdd-tour` (5) passed;
every new scenario was seen failing against broken code. Looked at in
headless Chrome at 375, 768 and 1280 px; on a 375x812 phone with a photo
the "Napiši poruku" and "Podijeli" row starts at the bottom edge of the
first screen. Never seen: a real app's browser, a QR code scanned by a
phone, the update shared from a phone.

Fixed on 5 December 2026 after the fifth security review (S2, S3, M4;
branch `worktree-agent-abc800c3fbf9302a2`), not yet reviewed by the owner:
flags and the limit on new conversations about one report count an IPv6
visitor by /48 (`core.net.WIDE_IPV6_PREFIX`; flags counted the /56
before); visitors' flags take at most `FLAG_HOLDS_PER_HOUR` (10) reports
an hour off public pages, counted from the reports' own rows; a
conversation's first report is never overwritten, the other side's is
recorded beside it (migration `messaging/0006`) and then both sides'
messages are held until a moderator clears both; a hidden report's photos
and thumbnails get new names after the hide is committed
(`reports/photo_names.py`), so addresses handed out before answer 404. On
native Windows after merging `review-fixes` at `ae1e00e` and later:
`make test` (402), `make lint`, `make check` ("No changes detected"),
`make bdd` (531 passed, 5 skipped, four shards, 1244 s) and `make
bdd-tour` (5) passed; every new scenario and unit test was seen failing
against the unfixed or broken code. After merging the wording pass at
`47a7869`: `make test` (402), `make lint` and `make check` passed again,
and the flags, limits, moderation and privacy features passed (118 of
118); the whole suite was not run again. Never seen: the renaming on S3 or
behind a CDN, a crash halfway through it, a moderator's clear racing a
new message. Owner items are in `docs/NEEDS_OWNER.md`.

Cleaned up on 5 December 2026 (branch
`worktree-agent-a1eb25f21231e6a7f`), test code only, no application
change: step helpers that parallel builders had written twice now live
once in `bdd/support/` (a connection of one's own, the lavender tint and
tiles, the conversation-link pattern, an admin action on every row, the
contact form, posting as a person), districts uses the robot's preview
step, four `networkidle` waits are `Person.wait_until_settled()`, and the
runner shares its process-group option and Windows tree kill. Every
changed step was seen failing against a broken helper. On native Windows
at `b6b864d`: `make test` (400), `make lint`, `make check` and `make bdd`
(525 passed, 5 skipped, four shards) passed; after merging
`review-fixes` at `47a7869`, `make test`, `make lint`, `make check`,
`flags.feature` with `districts.feature` (`BDD_SHARDS=1`, 44) and `make
bdd-tour` (5) passed, and a two-shard run whose shard lost its behave
stopped both shards and left no process behind.

Fixed on 5 December 2026 after security review 5 (S1, M5, M6, L8, L9;
branch `worktree-agent-acf6bf741b5f1d629`), not yet reviewed by the owner:
"Pošalji mi moje poveznice" sends each stored address only its own links
(`contacts/recipients.py`; an ICU database took "gmaıl.com" for
"gmail.com" and the look-alike got the victim's owner link); only active
reports count for the same-photo hold; the upload limit counts only posts
that passed the CSRF check and reached a view that takes files
(`core.uploads.FILE_VIEWS`); the manage address answers the 403 "no
access" page for any well-formed id; the short address says "being
checked" only for the six printed letters or the whole id; "veterin",
and "vet", "dr" and "skl" as words, are refused as names. The reviewer's
script printed the victim's link in the look-alike's email before the fix
and only the look-alike's own reports after it, on an ICU database on
Windows, never on the Docker image. On native Windows at `d400d91`:
`make test` (411), `make lint`, `make check` and `make bdd` (530 passed,
5 skipped, four shards, 937 s) passed; after merging `review-fixes` at
`47a7869`: `make test`, `make lint`, `make check`, owning, privacy,
flags, limits and contact (200 passed, 1 failed: `contact.feature:170`,
the "Šaljem..." button, which then passed alone) and `make bdd-tour` (5).
Every new scenario and unit test was seen failing against unfixed code.

Fixed on 5 December 2026 after security review 5, addendum (S10, L7, L11,
L12, L13; branch `worktree-agent-aea03f679a41f4f06`), not yet reviewed by
the owner: every status change an owner, a visitor or a signed link causes
goes through `reports.services.change_status` on the row read afresh and
locked, and the moderator's hide, keep and `put_in_review` lock the same
row; the edit form writes only its own columns. "Aktivan" saved on a
resolved report goes through the one reactivation path (it clears
`resolved_at`); the admin's "mark resolved" skips reports that are not
public; a poster cannot reactivate a report moderation hid after they
ended it (`Report.hidden_at`, `reports/0009`); a reactivated report that
ever met a flag goes "Na provjeri" with the site's own flag "Ponovno
aktiviran nakon provjere", outside the `FLAG_HOLDS_PER_HOUR` count;
reminder links carry the report's `reminder_links_run` (`reports/0010`)
and die on reactivation and on "Pošalji mi moje poveznice", with a 410
page that points there. The reviewer's race script `g07`, extended to the
edit form and the "still looking" link, ran under waitress before the fix
(a hidden or checked report public again in 1 to 4 of 6 or 10 trials per
case) and at `fb1ec78` after it (0 of 20 in each of 8 cases); no scenario
covers the race. On native Windows at `a1cc718`: `make test` (408), `make
lint`, `make check` and `make bdd` (539 passed, 5 skipped, four shards,
680 s) passed; after merging `review-fixes` at `69514b1`: `make test`
(419), `make lint`, `make check` ("No changes detected") and owning,
search plan, moderation, flags, privacy, sharing and expiry (207 of 207)
passed. `make bdd-tour` was not run. Every new scenario and unit test was
seen failing against broken code. Owner items are in `docs/NEEDS_OWNER.md`.

Fixed on 5 December 2026 (branch `worktree-agent-a02df4822b7b5073d`), not
yet reviewed by the owner: a share image whose stored photo is missing or
cannot be decoded is still drawn without it, but the error is logged with
the report's id and the file name, and any other error propagates
(`reports/share_card.py`). That image is kept in no cache and is sent
`no-store` without an ETag (`reports/views_public.py`); before, it stayed
cached for up to an hour. Unit tests cover the reading; no test covers the
view's branch. Never seen: a broken file through the running app, S3.

Fixed on 5 December 2026 (branch `worktree-agent-a4652730a323d1078`), not
yet reviewed by the owner: the map tiles sent no Referer, because the
site's `Referrer-Policy: same-origin` strips it, and OpenStreetMap's tile
policy requires one and may block such traffic without notice. Leaflet's
tile layer in `static/js/map-base.js`, through which every map on the site
loads its tiles, now sets `referrerPolicy: "strict-origin-when-cross-origin"`:
the tiles send the site's origin, never the page's path; the site-wide
policy is unchanged. The privacy page now says what the tile server learns
(the visitor's address, the part of the map, this site's address).
`.env.example`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md` and an owner
item on choosing a tile provider (`docs/NEEDS_OWNER.md`) say the rest. The
new `security.feature` scenarios read the Referer the browser was about to
send when the suite stopped the tile request: no header before the fix,
the full report address with `unsafe-url`, the origin after it. On native
Windows: `make test` (423), `make lint`, `make check` ("No changes
detected") passed; with `BDD_SHARDS=1`, alerts, browsing, districts,
links, navigation, owning, places, posting, privacy and security passed
(274 of 274), and flags, moderation and sharing passed (114 of 114). The whole suite and
`make bdd-tour` were not run. Never seen: a real tile server answering,
production, any browser but the suite's Chromium.
Added on 5 December 2026 (branch `worktree-agent-a05f9205af0e500b2`), not
yet reviewed by the owner: the about page `/o-nama/` (footer "O nama": what
the site is for, the promise that what gets a pet home stays free with no
ads in its one lavender tile, who runs it, the costs,
`CONTACT_EMAIL`) and the support page `/podrzi/` (footer "Podrži
stranicu"), a 404 linked from nowhere until `DONATION_URL` or
`DONATION_IBAN` with `DONATION_RECIPIENT` is set, checked at start-up by
`core/site_donation.py` (any country's IBAN; separate from `FUNDRAISING`).
It says the site is not a registered charity, shows "Doniraj" with the
host it opens and the IBAN with "Kopiraj IBAN" (`copy-text.js`
unchanged). `about.feature`, two privacy rows, two tour pictures and 8 unit
tests; every scenario and unit test was seen failing against broken code.
On native Windows after merging `review-fixes`: `make test` (431), `make
lint`, `make check` ("No changes detected"), `make bdd` without @tour and
@matching (537 passed, 0 failed, 18 skipped, four shards, 644 s) and `make
bdd-tour` without @matching (4 passed) passed; @matching was not run (no
model files in the worktree). Looked at in headless Chrome at 375 and 1280
px; made without Anthropic's `frontend-design` skill, which is not
installed here. Never seen: a real payment page or account, a phone, the
Croatian read by a native speaker. Owner items are in
`docs/NEEDS_OWNER.md`. Changed on 6 December 2026 from the owner's words
of that day, not yet read by the owner: the about page speaks in the
first person singular (in Croatian without showing the owner's gender):
the site is built out of one wish, to help animals as much as possible,
with no intention to make money from it; a private person builds and runs
it and pays the costs; donations or another way to pay for the servers
only if the costs ever outgrow that. `about.feature` pins it in both
languages.

Changed on 5 December 2026 for the English version (slice D, branch
`worktree-agent-a3dd8e739e030b4f4`), not yet reviewed by the owner: the
rules that read what people write cover English as well as Croatian.
Messages warn on English fees (fuel, courier, travel costs, "in
advance"), bank details (sort code, routing or account number) and codes
asked for without the word ("the 6 digits you get by text"); "bank",
"wire", "transfer", "pin", "paid", "wise" and "steam" warn only in context.
A found or spotted report is held only for a request (`REQUEST_RULES`,
`messaging.safety.request_categories`): "pay 50 euros", "uplati",
"pošaljite kod", never "found near the bank"; a negation in the clause or
the finder's own offer holds nothing. English office names, more chat apps
and "DM me", English "official notice" / "verified by the team", English
announced account numbers and abbreviations ("e.g.", "etc.") are handled;
a number of any country written with "+" or "00" is accepted and
recognised (it already was; now tested). An IBAN in report text needs its
two check digits, so "Microchip 941000012345678" is no longer refused.
After merging `review-fixes`, on native Windows: `make test` (457), `make
lint`, `make check` ("No changes detected") and the suite without @tour
and @matching (`bdd/run.py`, two shards: 546 passed, 0 failed, 18 skipped,
1304 s) passed. Every new unit test and BDD row was seen failing against
the unfixed or deliberately broken code. Before the merge,
`contact.feature`, `flags.feature` and `posting.feature` in one shard had
161 passed and 26 errors, all Playwright timeouts in `contact.feature`
under load; `contact.feature` alone then had 78 passed and 1 failed (line
170, the "Šaljem..." button, as on earlier runs). Never seen: a real
English message or report; the English rules are guesses
(`docs/NEEDS_OWNER.md`).
Added on 5 December 2026 (branch `worktree-agent-a68822987f3930d71`, item
1 of the owner's approved list in `docs/NEXT.md`, backups excepted), not
yet reviewed by the owner: the person who runs the site, at the new
required setting `OPERATOR_EMAIL`, gets "Čeka te odluka" when a report goes
to "being checked", a conversation is reported or a message is held,
grouped (`OPERATOR_EMAIL_INTERVAL_SECONDS`, 900), counted at send time with
the admin front page's own counts, nothing sent when nothing waits, only
numbers and admin links; an error alert per distinct error an hour for a
request, a job that failed for good or a periodic task that raised, with
the route or task name, the class and the traceback's places, never the
message or the path (`operations/`, a logging handler of our own, see
`docs/DECISIONS.md`); and `/stanje-sustava/`, "ok" or 503 "database" or
"worker" from a heartbeat the worker writes every minute. On native
Windows: `make test` (437), `make lint`, `make check` ("No changes
detected"), `make deploy-check` (clean with `MATCHING_EMBEDDER=off`, the
worktree has no model files) and `make bdd` without `@tour` and
`@matching` (545 passed, 18 skipped, two shards, 1285 s) passed; every new
scenario and unit test was seen failing against broken code. The request
error alert was seen by hand only (a view made to raise, three requests,
one email on the console backend, no token or address in it). Never seen:
a real mailbox, an uptime checker calling the health address, a database
that is down, the alerts from the worker.
Added on 5 December 2026 (approved item 2, branch
`worktree-agent-a980126ca1c84fb0b`), not yet reviewed by the owner:
`/sitemap.xml` (`django.contrib.sitemaps`, the fixed public pages and
every active report, addresses from `SITE_URL`) and `/robots.txt` (only
`/admin/` blocked); every response says `X-Robots-Tag: noindex` unless its
view opened it (`core/search_engines.py`), so only active report pages
and the plain public pages are indexable, and the old robots meta tags are
gone. The about page, and the home page under the latest reports, say how
many pets their owners marked home (`reports/home_count.py`, a monthly
`HomeTally` with no report id, `Report.home_counted_in`, migration
`reports/0011`), from `HOME_COUNT_SHOWN_FROM` (5). On native Windows:
`make test` (441), `make lint`, `make check` ("No changes detected"),
`discovery.feature` and `privacy.feature` (55 of 55) passed; the whole
suite in two shards had 549 passed, 1 failed, 19 skipped (the failure was
the new sitemap row, Chromium's XML viewer breaking the CSP; the step now
reads the file's source, and `privacy.feature` then passed alone). The
tour's new count scenario passed (5 tour scenarios). Every new scenario
and unit test was seen failing against broken code. Never seen: a real
search engine reading the sitemap or the header, the count on real data.

Added on 5 December 2026 (branch `worktree-agent-ac4ae4a366403e7a5`,
English slice 0, the foundation), not yet reviewed by the owner: English
under `/en/` with Croatian at today's addresses (`core/urls.py`,
`i18n_patterns` without a Croatian prefix; the admin, media, health,
sitemap and robots outside it); a switch to the same page in the other
language (since the owner's decision of 5 December 2026, evening, one
switch at the header's far right on every screen; the footer's link and a
line offering the twin to a browser that preferred the other language,
with `Vary: Accept-Language`, are gone); `hreflang`
alternates with `x-default`, a canonical and `og:locale` per language
(`core/languages.py`); dates from
`core/dates.py`, whose formats are msgids (Croatian unchanged, English "4
Dec at 19:11"; share image `LAYOUT_VERSION` 7); a sparse hand-kept
`locale/en`; a sitemap in both languages; `make compilemessages` for both
languages before `run`, `test` and every BDD target. A report being
checked leaves out its twin links (`leave_out_twin`), which
`privacy.feature` caught. On native Windows after merging `review-fixes`
at `ab3092e` and later: `make test` (485), `make lint`, `make check`,
`make bdd` without `@tour` and `@matching` (586 passed, 19 skipped, two
shards, 1018 s) and `make bdd-tour` (5) passed; every new scenario and
unit test was seen failing against broken code. Looked at in Chrome at
375, 768 and 1280 px (home page, both languages). Not done yet (the
emails and the sharing came later, below): the English wording fixes and
privacy text, `templates/500.html`, the English journey and the crawl.
Never seen: the Dockerfile's changed
compile step, a real search engine reading the alternates.

Added on 5 December 2026 (English slice C, branch
`worktree-agent-a54620301e04324d6`), not yet reviewed by the owner:
sharing in English (`docs/DECISIONS.md`, D4 and D6). Croatian pages'
share blocks are unchanged. An English page's (report page, after
posting, manage page, a resolved report's update block) offers the
Croatian set first under "In Croatian", its pictures, poster and texts
labelled "(in Croatian)", then the English set folded under "In English"
with the `/en/QD7JM8` link, the English poster and pictures and an
outlined "Share" (`reports.sharing.offered`, `_share_set.html`,
`_share_update_set.html`). QR codes and typed addresses carry no prefix.
English share texts, image and poster say "this pet" and "it", never the
Croatian noun's "him" or "her", and drop "colour:" (`locale/en`). On
native Windows after merging `review-fixes`: `make test` (491), `make
lint`, `make check` ("No changes detected"), `make bdd` without @tour and
@matching (595 passed, 0 failed, 19 skipped, two shards, 1141 s) and
`make bdd-tour` without @matching (5) passed; every new scenario and unit
test was seen failing against broken code. Looked at in headless Chrome
at 375 px (the block folded and open, the poster, the share image).
Never seen: a real phone or app, a native British reader of the texts.

Added on 5 December 2026 (branch `worktree-agent-a7ca7ee0e5a469236`,
English slice B, emails), not yet reviewed by the owner: every email to a
visitor is built and sent inside one `translation.override` in the
recipient's language (`adapters.email.send_in_language`), so English
emails carry `/en/` links (List-Unsubscribe too) and English labels, and
Croatian emails are unchanged. `Report.language` follows the page where
the owner last saved the edit page; "send me my links" goes in the
language of the form's page; each side of a conversation reads its own
language. English email wording is fixed in `locale/en` ("Slice B:
emails"); the catalogue test now lets a plural form use its count.
`bdd/features/english_emails.feature` (8 scenarios; `bdd/support/english.py`
posts under `/en/` by field names) and one English alert scenario in
`privacy.feature`; every new scenario and unit test was seen failing
against broken code. On native Windows after merging `review-fixes` at
`66ebbd4`: `make test` (486), `make lint`, `make check` ("No changes
detected") and `make bdd` without `@tour` and `@matching` (595 passed, 0
failed, 19 skipped, two shards, 1242 s) passed; the tour and `@matching`
were not run. Seen only in the BDD mail catcher, never in a real mail
client; the English wording was not read by a native speaker.

Added on 5 December 2026 (branch `worktree-agent-a00a7abdb68cb059b`,
English slices E and F), not yet reviewed by the owner: the English copy
of every page, read from the catalogue and partly on screen, fixed in
`locale/en` ("Slice E: pages", 51 overrides: "email", "text message",
"premium-rate number", `name@example.com`, a "+44" phone example, the
map's letters L, F, S, sentences in Croatian order); the English privacy
page says, in English only, that the Croatian text applies where they
differ; `templates/500.html` follows the request's language
(`docs/DECISIONS.md`, D16 to D18). `bdd/features/english.feature`: the
English journey from posting to "back home", a Croatian finder writing to
an English owner, and a crawl of every `/en/` page from the home page plus
the 404, "no access", expired-form and "being checked" pages, failing on
`<html lang>` other than `en` or a Croatian letter outside `lang="hr"`
(`bdd/support/english.py`); Emma's browser now prefers English. Every new
check was seen failing (a Croatian sentence on the about and manage pages
and in two English emails, the map's "N"). On native Windows after
merging `review-fixes`: `make test` (492), `make lint`, `make check` ("No
changes detected"), `make bdd` without @tour and @matching (607 passed, 0
failed, 20 skipped, two shards, 1147 s) and `make bdd-tour` without
@matching (6) passed. The 500 page was seen only rendered by Django's
handler in a shell, in both languages. Never seen: a native British
reader, a real phone, the "dead reminder link" page and the alert pages in
the crawl (their wording was read from the catalogue only).

Added on 5 December 2026 (branch `worktree-agent-a5c89222cc9548cb9`), not
yet reviewed by the owner: found and spotted reports of an animal no
longer alive (`docs/ARCHITECTURE.md`, "Animals no longer alive";
`docs/DECISIONS.md`, "An animal found dead"). One tick, off by default, on
the posting form and the edit page (`Report.is_dead`, `reports/0012`);
plain titles ("Pronađena uginula mačka", "Cat found dead") and a grey
chip; photos optional and shown only on the report page, folded behind
"Prikaži fotografiju"; no poster, no photo on cards, the map, share
images or previews; three plain lines in the finder's "Što sada?"; alerts
and finds-nearby emails say it gently in the item's line; a lost report's
owner can end it "found, but no longer alive", never counted as home.
The safety advice on the report page, in the conversation and in the
emails keeps "never pay" and the SMS-code line and leaves out the fresh
photo, the meeting and the handover (`messaging/advice.py`, by
`Report.kind`). `found_dead.feature` (11 scenarios), a privacy row and a
tour picture set; every new scenario and unit test was seen failing
against broken code. On native Windows: `make test` (504), `make lint`,
`make check` and `make bdd` without @tour and @matching (618 passed, 0
failed, 21 skipped, two shards, 1410 s) passed before the advice fix and
the merge of `review-fixes` at `a529346`; after them, `make test` (500),
`make lint`, `make check`, `found_dead`, `contact`, `privacy` and
`english` (`BDD_SHARDS=1`: 168 passed, 1 failed, `contact.feature:170`,
the "Šaljem..." button, which then passed alone) and the tour's
found-dead scenario passed; the whole suite was not run after them.
Seen in five tour pictures at 390 px; never on a real phone, never read by
a native speaker or by anyone who has lost a pet.
Added on 5 December 2026 (approved item 5, branch
`worktree-agent-a4293c3d44f4fefd7`), not yet reviewed by the owner, and
switched off (`FIRST_AID_VISIBLE=0`): first aid and poisons (`firstaid/`,
`/prva-pomoc/` and `/prva-pomoc/<slug>/`, English under `/en/`). Entries
are kept in the admin; one is published only with the date a vet read it
(`clean()` and a check constraint), shows in a language only when that
text is filled, and reaches templates only as `PublicEntry` (the editor's
note and the words people type never do). 42 unpublished drafts in both
languages, written only from the two research notes, sit in
`firstaid/data/drafts.json`; `manage.py load_first_aid` adds the missing
ones and never overwrites. The search is pure Python (`firstaid/search.py`:
folding, filler words, Croatian endings, typos; `docs/DECISIONS.md`, "First
aid"), measured by a unit-test table of 75 phrases and 8 that find nothing;
a small script refreshes the results as you type at the same address. The
list is open to search engines and in the sitemap, a search is not. Links
from the footer, the home page's injured-animal line and the vets pages,
only when on. `bdd/features/firstaid.feature` (16), six privacy rows, the
English crawl over every entry and a tour scenario; every new scenario and
unit test was seen failing against broken code. On native Windows after
merging `review-fixes`: `make test` (500), `make lint` and `make check`
("No changes detected") passed; `make bdd` without @tour and @matching
(two shards, 1084 s) had 634 passed, 2 failed, 21 skipped: the footer and
home-line scenarios of `navigation.feature` and `places.feature`, which
pinned the old links. After fixing them, places, navigation and first aid
passed (46 of 46) and `make bdd-tour` without @matching passed (7); the
whole suite was not run again. Looked at in tour pictures at 375, 768 and
1280 px. Never
seen: a vet reading any entry, a real phone, the Croatian read by a native
speaker. Owner items, with every fact only a vet or the owner can confirm,
are in `docs/NEEDS_OWNER.md`. A layout pass after `fe38ceb`: rows of one
shape, three short urgency chips of one width per language (the sentence
moved under the entry's title), one column, plain kind links, a "Search"
button of one width; `bdd/features/firstaid_layout.feature` (5) measures it
on emulated phones from 320 to 430 px and at 1280 px, in both languages,
and writes the numbers to `bdd/artifacts/first-aid-layout.json`.

Fixed on 5 December 2026 after a third design review (branch
`worktree-agent-af43f0c0301d742cc`), not yet reviewed by the owner:
every chip is one system (equal tracks, semibold chosen or not, one
hover); the image page's and the vets pages' buttons sit in fixed
tracks; the header reserves its labels' bold width; two pill labels are
short with the rest under them (`docs/NEEDS_OWNER.md`); notices and tile
headings follow one contract; the share block has one order, one row
start and one rule between folds; card dates drop the dot when they
wrap; the vets places end at the tile's edge; larger tap targets; one h1
position; a 404's switch keeps the address and its code hint shows only
for a code-like address; the poster's own report page opens the plan at
today's part. `bdd/features/steps/consistency_steps.py` measures it. On
native Windows: `make test` (517), `make lint`, `make check` and
layout, languages, places, search plan, navigation, sharing,
english_sharing, owning, posting, alerts, flags, browsing, found_dead,
firstaid_layout, discovery, english, privacy and wording (`BDD_SHARDS=1`,
474 passed, 1 failed: `posting.feature:34`, the "Šaljem..." button, which
then passed alone). 17 new scenarios failed against `10cce6f`; the
alerts-controls and list-chip rows passed there and were never seen
failing. Looked at in headless Chrome at 320, 375 and 1280 px; never on
a real phone. The whole suite and `make bdd-tour` were not run.

Fixed on 5 December 2026 after a second design reviewer's browser check
of `401b459` (same branch), not yet reviewed by the owner: one spacing
scale for every space between a page's parts, 16px summaries, 16px app
pills that go side by side from 25rem, the image page's formats as
choice chips, the group steps as a list, a 44px switch target, one
right edge on the manage page and the vets filters, the conversation's
"Pogledaj oglas" as an action, the copy icon on a resolved report's
update, the first-aid label's weight, the 404's second choice and the
video section. New checks in `layout.feature`, `places.feature`,
`firstaid_layout.feature` and `links.feature` (`layout.CHECKS`); all 12
failed against `608bc01`. On native Windows: `make test` (517), `make
lint`, `make check` and 17 features (layout, languages, navigation,
sharing, english_sharing, places, owning, posting, alerts, flags,
browsing, found_dead, firstaid, firstaid_layout, contact, links, search
plan; `BDD_SHARDS=1`, 516 passed, 2 failed). The failures:
`contact.feature:99`, the newest message 0.28 px above the screen's top
after the scroll (the step now allows sub-pixel rounding; it and
`sharing.feature` then passed), and `contact.feature:170`, the
"Šaljem..." button, which also fails alone on `608bc01`. Looked at in
headless Chrome at 320, 375 and 1280 px. The whole suite and `make
bdd-tour` were not run.

Fixed on 5 December 2026 after a third design reviewer's check of
`9d171e3` (same branch), not yet reviewed by the owner: help lines 8px
under their button, "Kopiraj IBAN" under the number at every width,
the manage page's conversations at the tile's edge, chips of one
height, and one date system with no dot at a line's end. Five checks in
`layout.CHECKS`, each seen failing on `9d171e3`. On native Windows:
`make test` (517), `make lint`, `make check` and 11 features (layout,
languages, contact, owning, sharing, browsing, links, about,
firstaid_layout, places, found_dead; `BDD_SHARDS=1`, 349 passed, 1
failed: `contact.feature:170`, the "Šaljem..." button, which also fails
on earlier commits). Looked at in headless Chrome at 320 and 1280 px;
never on a real phone.

Fixed on 5 December 2026 after the orchestrator's own look at `78b1739`
in a browser, not a reviewer's (same branch), not yet reviewed by the
owner: on the report page a video or a
fundraiser right after the share block no longer draws a second rule
(the last fold's rule is the section's); on the manage page the rule
above "Obriši oglas i moje podatke" spans the column like the other
ruled blocks, active or resolved. Five new scenarios in `layout.feature`
and `links.feature`; four failed against `78b1739`, and the manage
page's "one rule after the share block" passed there and was never seen
failing. On native Windows: `make test` (517), `make lint`, `make check`
and layout, links, owning and sharing (`BDD_SHARDS=1`, 189 of 189)
passed. The whole suite and `make bdd-tour` were not run.

Added on 6 December 2026 (branch `worktree-agent-a73b39403e06adea9`, on
`review-fixes` at `cdc04e0`), not yet reviewed by the owner: draft vets
and shelters, and two ways for a place to be public (the owner's
decisions of that day). A place may be an unpublished draft without its
point or a phone check; `sources`, `source_read_on`, `source_note` and a
unique `import_key` say where it came from and stay in the admin
(migration `places/0002`). `manage.py load_places [--file PATH]` adds the
records of places/data/drafts.json (not in this branch; another builder
writes it) whose key is new, unpublished; it never overwrites or deletes
and refuses `"published": true`, `last_checked`, `checked_by`, unknown
fields and points outside `PLACES_AREA_BBOX` (new, Croatia by default,
separate from `SERVICE_AREA_BBOX`, which was already Croatia). A phone
check is whole or absent; publishing needs the point and a phone check or
read sources (`clean()` at the field and two check constraints). The
public line says "Provjereno telefonom: <date>" only where someone phoned,
else "Prema njihovoj stranici, pročitano <date> Nazovi prije dolaska.",
and the 60 days run from the day the sources were read
(`PublicPlace.is_phone_checked`, `checked_on`). The admin links the
sources (new tab, no referrer) and the saved point on openstreetmap.org.
On native Windows: `make test` (527), `make lint`, `make check` ("No
changes detected") and, with `BDD_SHARDS=1`, places, privacy, moderation,
english, security and discovery (169 of 169) passed. 10 new unit tests
and 8 new scenarios were each seen failing against deliberately broken
code. The whole suite and `make bdd-tour` were not run. Never seen: the
real drafts file, a published website-only place on a screen or a phone,
the English website line read by anyone, the admin's new block looked at
by a person.
Changed on 6 December 2026 after three owner decisions (branch
`worktree-agent-a1f7dbbab1b48ede6`), not yet reviewed by the owner: the
footer lost its "Oglasi" group (posting, the reports and the map are in
the header only); the first-aid section exists for visitors only while
`FIRST_AID_VISIBLE` is on and an entry is published in the page's
language (`firstaid.public.section_shown`; otherwise every page answers
404 and the footer, the home line, the vets pages' tile, the privacy
section and the sitemap leave it out); signed-in staff read the list and
every entry, drafts included, under the red staff band, with a "Nacrt"
chip and no "read by a vet" line, sent `no-store` and `noindex`; the
tour's first-aid pictures come from that staff view. The first-aid
pages leading to named vets was withdrawn by the orchestrator and not
built. On native Windows: `make test` (519), `make lint`, `make check`
("No changes detected"), and with `BDD_SHARDS=1` navigation, languages,
layout, firstaid, firstaid_layout, places, privacy, discovery, english,
about and security (278 of 278, 816 s) and the tour's first-aid scenario
passed; every new scenario and unit test was seen failing against
unfixed or broken code. Looked at in headless Chrome at 320, 375 and
1280 px in both languages (the footer, the staff list, a draft entry and
a search). The whole suite and the rest of `make bdd-tour` were not run;
the new Croatian has not been read by a native speaker
(`docs/NEEDS_OWNER.md`).

Written on 6 December 2026, not yet reviewed by the owner and not in the
repository: draft entries on what cats and dogs may and may not be
given, in Croatian and English, every visitor line with the page it rests
on (`claims`). The first version had 41 entries (19 never, 10 careful, 12
fine); since the withdrawn sources came out that day (next paragraph) it
has 40 (18 never, 10 careful, 12 fine). The file stays on the owner's
machine (`.dev/evidence/guide-drafts.json`, with the pages' own words
behind each line, 311 quotes, in `.dev/evidence/guide-claims.json`) until
the sources answer the owner's request for permission
(`docs/NEEDS_OWNER.md`, "The sources' terms of use"); `load_guide --file`
loads it. A first
reviewer compared all 201 lines of the first version with their pages: 288
of 288 quotes literal, 13 lines said more than their quotes. The builder
fixed them, then compared every line with its own quotes and brought 34
more back inside their sources' hedges. A second, stricter reviewer judged
every changed line and all 38 unchanged lines that say safe, fine, treat
or an amount, in three rounds, the last with none unsupported. About 126
unchanged lines rest on the first review and the builder's own pass. The
first version's sources were charities, veterinary schools, the Merck
manual and regulators; some charity pages name no author. The sources' own terms
were read only after the entries were written, and most restrict reuse.
No vet has read any entry. No source read mentions sunflower oil: the tuna entry
says water, not oil or brine, and not regularly.
Changed on 6 December 2026 (branch `firstaid-clean`, merged into
`review-fixes` at `e8d4a76`), not yet reviewed by the owner, nothing shown
to visitors:
the 42 first-aid drafts in `firstaid/data/drafts.json`, rewritten by an AI
builder line by line against their pages. Two independent reviewers had
read all 367 lines of the previous version against their pages and found
27 outside them; those were fixed. Then the owner chose that day to ask
the sources for permission and to show nothing until they answer, and
the orchestrator withdrew the sources whose terms forbid automated tools
(its own step, told to the owner): vcahospitals.com, merckvetmanual.com,
msdvetmanual.com, aspca.org
and esccap.org stopped being sources (`docs/DECISIONS.md`): every claim
on them was removed, and each line left without one was rewritten from a
page that stays or taken out. The builder found each of the 186 quotes
added in that pass (first aid and the guide together) word for word in
its page's raw text, read over the network that day. An independent
reviewer then judged the 160 changed lines: 152 within their pages, 8
beyond them, and some entries' animal or urgency wider than their pages.
A fourth round fixed those: a line says no more than its quotes and is
about no other animal than they are; "Što šteti, i kad je iz dobre
namjere" now says to call a vet at once and is "now"; the snake bite
entry rests on PDSA's pages for dogs and for cats; paracetamol's dog line
rests on Pet Poison Helpline; gaps a vet must judge are named in the
entries' editor notes. Now 42 entries (40 "now", 2 "watch"), 340 lines
and 435 claims (field, line, page) on 62 pages of pdsa.org.uk,
petpoisonhelpline.com, cats.org.uk, vet.cornell.edu, icatcare.org,
dogstrust.org.uk, fda.gov and zakon.hr; no entry carries
`sources_checked_on`, so a load publishes nothing. The pages' own words
behind the claims (523 quotes) are kept outside the repository, because
they are other people's text. The same reviewer then judged the fourth
round's 30 changed lines (20 of first aid, 10 of the guide): 29 within
their pages and one guide line that named no animal, which the
orchestrator narrowed to dogs along with one Croatian wording, as the
reviewer proposed; nobody read those two edits again. Lines a round did
not change were not judged again in it, and no vet has read any entry.
The food guide's copy outside the
repository was cleaned the same way: 40 entries (18 never, 10 careful,
12 fine), 200 lines, 311 quotes; the liver entry came out whole, raw eggs
and raw fish are for cats only, and salty food is "careful". Six letters
asking the sources that stay for permission are drafted on the owner's
machine for the owner to send; none has been sent. On the branch, on
native Windows: `make test` (574), `make lint` and `make check` passed,
and with `BDD_SHARDS=1` firstaid, guide and english (49 of 49) and the
first-aid and guide rows of privacy (14 of 14).
Added on 6 December 2026 (branch `worktree-agent-a63bfeef155eccec4`, on
`review-fixes` at `07692b4`), not yet reviewed by the owner: vets from the
Ministry of Agriculture's registers, for job 2 of the intent.
`manage.py convert_vet_registers <folder>` (`places/registers.py`,
standard library only) read the six XLSX files of data.gov.hr's
"Veterinarstvo" downloaded that day (677 rows, SHA-256 checked, the files
not committed; `places/data/REGISTER.md`) and wrote
`places/data/register-drafts.json`: 464 unpublished places from 545 rows,
"službe" (70) and 35 rows without a Croatian number left out, 26 rows that
are 19 of the Zagreb drafts added to those drafts as sources (5 got the
register's point), one ambiguous row left out. The OIB is read only to
match rows and stored nowhere (data minimisation, public repository; the
first commits of the branch still hold it in their data files, so the
branch is merged squashed). Every place has a county
(21 choices) and `known_from` (migration `places/0003`); a place nobody
phoned that is known only from the register says "Prema Upisniku
Ministarstva poljoprivrede, preuzeto <date> Nazovi prije dolaska.", a page
showing one ends with the licence's credit (with the files' versions, 25
and 26 February 2026, and the day of the download, from constants in
`places/registers.py`), and a place with no hours
still says "Radno vrijeme nije potvrđeno, nazovi prvo". The admin filters
by county, by how a place is known and by published, and "Objavi odabrana
mjesta" publishes only the selected places that pass `full_clean`, saying
how many it skipped and why. The reviewer's fixes to the Zagreb drafts
are in `drafts.json` (the faculty's reception 0-24, Buba clinic's own
phone, three notes). Nothing was published. On native Windows: `make test`
(560), `make lint` and `make check` ("No changes detected") passed;
with `BDD_SHARDS=1`, places, privacy, moderation, discovery, english and
security passed (176 of 176, 685 s), and after a last change to the
import keys ("register-" instead of "upisnik-", which gitleaks took for
API keys) places and privacy passed again (119 of 119). The register
drafts loaded into a scratch database (464 added). 31 new unit tests and 7 new or changed scenarios
were each seen failing against deliberately broken code. The whole suite
and `make bdd-tour` were not run. Never seen: a register place on a
screen or a phone, the register's data checked by a call, the English
line read by anyone, the credit read by a lawyer, the new admin filters
and action used by a person.
Added on 6 December 2026 after the owner's decisions of that day (branch
`worktree-agent-a4f29d317acfa907d`), not yet reviewed by the owner, and
still behind `FIRST_AID_VISIBLE=0`: a second way for a first-aid entry
to be public, and the food guide. An entry is published with its sources
and either the date a vet read it or the date someone compared every line
with its sources (`sources_checked_on`, `clean()` and a check
constraint); the page says "Veterinar je ovo pročitao <date>." only with
a vet's date, otherwise "Sastavljeno iz navedenih izvora. Veterinar ovo
nije pročitao.", with each source linked under "Izvori". The loaders
(`load_first_aid`, new `load_guide`, `firstaid/loading.py`) add a
record with the source check published that way, refuse a vet's date or
"published" in a file, and with `--replace-drafts` replace only
unpublished entries nobody saved in the admin. The guide (`GuideEntry`,
`/sto-smije/`, "Što smije, a što ne") lists entries by verdict ("Ne
smije", "Oprezno", "Smije") with a cat and dog chip filter; an entry
gives the verdict, why, what instead, what to watch for and "Ako je već
pojeo" with its first-aid entries. One search answers from both parts on
both lists, favouring first aid for "pojeo" and the guide for "smije
li"; the parts link to each other once; the footer, the sitemap and the
English crawl cover the guide, each part only while it has something
public in that language. A record's `claims` keep the field, the line
and the source page only, never words copied from the page.
The guide's own 41 records are not in the repository (see above): the
loader built and validated them outside the database, and the guide was
seen only with the suite's three "probni unos" entries
(`firstaid/tests/data/`). On
native Windows: `make test` (542), `make lint` and `make check` ("No
changes detected") passed; with `BDD_SHARDS=1` guide with firstaid
passed (46 of 46, after a fix to one step), guide, firstaid_layout,
privacy, navigation, discovery, english, languages and layout had 233 of
234 (the English heading moved the search at 320 px; fixed, then guide
with firstaid_layout passed, 33 of 33), and the tour's guide scenario
passed; after the claims lost their quotes, guide and the first-aid and
guide privacy rows passed (32 of 32). The whole suite was not run. Every
new unit test and scenario was seen failing against broken code. Looked at in the tour pictures at 375 and
1280 px in both languages; never on a real phone, the Croatian never
read by a native speaker, no real guide entry ever shown.

Added on 6 December 2026 (branch `worktree-agent-a18cbac609c85c307`,
merged into `review-fixes` at `1c28c8b`), not yet reviewed by the owner,
and still behind `PLACES_VISIBLE`: Hitno, the nearest vet to call
(`docs/DECISIONS.md`, "Hitno"). `/hitno/` lists vets only: the
counties that have a published vet, and with JavaScript "Pronađi
najbliže veterinare", which sorts the vets' map data by straight-line
distance in the browser (`static/js/nearest-vets.js`: places known to be
open and at most 30 km away first, at most three; with none that near,
the nearest first and the nearest open place anywhere once after the
first five; five, then ten more per "Prikaži još", places known to be
closed last within each group shown at once); the position is never sent
or stored. `?zupanija=` lists
a county's vets on the server, five at a time, without JavaScript. The
first-aid tile has the same block with three places. The map data
carries each place's lines ready in the page's language (`knownLine`,
`stateLine`, `generatedAt`, `snapshotLine`); the privacy page has "Tvoj
položaj" and a sentence that the reports' "U mojoj blizini" puts the
position in the address. "Hitno" ("Urgent") is the header's last item
while the vets pages are shown, and "Karta" leaves the phone header only
then (`68f473b`, `243ecf0`); the footer's and the home page's quiet links
to `/hitno/` are gone; `/veterinari/` lists a county's places five at a
time with `/hitno/`'s paging (`e0eb21c`). After a design reviewer's look
in Chrome (`ccb8ba6`): the 30 km limit; the places before the call-first
tile, so the first "Nazovi" is on a phone's first screen; open places
drawn above the others on the map; county rows wholly their links; the
focus on the refused sentence; "Najbliži veterinari" on the home page;
the footer's sentence "za ljubimce u nevolji". Run on native Windows:
the whole suite once on a trial merge of `34758d6` with `review-fixes`
at `b4103f4` (830 passed, 0 failed, 10 skipped, 955 s; `make bdd-tour`
10), before the three later commits. After them only the builder's own
runs with `BDD_SHARDS=1`: languages, navigation, places, layout and
english (146 of 146) with `243ecf0` and `e0eb21c`, and `places.feature`
(44 of 44) with `ccb8ba6`. The orchestrator then ran, at `cf23d8e`, only
the nine scenarios of firstaid, privacy, navigation and languages that
use the changed script, footer and home line (9 of 9, 74 s); nothing
else was run again (the owner's limit of that day on full runs). At
`1c28c8b` `make test` (584), `make lint` and `make check` passed. Every new scenario and unit test was seen failing
against broken code. The design reviewer looked at the trial merge of
`e0eb21c` at 320 to 1280 px in both languages; the orchestrator looked
at each fix of `ccb8ba6` in Chrome at 320 and 375 px on the register's
vets of Grad Zagreb and Ličko-senjska, published on a scratch instance
only: the position granted from Zagreb, Gospić and Split, refused, and
with JavaScript off. The reviewer then looked at the seven fixes again
and found six as intended; it measured the brand's tap area at 320 px as
24x24, where the orchestrator's scan of the same page found 44x44, and
nothing was changed there. What the reviewer saw and nobody built is in
`docs/NEXT.md`. Never seen: a real phone, a real GPS fix, iOS Safari's
prompt, an app's own browser, the order in daytime.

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
  contact form are the left column. On the manage page the look-alikes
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
