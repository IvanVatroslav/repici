# Architecture

A server-rendered Django app (Python 3.13, Django 5.2 LTS) on Postgres 16 with
PostGIS and pgvector. Templates plus a little vanilla JavaScript (Leaflet for
maps). No accounts. Croatian UI through Django's translation system.

## Modules

| Path | What it holds |
|---|---|
| `core/` | Project package: settings (all from env), URLs, WSGI/ASGI, `env.py` helpers, `net.py` (client IP behind proxies), `ratelimit.py` (cache-based fixed window). |
| `adapters/` | The only code that knows about outside services: `storage.py` (filesystem or any S3 API), `email.py` (Django email backend), `maps.py` (tile URL and attribution). |
| `jobs/` | Postgres-backed job queue: `Job` model, `queue.py` (`@task`, `@periodic`, `enqueue`), `run_worker` command. |
| `reports/` | Reports, photos, match candidates. Posting (`views_post.py`), public read-only pages (`views_public.py`), owner actions (`views_owner.py`), image processing (`images.py`), geo helpers (`geo.py`), public data builder (`public.py`), ownership (`ownership.py`), write services (`services.py`), background tasks (`tasks.py`), admin. |
| `contacts/` | `PosterContact`: email, phone, consents, owner token hash. The privacy boundary. |
| `templates/`, `reports/templates/` | Base layout, emails, report pages. |
| `static/` | `css/site.css`, small JS files, vendored Leaflet. |
| `locale/hr/` | Croatian catalogue. Source strings (msgids) are English. |
| `tests/` | pytest suite against real Postgres + PostGIS + pgvector. |

## Data model

- **Report**: `public_id` (random 10 chars, used in URLs), `report_type`
  (lost / found / spotted), `species` (cat / dog / other), `status` (active /
  resolved / expired / hidden), `name`, `description`, `sex`, `colours`
  (array), `coat_pattern`, `size`, `age_band`, `has_collar` (nullable),
  `microchip_number` (private), `secret_mark` (private, lost only, enforced by
  a check constraint), `event_at`, `location` (exact pin, geography point,
  private), `public_location` (snapped to a ~150 m grid on every save, GiST
  index), `area_name`, `language`, `created_at`, `updated_at`, `expires_at`
  (created + 60 days), `resolved_at`, `extension_count`, `moderation_note`.
- **Photo**: FK to report, `image` and `thumbnail` (storage names), `width`,
  `height`, `position`, `sha256` (of the upload), `phash` (64-bit dHash, hex),
  `exif_location` (private), `embedding` (pgvector, 512-d, nullable),
  `embedding_model`, `embedding_model_version`, `embedded_at`.
- **PosterContact** (`contacts`): one-to-one with report (primary key), `email`,
  `phone`, `consent_publish(_at)`, `consent_contact(_at)`, `owner_token_hash`,
  `last_link_sent_at`, `email_confirmed_at`.
- **MatchCandidate**: unordered pair stored once (`report_a.pk < report_b.pk`,
  check + unique constraints), matched photo per side, `visual_score`,
  `attribute_score`, `geo_score`, `time_score`, `final_score`,
  `scorer_version`, `status` (pending / notified / dismissed / confirmed),
  timestamps. `MatchCandidate.record()` never reopens a dismissal, `save()`
  refuses it, and a database trigger (`reports/0002`) blocks it for raw SQL.
- **Job** (`jobs`): task name, JSON payload, status, attempts, `run_after`,
  lock time, last error.

Later phases add tables next to these without changing them: messages can
reference `Report` and `PosterContact` (relay by contact id, never by email),
alert subscriptions are their own table with a geography point and radius,
clinics and organisations are independent tables. If several embedding models
must coexist, move the embedding columns to a `PhotoEmbedding(photo, model,
version, vector)` table.

## Privacy boundary

1. **Contact data is in another table and another app.** `PosterContact`
   points at `Report` with `related_name="+"`, so `report.<anything>` can never
   reach an email or phone, including from templates.
