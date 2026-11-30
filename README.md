# pet-platform

A free website for Zagreb that helps lost pets get home, cats first and dogs
included. People post **lost**, **found** or **spotted** reports with photos (JPEG, PNG,
WebP or HEIC), a map pin and a date. No accounts: owners manage their report
through an emailed private link or the browser that posted it. Anyone can
write to the poster through the site; neither side sees the other's address.
The UI is Croatian.

The product name is not decided yet. It is set only by the `SITE_NAME`
environment variable (default "Radni naziv").

Stack: Python 3.13, Django 5.2 LTS, Postgres 16 with PostGIS and pgvector,
server-rendered templates, Leaflet with OpenStreetMap tiles, a Postgres-backed
job queue. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
[docs/NEXT.md](docs/NEXT.md).

## Run with Docker (recommended)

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
# S3_PUBLIC_DOMAIN=localhost:9000/pet-photos, S3_URL_PROTOCOL=http:
```

Tests in Docker: `docker compose run --rm app pytest`.

## Run without Docker

Needs Postgres 16 with the PostGIS and pgvector extensions, and GDAL/GEOS
(`apt-get install gdal-bin gettext postgresql-16-postgis-3 postgresql-16-pgvector`
on Ubuntu 24.04).

```sh
make venv                                  # .venv with dev dependencies (uv)
cp .env.example .env && set -a && . ./.env && set +a
export DATABASE_URL=postgis://USER:PASS@localhost:5432/DBNAME
export JOBS_RUN_INLINE=1                   # or run `make worker` in another shell
make run                                   # migrate, create cache table, runserver
```

The database user needs permission to create the `postgis` and `vector`
extensions (the first migration does it), and to create a test database for
the test run.

## Tests and lint

```sh
DATABASE_URL=postgis://USER:PASS@localhost:5432/DBNAME .venv/bin/pytest
make lint         # ruff check + ruff format --check
make check        # Django checks + missing migrations
```

Tests run against real Postgres with PostGIS and pgvector; there is no SQLite
fallback. `tests/settings.py` supplies test defaults (locmem cache, inline
jobs, locmem email).

If your GDAL is older than 3.9, Django prints warning `gis.W001`; set
`DJANGO_SILENCED_CHECKS=gis.W001` to hide it (the app never parses
user-supplied spatial reference systems).

## Common commands

`make help` lists them: `up`, `down`, `logs`, `migrate`, `superuser`, `test`,
`run`, `worker`, `lint`, `fmt`, `check`, `messages`, `compilemessages`.

## Translations

Source strings are English msgids; Croatian lives in
`locale/hr/LC_MESSAGES/django.po`. After changing strings: `make messages`,
translate the new entries, `make compilemessages`, and commit both `.po` and
`.mo`.

## Main URLs

| URL | Page |
|---|---|
| `/` | Entry page: lost / found / spotted |
| `/prijava/nestao/`, `/prijava/pronaden/`, `/prijava/viden/` | Posting forms |
| `/oglasi/` | List with filters (type, species, active/all, near a point) |
| `/oglasi/karta/` | Map view (`/oglasi/karta.geojson` behind it) |
| `/oglas/<id>/` | Report page |
| `/oglas/<id>/vlasnik/[<token>/]` | Owner management (token or cookie): edit, photos, contact on/off, conversations |
| `/oglas/<id>/kontakt/` | Contact form (also embedded in the report page) |
| `/razgovor/<id>/[<token>/]` | Conversation page (emailed link, browser cookie, or owner cookie) |
| `/izgubljena-poveznica/` | Get new owner links by email; delete-my-data path |
| `/privatnost/` | Privacy summary (draft) |
| `/admin/` | Moderation |

## Background worker

`python manage.py run_worker` processes queued jobs (owner and conversation
emails) and runs periodic tasks (hourly expiry, a one-minute sweep for
coalesced message notifications, daily retention of conversations and poster
contact details, daily purge of finished jobs). Run one or more
anywhere that can reach the database. `--once` drains due jobs and exits
(usable from cron).
