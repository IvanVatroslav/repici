# Repići

A free website for Zagreb that helps lost pets get home, cats first and dogs
included. People post **lost**, **found** or **spotted** reports with photos (JPEG, PNG,
WebP or HEIC), a map pin and a date. No accounts: owners manage their report
through an emailed private link or the browser that posted it. Anyone can
write to the poster through the site; neither side sees the other's address.
The UI is Croatian at the plain addresses and English under `/en/`.

The product name is Repići ("little tails"). It is set only by the
`SITE_NAME` environment variable, so it can change without touching code.

Stack: Python 3.13, Django 5.2 LTS, Postgres 16 with PostGIS and pgvector,
server-rendered templates, Leaflet with OpenStreetMap tiles, a Postgres-backed
job queue. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
[docs/NEXT.md](docs/NEXT.md).

## Run with Docker (recommended)

Not verified: the Dockerfile and `docker-compose.yml` have never been run.

```sh
cp .env.example .env          # defaults work for local development
docker compose up --build     # db + app (http://localhost:8000) + worker
docker compose run --rm app python manage.py createsuperuser   # admin at /admin/
```

Emails (with the magic links) are printed to the worker log:
`docker compose logs -f worker`.

Optional S3-compatible storage with MinIO:

```sh
docker compose --profile s3 up --build
# then in .env: STORAGE_BACKEND=s3, S3_ENDPOINT_URL=http://minio:9000,
# S3_ACCESS_KEY_ID=minioadmin, S3_SECRET_ACCESS_KEY=minioadmin,
# S3_PUBLIC_DOMAIN=localhost:9000/pet-photos, S3_URL_PROTOCOL=http:,
# S3_PRIVATE_BUCKET=pet-messages
```

Photos sent with messages are private and never stored with the public
photos: on the filesystem they go to `PRIVATE_MEDIA_ROOT` (outside
`MEDIA_ROOT`; in development `private-media/` next to `media/`), with S3 to
the bucket `S3_PRIVATE_BUCKET`, which must not be public. With S3 and no
private bucket, or with `DJANGO_DEBUG=0` and no `PRIVATE_MEDIA_ROOT`, the
app refuses to start (`.env.example`).

## Run without Docker

Needs Postgres 16 with the PostGIS and pgvector extensions, and GDAL/GEOS
(`apt-get install gdal-bin gettext postgresql-16-postgis-3 postgresql-16-pgvector`
on Ubuntu 24.04).

```sh
make venv                                  # .venv with dev dependencies (uv)
make models                                # matching model weights, about 460 MB
cp .env.example .env && set -a && . ./.env && set +a
export DATABASE_URL=postgis://USER:PASS@localhost:5432/DBNAME
export JOBS_RUN_INLINE=1                   # or run `make worker` in another shell
make run                                   # migrate, create cache table, runserver
```

The database user needs permission to create the `postgis` and `vector`
extensions (the first migration does it).

## Run on Windows (native, no WSL or Docker)