2. **Public views never see model instances.** `reports/public.py` builds a
   frozen `PublicReport` dataclass from an explicit allow-list
   (`PUBLIC_FIELDS`) and the public queryset uses `.only(*PUBLIC_FIELDS)`.
   A new model field stays private until someone adds it there.
3. **Exact pin never leaves the server.** Pages, maps and GeoJSON use
   `public_location`; the radius filter also runs on `public_location`, so
   repeated searches cannot triangulate the pin. The detail map draws a circle,
   not a marker.
4. **Photos are re-encoded** without EXIF/ICC/XMP; GPS is read first and kept
   in a private column (`Photo.exif_location`) and used only to prefill the pin.
5. **Owner tokens are stored hashed** (SHA-256). Sending a new link rotates
   the token, so old links stop working.
6. **Tests enforce it.** `tests/test_privacy.py` posts a report with sentinel
   values, fetches every public URL as a stranger and as the owner, and checks
   none of the email, phone, microchip number, secret mark, exact coordinates,
   token or token hash appear; checks that no model instance reaches a public
   template; checks GeoJSON keys; checks that `views_public.py` and `public.py`
   do not import `contacts`; and requires every URL name to be classified as
   public or owner.

## Ownership without accounts

Two independent paths (`reports/ownership.py`, `reports/views_owner.py`):

- **Magic link** `/oglas/<id>/vlasnik/<token>/…` from the email sent by the
  `reports.send_owner_link` job.
- **Signed cookie** `owned_reports` (HttpOnly, SameSite=Lax, 1 year) listing
  public ids created or opened in this browser.

Either is enough for edit, resolve, extend and delete. A lost link and lost
cookie are recovered at `/izgubljena-poveznica/`: enter the email and every
report posted with it gets a fresh link (same response whether or not the
address is known; rate limited per IP and per address). This is also the
"delete my data" path.

## Lifecycle

Reports expire `REPORT_EXPIRY_DAYS` (60) after posting. Pages treat a report as
expired as soon as `expires_at` passes (`effective_status`); the worker's
hourly periodic task (or `manage.py expire_reports`) also flips the stored
status. Expired reports stay viewable and are labelled; owners can extend
(another 60 days from now). Hidden (moderated) reports return 404 publicly but
stay manageable by the owner.

## Swapping outside services

- **File storage**: set `STORAGE_BACKEND=s3` and the `S3_*` variables. Works
  with Cloudflare R2 (use an EU-jurisdiction bucket and a custom public
  domain), MinIO, Scaleway, Hetzner or AWS. Code only uses Django's
  `default_storage` and `adapters.storage.save_bytes/delete_quietly`. To add a
  different vendor, add a branch in `adapters/storage.build_storages()`.
- **Email**: any SMTP provider via `EMAIL_BACKEND`/`EMAIL_HOST`/…, or any
  Django email backend package. Sending goes through
  `adapters.email.send_templated()` only.
- **Background jobs**: the queue is a table in the same Postgres, so a worker
  (`manage.py run_worker`) can run in any container that reaches the database.
  To move to another queue, reimplement `jobs.queue.enqueue` and the worker;
  tasks are plain functions registered with `@task`. `JOBS_RUN_INLINE=1` runs
  tasks in-process (tests, tiny deployments).
- **Maps**: `MAP_TILE_URL` and `MAP_TILE_ATTRIBUTION`. Leaflet is vendored so
  no CDN is contacted. OpenStreetMap's public tiles suit low traffic only; for
  real traffic use a tile provider or self-hosted tiles. No geocoder is used.
- **Rate limiting** uses Django's cache (database cache by default, no extra
  service).

## Request limits

Django checks file count; photos are checked one by one (`PHOTO_MAX_BYTES`,
minimum side, pixel count, allowed formats). The reverse proxy in front of the
app should cap request bodies at about `REPORT_MAX_PHOTOS x PHOTO_MAX_BYTES`
plus margin (around 70 MB with the defaults).