Everything lives in two git-ignored folders in the project, `.winenv/` (tools
and libraries) and `.pgdata/` (the database), and needs no administrator
rights. Requirements: [uv](https://docs.astral.sh/uv/), Google Chrome and
micromamba (`winget install Mamba.Micromamba`). In Git Bash:

```sh
# GDAL, GEOS, make, gettext and a pgvector build for Postgres 16 (conda-forge)
micromamba create -y -p ./.winenv -c conda-forge "postgresql=16" pgvector \
  libgdal-core geos make gettext-tools
export PATH="$PWD/.winenv/Library/bin:$PATH"     # make, msgfmt, xgettext

# PostgreSQL 16 binaries (EDB zip) and the PostGIS bundle for it (OSGeo).
# conda-forge has no PostGIS for Windows, so the server comes from here.
curl -LO https://get.enterprisedb.com/postgresql/postgresql-16.15-1-windows-x64-binaries.zip
curl -LO https://download.osgeo.org/postgis/windows/pg16/postgis-bundle-pg16-3.7.0x64.zip
unzip -q postgresql-16.15-1-windows-x64-binaries.zip -d .winenv     # .winenv/pgsql
unzip -q postgis-bundle-pg16-3.7.0x64.zip
cp -r postgis-bundle-pg16-3.7.0x64/{bin,lib,share,gdal-data,proj} .winenv/pgsql/ 2>/dev/null
cp .winenv/Library/lib/vector.dll .winenv/pgsql/lib/
cp .winenv/Library/share/extension/vector* .winenv/pgsql/share/extension/

make venv bdd-install models
make win-db-init          # once: cluster in .pgdata, user "pet", trust on localhost
make win-db-start         # each session; make win-db-stop to stop it
.winenv/pgsql/bin/createdb -U pet -h localhost pet   # once: the dev database
export DJANGO_DEBUG=1     # for `make check` and `make run`; without it see "Security settings"
make test                 # unit tests of the pure logic; needs no database
make lint check bdd       # DATABASE_URL defaults to the local server
```

On Windows the Makefile uses `.venv/Scripts/python.exe` and points Django at
`.winenv`'s GDAL and GEOS (`GDAL_LIBRARY_PATH`, `GEOS_LIBRARY_PATH`), and
`bdd/run.py` starts the app under waitress instead of gunicorn, which cannot
run on Windows. Production still runs gunicorn in the Linux container.

## Photo matching models

Look-alike matching (`docs/ARCHITECTURE.md`, "Look-alike matching") runs two
ONNX models on the CPU with onnxruntime: RF-DETR Small finds the animal in a
photo and pet-recognition-base turns the crop into a 512-number embedding.
The weights are not in git. `make models` (`manage.py download_models`)
downloads them, about 460 MB, from pinned revisions on Hugging Face into
`.models/` (git-ignored; `VISION_MODELS_DIR` to change it) and checks their
SHA-256, which is checked again whenever the worker loads them. Licences and
sources: `THIRD_PARTY_NOTICES.md`.

Without the weights:

- `MATCHING_EMBEDDER=onnx` (the default): the site runs and posting works.
  `manage.py check` (so also `make check`, `make run` and the worker at
  start) prints a warning (`reports.W002`) and exits normally. Each photo
  still queues an embedding job; without the files that job ends at once
  without retrying, and the worker logs one line per process ("Photos are
  not compared with look-alikes: ... Run `make models`"). The same happens
  inside the web request with `JOBS_RUN_INLINE=1`. Nothing piles up and no
  other job waits for it. Photos stay uncompared: after downloading, run
  `manage.py embed_photos` to catch up. Do not switch on
  `MATCHES_VISIBLE_TO_OWNERS` without the files, or owners of lost reports
  see "still comparing" for good.
- With the files, the first photo a worker process embeds also loads the
  models (under a second on the development laptop), then each photo takes
  about 0.3 s of CPU (measured on 2 December 2026, `VISION_THREADS=2`). With
  `JOBS_RUN_INLINE=1` that time is spent inside the posting request.
- `MATCHING_EMBEDDER=off`: photos are not embedded or matched at all.
- `MATCHING_EMBEDDER=fake`: a colour-layout stand-in for development, which
  says nothing about animals. Never use it in production (`reports.W001`).
- `make bdd` checks for the files first. If they are missing it says so,
  runs the app with matching off, and every `@matching` scenario fails with
  a message telling you to run `make models`; the rest of the suite runs.

Owners see "look-alikes nearby" only with `MATCHES_VISIBLE_TO_OWNERS=1`
(default off). Staff always see candidates and their scores in the admin
under "Match candidates". To measure the model on your own photos:
`manage.py evaluate_matching <folder>`, where the folder has one subfolder
per animal with photos of it from different days; it prints Recall@1, @5
and @10 and the similarity of same-animal and different-animal photo pairs.

## Video and fundraiser links

A poster can add one video link (Instagram, TikTok, YouTube or Facebook) to a
report; the server checks it by fixed rules and never opens it, and the
player loads only when a visitor presses play (`reports/links.py`). Fundraising
is switched off: set `FUNDRAISING=1` to offer, on lost and found reports, a
fundraiser link on a host listed in `FUNDRAISER_HOSTS` (default
`4fund.com,gofundme.com`) and a Croatian IBAN with the account holder's name
(`reports/donations.py`). `make bdd` turns it on in the main test instance
and leaves it off in the second one.

## Vets and shelters

`/hitno/` (the emergency page: the nearest vets, worked out in the
browser, or a county's vets) and `/veterinari/` (vets and shelters, list,
filters and map) show the places staff publish in the admin (`places/`).
Switched off: set `PLACES_VISIBLE=1` once the list is filled in; until
then, and while no vet is published, both pages answer 404 and nothing
links to them.
`PLACES_CHECK_VALID_DAYS` (default 60) is how long a phone check (or, for
a place nobody phoned, the reading of its website) counts before a place's
hours are shown as unknown. `PLACES_AREA_BBOX` (default: Croatia) is the
box a place's point must be in. `python manage.py load_places` adds the
draft places in places/data/drafts.json (written separately, not yet in the repository; `--file PATH` for another file
of the same shape) that the database does not have yet, all unpublished
and never checked by phone; it never changes a place that is already
there. A place is published in the admin, after a phone call or from its
sources alone, and its page says which. `make bdd` turns the pages on
in the main test instance and leaves them off in the second one.

## First aid and poisons

`/prva-pomoc/` lists first-aid and poison entries, and `/sto-smije/` (the
food guide) what cats and dogs may and may not be given; one search answers
from both, and each entry has its own page (`firstaid/`). Staff keep the
entries in the admin ("Unosi prve pomoći", "Unosi vodiča o hrani"). One is
published only with its sources and either the date a vet read it or the
date someone compared every line with its sources; the page says which.
`python manage.py load_first_aid` adds the drafts in
`firstaid/data/drafts.json` that the database does not have yet, and
`python manage.py load_guide --file PATH` those of a guide file (its
default, firstaid/data/guide-drafts.json, is not in the repository yet).
A record with `sources_checked_on` is added published that way; a file can
never say a vet read an entry. Neither ever changes an entry that is
already there, so both are safe to run again (`--file PATH` loads another
file of the same shape). With `--replace-drafts` they also replace entries
that are unpublished and unchanged since a file added them; they leave
published entries, entries added or saved in the admin, and entries the
file does not name exactly as they are, and they delete nothing.
Switched off: set `FIRST_AID_VISIBLE=1` once entries are published; until
then, and in each language while that part has no published entry in it,
its pages answer 404 to visitors and nothing links to them.
`make bdd` turns the section on in the main test instance and leaves it
off in the second one.

## About and support pages

`/o-nama/` says what the site is for and that it stays free. `/podrzi/`,
for donations to the person who runs the site, answers 404 and is linked
from nowhere until `DONATION_URL` (an https address) or `DONATION_IBAN`
(any country, mod-97 checked) with `DONATION_RECIPIENT` is set; a bad value
stops the start (`core/site_donation.py`, `.env.example`). This is separate
from `FUNDRAISING`. `make bdd` sets made-up values in the main test
instance and none in the second one.

## Tests

Two layers (the owner's rule, changed on 4 December 2026): behaviour through
the UI is tested only by BDD scenarios against the live app, and pure logic
also has fast unit tests.

### Unit tests of pure logic

```sh
make test                                          # all of them, about a second
make test TEST_ARGS="reports.tests.test_links"     # one module
```

Only for functions that take values and return values, with no browser, no
HTTP and no database: link and IBAN rules, phone numbers, wording, message
safety rules, scoring arithmetic, grid snapping, signed tokens
(`docs/ARCHITECTURE.md`, "Unit tests of pure logic", lists them). They live
in `<app>/tests/test_<module>.py` and run with Django's own test runner as
`SimpleTestCase`s, which refuse database queries, so no Postgres has to run.
No pytest, no Django test client for views. `make test` sets
`DJANGO_DEBUG=1` if it is not set; on Windows it needs `.winenv` for GDAL
and GEOS like every other target. Each test's docstring says which intent it
protects, and each was seen failing once against broken code.

### BDD scenarios against the live app

Everything a person does on the site is tested by behaviour-driven
scenarios, written in plain-language Gherkin (`bdd/features/*.feature`), that
run against the real, running application through a real browser.
The step definitions are a black-box client: they drive the browser, make
plain HTTP requests (map data, served photos), read the emails the app sent
over SMTP, and run the app's own management commands as subprocesses for
setup. They never import Django or the project and never read the database.

```sh
make bdd-install    # behave, Playwright, aiosmtpd, Pillow (requirements-bdd.txt)
export DATABASE_URL=postgis://pet:pet@localhost:5432/pet   # the server to use
make models         # the real matching models, needed by @matching scenarios
make bdd            # everything, in 4 shards at once (timings below)
make bdd-quick      # without @matching, @short_expiry and @small_limits
make bdd BDD_SHARDS=1                                        # one environment
make bdd BDD_ARGS="features/contact.feature"                # one feature
make bdd BDD_ARGS="features/posting.feature:42 --format plain"  # one scenario
make bdd-tour       # screenshots of the main pages in bdd/artifacts/tour/
```

`make bdd` runs the suite in `BDD_SHARDS` (default 4) complete, separate
environments at once (`bdd/shards.py`): each has its own database
(`<BDD_DB_NAME>_<n>`, so `pet_bdd_1` to `pet_bdd_4`), ports, mail catcher,
media folder and artifacts folder `bdd/artifacts/shard-<n>/` (its full log
is `run.log` there), and runs a share of the feature files. The files are
split so that each shard takes about as long, by each scenario's time in
earlier runs (`bdd/artifacts/scenario-seconds.json`; a scenario never timed
counts as 8 s, so the first run after a fresh checkout is less even). Files
with `@matching` scenarios all run in shard 1, the only one whose worker
loads the model files; the others run with matching off. `collectstatic`
runs once before the shards start. While they run, one line every 15 s
shows each shard's progress; at the end come the 20 slowest steps, the 10
slowest scenarios and one summary: scenarios passed, failed and skipped,
the failing ones with file and line, each shard's time, and the total. The
exit code is non-zero if any scenario fails or any shard fails to start or
dies; then, or on Ctrl-C, every shard is stopped with every process it
started (on Windows by killing each shard's process tree by its process
ID). Arguments that name feature files or scenarios (`BDD_ARGS` above) run
in one environment, as does `BDD_SHARDS=1`.

Database connections: shards open a connection per request
(`DATABASE_CONN_MAX_AGE=0`) instead of keeping one per server thread, so a
full four-shard run held at most 11 at once (3 or 4 per shard, measured on
5 December 2026), where one environment with the default keeps about 10.
The runner asks the server (`SHOW max_connections`) and refuses to start
unless 10 per shard are free, saying how many are. Postgres's default of
100 (what `make win-db-init` creates) is enough for one four-shard run; for
several runs at once, raise `max_connections` in `.pgdata/postgresql.conf`
and restart the server (`make win-db-stop win-db-start`).

`make bdd-quick` is for the inner loop while building: it leaves out the
look-alike matching, the short-expiry instance's scenarios and the small
limits' scenarios, the slowest groups. `make bdd` stays the gate.

How long it takes, measured on 5 December 2026 on the Windows development
laptop while other checkouts ran their own suites (rough numbers): before
these changes, one environment took 26 minutes for 334 scenarios, 11 of
them spent starting a `reset_data` process before each scenario (about
1.9 s each). After the changes, with 344 scenarios: `make bdd` took 5.5
minutes (4 shards of 5 to 5.5 minutes), `BDD_SHARDS=1` 15 minutes,
`make bdd-quick` 4.5 minutes (300 of the 334 scenarios before the merge of
10 more), and the data reset about 0.13 s. What is left is mostly waiting
on purpose: a 30 s retry, a 26 s expiry, 10 to 20 s reminders, 15 s
grouping, an 8 s lockout and an 8 s message interval. Later that day,
four-shard runs of the merged `review-fixes` (374 to 515 scenarios) took
432 to 873 s on the same busy laptop.

One environment (`BDD_SHARDS=1`, or a run of named features) works like this.
`make bdd` (`bdd/run.py`) builds the whole environment and tears it down:
it drops and creates the database `pet_bdd` (`BDD_DB_NAME`) on the server in
`DATABASE_URL` (or uses `BDD_DATABASE_URL`) with PostGIS and pgvector, runs
migrations, `collectstatic` and creates a moderator account, starts a local
SMTP catcher, the app under gunicorn with `DJANGO_DEBUG=0`, the worker in
queue mode (with the real matching models) and a second gunicorn whose
reports expire in about 26 seconds and whose owners see no look-alikes,
and `manage.py reset_data --listen`, one process that empties the site each
time behave asks before a scenario (if a reset fails it says why and exits,
and the run stops), runs behave, stops everything and exits with behave's
code. If the web, the worker, the mail catcher or the reset helper exits
while behave runs, it stops behave at once, prints one `FAILED:` line
naming the process and its log, and exits 1 (a sharded run repeats that
line in its summary). Logs are in `bdd/artifacts/logs/`, behave's JSON report and each
scenario's and step's time (`timings.jsonl`) in `bdd/artifacts/`; a failing
step saves a screenshot and the page HTML of every person's browser in
`bdd/artifacts/failures/` (git-ignored).

Database permissions: the role in `DATABASE_URL` must be able to drop and
create the `pet_bdd` database (`CREATEDB`) and create the `postgis` and
`vector` extensions in it. PostGIS is not a trusted extension, so in
practice that is a superuser role on a development server, for example
`ALTER ROLE pet SUPERUSER;` (the Docker and CI database users are already
superusers). Never point it at a server with data you care about: the
database named `pet_bdd` is dropped on every run.

Two checkouts on one machine can run the suite at the same time: give each
its own `BDD_DB_NAME`. The ports of the app, the second app, the SMTP
catcher, its API and the reset helper are free ones picked at start;
`BDD_WEB_PORT`, `BDD_SHORT_EXPIRY_PORT`, `BDD_SMTP_PORT`, `BDD_MAIL_PORT`
and `BDD_RESET_PORT` fix them (the names and defaults are in one place at
the top of `bdd/run.py`). With shards, a fixed port is shard 1's and shard
n uses it plus 10 * (n - 1): `BDD_WEB_PORT=8400` gives 8400, 8410, 8420 and
8430, so fix the five ports within a block of 10 (8400 to 8404). With
`BDD_DATABASE_URL`, shard n uses that database's name plus `_<n>`. Each
run (each shard) makes its own temporary media and private-photo folders.

Browser: by default the installed Google Chrome (`BDD_BROWSER_CHANNEL=chrome`).
Elsewhere use Playwright's Chromium: `.venv/bin/playwright install chromium`
and `BDD_BROWSER_CHANNEL=chromium`. `BDD_HEADED=1` shows the browser,
`BDD_SLOWMO=300` slows it down. Every scenario runs at a phone viewport
(390 x 844); the moderator uses a desktop-size one.

Against an instance that is already running (for example staging), set
`BDD_BASE_URL`, `BDD_MAIL_URL` (the HTTP API of `bdd/mailcatcher.py`, which
the instance must use as its SMTP server), `BDD_MANAGE` (a command prefix
that runs that instance's `manage.py`, with `ALLOW_DATA_RESET=1` in its
environment; scenarios reset the data between them, so never use it on
production), `BDD_ADMIN_USER` and `BDD_ADMIN_PASSWORD`, and optionally
`BDD_SHORT_EXPIRY_URL` (an instance with `REPORT_EXPIRY_DAYS=0.0003` and
`NUDGE_DELAYS_SECONDS=10,18,19,20`; without it the expiry and reminder
scenarios are skipped). The `@small_limits` scenarios
assume the limits set in `bdd/run.py`.

## Lint and checks

```sh
make lint         # ruff check + ruff format --check
make check        # Django checks + missing migrations
make audit        # pip-audit: every pinned dependency against known advisories
make deploy-check # Django's check --deploy with production-like settings
```

`make audit` asks pypi.org about the versions in the three requirements
files, so it needs the internet. `make deploy-check` sets HTTPS behind one
proxy and a year of HSTS for the check only; the HSTS preload warning
(`security.W021`) is silenced there until the owner decides on it.

## Security settings

Every response carries a Content-Security-Policy (django-csp) and a
Permissions-Policy (django-permissions-policy), and the admin sign-in locks
after repeated wrong passwords (django-axes); see `docs/ARCHITECTURE.md`,
"Security headers and lockout". Variables (`.env.example`, "Security"):

- With `DJANGO_DEBUG=0` the app refuses to start unless
  `DJANGO_BEHIND_TLS_PROXY`, `DJANGO_SSL_REDIRECT`, `DJANGO_HSTS_SECONDS`
  and `NUM_PROXIES` are set. Behind one HTTPS proxy: `1`, `1`, a number of
  seconds (start with `3600`, later `31536000`) and `1`. It also refuses to
  start without `CONTACT_EMAIL`, the address people write to about the site
  (footer, privacy page, manage page, every "do not reply" email), without
  `OPERATOR_EMAIL`, the address of the person who runs the site (emails
  when a decision waits and error alerts; may be the same address), and,
  with the filesystem storage, without `PRIVATE_MEDIA_ROOT`.
- `DJANGO_HSTS_INCLUDE_SUBDOMAINS` and `DJANGO_HSTS_PRELOAD` (both off).
- `ADMIN_LOGIN_FAILURE_LIMIT` (5) and `ADMIN_LOGIN_COOLOFF_SECONDS` (900).
  `manage.py axes_reset` lifts every lockout. Only failed sign-ins are
  stored; the worker deletes them `AXES_LOG_RETENTION_DAYS` (30) after the
  last wrong password.
- The policy's image sources follow `MAP_TILE_URL` and, with
  `STORAGE_BACKEND=s3`, `S3_PUBLIC_DOMAIN` (or `S3_ENDPOINT_URL`).

After pulling new code, run `manage.py migrate` (django-axes has tables of
its own).

### Deploying behind a proxy

Every limit per connection, the flags and the admin lockout use the
visitor's address, which the app reads from `X-Forwarded-For` with
`NUM_PROXIES` (`core/net.py`). So:

- **The app's port must be reachable only through the proxy.** Bind
  gunicorn to `127.0.0.1` or a private network, or firewall it. Anyone who
  reaches the port directly can write their own `X-Forwarded-For`. Nothing
  that bypasses the proxy (a health check, a monitor) may post forms or open
  the admin; reading a public page needs no address and works.
- **`NUM_PROXIES` is the number of proxies that append to the header**
  (usually 1). Too high: a request without enough entries, or with an entry
  that is no address, is answered 400 and logged as an error naming
  `NUM_PROXIES`. Too low: everybody looks like the proxy, the limits apply
  to everybody together and a stranger can lock the moderator out; the app
  logs an error once per process when the address it settles on is loopback
  or private.
- **Check it after deploying**: sign in to `/admin/` and read "Adresa s
  koje te stranica vidi" on the front page. It must be your own public
  address (compare with any "what is my IP" page, over mobile data too).
  Then load that page again with a made-up header (a browser extension, or
  `curl -H "X-Forwarded-For: 192.0.2.1"` with your session cookie): it must
  still show your real address, never `192.0.2.1`.
- **Cap the request body at the proxy**: about `REPORT_MAX_PHOTOS x
  PHOTO_MAX_BYTES` plus a margin, 70 MB with the defaults (nginx
  `client_max_body_size 70m;`). The app stops keeping a file once it passes
  `PHOTO_MAX_BYTES`, but it still reads the rest of the body.
- **Compress HTML at the proxy** (gzip or deflate): Facebook's link-preview
  crawler requires it, and the app does not compress.

If your GDAL is older than 3.9, Django prints warning `gis.W001`; set
`DJANGO_SILENCED_CHECKS=gis.W001` to hide it (the app never parses
user-supplied spatial reference systems).

## Common commands

`make help` lists them: `up`, `down`, `logs`, `migrate`, `superuser`, `run`,
`worker`, `lint`, `fmt`, `check`, `audit`, `deploy-check`, `messages`,
`compilemessages`, `models`, `test`, `bdd-install`, `bdd`, `bdd-quick`,
`bdd-tour`, and on Windows `win-db-init`, `win-db-start`, `win-db-stop`.

## Translations

Source strings are English msgids; Croatian lives in
`locale/hr/LC_MESSAGES/django.po`. English needs no catalogue except where
its words differ from the msgid: `locale/en/LC_MESSAGES/django.po` is kept by
hand and holds only those entries (never run `makemessages -l en`). After
changing strings: `make messages` (Croatian only), translate the new
entries, and commit the `.po` files. `.mo` files are compiled by `make
compilemessages`, which `make run`, `make test` and every `make bdd` target
run first, and by the Dockerfile; builders leave `.mo` changes out of their
commits and the person who merges compiles and commits them.

## Main URLs

| URL | Page |
|---|---|
| `/` | Entry page: lost / found / spotted |
| `/prijava/nestao/`, `/prijava/pronaden/`, `/prijava/viden/` | Posting forms |
| `/oglasi/` | List with filters (type, species, active/all, near a point) |
| `/oglasi/karta/` | Map view (`/oglasi/karta.geojson` behind it) |
| `/oglas/<id>/` | Report page |
| `/oglas/<id>/vlasnik/[<token>/]` | Owner management (token or cookie): edit, photos, contact on/off, conversations; `potvrdi/` confirms the address (only with the token) |
| `/oglas/<id>/kontakt/` | Contact form (also embedded in the report page) |
| `/razgovor/<id>/[<token>/]` | Conversation page (emailed link, browser cookie, or owner cookie) |
| `/razgovor/<id>/slika/<message>/` | A message's photo, only for the two people in the conversation and moderators |
| `/izgubljena-poveznica/` | "Pošalji mi moje poveznice": new owner and conversation links by email; delete-my-data path |
| `/obavijesti/` | Radius alerts sign-up (confirm and stop links under `/obavijesti/potvrdi/…` and `/obavijesti/odjava/…`) |
| `/oglas/<id>/sumnjiv/` | "Sumnjiv oglas? Javi nam": flag a report for the moderators (thank-you page at `/sumnjiv-oglas/hvala/`) |
| `/hitno/` | Emergency page: the nearest vets to call, or a county's (`?zupanija=`); only with `PLACES_VISIBLE=1` and a published vet |
| `/veterinari/` | Vets and shelters with filters and a map (`/veterinari/karta.geojson` behind it; only with `PLACES_VISIBLE=1` and a published place) |
| `/prva-pomoc/` | First aid and poisons, with a search (`?q=`); `/prva-pomoc/<slug>/` is one entry (only with `FIRST_AID_VISIBLE=1` and an entry published in the page's language) |
| `/privatnost/` | Privacy summary (draft) |
| `/o-nama/` | About the site: what it is for, the promise that it stays free, who runs it |
| `/podrzi/` | Donations to the person who runs the site (only with `DONATION_URL` or `DONATION_IBAN` and `DONATION_RECIPIENT`) |
| `/admin/` | Moderation |

## Background worker

`python manage.py run_worker` processes queued jobs (owner and conversation
emails, photo embedding and look-alike matching) and runs periodic tasks
(hourly expiry, one-minute sweeps for grouped message notifications,
alerts and finds nearby, hourly deletion of expired rate-limit counters and
of old admin sign-in attempts, daily retention of
conversations, poster contact details, flags and unconfirmed alert subscriptions,
daily purge of finished jobs). Radius alerts are set with
`ALERT_MIN_INTERVAL_SECONDS`, `ALERT_SIGNUP_IP_LIMIT`,
`ALERT_SIGNUP_EMAIL_LIMIT` and `ALERT_UNCONFIRMED_DAYS`; emails to owners of
lost reports about finds nearby with `NEARBY_FINDS_RADIUS_M` and
`NEARBY_FINDS_DAILY_LIMIT`; flags on reports with
`FLAGS_TO_HIDE`, `FLAG_IP_LIMIT`, `FLAG_HOLDS_PER_HOUR` and
`FLAG_RETENTION_DAYS`; new conversations
with `CONTACT_START_IP_LIMIT`, `CONTACT_START_EMAIL_LIMIT` and
`CONTACT_START_REPORT_LIMIT` (3 a day per connection and report), and the
grouping of message emails (also per report to its poster) with
`MESSAGE_NOTIFY_INTERVAL_SECONDS` (see `.env.example`).
Limits per connection and the flags' network count read the client address
through `NUM_PROXIES`: set it to the number of reverse proxies in front of
the app. Run one or more workers anywhere that can reach the database. `--once` drains due jobs and exits
(usable from cron).
