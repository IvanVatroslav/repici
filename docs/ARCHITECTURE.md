# Architecture

A server-rendered Django app (Python 3.13, Django 5.2 LTS) on Postgres 16 with
PostGIS and pgvector. Templates plus a little vanilla JavaScript (Leaflet for
maps). No accounts. A Croatian and an English UI through Django's translation
system ("Languages").

## Modules

| Path | What it holds |
|---|---|
| `core/` | Project package: settings (all from env), URLs, `converters.py` (the path converters for ids, see "Addresses"), WSGI/ASGI, `env.py` helpers, `net.py` (client IP behind proxies), `uploads.py` (the upload size and rate limits), `ratelimit.py` (cache-based; each counter's window opens at its first hit and every counter has an explicit lifetime), `links.py` (full addresses from `SITE_URL`, signed action links), `forms.py` (the honeypot check), `characters.py` (plain 0 to 9 digits, dropping invisible format characters; shared by reports and messaging), `site_donation.py` (the `DONATION_*` settings of the support page, see "About and support pages"), `no_break.py` (`NoBreakEmailMiddleware`: in every whole HTML page, each "e-mail" in the text, never in a tag, an attribute, a form's value, `<title>`, `<script>`, `<style>`, `<pre>` or `<code>`, goes into `<span class="no-break">` (`display: contents`, so a flex link keeps the space before it), so a phone never breaks it at its hyphen; emails are not pages and keep the plain word). |
| `adapters/` | The only code that knows about outside services: `storage.py` (filesystem or any S3 API; a public store for report photos and a private one for message photos), `email.py` (Django email backend), `maps.py` (tile URL and attribution), `vision.py` (the matching models: download, checksums, detect-crop-embed on CPU with onnxruntime, the fake and off embedders). |
| `jobs/` | Postgres-backed job queue: `Job` model, `queue.py` (`@task`, `@periodic`, `enqueue`), `run_worker` command. |
| `reports/` | Reports, photos, match candidates. Posting (`views_post.py`), public read-only pages (`views_public.py`), owner actions (`views_owner.py`), image processing (`images.py`), the three share images (`share_card.py`, Figtree TTF in `fonts/`), the share texts (`sharing.py`) and short codes (`codes.py`, see "Sharing"), geo helpers (`geo.py`), the city district of a point (`districts.py`, boundaries in `data/`), public data builder (`public.py`), ownership (`ownership.py`), write services (`services.py`), when a report ended for every retention clean-up (`retention.py`), look-alike matching (`matching.py`), video and fundraiser links (`links.py`), donation IBANs (`donations.py`), background tasks (`tasks.py`), admin. |
| `contacts/` | `PosterContact`: email, phone, consents, owner token hash. The privacy boundary. `confirmation.py` decides and records when an address is confirmed (see "Confirming an address"). `retention.py` deletes old contact records. |
| `alerts/` | Radius alerts: `AlertSubscription` and `PendingAlert`, sign-up, confirm and stop pages (`views.py`), matching and grouping (`services.py`), jobs (`tasks.py`), the signed stop links (`links.py`), admin. Emails to owners of lost reports about finds nearby (`nearby.py`, `NearbyFindsSubscription`, `PendingNearbyFind`). |
| `flags/` | "Sumnjiv oglas? Javi nam": `ReportFlag`, the form and thank-you page (`views.py`), the keyed hash of a visitor's network (`network.py`), the hide rule (`decision.py`), storing, hiding, keeping and retention (`services.py`, `tasks.py`), the moderators' list (`admin.py`). |
| `messaging/` | Contact through the site: conversations, participants, messages, the email blocklist. Rules and writes (`services.py`), scam rules (`safety.py`), the safety advice by reader (`advice.py`), page access (`access.py`), views, notification and retention jobs (`tasks.py`), admin. |
| `operations/` | For the person who runs the site (`OPERATOR_EMAIL`): the "something waits for you" email (`notice.py`, `tasks.py`), the counts it shares with the admin's front page (`waiting.py`), error alerts (`error_alerts.py`, a logging handler), the health address (`views.py`, verdict in `health.py`) and the worker's heartbeat. See "Telling the person who runs the site". |
| `places/` | Vets and shelters that staff keep by hand: `CuratedPlace` and `CuratedHours`, whether a place is open now (`opening.py`, pure), the public data builder (`public.py`), GET filters (`filters.py`), the emergency page and the page with the map (`views.py`), the drafts' loader (`load_places`), admin. |
| `firstaid/` | First aid and poisons, kept by staff and read by a vet: `FirstAidEntry`, the public data builder (`public.py`), the search (`search.py`, pure), the list and entry pages (`views.py`), the sitemap (`sitemaps.py`), the drafts (`data/drafts.json`) and their loader (`load_first_aid`), admin. See "First aid and poisons". |
| `templates/`, `reports/templates/` | Base layout, emails, report pages. |
| `static/` | `css/site.css`, small JS files, vendored Leaflet. |
| `locale/hr/` | Croatian catalogue. Source strings (msgids) are English. It also translates the Django admin's sentences that carry a model's name (in a form where the name stays in the nominative: "Izbriši odabrano: oglasi") and django-axes' names, which win over their own catalogues; `core/admin_wording.py` marks those msgids so `make messages` keeps them. Every model and field a moderator sees has a `verbose_name`. The admin's own "Home" is "Početna"; a report's ending "Home" ("Kod kuće") has the context `outcome`. The admin's header and tab carry `SITE_NAME`, it has no models' sidebar (`core/urls.py`), and its lists count "3 rezultata" (`templates/admin/pagination.html`). |

## Data model

- **Report**: `public_id` (random 10 chars, used in URLs), `report_type`
  (lost / found / spotted), `species` (cat / dog / other), `status` (active /
  resolved / expired / hidden / review, see "Flagging a report"), `name`, `description`, `sex`, `colours`
  (array), `coat_pattern`, `size`, `age_band`, `has_collar` (nullable),
  `video_url`, `fundraiser_url`, `donation_iban` and `donation_holder`
  (public, optional, see "Video and fundraiser links"),
  `microchip_number` (private), `secret_mark` (private, lost only, enforced by
  a check constraint), `event_at`, `location` (exact pin, geography point,
  private), `public_location` (snapped to a ~150 m grid on every save, GiST
  index), `area_name` (only what the poster typed; the district is added
  when the public report is built, see "Where a report is"), `language`,
  `created_at`, `updated_at`, `expires_at`
  (created + 60 days), `resolved_at`, `taken_down_at` (when it went off
  public pages, hidden or being checked; empty while public; kept in step
  with the status by `save()` and `flags.services.hide_reports`),
  `extension_count`, `moderation_note`.
- **Photo**: FK to report, `image` and `thumbnail` (storage names), `width`,
  `height`, `position`, `sha256` (of the upload), `phash` (64-bit dHash, hex),
  `exif_location` (private), `embedding` (pgvector, 512-d, nullable),
  `embedding_model`, `embedding_model_version`, `embedded_at`. Owners can add
  photos up to `REPORT_MAX_PHOTOS`, remove any but the last (a sighting,
  which may have no photo at all, can lose its last one too:
  `PHOTO_REQUIRED_TYPES` in `reports/models.py`), and choose the
  first one (`reports/services.py`: `add_photos`, `remove_photo`,
  `make_cover`); positions stay 0..n-1 and a removed photo's files are deleted
  after the transaction commits.
- **PosterContact** (`contacts`): one-to-one with report (primary key), `email`,
  `phone` (E.164), `phone_public(_at)` (the opt-in to show it, see "Privacy
  boundary"), `consent_publish(_at)`, `consent_contact(_at)`, `owner_token_hash`,
  `last_link_sent_at`, `email_confirmed_at`.
- **MatchCandidate**: unordered pair stored once (`report_a.pk < report_b.pk`,
  check + unique constraints), matched photo per side, `visual_score`,
  `attribute_score`, `geo_score`, `time_score`, `final_score`,
  `scorer_version`, `status` (pending / notified / dismissed / confirmed),
  timestamps. `MatchCandidate.record()` never reopens a dismissal, `save()`
  refuses it, and a database trigger (`reports/0002`) blocks it for raw SQL.
- **ReportFlag** (`flags`): FK to report (cascade), `reason` (scam /
  offensive / not_animal), `note` (at most 500 characters), `network_key`
  (HMAC-SHA256 of the visitor's network, emptied once decided), `status`
  (open / dismissed / upheld), `created_at`, `decided_at`.
- **Job** (`jobs`): task name, JSON payload, status, attempts, `run_after`,
  lock time, last error. Due jobs run in the order they became due, except
  that tasks registered with `@task(..., slow=True)` (photo embedding and
  rematching, seconds of CPU each) are taken only when no other job is due,
  so a backlog of them (`embed_photos --all`) holds up an email or a
  periodic task by at most the one photo being embedded. Each group keeps
  its own order. See "Background jobs".

- **Conversation** (`messaging`): `public_id` (16 random chars, in URLs),
  `report` (FK, `SET_NULL`, no reverse accessor), `sender_key` (SHA-256 of the
  sender's normalised address; unique together with `report`), `status`
  (open / closed), `closed_at`, `closed_by` (poster / sender / admin /
  system), `report_gone_at`, `is_flagged`, `flagged_at`, `flagged_by`,
  `flag_reason`, `has_risky`, `created_at`, `last_message_at`.
- **Participant**: exactly one `poster` and one `sender` per conversation.
  The poster row points at `PosterContact` by id (its address is never
  copied); the sender row holds `email`, `email_verified_at` and an optional
  `first_name`. Both have `token_hash`, `link_sent_at`, `last_seen_at`,
  `language`, and the notification state `notify_due_at`, `last_notified_at`,
  `last_notified_message_id`.
- **Message**: `author_role`, `body` (max 2000), `risk_categories`,
  `is_risky`, `via_contact_form`, `held` (written by the other side after
  one side reported the conversation), `created_at`, and one optional `photo`
  (a name in the private storage, `messages/<conversation>/<secret>.jpg`,
  never shown) with `photo_width` and `photo_height`.
- **FirstMessageNotice**: one row per report (primary key) whose unconfirmed
  poster has been sent the one "someone wrote" email, `sent_at`.
- **PosterDigest**: one row per report (primary key) for the grouped
  new-message email to its poster: `notify_due_at`, `last_notified_at`.
- **BlockedEmail**: `email_hash` (SHA-256 of the normalised address), `note`.

- **AlertSubscription** (`alerts`): `public_id`, `email`, `email_hash`
  (SHA-256 of the normalised address), `point` (geography, private),
  `radius_m`, `species` (cats / dogs / both), `language`, `consent_at`,
  `created_at`, `confirm_token_hash`, `confirm_sent_at`, `confirmed_at`,
  `notify_due_at`, `last_notified_at`. At most one unconfirmed row per
  address (partial unique constraint).
- **PendingAlert**: (subscription, report) pairs waiting for the next alert
  email; both foreign keys cascade.
- **NearbyFindsSubscription** (`alerts`): one per lost report whose owner
  ticked "email me about finds nearby": `public_id`, `report` (one-to-one,
  cascades), `created_at`, `notify_due_at`, `last_notified_at`,
  `window_started_at`, `sent_in_window`. No address, no place.
- **PendingNearbyFind**: (subscription, report) pairs waiting for the
  owner's next email; both foreign keys cascade.

Later phases add tables next to these without changing them: clinics and
organisations are independent tables. If several embedding models
must coexist, move the embedding columns to a `PhotoEmbedding(photo, model,
version, vector)` table.

## Privacy boundary

1. **Contact data is in another table and another app.** `PosterContact`
   points at `Report` with `related_name="+"`, so `report.<anything>` can never
   reach an email or phone, including from templates.
2. **Public views never see model instances.** `reports/public.py` builds a
   frozen `PublicReport` dataclass from an explicit allow-list
   (`PUBLIC_FIELDS`) and the public queryset uses `.only(*PUBLIC_FIELDS)`.
   A new model field stays private until someone adds it there. The one
   page that also shows a report visitors cannot see (hidden or being
   checked) is the report page for staff with the `reports.view_report`
   permission: `staff_preview_queryset()` loads the same public columns in
   any status, the page carries a red "Samo za moderatore" band with the
   status, `noindex` and no link-preview tags. Everyone else still gets a
   404: the "being checked" page with nothing of the report for a report
   in review, the general not-found page otherwise.
3. **Exact pin never leaves the server.** Pages, maps and GeoJSON use
   `public_location`; the radius filter also runs on `public_location`, so
   repeated searches cannot triangulate the pin. The detail map draws a circle,
   not a marker.
4. **Photos are re-encoded** without EXIF/ICC/XMP or a JPEG comment (the
   decoded image's `info` is emptied before saving); GPS is read first and kept
   in a private column (`Photo.exif_location`) and used only to prefill the pin.
   JPEG, PNG, WebP and HEIC/HEIF are accepted; HEIC is decoded by pillow-heif
   (its wheels bundle libheif) and goes through the same pipeline.
   A report photo's file is public to whoever has its address, so when a
   moderator hides a report (an action, "Sakriven" on its page, or the
   clean-up that hides a report nobody decided on), each photo and
   thumbnail is copied to a new random name, the row is pointed at the
   copy and the old file is deleted, after the hide is committed
   (`reports/photo_names.py`, `adapters.storage.copy_to_new_name`). Old
   addresses then answer 404; the staff view and a report put back use the
   new names, and the share images' ETag (and so their per-process cache
   key) contains the cover's name, so no copy drawn before is reused. A
   report being checked keeps its names. A crash between the copy and the
   save leaves an unused copy in storage; between the save and the delete,
   the old file at its old address. A file that cannot be copied or
   deleted is logged with the report's id. Seen with files on disk only,
   never on S3.
5. **Owner and conversation tokens are stored hashed** (SHA-256). Sending a
   new link rotates the token, so old links stop working.
6. **Messaging keeps addresses apart.** Conversation pages and emails get
   only frozen view objects (`messaging/views.py`) and short strings, never
   `Participant`, `Conversation` or `Report` instances, so a template cannot
   reach the other side's address, the poster's phone or the secret mark.
   The secret mark is shown only on the owner's conversation page and never
   in any email.
7. **One opt-in exception: the phone.** `PosterContact.phone_public` is off
   unless the poster ticks "Prikaži moj broj na oglasu i plakatu" on the
   posting form or the edit page (ticked without a number is an error).
   Phones are read with libphonenumber (`contacts/phones.py`, Croatia as the
   default region; a number of any country is accepted when written with
   "+" or "00" and its country code) and stored in E.164. Only mobile, landline, VoIP and
   toll-free numbers are accepted (`phones.CALLABLE_KINDS`, by
   libphonenumber's `number_type`): premium-rate (060, 064), shared-cost,
   universal-access (072) and personal numbers are refused, so a call
   button never earns its holder money; a number written with letters or
   an extension is refused too. The same rule applies when a stored number
   is read, so an older row of a refused kind is never shown.
   `contacts/disclosure.py` is the only
   way public code gets the number: an active report whose poster opted in
   and confirmed their email (`PosterContact.email_confirmed_at`, see
   "Confirming an address") gets a `PublicPhone` (display form and a `tel:` value built only from
   `+`, digits and `-`), everything else gets `None`. Only the report page
   and the poster view ask for it; cards, lists, the map data, the share
   image, link previews, sharing texts and emails are built without it.
   Until the email is confirmed, the page after posting and the manage page
   say that the number appears once the poster opens the link. The
   confirmation proves a working mailbox, not whose number it is: a
   throwaway address can still publish a stranger's number, and the number
   can be changed after confirming (`docs/NEEDS_OWNER.md`).
8. **A photo in a message is for two people.** It goes through the report
   photo pipeline (`reports/images.py`: same checks, re-encoded, no EXIF; its
   GPS is read by that pipeline and then dropped, not stored). The file is
   kept in the private storage (`STORAGES["private"]`, `adapters/storage.py`),
   never with the public photos: on the filesystem a folder outside
   `MEDIA_ROOT` (`PRIVATE_MEDIA_ROOT`; the settings refuse to start when it
   is `MEDIA_ROOT` or inside it, and with `DJANGO_DEBUG=0` when it is not
   set), on S3 a bucket of its own (`S3_PRIVATE_BUCKET`, required, objects
   sent with `Cache-Control: private, no-store` and no public domain).
   Nothing that serves `MEDIA_ROOT` or the public bucket can reach it,
   however the address is written; the media route's old guard against
   `private/` was beaten by `//`, encoded dots and, on Windows, a capital
   letter, and is gone. Its name is still a 256-bit random secret that no
   page, email or admin screen contains. The only address anyone gets is
   `/razgovor/<id>/slika/<message>/` (`messaging.views.message_photo`),
   which streams the bytes after the same rights check as the conversation
   page (`access.may_see_photos`: a participant's cookie, the poster's
   ownership cookie, or staff with the permission to view messages) and
   answers 404 to everybody else, with `Cache-Control: private, no-store`.
   Rejected: a presigned or unguessable public URL in the page (works only
   on S3, cannot be taken back when a conversation is closed or a browser
   loses its rights, and leaks through the Referer header and browser
   history). The cost: every view of a photo passes through the app.
   Photos are never attached to or linked from an email (the email says a
   photo is on the private page), and are deleted with their message
   (`messaging/signals.py`).
9. **The BDD privacy scenarios check it from outside.** `bdd/features/
   privacy.feature` posts a report with a distinctive email, phone,
   microchip number, secret mark, exact pin and a photo with GPS, then
   checks that none of them appears on any public page (as shown and in the
   raw HTML), in the map data, and that the public pin is within the grid
   but not the exact one and the served photo and thumbnail carry no EXIF.
   `contact.feature` checks the same for both sides of a conversation, on
   every page each person saw and in every email they got. The same
   private-details check runs on a reminder email and on both pages its
   links open. The share images (`reports/share_card.py`) are pictures, so
   these text checks cannot read them: they are checked for metadata only,
   and they stay private by being drawn from a `PublicReport` alone. The
   texts a share sheet is handed, the image pages and the page a short
   address opens go through the same text checks. The opted-in
   phone is checked both ways: absent everywhere by default and before the
   poster confirms their email; present on the
   report page and poster only, absent from every other public page, the map
   data, the link preview, the sharing texts and alerts; and gone again when
   the poster unticks it or the report is resolved, hidden or expired. A
   message photo posted with GPS is checked too: no metadata in the served
   file, 404 for a browser without cookies and for the browser that only
   started the conversation, no attachment or photo link in any email, and
   nothing of it in the source of the report's public pages. One step reads
   the names of the stored message photos from the suite's own folders (the
   only place a step looks at the app's files) and asks for each under the
   media address, plainly and with the tricks above: every answer is 404.
   After the retention clean-up the photo's address answers 404 too. What
   no scenario sees: that the stored file itself is gone.

## Where a report is

"Kvart ili ulica" is optional and most posters leave it empty, so the public
"where" is filled in from the place. `reports/districts.py` holds the
boundaries of Zagreb's 17 gradske četvrti (`reports/data/
zagreb_districts.geojson`, the City of Zagreb's own file under Otvorena
dozvola; how it was converted is in `reports/data/README.md`) and answers
"which district is this point in" in the process: no table, no migration,
no network. The file is read once, when the module is imported, into a
tuple nothing changes; a missing or broken file stops the app at startup.
A lookup tests the point against the polygons with GEOS and took about
80 microseconds on the development laptop. A point on a shared edge gets
the district that comes first in the file; a point outside Zagreb gets none.

`reports.public.to_public` is the only caller. It sets
`PublicReport.area_name` to `public_area(typed, district)`:

| Typed | District of the public point | Shown |
|---|---|---|
| nothing | Trnje | Trnje |
| Kod Cvjetnog placa | Donji grad | Kod Cvjetnog placa, Donji grad |
| Trešnjevka, kod tržnice | Trešnjevka - sjever | Trešnjevka, kod tržnice |
| Dubrava | Gornja Dubrava | Gornja Dubrava |
| Samobor | none (outside Zagreb) | Samobor |

The comparison ignores case, diacritics and punctuation, and a compass word
alone ("sjever") does not count as naming a district. Everything that shows
the area reads `PublicReport.area_name`, so cards, the report page, its
browser title and link preview, the map popup, the poster, the sharing texts,
the share image and alert emails all say the same thing. A report's own title
(`reports/wording.py`, `title()`) never carries it: the area with its
district wrapped a card's title to three lines, so the place has its own line
under the title. Nothing is stored:
`Report.area_name` stays what the poster typed (the edit form shows that),
so existing reports needed no backfill and moving the pin changes the
district on the next page view. The share image's ETag includes the area,
so a changed district redraws it.

**Privacy rule: the district comes from the snapped public point, never
from the exact pin.** If it came from the pin while the public circle sat
across a boundary, the mismatch would tell which side the pin is on.
`to_public` passes `report.public_location`, and the public queryset does
not load `location` at all. `privacy.feature` posts a pin in Donji grad
whose public point is in Trnje and checks that only Trnje is shown.

## Ownership without accounts

Two independent paths (`reports/ownership.py`, `reports/views_owner.py`):

- **Magic link** `/oglas/<id>/vlasnik/<token>/…` from the email sent by the
  `reports.send_owner_link` job.
- **Signed cookie** `owned_reports` (HttpOnly, SameSite=Lax, 1 year) listing
  public ids created or opened in this browser.

Either is enough for edit, resolve, extend and delete. Without either, the
answer is the 403 "no access" page (`reports/templates/reports/no_access.html`, which offers
the lost-link form) for every well-formed id, whether a report has it or
not, so an outsider cannot tell a hidden report from a deleted one. A lost link and lost
cookie are recovered at `/izgubljena-poveznica/`: enter the email and every
report posted with it gets a fresh link (same response whether or not the
address is known; rate limited per IP and per address). The form is called
"Pošalji mi moje poveznice": the same email also carries a fresh link to
every open conversation in which the address is a confirmed participant,
on either side (`messaging.services.confirmed_open_conversations`), at most
`LINKS_PER_EMAIL` (20) of each. The database's case-insensitive match is
only a first net: a row stays only when its stored address is the typed
one under `messaging.models.normalise_email`, and each stored address gets
its own email with only its own links (`contacts/recipients.py`; ASCII
addresses that differ only in case count as one). An ICU database takes a
dotless "ı" for an "i", so without this a look-alike address got another
person's links. Every link is a new token, so the links in
older emails stop working, and the email says so. The page a stale
conversation link opens offers this form. It is also the "delete my data"
path for posters; people who only wrote or flagged write to
`CONTACT_EMAIL` (the privacy page says so).

A third cookie, `posted_reports` (signed, salt `reports.posted.v1`,
HttpOnly, SameSite=Lax, 1 year), is set only by the posting form, never by
opening a link, and grants nothing but one thing: the emailed link opened
in that browser confirms the address ("Confirming an address").

## Confirming an address

`contacts/confirmation.py`; the owner's decision of 5 December 2026, why in
`docs/DECISIONS.md`. A confirmed address is what everything below depends
on: the opted-in public phone, reminders, emails about finds nearby, emails
about every new message. It takes no warning away (5 December 2026,
"Unconfirmed senders" below). They all read `PosterContact.email_confirmed_at` (poster) or
`Participant.email_verified_at` (sender), and only `confirm_poster` and
`confirm_participant` write them. Anything that must happen at the moment a
poster's address becomes confirmed belongs in `confirm_poster`, which every
path calls.

The rule, the same for every emailed link that can confirm (the email after
posting, the lost-link email, the one notice about a first message, both
sides' conversation links): the link alone never confirms, because mail
gateways open links by themselves and people click once to see what a
strange email is. An address is confirmed only when

- the link is opened in the browser that posted the report (the
  `posted_reports` cookie) or wrote the first message of the conversation
  (the `started_conversations` cookie, `messaging/starters.py`), or
- the person presses the button on the page the link opens: a POST with the
  CSRF token, to the address that still carries the link's token.

A button pressed on a page opened through a cookie alone confirms nothing:
that browser may be the one that typed somebody else's address. Any other
GET of the link opens the page as before (the link is the key) and confirms
nothing. While the address is unconfirmed, the page the link opens has one
lavender tile:

- the manage page and the poster's conversation page: "Je li ovo tvoj
  oglas?" with "Da, ovo je moj oglas" (`potvrdi/` under the owner link, or
  the `confirm_address` action of the conversation page) and, last and
  quiet, "Nije moj oglas": on the manage page a link to the usual delete
  page, on the conversation page a confirmation page
  (`messaging/templates/messaging/not_mine.html`) whose button deletes the report. Deleting it
  stops every email about it;
- the sender's conversation page: "Je li prva poruka u ovom razgovoru
  tvoja?" with "Da, poruka je moja". No "not mine" button: the person need
  not do anything, nothing is emailed to an unconfirmed sender.

The manage page opened through the cookie alone keeps the tile that asks
the poster to open the emailed link. Alert subscriptions follow the same
rule ("Radius alerts", "Double opt-in"): their link opens a page, the
button confirms.

## Contact through the site

`messaging/` lets someone write to the person who posted a report without
either side seeing the other's address. There is no inbound email: replies
are written on the site.

- **Contact consent**: "people may contact me through the site" is
  required when posting a LOST or FOUND report (the form explains that being
  contacted is the point of the post and that the address and phone are never
  shown) and optional for SPOTTED reports (`reports/forms.py`,
  `CONTACT_REQUIRED_TYPES`). On the manage page the owner of a spotted report
  can turn the contact form on and off; for lost and found reports it can
  only be turned on (for records posted before the rule), never off: an
  owner who wants no more messages marks the report resolved or deletes it,
  so an active lost or found report is always reachable.
- **Starting**: the form on an active report's page (shown only if the
  poster accepts messages, see above) takes a message, the sender's email,
  an optional first name, an optional photo and consent, with the posting
  honeypot. One conversation per report and
  normalised sender address. Writing again with the same address adds to it
  from two kinds of browser. One whose `conversations` cookie already holds
  that conversation (the sender opened their emailed link there) is taken to
  the conversation. The one that started the conversation
  (`started_conversations` cookie, see below) gets the "check your email"
  page again and no new email. Both messages are marked "sent from the
  contact form". From any other browser the message is not stored and the
  address is emailed a fresh link ("A new link to your conversation"), so
  knowing someone's address is not enough to write in their name, and a
  sender who lost both the first email and the cookie gets back in by
  filling in the form again. Every outcome but "taken to the conversation"
  shows the same "check your email" page, which says what happened in each
  case, so the form does not reveal whether an address
  has written about a report. Writing to your own report does nothing and
  looks like a success, so the form cannot reveal who posted a report. A
  message with a link or an IBAN is refused before anything else, on every
  path. The limits are the same for an address that posted the report, one
  that has written about it and a fresh one, sent again and again from one
  browser: the first send of a report and address from a browser spends
  the daily limits per connection (`CONTACT_START_IP_LIMIT`) and per
  address (`CONTACT_START_EMAIL_LIMIT`), as a first message does; every
  later send from that browser spends only the hourly per-conversation
  limit (`MESSAGE_RATE_LIMIT`), as a starter writing again does (for a
  decoy entry, a counter of its own). Over either, the same "too many"
  page (429). A fresh link is emailed to a finder only on the first such
  send from a browser, not on every try. What still differs, and is not
  visible to the person filling in the form: the emails the site sends (a
  real message reaches the poster, a fresh link reaches the finder), the
  work done for a stored message, and the per-address daily counter, which
  the address's own first messages about any report spend too.
- **Access** (`messaging/access.py`): a participant's emailed link
  `/razgovor/<id>/<token>/`; a signed `conversations` cookie set when such a
  link is opened (it keeps working after newer emails rotate the token); for
  the poster also the report's ownership cookie, so the manage page links to
  `/razgovor/<id>/`. A token or cookie entry belongs to one participant of one
  conversation.
- **The browser that started a conversation** (`messaging/starters.py`): the
  contact form sets a signed `started_conversations` cookie (HttpOnly,
  SameSite=Lax, its own salt) holding the sender participant's id. It was
  added on 4 December 2026 because a second message written before the
  emailed link was opened used to be dropped. The reasoning: that browser
  proved one thing, that it typed this address into this report's form
  first, and whoever did that could already put a message into the
  conversation under that address. So the cookie grants exactly that again
  (the contact form adds its later messages, within the same limits) and
  nothing an address has to earn. It does not open `/razgovor/<id>/`: the
  poster's replies may carry a phone number, a street or a photo meant for
  the owner of the address, and the address may be mistyped or somebody
  else's. It does not serve message photos and brings no notification
  emails. It confirms the address only together with the emailed link: the
  link opened in this browser ("Confirming an address"). It also does not show the starter
  their own earlier messages: the conversation page is the only place
  messages are shown, and they are in the first email. What it costs: an
  impostor who started a conversation in someone's name can add to it from
  that browser, as they could write the first message; the real owner of
  the address has the emailed link and can close or report it. Every answer
  of the form sets the cookie, with a decoy entry when no conversation was
  started or continued by this browser, so neither the cookie's presence
  nor its length tells "first message", "own report" and "fresh link"
  apart. The decoy is an HMAC of a random key of this browser (kept in the
  same cookie, value `<key>|<entry>,<entry>,...`), the report and the
  address, shaped like an id: two browsers never get the same decoy, so
  comparing them tells nothing either. A browser that holds the decoy for a
  report and address is treated like a starter writing again (limits
  above).
- **Verification rule**: "Confirming an address" above: an owner link or a
  conversation link opened in the browser that posted the report or wrote
  the first message, or the confirmation button on the page a link opens
  (`PosterContact.email_confirmed_at`, `Participant.email_verified_at`).
  Starting a conversation sends the sender exactly one email, with the link
  (`messaging.send_sender_link`); an unverified sender can otherwise get only
  a fresh copy of it. An unverified poster's messages are stored and listed
  on the manage page, which asks them to confirm their address, and they
  get one email about messages: when the first message about a report
  arrives, `messaging.send_first_message_notice` tells them that someone
  wrote, with the link to that conversation (whose page asks "Je li ovo
  tvoj oglas?") and nothing of the message or its sender, because the address
  may be mistyped. Once per report, ever: the `FirstMessageNotice` row is
  created in the transaction that sends the email, so a refused send is
  retried by the job and a second writer or a second message sends nothing.
  It is queued by `schedule_notification` like every other message email,
  behind the same contact-form limits. The owner's decision of 4 December
  2026; before it an unverified poster got nothing.
- **Notifications** (`messaging.notify`, `messaging.notify_poster`): only to
  verified addresses, with the new messages as plain text, the safety
  warning and a fresh link (each email rotates the token). At most one per
  recipient per `MESSAGE_NOTIFY_INTERVAL_SECONDS` (600): per conversation
  for the person who wrote, per report for its poster (`PosterDigest`), so
  any number of new conversations about one report reach its poster as one
  email per interval, each conversation with its own section and link
  (before 5 December 2026, 26 conversations sent 26 emails). A new message sets
  `notify_due_at` (now, or the end of the interval) unless one is pending,
  and queues a delayed job; a periodic sweep every minute picks up anything
  due. The job sends everything since `last_notified_message_id`, so
  duplicates are harmless; it holds no row lock while sending, and a
  message that arrived during the send is scheduled once the send is
  recorded (`jobs/grouped.py`, the scheme alerts use too). The new link
  token is stored only after the send, so a failed send leaves the
  previous email's link working. With
  `JOBS_RUN_INLINE=1` delays are ignored, so a coalesced email waits for the
  sweep: run the worker (or `run_worker --once` from cron).
- **Safeguards** (`messaging/safety.py`, `services.py`): a permanent banner
  on the form, the thread and every email, chosen by who reads it
  (`messaging/advice.py`): the owner of a lost animal, and whoever writes
  about a found or spotted report, reads "never pay", never pass on SMS
  codes, ask for a fresh photo; the poster of a found report reads "ask for
  older photos or the booklet and about something your photos do not show",
  do not take money, no SMS codes; a person who writes about a lost report,
  the poster of a sighting and alert subscribers read do not take money and
  no SMS codes; a page that names no report only the SMS line; on a
  report of an animal no longer alive, see "Animals no longer alive"; links and IBAN-like strings refused with a Croatian
  explanation (phone numbers and email addresses are allowed; fullwidth
  letters, digits and dots are read as the plain ones, invisible format
  characters are dropped, an IBAN may be grouped with spaces, line breaks,
  dots or dashes, and domain names may hold any letters; "ga.To je" is a
  sentence with the space left out, not a link: one word, an ending in
  `SENTENCE_WORD_TLDS` written with a capital, no path, or any ending after
  a Croatian or English abbreviation ("npr.to", "e.g.at"); what is still not
  covered is listed in `blocked_reasons`); risky wording
  (money, payment services, gift cards, codes; Croatian and English, the
  editable lists `RISK_RULES` and `REQUEST_RULES`) stored and shown to the
  recipient with an extra warning. English nouns with an everyday meaning
  warn only in context: "bank account", not "near the bank"; "wire me", not
  "a wire fence"; "bank transfer", not "the tram transfer stop"; "your
  PIN", not "the pin on the map"; "via Wise", "a Steam card"; "get paid",
  not "I paid the vet"; the owner of a LOST report with a secret mark sees a reminder to
  ask for it; daily limits on new conversations per IP and per sender address
  and an hourly limit per conversation (`core/ratelimit.py`); either side can
  close or report a conversation; blocked addresses (hash of the normalised
  address) get a neutral error. The poster can mark the report resolved from
  the thread, through the same choice of ending as the manage page
  ("Lifecycle").
- **Messages that lead off the site** (`messaging/risk.py`, pure checks
  with unit tests): a message from the person who wrote about a report
  that gives a phone number (`phonenumbers.PhoneNumberMatcher`, Croatia as
  the default region, any country with "+" or "00") or names WhatsApp,
  Viber, Telegram, Signal, Messenger, Instagram, Discord, Snapchat, WeChat,
  Threema, Skype, iMessage or FaceTime, or asks for a DM ("DM me", "in my
  DMs", "u DM", "piši mi u inbox"; not "kod dm-a", the drugstore) gets the
  "Oprezno" box, the card on the manage page the
  "Oprezno" badge and the notification email the same lines; a
  special-tariff number warns whoever writes it. Whether an address is
  confirmed plays no part (`docs/DECISIONS.md`, "Warnings depend on the
  message and its author"). Nothing is stored: the checks run when the
  page or email is built. The sender's first name is refused when it
  poses as an office (`AUTHORITY_STEMS`: veterinar, sklonište, azil,
  policija, udruga, moderator, administrator, the English shelter, clinic,
  rescue, official, support, staff, team and more (see "Names" below) and
  `SITE_NAME`; case and
  diacritics ignored). The risky-wording list (`RISK_RULES`) since
  5 December 2026 also catches the fake finder's fees
  ("pokrij trošak prijevoza", "treba mi za benzin", "šalješ mi pare") and an
  SMS code asked for without the word ("poslat ću ti kod na mobitel",
  "pročitaj mi te brojeve", "javi broj koji ti stigne u poruci"), and the
  same in English: fuel, petrol, courier, shipping, travel costs, expenses,
  money "in advance" or "up front", a sort code, routing or account
  number, "the 6 digits you get by text", "the number that arrives by
  SMS". Known
  misses: any fee in other words ("daj mi nešto za trud"), a code asked for
  in two messages, any language but Croatian and English. "Benzinska" (a
  petrol station), "petrol station" and "kod broja 12" (a house number) stay unmarked, and the
  unit tests hold a list of honest sentences that must pass. The owner of a
  LOST report with a secret mark sees a reminder to ask for it; daily limits
  on new conversations per IP, per sender address and per IP and report
  (`CONTACT_START_REPORT_LIMIT`, 3; an IPv6 connection counts by its /48
  here, by its /64 elsewhere) and an hourly limit per conversation
  (`core/ratelimit.py`), all answered with the same "too many" page; either
  side can close or report a conversation; blocked addresses (hash of the
  normalised address) get a neutral error. The poster can mark the report
  resolved from the thread.
- **Held after a report**: once one side reports a conversation, the other
  side's new messages are stored with `held` and are neither shown to nor
  emailed to the one who reported it; their author sees them as sent.
  The reporter's own messages go through. The first report (who, when,
  why) is never overwritten: a report from the other side is recorded
  beside it (`other_side_flagged_at`, `other_side_flag_reason`), and from
  then on both sides' messages are held, so reporting back cannot lift a
  hold (`Conversation.reporters`, `services.is_held`). The admin shows both
  reports. A moderator's "clear the report" action
  (`services.clear_reports`) clears both and passes the held messages on,
  in the order written, as if just written; blocking the sender or closing
  leaves them unseen. A moderator changes "reported" only through these
  actions, so nothing stays held without a report. Writing a message and
  clearing both lock the conversation row, so a message is never held
  after the clear that should have passed it on. The new-message emails
  take messages after the last one emailed (`last_notified_message_id`):
  correct because every held message to a person is newer than every
  message to them that went through since the report.
- **Warnings by what a message says** (`messaging/risk.py`,
  `warning_signs`, pure checks with unit tests): a message from the person
  who wrote to the poster that gives a phone number
  (`phonenumbers.PhoneNumberMatcher`, Croatia as the default region) or
  names a chat app or asks for a DM (the list above, Croatian and English)
  gets the "Oprezno" box, worded as advice ("most people who do this mean well"); the card on
  the manage page gets the "Oprezno" badge and the notification email the
  same lines. A number of a special tariff (premium rate such as 060 or 064,
  shared cost; anything `phonenumbers` does not call fixed line or mobile)
  warns whoever writes it, the poster too. The poster's own number in a
  reply earns nothing. Whether an address is confirmed plays no part any
  more (the owner's rule of 4 December 2026 changed on 5 December,
  `docs/DECISIONS.md`): a scammer confirmed with one click and lost his
  warnings. Nothing is stored: the checks run when the page or email is
  built.
- **Names** (`messaging/risk.py`, `poses_as_authority`, `mixes_alphabets`):
  the sender's first name is refused when a word in it starts with an
  office's stem (`AUTHORITY_STEMS`: veterin, and "vet", "dr" and "skl" as
  whole words with or without a dot, ambulant, sklonište, azil, polic before a police ending, mup, redar,
  udruga, admin, moder, podršk, služb, dumovec; in English shelter, clinic,
  hospital, rescue, animal control, offic(e, ial, er), support, customer,
  servic(e), council, municipal, city hall, foundation, sanctuar(y),
  humane, authorit(y), department, police, help desk, and as whole words
  staff, team, charity, warden, doctor, (A)SPCA, RSPCA; and the site's name in any
  grammatical case; case, diacritics and Cyrillic or Greek look-alike
  letters ignored), or when it mixes Latin letters with another alphabet
  ("Mаrko" with a Cyrillic "а"). Iveta, Svetlana, Veton, Drago, Dragica,
  Andrea, Admir, Polona, Polić, Modrić, Redžep, Repić, Teamo, Staffan,
  Charlotte and Doctorow pass (unit
  tests); "Vet" or "Dr" alone is refused, and so is a person called
  Charity or Warden. Known misses: an office
  in words the list lacks ("Ured za životinje", "Klinika"), a name in a
  language other than Croatian and English.
- **Photos**: one optional photo per message, on the contact form and in
  replies, both sides; see "Privacy boundary", point 8.
- **Moderation**: the admin lists conversations with filters (reported,
  open/closed, risky), search (including message text and sender address),
  read-only participants and messages, and actions to close, block the
  sender, and clear the report (which passes on held messages). Each
  message's "Upozorenja na stranici" is what the recipient's page warns
  of: the stored risk categories, and the signs the page checks when it is
  built, by the same `risk.warning_signs` call
  (`messaging.admin.page_warnings`). Moderators
  can read messages, held ones marked, and see their
  photos (through the same rights-checked view, never a storage address);
  the privacy page says so.
- **Deleted reports**: a `pre_delete` signal closes the report's
  conversations and records `report_gone_at`; the foreign key becomes NULL
  and the messages are kept for the retention period for abuse handling.
- **Hidden reports**: every path that hides a report (the admin's hide
  action on reports, the hide action in the list of flags, setting the
  status to hidden on the report's own admin page) closes its open
  conversations as closed by a moderator
  (`messaging.services.close_for_hidden_reports`), so neither side can
  write and both pages say "Moderator je zatvorio ovaj razgovor". Putting
  the report back does not reopen them. While a report is being checked
  (`review`, after visitors' flags or the site's own checks), its
  conversations stay open, but the conversation page of the person who
  wrote, and every new-message email to them, say that the report is being
  checked and repeat the money and code warning (since 5 December 2026
  without saying who raised it); when a moderator keeps the report, the
  notice goes. The
  poster's side shows nothing of it (their manage page already says so).

## Search plan and reminders

- **Plan** (`reports/search_plan.py`): plain data (steps grouped by day) for
  lost cats and a shorter one for lost dogs, general advice only (no phone
  numbers, addresses, hours or statistics). Shown by
  `reports/_search_plan.html` as the lavender "what to do next" tile: on the
  report page to the browser that owns an active lost report (it replaces
  the "this is your report" notice and keeps that link), and on the manage
  page.
- **Reminders** (`reports/nudges.py`, `reports.send_nudge` in
  `reports/tasks.py`): posting a lost report queues four delayed jobs at
  `NUDGE_DELAYS_SECONDS` (days 1, 3, 7, 30). When a job runs it locks the
  contact row and sends only if the report is still active (not resolved,
  expired, hidden, being checked after flags or deleted; a reminder that
  falls due while the report is being checked is skipped for good), the
  address is confirmed
  (`email_confirmed_at`) and this reminder was not sent before
  (`PosterContact.nudges_sent`). With `JOBS_RUN_INLINE=1` nothing is queued,
  since delays would be ignored.
- **Action links**: "still looking" (`/oglas/<id>/podsjetnik/produlji/<sig>/`)
  and "home" (`.../rijeseno/<sig>/`) are signed with `django.core.signing`
  (salt `reports.nudge-action.v1`, the public id, the action and the
  report's `reminder_links_run`, valid `NUDGE_LINK_MAX_AGE_DAYS`). The run
  moves on when the report is made active again (`Report.reactivate`) and
  when fresh links are sent for its address (`reports/tasks.py`), so an old
  "home" link cannot end the report again. A link we signed that is too old
  or from an earlier run opens "Ova poveznica više ne radi" (410) with a
  button to "Pošalji mi moje poveznice"; a forged one gets the 403 "no
  access" page (`nudges.check_action_token`). They do not use the owner token, because that
  is stored only as a hash and rotating it would break the link in the
  "report published" email. A GET shows a confirmation page with the report's
  name or animal only; the POST extends or resolves through the same
  `services.extend_report` / `resolve_report` as the manage page. The link
  gives no other access and sets no cookie. While the report is being
  checked after flags (`review`), "home" works and "still looking" answers
  "Ovaj oglas upravo provjeravamo, pa ništa nije promijenjeno."

## Radius alerts

`alerts/` emails people about new reports near a place they chose. Email
only; no web push yet.

- **Sign-up** (`/obavijesti/`): the posting form's map picker (with the
  chosen distance drawn as a circle), animals, distance, email, consent and
  the honeypot. Limited per IP (`ALERT_SIGNUP_IP_LIMIT`, over it a "too
  many" page) and per normalised address (`ALERT_SIGNUP_EMAIL_LIMIT`, over
  it nothing is sent but the page is the same) per day. The response never
  says whether an address is known. An address with an unconfirmed
  subscription gets nothing new; an address whose subscriptions are all
  confirmed can add another place, which needs its own confirmation.
- **Double opt-in**: `alerts.send_confirmation` sends the one email an
  unconfirmed subscription ever gets (token stored hashed). Its link opens
  a page; the button on it confirms (mail scanners open links). The same
  rule as "Confirming an address", without the first-browser shortcut: the
  sign-up form sets no cookie.
- **Matching**: `reports.services.create_report` queues
  `alerts.match_report` for every new report. It takes confirmed
  subscriptions whose circle contains the report's `public_location`
  (`ST_DWithin` on geography, never the exact pin) and whose animals match
  ("other animal" reports match nobody), one per address, leaving out the
  poster's own address (hash of the normalised address), and adds a
  `PendingAlert` row for each.
- **Grouping**: the same scheme as message notifications. A new pending
  report sets `notify_due_at` (now, or `ALERT_MIN_INTERVAL_SECONDS` after
  the last alert) unless one is pending, and queues a delayed
  `alerts.send_alert`; a periodic sweep every minute picks up anything due.
  The job claims the row, builds `PublicReport` objects for the pending
  reports that are still publicly visible and active, sends one email with
  their public facts and links, and deletes the pending rows. One
  implementation for messages, alerts and finds nearby, `jobs/grouped.py`:
  while an email is being sent its row's `notify_due_at` is moved 15
  minutes ahead (no row lock is held across the send), so neither another
  job nor the sweep sends it too; after the send it is cleared, and the job
  then schedules whatever arrived during the send, which found the row
  claimed. A failed send gives the due time back, so the job's retry sends
  it; a worker that dies mid-send leaves it to the sweep after 15 minutes.
- **Stopping**: every alert email has a stop link signed with
  `django.core.signing` (salt `alerts.unsubscribe.v1`, the subscription's
  public id; nothing stored, so older emails' links keep working). GET
  shows a confirmation page, POST deletes the subscription. The same link
  is sent as a `List-Unsubscribe` header (`send_templated(headers=...)`), so
  mail apps can offer it. There is no `List-Unsubscribe-Post` (RFC 8058
  one-click): the stop page's POST is a CSRF-protected form, which a mail
  provider's automatic POST could not send.
- **Privacy**: the subscriber's address and point are never shown on any
  page or in anyone else's email; the confirm and stop pages show only the
  animals and distance. `alerts.feature` checks that neither the poster's
  pages and emails nor public pages contain them, and that the public
  point, not the pin, decides matching.

### Finds near a lost report

`alerts/nearby.py`. The owner of a lost report can tick "Javi mi e-mailom
kad netko u blizini prijavi pronađenu ili viđenu životinju iste vrste" on
the lost form (contact section, optional, off by default) or on the edit
page.

- **Opt-in**: a `NearbyFindsSubscription` row per lost report; it exists
  while the owner wants the emails (`created_at` is when they agreed). It
  holds no address and no place: mail goes to the report's `PosterContact`,
  matching uses the report's `public_location`.
- **Matching**: the same `alerts.match_report` job, after the radius
  alerts. For a new found or spotted report, the database keeps active
  lost reports of the same species with the opt-in whose public point is
  within `NEARBY_FINDS_RADIUS_M` of the new report's public point
  (`ReportQuerySet.near`). `should_hear` (pure, unit-tested) then requires
  both reports active, the owner's address confirmed (they opened a private
  link), the find dated no more than `MATCH_DAYS_BEFORE` days before the
  loss, and a poster address other than the owner's (normalised hash).
  "Other animal" hears about "other animal", as look-alike matching does.
  A report is matched once, when it is posted; ticking the box later does
  not bring up older finds.
- **Grouping and the cap**: like alerts (`jobs/grouped.py`,
  `ALERT_MIN_INTERVAL_SECONDS`), plus at most `NEARBY_FINDS_DAILY_LIMIT`
  emails per lost report in a 24-hour window that opens with its first
  email (`capped_due`); finds after that wait and go out together.
- **Sending**: `alerts.send_nearby_finds` sends nothing, and drops the
  pending finds, unless the lost report is active and the address
  confirmed at that moment; it lists only finds still public and active,
  built from `PublicReport`. The email says something was reported nearby,
  never that it is the owner's pet.
- **Stopping**: a signed stop link (salt `alerts.nearby-finds-stop.v1`,
  the subscription's public id, so an old link cannot stop a later opt-in)
  and the same `List-Unsubscribe` header as alerts. GET asks, POST deletes
  the row; the page names no report. Resolving, expiry, hiding or review
  stop the emails without it.
- **Privacy**: the finder's pages and emails are unchanged, so they learn
  nothing about the owner; `privacy.feature` checks that, and that the
  email carries nothing private of the finder.

## Places: vets and shelters

`places/`; why in `docs/DECISIONS.md`. Shown only while
`places.public.places_shown()` is true: `PLACES_VISIBLE` is on (off by
default) and at least one vet is published (`/hitno/` lists vets only, so
a published shelter alone would leave it empty). Otherwise `/hitno/`,
`/veterinari/` and `/veterinari/karta.geojson` answer 404, the sitemap
leaves them out and no template links to them (the `PLACES_VISIBLE`
context variable, which is that function's answer, asked only by a page
that uses it). No page is an empty shell (`docs/DECISIONS.md`, "No empty
shell").

- **Data.** Staff keep each `CuratedPlace` in the admin: name, kind (vet or
  shelter), address, county (one of the 21 in `places/counties.py`), a point (typed as latitude and longitude, inside
  `PLACES_AREA_BBOX`, Croatia by default; report pins use
  `SERVICE_AREA_BBOX`), phone (normalised by `contacts/phones.py`), optional
  website, `is_round_the_clock`, `holiday_rule`, two public notes,
  `last_checked` (the day of the last phone call, never in the future),
  `checked_by` (internal) and `is_published`. `CuratedHours` rows are
  weekday, opens, closes; a closing time before the opening time runs past
  midnight, equal times are refused. Nothing is fetched from OpenStreetMap
  or anywhere else.
- **Drafts and their sources.** A place may be an unpublished draft
  without its point or a phone check. Five internal fields say where a
  draft came from: `sources` (addresses, one per line), `source_read_on`,
  `known_from` ("website" or "register"), `source_note` (what the sources
  say, quoted, and what they do not) and a unique `import_key`. `manage.py
  load_places [--file PATH]` (default places/data/drafts.json, the 21
  Zagreb drafts read on their websites; places/data/register-drafts.json
  for the register) adds the records whose `key` is not in the database
  yet, unpublished; it never overwrites or deletes, validates each record
  and its hours with `full_clean`, requires `county` and `known_from`,
  refuses a point outside `PLACES_AREA_BBOX`, a field the file does not
  have, `"published": true`, `last_checked` and `checked_by`, and one bad
  record adds nothing. `place_from` (pure) turns a record into an unsaved
  place and hours rows.
- **The Ministry's registers.** `manage.py convert_vet_registers <folder>
  [--out PATH] [--drafts PATH]` reads the six XLSX files of the data.gov.hr
  dataset "Veterinarstvo" with the standard library (`zipfile`,
  `xml.etree`; `places/registers.py`, pure apart from the command) and
  writes `places/data/register-drafts.json`. It refuses a file whose size
  or SHA-256 is not the listed download, leaves out "službe", never reads
  the e-mail column, reads the OIB only to match rows and stores it nowhere
  (a rerun replaces each row's line in a draft's note), merges rows that
  are one place (same address with the same OIB or a phone number in
  common) into one record that lists every row, and adds rows that are one
  of the Zagreb drafts to that draft as a source instead of a new place,
  filling its null point. Every change to the data is in
  `places/data/REGISTER.md`. Its records have no hours and are never round
  the clock.
- **Two ways to be public.** A phone check is whole or absent: the day of
  the call and who made it together (`clean()` and the check constraint
  `places_phone_check_whole`). Publishing needs the point and either a
  phone check or sources that were read (`sources` and `source_read_on`):
  `clean()` with the error at the field, and the check constraint
  `places_published_needs_point_and_check`. The admin shows a draft's
  sources as links (new tab, `rel="noopener noreferrer"`), the day they
  were read, the note, and a plain link to the saved point on
  openstreetmap.org; its list shows the phone check's day and the day the
  sources were read.
- **Open now.** `places/opening.py` `open_state(place, now)` is pure and
  returns OPEN (with the closing time), CLOSED or UNKNOWN. It works in
  Europe/Zagreb, refuses a naive `now`, counts the opening minute as open
  and the closing minute as closed, includes the previous day's rows that
  run past midnight, and on Croatian public holidays (the `holidays`
  library) applies the place's rule: Sunday's rows, closed, or open all
  day. It answers UNKNOWN when there are no rows, and whenever the day the
  hours were confirmed (`PlaceHours.confirmed_on`: the phone check, or
  `source_read_on` for a place nobody phoned) is older than
  `PLACES_CHECK_VALID_DAYS` (60), also for a round-the-clock place: old
  data never says "open".
- **Public boundary.** Templates and the GeoJSON get only
  `places.public.PublicPlace` objects, built field by field from published
  places. `checked_by`, `sources`, `source_note` and `import_key` are not
  among the fields; `PublicPlace.is_phone_checked`, `is_from_register` and
  `checked_on` say how the data is known, and `known_line`
  (`places.public.known_line`) says it in the page's language. The pages
  show the time of the
  snapshot, for each place "Provjereno telefonom: <date>" (phoned),
  "Prema Upisniku Ministarstva poljoprivrede, preuzeto <date> Nazovi prije
  dolaska." (nobody phoned, `known_from` "register") or "Prema njihovoj
  stranici, pročitano <date> Nazovi prije dolaska." (nobody phoned, read on
  its website, also when the register is a further source), never a
  stronger claim, and "always call before you go"; a place with no hours
  says "Radno vrijeme nije potvrđeno, nazovi prvo", never closed; there is
  no medical advice. The GeoJSON (`Cache-Control: max-age=60`) gives each
  place the lines as the page writes them in the address's language
  (`stateLine`, `knownLine`), the public notes, the website,
  `usesRegister`, the phone and the directions link. At the top it gives
  `generatedAt` and `snapshotLine`, the time "open" and "closed" were
  worked out. `privacy.feature` pins the list of keys.
  `public_places` asks the database whether the register is among a
  place's sources (`PublicPlace.uses_register`) without loading them; a
  page that shows such a place ends its list with the licence's credit
  (`_register_credit.html`: the source, a link to the dataset, names and
  addresses as the register wrote them, our changes).
- **Pages.** `/hitno/` (why in `docs/DECISIONS.md`, "Hitno") lists vets
  only. Without a county it offers the counties with a published vet
  (`county_choices`: Grad Zagreb first, then by name, with counts) and,
  with JavaScript, "Pronađi najbliže veterinare"
  (`places/templates/places/_nearest.html`, `static/js/nearest-vets.js`).
  The script fetches the vets' map data and sorts it by straight-line
  distance in the browser. Open places at most 30 km away come first (at
  most three), closed ones last in each group shown; five show at first,
  ten more per "Prikaži još". With no open place that near the order is
  plain distance, and the nearest open place anywhere is shown once after
  the first five. The block stands right under the h1 with the "as of"
  line after it; the script moves the call-first tile from after the
  counties to before them, so without it the counties come first. The
  register's credit (`.nearest-credit`) ends the page, after the map link,
  as on a county's list. The position lives in one variable of the script
  and is never sent or stored. It asks only after the press, or at once
  when the permission was granted before. With `?zupanija=` the page lists
  that county's vets on the server, round-the-clock first, then open now,
  then the rest, five at a time (`?broj=`; a list one longer is shown
  whole), which works without JavaScript.
  The first-aid tile includes the same block with three places, compact:
  each a name, the distance and one "Nazovi <number>" (the first filled),
  then how they are known once when it is the same for all three, and
  "Više veterinara" to `/hitno/`. The register's credit ends the entry's
  page, after its content, when a register place is shown.
  `/veterinari/` adds GET filters
  (`?otvoreno=1`, `?0-24=1`, `?vrsta=veterinar|skloniste`, `?zupanija=`,
  read by `places/filters.py`) and a Leaflet map (`static/js/places-map.js`)
  fed by the GeoJSON with the same filters. It lists places only for a
  chosen county, five at a time with "Prikaži još" adding ten (`?broj=`,
  the same `_paged` as `/hitno/`, keeping the other filters); without one
  it offers the counties that have a place the
  other filters keep, each with its count, and the map still shows every
  place they keep. On `/hitno/` the cards leave out the kind chip (it lists
  only vets), and "Nazovi" and "Upute" share one row in fixed tracks from
  23rem ("Upute" 7rem), one under the other below it. The line "Otvoreno i
  zatvoreno računamo za HH:MM" shows only when a place shown has a known
  open or closed state (`places.public.shows_open_state`, the script the
  same). Both work without JavaScript; only the
  map needs it. Places are squares (filled when open now, outlined
  otherwise), reports are circles. The call button is a `tel:` link and
  "Upute" is a plain link to Google Maps directions: nothing loads from
  Google until it is followed.
- **Links to `/hitno/`.** The header's last item "Hitno" ("Urgent"), on
  every page while `places_shown()`, the current section on `/hitno/`,
  `/veterinari/` and the first-aid pages; the first-aid tile's button and "Više veterinara"; the
  finder's "Što sada?" box and the vet and shelter steps of the search
  plan (`Step.link == "places"`); on the home page also "Najbliži
  veterinari" in the line under its buttons. Not the footer, and no longer
  the home page's quiet link: the header is on every page.
- **Admin.** The list is ordered by `last_checked`, oldest first (places
  nobody phoned last), and its "Provjera" column says "Istekla: nazovi
  ponovno", the day the check stops counting, or "Nije provjereno
  telefonom". It filters by published, county, how a place is known
  (phoned, its own website, the register only) and kind. "Objavi odabrana
  mjesta" publishes each selected place that passes the checks of a save
  by hand (`full_clean`) and says how many it published, how many were
  already published and how many it skipped, with each reason and its
  count. Nothing else publishes a place.

## First aid and poisons, and the food guide

`firstaid/`; why in `docs/DECISIONS.md`, "First aid". Two parts in one app
that share everything but their texts: first aid (`FirstAidEntry`,
`/prva-pomoc/`) and the food guide, what cats and dogs may and may not be
given (`GuideEntry`, `/sto-smije/`, "Što smije, a što ne"). First aid is
shown in a language only while `firstaid.public.section_shown(language)` is
true:
`FIRST_AID_VISIBLE` is on (off by default) and at least one published entry
exists in that language. Otherwise `/prva-pomoc/` and `/prva-pomoc/<slug>/`
answer 404 in that language, the sitemap lists neither and no template
links to them (the `FIRST_AID_VISIBLE` context variable, which is that
function's answer for the page's language: the footer, the home page's
injured-animal line, the vets pages' "call first" tile and the privacy
page's first-aid section). No page is an empty shell (`docs/DECISIONS.md`,
"No empty shell"). English is the same under `/en/`; the path words stay
Croatian. A Croatian list whose English twin does not exist calls
`leave_out_twin`. The guide follows the same rule through
`guide_shown(language)` and the `GUIDE_VISIBLE` context variable (the
footer and the privacy page); `FIRST_AID_VISIBLE` switches both parts.

- **Data.** `FirstAidEntry`, kept in the admin: `slug` (the address), kind
  (poison, injury or illness, a found injured animal, prevention), animal
  (cat, dog, both), urgency (vet now, call a vet today, watch; never shown
  on a prevention entry, which says what to do before anything has
  happened, so no urgency is true of it), and per
  language (`_hr`, `_en`) the name, one summary line, "do", "do not", "how
  fast", "bring or tell the vet" (plain text, one item per line, escaped
  like any template text) and "words people type" (searched, never shown).
  `GuideEntry`: `slug`, animal, verdict (`never`, `careful`, `fine`),
  `see_also` (first-aid slugs, one per line) and per language the name,
  one summary line, "why", "what to give instead", "what to watch for"
  and the words people type. Both share the abstract `CuratedText`:
  `sources` (one address per line, validated), `claims` (internal: for
  each shown line its field, its number and the page it rests on, shown
  only in the admin; no words copied from a source page are kept in the
  repository or the database, because they are other people's text), `editor_note` (internal), `vet_read_on` and
  `sources_checked_on` (never in the future), `is_published` and
  `loaded_from_file` (set by the loader, cleared by any admin save).
- **Checked first, and said how.** `clean()` refuses `is_published`
  without its sources, without either date (a vet's reading or the day
  someone compared every shown line with its sources) or without the
  Croatian required texts (first aid: name, line and "do"; guide: name
  and line); a check constraint per model
  (`firstaid_firstaidentry_published_needs_reading`,
  `firstaid_guideentry_published_needs_reading`) refuses the first two
  even past the admin. An entry exists in a language only when that
  language's required texts are filled (`has_language`).
- **Public boundary.** Templates get only `firstaid.public.PublicEntry`
  and `PublicGuideEntry` objects, built field by field
  (`first_aid_section`, `guide_section`, `first_aid_entry`,
  `guide_entry`); `editor_note` and `claims` are never loaded, and the
  words people type go only to the search's `Document`. How an entry is
  known is a `Reading`: a published entry with a vet's date has
  `vet_read_on`, one published from its sources alone `is_from_sources`,
  and a draft neither, even when a date was typed in. Under "Izvori"
  (`_sources.html`) the page says "Veterinar je ovo pročitao <date>."
  only with a vet's date, otherwise "Sastavljeno iz navedenih izvora.
  Veterinar ovo nije pročitao.", then each source on its own line, in a
  new tab with `rel="noopener noreferrer nofollow"`. The link text is
  the host and the address's last path part
  (`pdsa.org.uk/…/first-aid-for-burns`, `cats.org.uk/poisoning`;
  `firstaid.public.source`), so two pages of one site differ;
  `test_drafts.py` checks that no draft lists two that read the same.
  No source records its language, so a link to a host under `.hr` is
  marked `lang="hr"` (its words are Croatian on an English page too).
- **The staff's view of drafts.** A browser signed in to the admin with
  the view permission on entries (`firstaid.view_firstaidentry` or `firstaid.view_guideentry`; asked only
  when the request carries a session cookie, so a visitor's page never
  loads a session) opens the list and every entry whatever
  `FIRST_AID_VISIBLE` says, drafts included (`staff_section`,
  `staff_entry`), and the search covers the drafts. The house's red staff
  band stands first: "Samo za osoblje: nacrt..." on a draft, "...popis
  pokazuje i nacrte..." on a list with drafts, and "Prva pomoć je za
  posjetitelje isključena." while the section is a 404 for visitors. Its
  first sentence is 16/24 bold here (`.aid-staff-band`), not the band's
  20/28, so on a 375x800 phone staff see the search begin on the first
  screen, as visitors do. A
  draft's row carries the chip "Nacrt". A published entry the visitors can
  open is the visitors' page, without a band. Every staff page is sent
  with Django's never-cache headers (`no-store`), keeps `X-Robots-Tag:
  noindex` and is never in the sitemap.
- **The drafts.** `firstaid/data/drafts.json` holds the first-aid drafts,
  both languages, with sources, `claims` (the field, the line and the page
  each shown line rests on, never the page's words) and an `editor_note`.
  The guide's file,
  firstaid/data/guide-drafts.json (the same shape, with `claims`), is not
  in the repository yet: `load_guide` without `--file` stops with "Cannot
  read the data file". `manage.py load_first_aid` and
  `manage.py load_guide` (`[--file PATH] [--replace-drafts]`,
  `firstaid/loading.py`) add the entries whose slug the database does not
  have; each is validated like the admin does, and one invalid record
  adds nothing. A record with `sources_checked_on` is added published
  that way; `vet_read_on`, `published` and unknown keys are refused, so a
  file can never say a vet read an entry. Every existing entry is left as
  it is, except with `--replace-drafts` one that is unpublished and still
  `loaded_from_file`: it is replaced by the file's record. Published
  entries, entries added or saved in the admin and entries the file does
  not name are never touched, and nothing is deleted. A command, not a
  data migration: the drafts are content the editor may delete, and a
  migration would bring them back into every new database.
- **The search** (`firstaid/search.py`, pure, unit-tested with a table of
  phrases over the first-aid drafts, a table over the guide's test entries
  and both together, and phrases that must find nothing, in
  `firstaid/tests/test_search.py`). One search answers on both lists from
  both parts: it reads the page language's name, words people type and
  summary of every published entry of each (the lists load them all
  anyway). Each `Document` knows its part: a phrase that says the pet
  already ate it ("pojeo", "ate", "swallowed") multiplies first aid's
  scores by 1.5, one that asks whether it may ("smije", "give", or "can"
  with "eat" and no "not": "može li pas jesti") the guide's, and on an
  equal score first aid comes first. The words that only say this are not
  searched themselves. A food the guide allows (verdict "fine" or
  "careful") never stands above a first-aid entry of the kind "emergency"
  found by the same phrase: it ranks as if it scored no more than the
  lowest of them, and after it ("my dog is vomiting grass" leads with the
  bloat entry). On the guide list the
  chosen animal also filters what was found (entries for both animals
  stay). Words are
  folded (case, Croatian letters, "đ" and "dj"); filler words and the
  verbs people put round the thing are dropped; a named animal is kept
  aside and halves the score of an entry about only the other animal.
  A typed word matches a word of the entry exactly (1), with a shared
  start of all but its last two letters, if they are under a third of the
  shorter word (0.9, endings and plurals; "povrće" is not "povraća"), or,
  from five letters, with the same first letter at `difflib` ratio 0.8 or
  more (0.75, a typo; "smije" is not "zmije"). A
  word's best match counts three times in the name, two and a half times
  in the words people type and once in the summary; an entry needs 1 in
  all, and at least 0.3 of the best entry's score, to be found. Standard
  library only.
- **Pages.** `/prva-pomoc/` (`firstaid:list`): the lavender "Prvo nazovi
  veterinara" tile with "Pronađi najbliže veterinare" as the one filled
  button when the vets pages are shown (`places_shown()`; otherwise
  "Nazovi svog veterinara."). The button links to `/hitno/`; with
  JavaScript it shows the three nearest vets in the tile
  (`places/templates/places/_nearest.html`). Then the three rules, then the search form (GET, `?q=`), the kinds as plain jump
  links in one wrapping line, and the entries as rows of one shape (the
  name; the animal and the urgency chip in fixed columns, under the name on
  a phone, at the right from 48rem; a prevention entry has no chip). Names
  sort by `firstaid.public.name_order` within a kind, and so in every list
  of names in both parts (the guide's verdicts, the guide entries a
  first-aid entry names, a tie among search results). In Croatian that is
  the Croatian alphabet (č and ć after c, dž and đ after d, lj after l, nj
  after n, š after s, ž after z); in English it is plain, with a leading
  "A", "An" or "The" left out. The chip is one of three short labels
  of one width in both languages, the longest label's, so the animal and
  chip columns stay put when the language changes (`--aid-chip`,
  `firstaid.public.URGENCY_CHIP`: "Odmah
  veterinaru", "Veterinaru danas", "Prati stanje"; "Vet now", "Vet today",
  "Watch closely"); the admin keeps the model's longer labels. Everything
  on the page shares one column's edges. With `?q=` the page
  shows what was found ("1 rezultat za ...") and under it "Natrag na
  cijeli popis", the list without the search (on the guide, with the
  chosen animal); when nothing is found it says so and shows the
  whole list under it. `static/js/first-aid-search.js` fetches the same
  address while you type, swaps `#aid-results`, replaces the address and
  puts the count in the polite `#aid-status`; without it the button opens
  the page. `/prva-pomoc/<slug>/` (`firstaid:detail`): urgency and animal,
  the urgency as a sentence (`URGENCY_ADVICE`; a prevention entry has
  neither), the summary, the same tile without the rules, "Učini", "Nemoj", "Koliko
  brzo", "Ponesi ili reci veterinaru", "Izvori" (each address as its host and last path part,
  `rel="noopener noreferrer nofollow"`), "read by a vet on" through
  `core/dates.py`, and the line that this is first aid, not treatment.
- **The guide's pages.** `/sto-smije/` (`firstaid:guide_list`): the h1,
  the line "Je li već pojeo nešto opasno?" with the link to first aid
  (while it is shown), the search form with the animal (`?zivotinja=macka`
  or `pas`, the site's chip system; a tap shows the result through
  `js/filter-chips.js`, which reads the field's name from
  `data-submit-on-type`), and the entries grouped by verdict, never first,
  as rows of first aid's shape with a verdict chip of the urgency chip's
  width (`VERDICT_CHIP`: "Ne smije", "Oprezno", "Smije"; "Not
  safe", "Careful", "Safe"; red only for "never", nothing green).
  `js/first-aid-search.js` sends every field of the form, so the animal
  holds as you type. `/sto-smije/<slug>/` (`firstaid:guide_detail`): the
  verdict and the animal first, the summary, "Zašto", "Što umjesto
  toga", "Na što paziti", then "Ako je već pojeo" with each `see_also`
  first-aid entry published in the page's language, then the sources
  block. A first-aid entry lists the guide entries that name it, after
  "Ponesi ili reci veterinaru". The first-aid list links the guide once,
  at its foot.
- **Languages.** An entry without English answers 404 under `/en/`, and
  its Croatian page calls `leave_out_twin`, so it has no English alternate
  and the switch leads to the English home page. The sitemap lists each
  entry only in the languages it has (`FirstAidPages` and `GuidePages` in
  `firstaid/sitemaps.py`, `get_languages_for_item`).
- **Links.** The guide: the footer's "Pomoć" group, the first-aid list
  and first-aid entries, each only while the guide is shown in the page's
  language. First aid: the footer, the home page's line about an injured animal
  ("Prva pomoć"), the "Always call before you go" tile on `/hitno/` and
  `/veterinari/` and the privacy page's section about the search, each
  only while the section is shown in the page's language.
- **Nothing typed is stored.** The phrase lives only in the address; the
  app writes no access log (gunicorn runs without one) and Django logs
  only the path of a 404.

## About and support pages

Why in `docs/DECISIONS.md`. Two plain pages in `reports/views_public.py`,
linked from the footer, with no tables and no script of their own.

- **`/o-nama/`** (`reports:about`, always on): what the site is for, the
  promise in the page's one lavender tile, why the site exists and that it
  is not there to make money (in the owner's voice, first person), that a
  private person runs it, what it costs and `CONTACT_EMAIL`. It has no filled button.
- **`/podrzi/`** (`reports:support`): visible only when
  `SUPPORT_PAGE_VISIBLE`, which `core/settings.py` sets when `DONATION_URL`
  or the pair `DONATION_IBAN` and `DONATION_RECIPIENT` is set. The three are
  checked once at start-up by `core/site_donation.py`
  (`read_site_donation`, unit-tested): an https address with a host and no
  user name; any country's IBAN with valid mod-97 check digits, stored
  without spaces (the arithmetic and the clean-up of the name are
  `reports/donations.py`'s); IBAN and recipient together or neither. A bad
  value raises `ImproperlyConfigured` naming the variable. When the page is
  off it answers the ordinary 404 page and no template links to it (the
  `SUPPORT_PAGE_VISIBLE` context variable, in the footer and on the about
  page). When on, it shows the outlined "not a registered charity" notice,
  then "Doniraj" (the one filled button, `rel="noopener noreferrer"`, with
  the host it opens under it) and the IBAN in groups of four with a "Kopiraj
  IBAN" button from `static/js/copy-text.js`, unchanged.
- Not connected to `FUNDRAISING` (fundraisers on reports).
- `about.feature` uses the second BDD instance, where no `DONATION_*` is
  set, for the hidden case; `privacy.feature` checks both pages.
- The about page, and the home page under the latest reports, carry one
  sentence with the count of pets back home (`reports/templates/reports/_home_count.html`,
  `ngettext` through `blocktranslate count`), only from
  `HOME_COUNT_SHOWN_FROM`; see "Search engines and the count of pets home".

## Animals no longer alive

Why in `docs/DECISIONS.md`, "An animal found dead". Tested by
`bdd/features/found_dead.feature` and a scenario in `privacy.feature`.

- **Not a report type.** Found and spotted reports have one column,
  `Report.is_dead` (`reports/migrations/0012_report_is_dead.py`), ticked
  on the posting form and the edit page in plain sight
  (`reports/templates/reports/_dead_field.html`), off by default. It
  comes after the species and the colours, before the description and
  "Dodaj više detalja": most finders have a live animal in front of them.
  `Report.save` clears it on a lost report. `PublicReport.is_dead` copies it.
- **Words.** `wording.kind(report_type, is_dead)` gives `found_dead` or
  `spotted_dead`; `headline`, `chip`, `title` and `about` take the kind
  ("Pronađena uginula mačka", "Cat found dead", chip "Uginula"). The asks
  in share texts and on the share image stay those of the report type.
  Share texts and the image's type line say the headline without
  capitals; the chip is grey (`PublicReport.chip_colour`, `kind-dead`,
  `badge-dead`), never the found green. The map's dot keeps its type's
  colour and letter.
- **Photos.** `PublicReport.cover` is None for such a report, so cards,
  the map data (`thumb`), the share images, the link preview and the
  look-alike cards draw their no-photo forms. Only the report page shows
  `photos`, inside `<details id="photo-fold">` whose summary says "Prikaži"
  or, open, "Sakrij", under a line before it saying they may be upsetting
  (read before the press), every image `loading="lazy"`; the page is one reading
  column. Photos are optional (`models.photo_required`, read by
  `clean_photos` after the tick is cleaned), and the last one can be
  removed. The file input keeps `required` on a found form, but the form
  is `novalidate`, so the browser never stops the send, with JavaScript
  or without: the server alone decides. Once ticked, the photo heading
  swaps "Dodaj od 1 do 6 fotografija *" for "Dodaj do 6 fotografija (nije
  obavezno)" through `:has()` in `site.css`; the tick's help says the photo
  is not required only there (`DEAD_HELP_PHOTO_OPTIONAL`), never on a
  sighting or the edit page. Unticking on the edit page makes an ordinary report
  again, without asking for a photo.
- **No poster.** `poster_url(..., is_dead=True)` is "", and the poster's
  address answers 404, not a redirect.
- **The finder's "Što sada?"** (`_finder_steps.html`) shows three lines
  for such a report, found or spotted: what a collar or tag says, a vet or
  the shelter can read a chip, keep the report open.
- **Emails.** Alerts and finds nearby include them; the item's own line
  is the headline. In the finds-nearby email such an item opens with
  "Žao nam je što ti ovo moramo reći: životinja iz ovog oglasa više nije
  živa." Subjects are unchanged (no capitals, no exclamation).
- **The owner's ending.** `Outcome.DIED` ("died"): resolved, never home,
  so never counted (`home_count.counts_as_home` needs `home`). Its status
  label agrees with the animal (`wording.died_chip`, "Pronađena, nije
  živa"); the page's band is the plain grey one with `wording.died_title`
  ("Mrkva je pronađena, ali više nije živa."), the share images' band is
  grey in the same words, and the "tell them there too" text starts
  "Novost:" with no exclamation (`sharing.update_text`).
- **Safety advice.** `advice.safety_lines` takes the report's kind: whoever
  writes about such a report reads "never pay anyone for news of your
  pet" and the SMS line, its poster "do not take money for what you tell
  the owner" and the SMS line; nobody is told to ask for a fresh photo,
  to meet, or to check a claimant. A finds-nearby email with such an item
  carries the first pair. The report page's "Je li ovo tvoja životinja?"
  box compares the description; the safety advice stands once, at the
  contact form; a message's "Oprezno" box, on the page and in the email, leaves
  out "ask for a photo taken today".
- Unchanged: flags, screening, expiry, retention, the sitemap, matching and
  the list's filters.

## Search engines and the count of pets home

Why in `docs/DECISIONS.md`. Tested by `bdd/features/discovery.feature`;
`privacy.feature` checks the sitemap and the robots file for private details.

- **`core/search_engines.py`.** `NoIndexMiddleware` (second in
  `MIDDLEWARE`) adds `X-Robots-Tag: noindex` to every response that its
  view did not open. Views open themselves with `@open_to_search_engines`
  (a 200 at a plain GET address) or `mark_indexable(request, response)`:
  the home page, the list, the map, the three posting forms, the alerts
  form, about, privacy, support, `/hitno/` and `/veterinari/` (both
  404 unless `places_shown()`), and `/prva-pomoc/` and each published
  entry (404 unless `firstaid.public.section_shown()`; a search, `?q=`, is not a plain
  address and says noindex). The report page opens itself only while
  the report is active and never for a staff preview. No template carries
  a robots meta tag. A new view is noindex until it opts in.
- **`/robots.txt`** (`robots_txt`): `Disallow: /admin/` and the sitemap's
  address from `SITE_URL`.
- **`/sitemap.xml`** (`reports/sitemaps.py`, `django.contrib.sitemaps`):
  `StaticPages` (the pages above, support and the vets pages only when on),
  `FirstAidPages` (`firstaid/sitemaps.py`, added in `core/urls.py`; see
  "First aid and poisons") and `ActiveReports` (`public_queryset().currently_active()`, read as
  `(public_id, updated_at)` pairs, `lastmod` from `updated_at`). Both take
  scheme and host from `SITE_URL`, never from the request's Host header.
  One page holds 50,000 addresses (Django's limit); past that
  `?p=2` and so on.
- **The count** (`reports/home_count.py`). `counts_as_home` is the pure
  rule (unit-tested): lost or found, resolved, outcome home, `hidden_at`
  empty, address confirmed. `settle(report_ids)` locks the rows and adds a
  report to this month's `HomeTally` row (setting
  `Report.home_counted_in`) or takes it out of the month it names. A
  report whose contact record retention already deleted stays counted.
  The tally rows hold only a month and a number and are never deleted by
  retention; `reset_data` empties them for the BDD suite. `shown_total()`
  sums them and returns None under `HOME_COUNT_SHOWN_FROM`.

## Languages

Croatian and English (`docs/DECISIONS.md`, "Croatian and English"). The
address is the language: Croatian pages keep their plain addresses and each
has an English twin under `/en/` (`i18n_patterns(...,
prefix_default_language=False)` in `core/urls.py`; path words are not
translated, `/en/oglas/<id>/`). `LocaleMiddleware` forces Croatian on every
unprefixed address whatever the browser asks for, so the admin, the media
route, `/stanje-sustava/`, `/sitemap.xml` and `/robots.txt`, all outside the
prefix, stay Croatian. The short-code route is the last pattern inside the
prefix: `/QD7JM8` opens the Croatian report and `/en/QD7JM8` the English
one. Printed short addresses and QR codes (`reports/codes.py`) carry no
prefix.

Nothing remembers a choice: no cookie, no redirect, no `set_language` view.
`core/languages.py` gives every page rendered with its request
(`core.context_processors.languages`, `LANGUAGE_LINKS`):

- **The switch**, the site's only link to the other language: the same
  page in that language (`translate_url` on the full path, so a signed
  link's token in the path and the query stay), at the far right of the
  header on every screen, shown as the language's code ("EN", "HR") and
  named by it for a screen reader ("English", "Hrvatski", `aria-label`,
  with `lang` and `hreflang`). An address that did not resolve links to
  the same address in the other language, which is that language's
  not-found page (`core.languages.unresolved_twin`, without the query). A
  page with no twin (the admin, a page that called `leave_out_twin`) links
  to the other language's home page. The not-found page says which letters
  codes leave out only when the address looks like a mistyped short code
  (`reports.codes.looks_like_code`).
- **Alternates and canonical**: `hreflang` links to both addresses, the
  Croatian one also as `x-default`, and a canonical link to the page's own
  address without its query. The report page leaves them out for a staff
  preview. `og:locale` follows the page's language (`hr_HR`, `en_GB`).

Accept-Language changes nothing on a page. Django's `LocaleMiddleware`
still sends `Vary: Accept-Language` on unprefixed (Croatian) addresses;
nothing of ours adds it.

Indexing needs nothing per language: a view that opens its page to search
engines opens both twins, and private pages say noindex under `/en/` too
(`core/search_engines.py`). The sitemap lists every page in both languages
with `xhtml:link` alternates and `x-default` (`reports/sitemaps.py`,
Django's `i18n`, `alternates` and `x_default`).

**Dates** come from `core/dates.py` (filters in `core/templatetags/dates.py`:
`day`, `full_date`, `full_date_before_stop`, `date_and_time`,
`day_at_time`). Each format is a msgid with a context, written as the
English format ("j M Y", "4 Dec 2026"); the Croatian catalogue gives today's
Croatian one ("j. n. Y.", "4. 12. 2026."). The admin's own dates stay
Croatian formats.

**Catalogues**: `locale/hr` is made by `make messages`; `locale/en` is kept
by hand and holds only English that differs from its msgid (and the date
formats). `core/tests/test_catalogues.py` checks every English entry names
a Croatian msgid with the same placeholders, and that both catalogues have
every date format. Not translated: what people write, district and place
names, the places' staff notes.

**Sharing** (`docs/DECISIONS.md`, D4 and D6). The share texts, the poster,
the three images and the link preview are built under the active
language, so `/en/oglas/<id>/plakat/`, `slika/`, `slika.jpg`, `prica.jpg`
and `pregled.jpg` are English twins. The images' ETag, and so their cache
key and the preview's `?v=`, holds the language (`share_card.etag`). A
text's clickable link follows the language (`codes.short_url`:
`host/en/QD7JM8`); the address to type and the QR code never carry a
prefix (`codes.typed_address`, `codes.qr_address`). On an English page
`reports.sharing.offered` gives the share block two sets: the Croatian
one first, built under `translation.override("hr")` from a fresh
`to_public`, under "In Croatian" with its labels marked "(in Croatian)"
(`in_croatian` in `report_tags`), then the page's own English set folded
in `<details class="spread-english">` "In English" without the QR code
(`_share_set.html`, `_share_update_set.html`). Each set is its own
`[data-share]` element, so `js/share.js` gives each its share sheet and
copy buttons; the English set's ids start `share-en-` and `update-en-`.
English that the msgids gendered after the Croatian noun is neutral in
`locale/en` ("this pet", "it").

**Emails** go in the recipient's stored language: the owner's
`Report.language` (the page where they posted, then the page where they
last saved the edit page), `AlertSubscription.language` (the sign-up
page), `Participant.language` for the person who wrote (the contact form's
page; the poster's side of a conversation reads `Report.language`), and
for "send me my links" the language of the page the form was sent from,
passed into the task. Every email to a visitor goes through
`adapters.email.send_in_language(language, compose)`: `compose` builds the
whole `Email` (addresses from `reverse`, `to_public` objects, labels, the
`List-Unsubscribe` header) inside one `translation.override`, so nothing
is built in the worker's default language first. An English email's links
are `/en/` addresses. The emails to the person who runs the site
(`operations/`) call `send_templated` in Croatian. English email wording
lives in `locale/en` under "Slice B: emails".

**The pages' English** is in `locale/en` under "Slice E: pages"
(`docs/DECISIONS.md`, D8). Text that is Croatian on purpose on an English
page carries `lang="hr"` (D16): the Croatian share set's texts and the
switch. The English privacy page adds, in
English only, that the Croatian text applies where the two differ (D17).
`templates/500.html` takes the active language without the database, a
session or a context processor (D18).

**Tests.** `bdd/features/english.feature` follows an English owner from
posting to "back home" with an English finder, and a Croatian finder
writing to an English owner, and checks every `/en/` page anyone saw and
every email the English readers got. Its crawl
(`bdd/support/english.py`, `crawl`) follows every `/en/` link from the
English home page as an anonymous browser that prefers English, then
reads the 404, "no access", expired-form and "being checked" pages.
`croatian_on_page` fails a page whose `<html lang>` is not `en`, or that
shows a Croatian letter in its text, its `title`, `alt`, `aria-label` or
`placeholder`, its data attributes (all but the share sheet's payload,
`data-title` and `data-text-without-link`) or its preview tags, outside
elements marked `lang="hr"` and the names from the settings (the site's
name, the support page's recipient). The test reports are posted in
Maksimir with English text, so what people wrote never trips it.

## Video and fundraiser links

`reports/links.py`; why in `docs/DECISIONS.md`.

- **Checking**: one video link and one fundraiser link per report, both
  optional. The address is parsed with `urllib.parse.urlsplit` and checked
  by fixed rules: https only, no user name or odd port, the host on a fixed
  list, the path in a known shape. Videos: Instagram (`/reel/`, `/reels/`,
  `/p/`, `/tv/`, also behind an account name), TikTok (full
  `/@user/video/<digits>` links only; `vm.tiktok.com` short links are
  refused), YouTube (`watch?v=`, `/shorts/`, `youtu.be`), Facebook
  (`/watch/?v=`, `/<page>/videos/<id>/`, `/reel/<id>/`, `/share/v|r/`,
  `fb.watch`). Fundraisers: hosts from `FUNDRAISER_HOSTS` (default
  `4fund.com, gofundme.com`, `www.` allowed), with known path shapes for
  those two and a generic one for others. The stored address is rebuilt
  from the identifying parts only, so tracking query strings are dropped.
  The model fields carry the same checks as validators, so the admin can
  only store accepted links too. **The server never requests these
  addresses**, so checking costs nothing and cannot be turned into requests
  from the server.
- **Embed addresses**: YouTube `https://www.youtube-nocookie.com/embed/<id>`,
  Instagram `https://www.instagram.com/<reel|p|tv>/<code>/embed/`, TikTok
  `https://www.tiktok.com/player/v1/<id>`, Facebook videos
  `https://www.facebook.com/plugins/video.php?href=<address>&show_text=false`.
  Facebook reels, `/share/` links and `fb.watch` short links get no embed
  and are shown as a plain link to Facebook. How each was confirmed is in
  `docs/DECISIONS.md`.
- **Click to load**: the report page shows a "Video" section with a pill
  that is an ordinary link to the video on its site (`rel="noopener
  noreferrer nofollow"`, new tab) and one line saying where the video comes
  from and that it loads only when pressed. `static/js/video-embed.js`
  replaces the pill with the provider's iframe only when it is pressed, so
  nothing is requested from the provider before that (these players set
  trackers). The iframe gets `referrerpolicy="strict-origin-when-cross-origin"`:
  the site's own `Referrer-Policy: same-origin` would send no referrer, and
  YouTube's player refuses to play without one (error 153); the provider
  sees only the site's origin, not the report address. The four players'
  origins are `VIDEO_PLAYER_ORIGINS` in the settings: the only frames the
  Content-Security-Policy allows and the only other sites the
  Permissions-Policy lets play, go full screen or float ("Security headers
  and lockout"). YouTube's, Instagram's and Facebook's players get a
  `sandbox` without `allow-top-navigation`; TikTok's gets none
  (`SANDBOXED` in `reports/links.py`, why in `docs/DECISIONS.md`).
  `X_FRAME_OPTIONS = "DENY"` is about others framing this site and stays.
- **Fundraising**: a fundraiser link and/or a donation IBAN with the
  account holder's name, only when `FUNDRAISING=1` (default 0) and only on
  lost and found reports. The IBAN (`reports/donations.py`) must be
  Croatian (`HR` and 19 digits) and pass the ISO 13616 mod-97 check; it is
  accepted in any case, grouped with spaces, dashes or dots, with a
  leading "IBAN:" or a closing full stop, and stored upper case without
  spaces. An IBAN needs a holder's name and a name needs an IBAN (form
  rule). When the switch is off, the three fields are not on the forms (so
  saving never touches stored values) and `to_public` leaves them out.
  Shown only on active reports, in its own section with a warning that the
  site neither runs nor checks it and never asks for money: the link as a
  plain link (never embedded), the holder's name, and the IBAN grouped in
  fours with a "copy" button (`static/js/copy-text.js`, hidden without
  JavaScript or a clipboard; the number is then plain selectable text). No
  payment barcode. These three fields are the only place for a link or an
  IBAN: the report's free text refuses them (next item).
- **Report text**: the public free-text fields (name, description, area,
  the donation holder's name) are read as a person reads them (NFKC,
  invisible characters dropped, a dot written "(.)", "[.]" or "{.}" read as
  a dot) and refuse what `messaging.safety.blocked_reasons` refuses in
  messages (links, IBAN-like strings), "name dot com" before com, hr, net,
  org, ly or me (not the words "dot" or "točka" elsewhere: "bijela točka
  na nosu" passes), email addresses, "@name" user names, and phone
  numbers. Stricter than messages, for the report only: a dot spaced on
  both sides or a comma for the dot before com, net, org, hr, eu, info,
  io, ly or cloud ("mace-zg . com", "mace-zg,com"; not after a sentence's
  full stop, so "Dubravi. Info na stranici" passes), endings the message
  list lacks (cloud, pet, blog, gov, punycode and a few more; not after an
  abbreviation written as a sentence starts, "e.g.Today"), an IBAN
  with a space after its letters or commas between its groups (two check
  digits after the letters, so "Microchip 941000012345678" passes), the old
  account form "2360000-1101234565", an account number announced in English
  ("sort code 12-34-56", "routing number 121000358", "account no. 1234"),
  and a chat app's name followed by a
  colon and one user name ("Telegram: nasaomacu", "Discord: lostcat_zg";
  "Facebook: objavljeno u
  grupi" passes). Phones are found by `contacts.phones.text_contains_number`
  (libphonenumber's `PhoneNumberMatcher`, Croatia, any country written
  with "+" or "00" and its code, VALID leniency, so ages,
  weights, house numbers, postcodes and chip numbers pass, the same finder
  `messaging/risk.py` uses) after dates with or without a time are blanked
  out, keycap and other Unicode digits become plain digits, ",", "*" and
  "_" count as spaces and a letter glued to a number is set apart. Still
  not caught: a number without its leading 0, a foreign number in its own
  national form without the country code ("07911 123456"), a letter for a
  digit, digits
  in words. Messages between two people keep their own, looser rules.
  Every public field of every type also refuses text that poses as the
  site (`poses_as_site`, since 5 December 2026): the site's name in any
  grammatical case with a capital first letter (look-alike Cyrillic or
  Greek letters read as Latin), "službena obavijest", "moderator",
  "moderacija", "administrator", and in English "official notice" (message,
  announcement...), "verified by the team" (staff, admins, moderation...),
  "message from the administrators", "site staff" (not "building site
  staff"). The capital is needed because "repić" is
  a little tail ("mačak s kratkim repićem" passes); a scammer who writes
  "repića podrška" in small letters is not caught by it.
  `reports/public_text.py` holds the rule; `ReportDetailsForm` applies it
  on posting and editing, with an error on the field that says what to
  remove and where the thing belongs (the video field, the IBAN field when
  fundraising is on, the phone field and its tick). Private fields are not checked; existing
  reports are not rewritten, and staff edits in the admin are not checked.
- **Where they appear**: all of these are on `PublicReport` on purpose, and
  only the report page shows them: not cards, the map data, the poster, the
  share image or any email. Hidden reports answer 404 as before. Staff can
  edit or empty the fields on the admin page of a report, or clear them
  for many reports with the "remove video, fundraiser link and IBAN"
  action. Visitors can flag the report ("Flagging a report" below).

## Sharing

Sharing has to work from any phone and any app, so the share block
(`reports/templates/reports/_share.html`, `static/js/share.js`) offers it
in layers, each shown only where it can work, tested on the browser
feature and never on its name. On the report page of an active report
and on the manage page.

Its first level is short (`_share_set.html`): the share sheet's button
where the browser has one, the WhatsApp, Viber and Facebook pills and
"Kopiraj poveznicu". On the poster's own pages (right after posting and the
manage page), where sharing is the page's job, the first level also has
"Kopiraj tekst za grupu" with its steps and the poster. Every other way
(the group text on the report page, "Kopiraj tekst", Telegram, e-mail,
the Messenger note, the picture for a post, the poster on the report page,
the Instagram steps, the QR code and the text fields) is under one fold,
"Više načina dijeljenja", so each layer below still has its next-best path;
`share.js` opens the fold when it shows a field whose copy failed. On an
English page the Croatian set comes first and "In English" stays its own
fold.

1. **Share sheet with the picture.** Where `navigator.canShare({files})`
   accepts the 1080x1350 picture, "Podijeli" hands the phone's share sheet
   the picture and the message text (T1, which ends with the link; the link
   is not passed on its own, because some apps keep only one of the two).
   The picture is fetched from the site before the tap (when the block is
   seen, or on the first touch), because the tap's permission to open the
   sheet runs out while a download waits
   ([MDN, user activation](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/User_activation)).
   A cancelled sheet (`AbortError`) changes nothing; any other error turns
   the picture off and says so, and the next press is layer 2.
2. **Share sheet with text and link**, where `navigator.share` exists but
   files do not. On a failure other than `AbortError` the button goes away:
   everything below is still there.
3. **App links**, plain HTML: WhatsApp (`wa.me/?text=`), Viber
   (`viber://forward?text=`, the 200-character T2; after 1.5 s with the page
   still in front it offers to copy the text instead, because a missing
   Viber does nothing), Facebook (`sharer.php`, plus the steps and a ready
   text, T3, for a neighbourhood group), Telegram and e-mail (T5 subject,
   T3 body). No SMS button (`sms:` with a body and no number is
   undocumented, and Apple says the URL must not carry text) and no
   Messenger button (its send dialog needs an app id and is not supported
   on phones); both are reached through the share sheet.
4. **Copy buttons** (`navigator.clipboard.writeText`) for the link, the
   message, the group text and the Instagram caption. The button says
   "Poveznica je kopirana" for 2 s, also to screen readers.
5. **The texts as fields.** Without a clipboard, or with JavaScript off, the
   link and the texts are read-only fields that select themselves on a tap.
   With the buttons they stay hidden until a copy is refused; then that
   field is shown, focused, selected, with "Kopiranje nije uspjelo".
6. **Image pages** `/oglas/<id>/slika/` and `/oglas/<id>/slika/prica/`: the
   picture large, a download link, and "press and hold the picture" for the
   in-app browsers where a download does nothing.

The Instagram section (a folded `<details>`) gives the steps, because
Instagram takes nothing from a web page
([sharing to Stories](https://developers.facebook.com/docs/instagram-platform/sharing-to-stories)
is for native apps): the 9:16 picture through the share sheet where it
takes files, else its image page; the link to paste into a Link sticker
([Instagram](https://about.instagram.com/blog/announcements/expanding-sharing-links-in-stories-to-everyone));
and a caption (T4) that carries the address to type, because a link in a
caption cannot be tapped.

7. **QR code on screen** ("Pokaži QR kod", a folded `<details>`, sightings
   included), for a neighbour standing next to you, with the short address
   to type under it. It and the poster's code come from `codes.qr_code`:
   `HTTPS://HOST/<full id>` in capitals at level Q. In capitals every
   character fits QR's alphanumeric mode, so the code has fewer, bigger
   modules than the lower-case address; the short address route takes the
   full id and ignores case.

A visitor's report page has "Napiši poruku" right under the title, with a
small outlined "Podijeli" pill beside it (and "Nazovi" where the poster
shows a number), on the first screen of a 320x640 phone with a photo
(`layout.feature`); the pill jumps to the share block. The contact section
under it is headed "Napiši poruku"; on the poster's own view it is headed
"Poruke" and links to the manage page.

**Inside an app's own browser** (Instagram, Facebook, Messenger, Viber,
TikTok and others; `core/in_app.py` reads the User-Agent, the only sign
there is) the posting form, the edit page and the image pages say how to
open the page in the browser, because choosing a photo or downloading may
not work there. The posting form and the image pages, which open for
anyone, add a button that copies the address. The edit page instead says
to open the emailed link in the browser, with "Pošalji mi moje
poveznice": its own address needs the owner's cookie, which the phone's
browser does not have. Those views send
`Vary: User-Agent` so a cache never hands that line to another browser.

**After a report ends** its manage page, also right after resolving,
leads with "Javi i tamo gdje si dijelio/la" (`_share_update.html`,
`sharing.update_context`): the share sheet with the picture and its band,
the WhatsApp, Viber and Facebook links (`_share_apps.html`, shared with the
share block) and T6, `sharing.update_text`, then what cannot be changed:
messages already sent stay, old posts keep the old picture. The
reactivation button is outlined under it ("Ipak nije kod kuće: ponovno
aktiviraj oglas" after "home").

**Texts** (`reports/sharing.py`, pure functions of a `PublicReport` and
`reports/wording.py`, to strangers in "vi"): T1 message, T2 Viber (at most
200 characters: the area is cut first, then the name, never the link,
[Viber](https://developers.viber.com/docs/tools/share-button/)), T3
Facebook group, T4 Instagram caption with hashtags (type and species, city,
the district from the city's list only), T5 e-mail subject. Every text
ends with the short address (`/en/QD7JM8` in an English text; an English
page offers the Croatian texts first, see "Languages"). The shown phone is never in a text: a post in
a group outlives the report.

**Short address** (`reports/codes.py`): `host/QD7JM8`, the first six
characters of the public id in capitals. The id alphabet has no 0, 1, i, l
or o, so no fixed page address can be read as a code
(`reports/tests/test_codes.py` checks every route), and the route is the
last of the site (`core/urls.py`). Lookup ignores case and takes 4 to 10
characters: one public report whose id starts with them redirects to it,
several are listed. With no public match, the six characters as printed
or the complete id (the QR code), in any case, answer the "being checked"
page when their only match is a report being checked ("The page of a
report being checked"); every other length, and every hidden, deleted or
never-made report, gets the ordinary not-found page, so the id of a
checked report cannot be walked letter by letter. Nothing is stored.

**Images** (`reports/share_card.py`, Pillow, from a `PublicReport` only,
each under 300 KB because WhatsApp drops larger preview images):

- `slika.jpg`, 1080x1350, for posts and messages: the photo in a
  1080-wide box that shows a portrait photo whole, the type in its colour,
  name, area and date, the typed address large (shrunk to fit, never cut).
- `prica.jpg`, 1080x1920, for a story: the top 250 and bottom 340 pixels
  empty for Instagram's bars, and a marked box for the Link sticker.
- `pregled.jpg`, 1200x630, for link previews
  ([Facebook's sizes](https://developers.facebook.com/docs/sharing/webmasters/images)).

A report that is no longer active gets a band: green "KOD KUĆE" for a
report its owner ended "home", "OGLAS JE ZATVOREN" for one they closed
(see "Lifecycle"), grey for an expired one. The ETag holds everything drawn and the layout version
(`LAYOUT_VERSION`); download names are made of public details
("nestala-macka-mrkva-tresnjevka.jpg").

**Link preview** (`reports/templates/reports/detail.html`): `og:title` at
most 60 characters, `og:description` at most 110, `og:locale` `hr_HR` (`en_GB` under `/en/`, the other as
`og:locale:alternate`),
`og:image` the preview picture with its size and alt text and a `?v=`
cache version from its ETag, so an app that keeps a picture by its address
fetches it again after an edit or "home"
([Open Graph](https://ogp.me),
[WhatsApp](https://developers.facebook.com/docs/whatsapp/link-previews)).
A resolved or expired report says so in the title, the description and on
the first screen of its page (`_status_band.html`).

What no web page can do, and so the site does not try: post into a
Facebook group, attach a picture to a WhatsApp or Viber link, open
Instagram's story editor, or read the clipboard without the person.
Facebook's crawler wants compressed HTML
([crawler](https://developers.facebook.com/docs/sharing/webmasters/crawler)):
the proxy does that (README). Seen only in emulated headless Chrome with a
stubbed share sheet and clipboard: never on a real phone, in a real app,
or in a real link preview.

## Flagging a report

`flags/`; why these rules in `docs/DECISIONS.md`.

- **The link**: every public report page ends with a small "Sumnjiv oglas?
  Javi nam" link (not shown to the poster's own browser) to
  `/oglas/<id>/sumnjiv/`: three reasons as radio chips, an optional note
  (plain text, 500 characters, read only by moderators), the honeypot. No
  account, no email. Works without JavaScript. The answer is always
  `/sumnjiv-oglas/hvala/`, a page that names no report.
- **Who flagged**: `flags/network.py` turns the client address
  (`core/net.py`, so `NUM_PROXIES` must be right) into a network (an IPv4
  address, or the /48 of an IPv6 one, through `core.net.network_of`) and
  stores only its HMAC-SHA256 with the site's secret. A flag stores no raw
  address.
- **Limits** (`core/ratelimit.py`): one flag per report per network per
  day; a second one does nothing and gets the same thank-you page.
  `FLAG_IP_LIMIT` flags per network per day over all reports; over it a
  "too many" page (429) that names no report. An open flag from the same
  network on the same report is never stored twice.
- **Ceiling**: site-wide, visitors' flags send at most `FLAG_HOLDS_PER_HOUR`
  (10) reports to `review` within an hour (`services._hide_if_due`). The
  count comes from the reports themselves: those in `review` whose
  `taken_down_at` is within the hour, less those an open flag of the site
  itself holds ("Same photo", "asks for money"; those are neither counted
  nor limited). Past it a flag is stored and listed as usual, and counted
  on the admin's front page, but takes nothing down until the hour has
  passed; an error is logged at most once an hour (a shared counter in
  `core/ratelimit.py`). Each flag locks only its own report, so flags on
  several reports at the same moment can each pass the ceiling by one.
- **Hiding** (`flags/decision.py`, `services.submit`): with the report row
  locked, open flags from `FLAGS_TO_HIDE` (3) different networks set the
  report's status to `review`. `Report.objects.publicly_visible()` leaves
  out `hidden` and `review`, so the page, the list, the map data, the
  poster, the share image and the contact form answer 404 or leave it out,
  and everything that asks for an active report (alerts, reminders,
  look-alikes, the public phone) skips it. The poster's manage page says
  that the report is being checked and is not deleted; they can still edit
  or delete it, and mark it resolved once (from the manage page, the
  conversation page or a reminder's "home" link). That only sets
  `resolved_at` (`Report.resolve`): the report stays `review` and off every
  public page until a moderator decides, reminders and emails about finds
  nearby stop (they ask for an active report), and for the clean-ups it
  ended then (`reports/retention.py`). The manage page then says both that
  it is marked resolved and that it is being checked, with no second
  "home" button. Kept, it becomes `resolved`; hidden, `hidden`; if nobody
  decides, it is hidden when its flags are purged. They cannot extend it.
  `FLAGS_TO_HIDE=0` turns hiding off.
- **The page of a report being checked**: `/oglas/<id>/` answers 404 with
  its own page, "Ovaj oglas privremeno provjeravamo. Pokušaj ponovno
  kasnije." (`reports/templates/reports/being_checked.html`, `noindex`), with nothing of the
  report, not even in the page's head: people who scan a poster must not
  conclude the animal is home. The short address `/<KOD>` does the same
  when its only match among public and checked reports is checked, but
  only for the six printed characters or the complete id, in any case
  (`reports.codes.may_say_being_checked`); other lengths get the general
  not-found page. The
  poster and the share image stay a plain 404; hidden and deleted reports
  get the general not-found page.
- **The owner is told by email** (`reports.services.tell_owner`, job
  `reports.send_moderation_notice`), only at a confirmed address: when the
  report goes to `review` (`reports.services.put_in_review`, the one place
  that sets the status: visitors' flags and the site's own holds below),
  when a moderator
  hides it (the hide action or the report's admin page) and when a
  moderator keeps it. The email never says who flagged or how many did,
  and carries no owner link (a new one would end the old ones). A report
  the site holds at posting gets no email (its address is not confirmed
  yet, and confirming later sends none): its poster is told on the page
  after posting and on the manage page.
- **The site's own flags** (`flags/screening.py`, `services.hold_for_review`,
  since 5 December 2026): the site writes a flag itself, with no network
  key, and sends the report to `review` at once, when a report gets a photo
  whose sha256 or perceptual hash (`Photo.phash`, a difference hash taken
  at posting; a uniform picture's hash does not count) is already on
  another active report ("Ista fotografija kao u drugom oglasu", the note
  names that report for the moderator), or when a found or spotted report's
  name, description, area or account holder asks, in Croatian or English,
  for money, a payment, a gift card or a code ("Tekst traži novac ili kod";
  lost reports may offer a reward and are exempt). A request, not a noun,
  holds it (`messaging.safety.request_categories`, `REQUEST_RULES`, since
  5 December 2026): "uplati 50 eura", "uz naknadu", "pošaljite kod koji vam
  stigne", "pay 50 euros", "cover my expenses", "send the code you get by
  SMS", a payment service's name; not "found near the bank", "I paid the vet
  myself", "a pin-shaped mark", "Pronađen kod banke". A request in a clause
  with a negation ("ne trebam nagradu", "I don't want a reward", "never send
  anyone the code") and the finder's own offer ("I cover the costs myself")
  hold nothing. The message warnings stay broader. The photos are checked on
  posting and when photos are added; the text on posting and editing. The
  report's own photos never count, nor reports that are hidden, being
  checked or ended. Its poster lands on the manage page, which says only
  that it is being checked; the emails are those of any report. These
  flags follow the visitors' rules: kept, hidden, purged with the report's
  clean-ups; a report kept by a moderator is not held again for the same
  reason (another reason holds it once). They do not count towards
  `FLAGS_TO_HIDE`. Known misses: a photo cropped, mirrored or re-coloured
  enough to change the difference hash, a copied photo posted before the
  original, any money wording the message rules lack. A third site's flag,
  "Ponovno aktiviran nakon provjere", is written when an owner makes a
  report that ever met a flag active again ("Lifecycle").
- **Moderators** (admin, "Dojave o sumnjivim oglasima"): open flags newest
  first, with the report, its status, the reason, the note and how many
  open flags the report has; filters by state, reason and report status;
  search by report id. "Sakrij oglase iz odabranih dojava" hides the
  reports, marks their open flags accepted and closes their conversations
  ("Contact through the site", "Hidden reports"). It, and the hide action
  in the list of reports, first shows a page that lists the reports and
  asks "Sakriti ove oglase?", laid out like the admin's delete confirmation
  (`flags.admin.hide_after_confirming`). "Odbaci dojave i zadrži
  oglase" dismisses every flag of the reports and puts a hidden or checked
  report back (resolved if its owner had resolved it, else active). A
  report with a dismissed flag has been cleared: later flags are stored
  and listed but never hide it again. The report's own admin page lists
  its flags, and its hide and restore actions do the same to the flags.
  Saving the status "Aktivan" on that page for a hidden or checked report
  is the restore action (`ReportAdmin.save_model` calls `keep_reports`).
  Its flags are dismissed and it is never hidden by flags again. A report
  its owner marked resolved becomes resolved, with a note saying so.
  Saving "Aktivan" on a resolved report is the owner's reactivation
  (`services.reactivate_for_moderator`, see "Lifecycle"), so `resolved_at`
  is cleared and the clean-ups no longer count from it; without a contact
  record it stays resolved, with a note saying why. The list's "Označi
  odabrane oglase kao riješene" closes only active and expired reports
  and says how many it skipped: on a hidden or checked report it would
  put the report back on public pages.
  The list of reports finds every report of a poster when the search is a
  whole email address (case ignored, through `PosterContact`'s
  `lower(email)` index); no list column shows the address. Its "Ista
  fotografija kao" column, also on each report's page, links the other
  reports with a photo of the same `sha256` or the same `phash`.
  Moderators learn of flags from this list and from the admin's front
  page, which counts the reports with open flags and the reported
  conversations, each a link to its list
  (`flags/templatetags/waiting_decisions.py`). The person who runs the
  site is emailed the same counts when a report goes to "being checked"
  ("Telling the person who runs the site").
- **Privacy**: the form shows the report's public title and nothing else
  of it; `privacy.feature` checks the form, the thank-you page, the page of
  a report being checked and the owner's emails about it. The thank-you
  page says only that a moderator will look, not how many flags hide a
  report.

## Look-alike matching

`reports/matching.py` and `adapters/vision.py`; why these models in
`docs/DECISIONS.md`, their licences in `THIRD_PARTY_NOTICES.md`.

- **Embedding**: every stored photo (posting, or added with "Spremi promjene" on the edit page, which saves the details and the chosen photos in one form)
  queues `reports.embed_photo`. The worker opens the stored image through
  the storage API (so S3 works too), finds the best cat or dog box with
  RF-DETR Small (`dog` only for dog reports, `cat` only for cats, either
  for other animals; score at least 0.4; 8% margin), crops it (the whole
  photo when nothing is found) and embeds the crop with
  pet-recognition-base (224 x 224, ImageNet normalisation, unit-length
  512-d vector). It stores `embedding`, `embedding_model`,
  `embedding_model_version` and `embedded_at`, and recomputes the report's
  candidates in the same transaction, so a photo counts as compared only
  when its matches exist. The job is idempotent: a photo already embedded
  with the current model is only rematched, a deleted one is skipped.
  `manage.py embed_photos [--all] [--now]` catches up after a model change,
  lost jobs or missing weights (without the model files the job logs once
  per process and ends without retrying; README, "Photo matching models"). Editing a report, removing a photo or extending a report
  queues `reports.match_report` (rematch without embedding).
  `MATCHING_EMBEDDER=off` queues nothing; `fake` is a colour stand-in for
  development only (a system check warns outside DEBUG).
- **Search** (`update_candidates`): a lost report is compared with active
  found and spotted reports, a found or spotted report with active lost
  ones; same species; the other report's PUBLIC point within
  `MATCH_RADIUS_KM` (10) of this one's; the other date from
  `MATCH_DAYS_BEFORE` (7) days before the loss to `MATCH_DAYS_AFTER` (90)
  after it. Among their photos with an embedding from the same model and
  version, pgvector orders by cosine distance; a report pair's visual score
  is the best photo pair, leaving out pairs with the same SHA-256 or dHashes
  at most 4 bits apart (the same picture posted twice).
- **Score** (`fuse`, one function): `0.70 visual + 0.10 attributes + 0.10
  geo + 0.10 time`. Attributes average what both posters said (colour
  overlap, sex, size with neighbours counting half, coat pattern, collar
  with a difference counting half); geo halves every 2 km between the
  public points; time halves every 14 days. A pair is stored only when
  visual is at least `MATCH_MIN_VISUAL` (0.4), as a `MatchCandidate` with
  every part and `scorer_version` ("fusion-1"). Undecided candidates that
  no longer qualify are deleted on the next rematch; dismissed ones are
  never touched.
- **Who sees it**: only the owner of an active lost report, on the manage
  page, and only with `MATCHES_VISIBLE_TO_OWNERS=1` (default off, until the
  owner's evaluation set is good enough). "Slični oglasi u blizini" shows
  the other reports as ordinary `PublicReport` cards (`_card.html`), at most
  `MATCH_SHOWN` (10), best first, only while the other report is active and
  publicly visible; it says that these are automatic guesses that are often
  wrong, and that only the owner sees the list. While a photo of the report
  is not compared yet it says so. "Ovo nije moja životinja" dismisses a
  pair for good (a dismissal row is created even if the pair was never a
  candidate, but only for a found or spotted report of the same species).
  The answer is the same whatever report id the form names, so it cannot
  be used to test which ids exist. Scores, embeddings and the fact that two reports were paired
  never reach a public page, map data, the other poster's pages or any
  email. Staff see every candidate with its scores in the admin ("Match
  candidates", read-only).
- **Evaluation**: `manage.py evaluate_matching <folder>` (one subfolder per
  animal) prints Recall@1/5/10 and same and different-animal similarities,
  without touching the database.

## Retention

One rule says when a report ended (`reports/retention.py`, `ended_before`):
the earliest of the day it was resolved (`resolved_at`), the day its date
passed (`expires_at`) and the day it went off public pages
(`taken_down_at`: hidden by a moderator, or being checked after flags).
The status never stops the clock, so a hidden report, or one waiting for a
moderator, is cleaned up like any other. Every clean-up below counts its
own days from that moment.

Daily periodic jobs in the worker:

- `messaging.purge_old_conversations`: deletes conversations (with their
  participants and messages) `MESSAGE_RETENTION_DAYS` (90) after their report
  ended or was deleted. A message's photo file is deleted with its row,
  whatever deleted it (`messaging/signals.py`, after commit, from the
  private storage).
- `contacts.purge_old_contacts`: deletes the `PosterContact`
  `CONTACT_RETENTION_DAYS` (90) after the report ended, and clears the
  report's microchip number and secret mark. A public report stays as an
  anonymous archive entry; without a contact record it can no longer be
  extended. A report that is not public (hidden or being checked) has no
  archive entry to keep, so its photos (rows and files) are deleted too.
- `flags.purge_old_flags`: deletes flags `FLAG_RETENTION_DAYS` (90) after
  their report ended. Deleting a report deletes its flags at once. A
  report still being checked then becomes hidden: the moderators' list is a
  list of flags, so it would otherwise wait for a decision nobody could
  find.
- `alerts.purge_unconfirmed`: deletes alert subscriptions nobody confirmed
  within `ALERT_UNCONFIRMED_DAYS` (3).
- `jobs.purge_finished`: removes finished job rows after 14 days.
- `core.purge_expired_cache` (hourly): deletes expired rate-limit counters.
- `core.purge_old_login_attempts` (hourly): deletes django-axes records of
  admin sign-ins older than `AXES_LOG_RETENTION_DAYS` (30), see "Security
  headers and lockout".

## Lifecycle

Reports expire `REPORT_EXPIRY_DAYS` (60) after posting. Pages treat a report as
expired as soon as `expires_at` passes (`effective_status`); the worker's
hourly periodic task (or `manage.py expire_reports`) also flips the stored
status. Expired reports stay viewable and are labelled; owners can extend
(another 60 days from now). Hidden (moderated) reports and reports being checked after flags
(`review`) return 404 publicly but stay manageable by the owner. A report
being checked does not expire while it waits; when a moderator keeps it,
its date decides again. Its owner can mark it resolved meanwhile.

**Ending a report.** No button resolves a report in one press. The resolve
button on the manage page and on the conversation page, and a reminder's
"home" link, open a page that asks how the search ended
(`reports/templates/reports/_ending_choice.html`). A lost report ends
"Kod kuće je", "Ljubimac je pronađen, ali više nije živ" (`died`, see
"Animals no longer alive") or "Zatvori oglas"; a found or spotted one only closes
(`services.outcomes_for`). The choice is stored in `Report.outcome` with
`resolved_at`. It decides the page's band, the pictures and the link
preview (`PublicReport.ending`), so "KOD KUĆE" is never printed over a sad
ending. A status set to resolved by hand in the admin gets "closed".
The resolve button reads "Označi oglas kao riješen" everywhere (the
manage page and the conversation page), so it never says home
before the owner has chosen. Afterwards the manage page leads with telling
the places the report was shared in ("Sharing", "After a report ends").

A resolved report can be made active again while its contact record is
kept, by its owner (`services.reactivate_report`) or by a moderator saving
"Aktivan" on its admin page (`services.reactivate_for_moderator`). Both go
through `Report.reactivate`, the one code path back to active from an
ending. Its owner may not reactivate a report that moderation hid at or
after the moment it ended, or ever if nobody ended it
(`Report.hidden_at`, set by every hide; `models.hidden_since_ended`),
whatever a moderator did after the hide: only a moderator can make such
a report active. A report that ever met a flag (any state, a visitor's
or the site's own) does not go active by its owner's button: it goes to
`review` with a flag the site writes itself, "Ponovno aktiviran nakon
provjere" (`flags.services.hold_reactivated`, every time, even after a
moderator kept it), and its owner reads that it is checked again before
others see it. Flags are deleted `FLAG_RETENTION_DAYS` after the report
ended; if that is set shorter than `CONTACT_RETENTION_DAYS`, a report
can outlive its flags and then reactivate at once. Its conversations, links and printed
code stay as they were; its outcome is cleared with the status.
`resolved_at` is cleared, so retention no longer counts from it, and
`expires_at` moves to at least a full expiry period ahead: the clock
starts again from whichever ending comes next. The button is outlined
under the update block, "Ipak nije kod kuće: ponovno aktiviraj oglas" after
"home" and "Ponovno aktiviraj oglas" after a close. A report being
checked keeps the behaviour above and cannot be reactivated. An expired
lost report's page links to posting a sighting, because its contact form
is closed.

**One way to change a status.** Every status change an owner, a visitor
or a signed link causes (extend, resolve and reactivate, from the manage
page, the conversation page and the reminder links) goes through
`reports.services.change_status`: in one transaction it reads the report's
row afresh with `select_for_update`, decides from the status it finds
there and writes only the fields it means to change (`update_fields`).
The moderator's hide and keep (`flags/services.py`, rows locked in id
order) and `put_in_review` (visitors' flags and the site's own holds, on
the row their caller locked; it refuses to run outside a transaction)
lock the same row, so an owner's button pressed while a moderator hides
the report waits, then finds it hidden and changes nothing; the manage
page then shows the state the report is in. A write that does not mean
to change the status never writes it: the edit form saves only its own
columns (`ReportDetailsForm.saved_fields`), photos lock the row and touch
only `Photo`. The hourly expiry and the clean-ups change a status with
one `UPDATE` whose `WHERE` names the status they expect. No scenario
can show a race reliably: this is covered by the reviewer's script
`g07` and its extension to the edit form and the "still looking" link,
run against a copy under waitress before and after the change (results
in `CLAUDE.md`), and by no scenario.

## Background jobs

`jobs/queue.py` and `manage.py run_worker`.

- **Order**: a worker takes the job that became due first, except that
  slow tasks (photo embedding) wait until no other job is due.
- **Periodic tasks** run on their own interval in every worker process,
  checked before each round and again after every job, so a backlog of
  slow jobs never holds up expiry, retention or the one-minute email
  sweeps. The clock is per process: every periodic task runs when a worker
  starts, and with several workers each runs it. That is safe, because
  every one of them can run twice at the same moment: the sweeps only
  queue jobs, and the email jobs claim their row first (`jobs/grouped.py`);
  expiry is one `UPDATE`; the purges (`messaging`, `contacts`, `flags`,
  `alerts`, `jobs`, the rate-limit cache, the admin sign-in records of
  `core.purge_old_login_attempts`) are `DELETE`s or `UPDATE`s by age whose
  second run finds nothing left to do.
- **A worker that died**: a job still running 15 minutes after it was taken
  (`STALE_LOCK`) goes back to the queue while it has attempts left
  (`max_attempts`, 5; each take counts), else it is marked failed and
  logged as an error with its task name and id. So a job that kills its
  worker (out of memory on one photo) stops after five tries.
- **Failures**: a task that raises is retried after 30 s, then twice as
  long each time, at most an hour, up to `max_attempts`. A job that failed
  for good, a job whose worker died five times and a periodic task that
  raised are logged with `alert_source`, so they are emailed too ("Telling
  the person who runs the site").

## Telling the person who runs the site

`operations/`. Two emails to `OPERATOR_EMAIL` (required with debug off; with
debug on and none set, neither is sent) and a health address.

- **"Čeka te odluka"**: queued (`operations.notice.tell_operator`) in the
  caller's transaction when a report goes to "being checked"
  (`reports.services.put_in_review`, the one place for visitors' flags, the
  site's own flags and reactivation holds), when a conversation is reported
  (`Conversation.flag`, also the other side's report) and when a message is
  held (`messaging.services.add_message`). Grouped through
  `jobs/grouped.py` on the one row of `OperatorNotice`: the first email goes
  out at once, then at most one per `OPERATOR_EMAIL_INTERVAL_SECONDS` (900;
  20 in the BDD run). At send time the job counts what waits with
  `operations.waiting.waiting_counts`, the same function as the admin's
  front page, and sends nothing when both counts are 0 (a moderator decided
  meanwhile). A held message always sits in a reported conversation, so two
  counts cover the three causes. The email carries the two numbers and
  links to the two admin lists and the admin, nothing else: no report text,
  name, address, message or photo, because a mailbox is outside the site's
  retention. Something that starts to wait while the email is being sent
  moves `last_event_at` past the job's start, and the job schedules the
  next email after it finishes; the sweep `operations.send_due_waiting_notice`
  (every minute) queues a lost job.
- **Error alerts**: `operations.error_alerts.OperatorAlertHandler` on the
  root logger at level ERROR. It emails a record from `django.request` that
  has an exception (an unhandled error in a request) and a record with
  `extra={"alert_source": ...}` (jobs/queue.py, run_worker); every other
  record only goes to the log. The email: when, where (the route's name,
  such as `reports:owner_token:manage`, or the task's name; never the path,
  because owner links carry tokens in it), the exception's class and the
  traceback's file, line and function names. Never the exception's message,
  form values, cookies, headers, addresses or local variables; the full
  error stays in the server log. One email per distinct error (the class and
  the innermost frame inside the project) per hour, counted with
  `core.ratelimit` in the cache. When the handler itself fails (mail server
  or database down) logging's `handleError` prints that to the server log.
  A database that is down therefore sends no alert: the health address
  reports it.
- **Health address** `/stanje-sustava/` (the hyphen keeps it from being
  read as a short code): one query reads `WorkerHeartbeat`, which the
  periodic task `operations.record_heartbeat` updates every minute. 200
  "ok"; 503 "database" when the query fails; 503 "worker" when no worker
  has run its periodic tasks for 10 minutes (`operations.health`). Plain
  text, `X-Robots-Tag: noindex`, `never_cache`, GET and HEAD only, no rate
  limit (a checker calls it every minute), nothing about the request is read.
- Both rows (`OperatorNotice`, `WorkerHeartbeat`) are made by the migration
  and never deleted; `reset_data` clears the notice's times.
- **Checked by** `bdd/features/operator.feature` (the email after three
  flags and after a reported conversation, no email once the moderator
  decided within the interval, the health address), a scenario in
  `privacy.feature`, and the unit tests in `operations/tests/` (the alert
  text and the "same error" key, the health verdict). No scenario makes the
  running app fail: the request error alert was seen by hand only.

## Swapping outside services

- **File storage**: set `STORAGE_BACKEND=s3` and the `S3_*` variables. Works
  with Cloudflare R2 (use an EU-jurisdiction bucket and a custom public
  domain), MinIO, Scaleway, Hetzner or AWS. Message photos need a second
  bucket without public access (`S3_PRIVATE_BUCKET`); on the filesystem
  they go to `PRIVATE_MEDIA_ROOT`. Code only uses Django's
  `default_storage`, `adapters.storage.private_storage` and the adapter's
  `save_bytes/delete_quietly`, `copy_to_new_name` and
  `save_private_bytes/delete_private_quietly`. To add a
  different vendor, add a branch in `adapters/storage.build_storages()`.
- **Email**: any SMTP provider via `EMAIL_BACKEND`/`EMAIL_HOST`/…, or any
  Django email backend package. Sending goes through
  `adapters.email.send_templated()` only.
- **Background jobs**: the queue is a table in the same Postgres, so a worker
  (`manage.py run_worker`) can run in any container that reaches the database.
  To move to another queue, reimplement `jobs.queue.enqueue` and the worker;
  tasks are plain functions registered with `@task`. `JOBS_RUN_INLINE=1` runs
  tasks in-process (tiny deployments).
- **Maps**: `MAP_TILE_URL` and `MAP_TILE_ATTRIBUTION`. Leaflet is vendored so
  no CDN is contacted. Every map is made by `siteMap()` in
  `static/js/map-base.js`, which loads the tiles with the site's origin as
  their referrer ("Security headers and lockout"). OpenStreetMap's public
  tiles suit low traffic only, and its policy lets it withdraw access at any
  time, especially from sites that seek donations; for real traffic use a
  tile provider or self-hosted tiles (`docs/NEEDS_OWNER.md`). No geocoder is
  used.
- **Rate limiting** uses Django's cache (database cache by default, no extra
  service). Every counter sets its own lifetime, because the database
  cache's `incr()` would otherwise reset it to the cache's five-minute
  default, and `MAX_ENTRIES` is raised so that a full cache does not cull
  live counters. Because Django's database cache deletes an expired row only
  when that key is read again or the table is over `MAX_ENTRIES`, and every
  write counts the whole table, the worker deletes expired rows every hour
  (`core.purge_expired_cache`, `ratelimit.purge_expired`). A counter's key
  is an HMAC (`salted_hmac`, salt `core.ratelimit.v1`) of its scope and
  identifier, so the table names no address and no email. Rendered share images are kept in a separate small
  per-process memory cache (`share_images`), keyed by their ETag. When the
  stored photo is missing or cannot be decoded, the image is drawn without
  it and an error names the report's id and the file
  (`reports/share_card.py`). That image is kept in no cache and is sent with
  `Cache-Control: no-store` and no ETag, so the photo is back with its file.

## The visitor's address

`core/net.py`; why in `docs/DECISIONS.md`, "The visitor's address, limits
and uploads".

- `client_ip(request)`: with `NUM_PROXIES=N` above 0, entry N from the
  right of `X-Forwarded-For`; with 0, `REMOTE_ADDR`. A header with fewer
  than N entries, a chosen entry that is no address, or (with 0) no
  `REMOTE_ADDR` raises `ClientAddressError`, a `SuspiciousOperation`:
  Django answers 400 and logs an error naming `NUM_PROXIES`. It is called
  only where an address is needed (limiters, flags, the admin lockout, the
  admin's front page), so other pages work without one. With debug off, a
  loopback or private result logs one error per process ("`NUM_PROXIES` is
  probably too low").
- `client_network(request)`: what every limiter and the admin lockout
  (`AXES_CLIENT_IP_CALLABLE`) count as one connection: the IPv4 address, or
  the /64 of an IPv6 one. Flags (`flags/network.py`) and the limit on new
  conversations about one report (`messaging/services.py`) count the /48
  (`core.net.WIDE_IPV6_PREFIX`).
- The admin's front page shows "Adresa s koje te stranica vidi"
  (`templates/admin/index.html`, `core/templatetags/client_address.py`).

Limits per connection: reports (`POST_RATE_LIMIT`), forms with files
(`UPLOAD_POST_RATE_LIMIT`), new conversations, lost-link requests, alert
sign-ups, flags. Limits per email address: reports
(`POST_EMAIL_DAILY_LIMIT`, 5 a day, checked after the form is valid and
before the report or any email exists; the same "too many" page as the
connection limit), new conversations, lost-link requests, alert sign-ups.

## Security headers and lockout

Three maintained libraries, configured in `core/settings.py` ("Security");
why these in `docs/DECISIONS.md`.

- **Content-Security-Policy** (django-csp, on every response, the admin
  included): `default-src 'none'`; scripts, styles, fonts and `connect-src`
  only from the site itself, with no inline script, no inline style and no
  eval; images from the site, the tile server (`adapters.maps.tile_source`,
  from `MAP_TILE_URL`), the photo host when photos are in object storage
  (`adapters.storage.media_source`), `blob:` (photo previews) and `data:`
  (Leaflet's empty image); frames only from `VIDEO_PLAYER_ORIGINS`;
  `form-action 'self'`, `frame-ancestors 'none'`, `base-uri 'none'`.
  Templates carry no inline script, handler or style; JSON for scripts goes
  through `json_script`, which browsers do not run. The admin's map widget
  for the exact pin needed a CDN and an inline script, so the pin is a text
  field there (`reports/admin.py`).
- **Referrer-Policy** (`SECURE_REFERRER_POLICY = "same-origin"`): no
  request to another site names the page it came from. Two exceptions set
  `strict-origin-when-cross-origin` on their own element. They send the
  site's origin, never the path (a path can hold a report's id or a private
  link). One is the video player's frame: YouTube refuses to play without a
  referrer. The other is the map tiles (`referrerPolicy` on Leaflet's tile
  layer in `static/js/map-base.js`, where every map's tiles are loaded):
  OpenStreetMap's tile policy requires a Referer and may block traffic
  without one. The privacy page says what the tile server learns.
- **Permissions-Policy** (django-permissions-policy): `geolocation`,
  `clipboard-write` and `web-share` for the site itself ("use my
  location", the copy buttons, the phone's share sheet); `autoplay`, `encrypted-media`, `fullscreen` and
  `picture-in-picture` for the site and the four players; every other
  listed feature (camera, microphone, payment, USB and so on) for nobody.
- **Admin login lockout** (django-axes, database handler, its own tables):
  `ADMIN_LOGIN_FAILURE_LIMIT` (5) wrong passwords for one user name from
  one address lock that pair for `ADMIN_LOGIN_COOLOFF_SECONDS` (900), the
  right password included; an attempt during the lockout starts the wait
  again; signing in clears the count. The answer is `templates/lockout.html`
  with status 429 and `Retry-After`. The address is
  `core.net.client_network`, the one the rate limiter uses (`NUM_PROXIES`;
  an IPv6 address counts as its /64). Staff can see and delete
  attempts in the admin under "Axes"; `manage.py axes_reset` clears them
  all. axes stores only what the lockout needs: one row per user name,
  address and browser name that gave a wrong password, with the time of
  the latest (`AXES_DISABLE_ACCESS_LOG`, so successful sign-ins are not
  logged; its failure log stays off). The worker deletes rows older than
  `AXES_LOG_RETENTION_DAYS` (30) every hour (`core.purge_old_login_attempts`,
  through axes' own `reset_logs` and `reset_failure_logs` and a delete of
  `AccessAttempt` by age). The privacy page says so.
- **Required in production**: with `DJANGO_DEBUG=0` the settings refuse to
  load unless `DJANGO_BEHIND_TLS_PROXY`, `DJANGO_SSL_REDIRECT`,
  `DJANGO_HSTS_SECONDS` and `NUM_PROXIES` are set, so a forgotten variable
  cannot quietly mean "no HTTPS" or "no proxy". They also refuse to load
  without `CONTACT_EMAIL`, the address people write to about the site: the
  footer, the privacy page, the manage page of a hidden or checked report
  and every email that says "do not reply" show it (with debug on it is
  `kontakt@localhost`; the BDD instance uses `kontakt@bdd.example.test`),
  and without `OPERATOR_EMAIL` ("Telling the person who runs the site").
  `make deploy-check` runs
  `manage.py check --deploy` with production-like values; `make audit`
  runs pip-audit over the three pinned requirements files.
- **Checked by** `bdd/features/security.feature` (the two headers on public
  pages, maps, previews, the poster and the admin working under the policy,
  the tiles' Referer on a report page and the reports map, the lockout) and by every other scenario: `bdd/features/environment.py`
  fails a scenario in which any page was stopped by the policy.

## Live test environment (BDD)

Behaviour through the UI is tested only by Gherkin scenarios in
`bdd/features/`, run by behave against the running app (see README). Pure
logic also has unit tests (`<app>/tests/`, `make test`, see "Unit tests of
pure logic" below). Pieces:

- `bdd/run.py` (`make bdd`): drops and creates the `pet_bdd` database with
  PostGIS and pgvector, migrates, `collectstatic`, creates a moderator, then
  starts as separate processes on free ports (or the ones the `BDD_*_PORT`
  variables name; `BDD_DB_NAME` changes the database, so two checkouts can
  run at once): `bdd/mailcatcher.py` (aiosmtpd
  SMTP server plus a small JSON API), gunicorn with `DJANGO_DEBUG=0` and the
  real SMTP email backend pointed at the catcher, `run_worker` in queue mode,
  and a second gunicorn on the same database with `REPORT_EXPIRY_DAYS=0.0003`
  and `NUDGE_DELAYS_SECONDS=10,18,19,20` for the `@short_expiry` scenarios
  (expiry and reminders). Small limits, an 8-second notification interval
  and a 15-second alert interval are set through the normal environment
  settings; the admin sign-in locks after 3 wrong passwords for 8 seconds.
  `NUM_PROXIES=1`, as behind the real proxy: every browser and
  plain request sends `X-Forwarded-For` (`bdd/support/connections.py`),
  everybody with 198.51.100.1 unless a step puts a person on a connection of
  their own (`flags.feature`, `limits.feature`, `security.feature`).
  `UPLOAD_POST_RATE_LIMIT` is 12 there. On Windows waitress is started with
  `--no-clear-untrusted-proxy-headers`, or it would drop that header. The cache's default lifetime is 2 seconds
  (`CACHE_DEFAULT_TIMEOUT`), so a limit that relied on it would visibly fail.
  The mail catcher can turn away the next email to an address with a
  temporary error (`POST /refuse`), to check that the worker's retry sends it,
  and keep the next email to an address waiting until a scenario lets it
  through (`POST /hold`, `GET /held`, `POST /release`, at most 10 s), to
  check what happens while an email is being sent.
  Photos are served by the app (`SERVE_MEDIA=1`) from a temporary
  `MEDIA_ROOT`, and message photos go to a temporary `PRIVATE_MEDIA_ROOT`
  of the run's own; cookies are not marked Secure because it is plain http.
  The worker embeds photos with the real models; `run.py` checks for them
  first (`download_models --check`) and, if they are missing, runs with
  matching off and makes every `@matching` scenario fail with a message
  saying to run `make models`. The main instance shows look-alikes to
  owners (`MATCHES_VISIBLE_TO_OWNERS=1`) and accepts fundraiser links and
  IBANs (`FUNDRAISING=1`), shows the vets and shelters
  (`PLACES_VISIBLE=1`) and the support page (made-up `DONATION_*` values);
  the short-expiry instance keeps the production defaults (all off), which
  `matching.feature`, `links.feature`, `places.feature` and
  `about.feature` use to check the switches.
- Shards (`bdd/shards.py`, `BDD_SHARDS`, default 4): unless the arguments
  name features or scenarios, `run.py` lists the selected scenarios with
  behave's dry run, deals the feature files out by their earlier times
  (`bdd/artifacts/scenario-seconds.json`), runs `collectstatic` once and
  starts itself once per shard with its own database `<BDD_DB_NAME>_<n>`,
  ports, mail catcher, media and artifacts folder. Only the shard with the
  `@matching` files loads the models; shards keep no idle database
  connections (`DATABASE_CONN_MAX_AGE=0`). A shard that ends without
  behave's report, or Ctrl-C, stops every shard by its process tree.
- `bdd/features/environment.py`: one Chrome (Playwright) for the run; before
  each scenario a reset through `manage.py reset_data --listen`, one process
  `run.py` starts per environment, answering on a local port (refuses unless
  `ALLOW_DATA_RESET=1`; waits for a running job, locks the queued jobs,
  deletes reports, conversations, jobs other than a running one (a job
  queued and claimed during the reset undoes it, and it waits for that job
  too, so a worker never loses the row of the job it runs), sessions,
  rate-limit counters, admin login
  lockouts and stored photos, public and private, keeps admin users; on any
  failure it answers with the reason and exits, and the run aborts);
  against an outside instance `BDD_MANAGE reset_data` instead; and an empty
  mailbox. After each scenario its time and its steps' times go to
  `timings.jsonl`, and `run.py` prints the slowest at the end. Each person
  gets their own browser context (phone viewport, Europe/Zagreb, hr-HR); requests to other hosts (map tiles) are
  answered with a blank image or refused, and recorded per person, so
  scenarios can check what a page asked other sites for (`links.feature`);
  each browser also records what a page's Content-Security-Policy stopped
  (`securitypolicyviolation` events), and a scenario with any fails.
- `bdd/support/`: the black-box helpers (browser actions by visible Croatian
  labels, mailbox, generated photos and four public-domain cat photos for
  matching (`cc0/`), the private-details leak check (`leaks.py`), plain HTTP, management commands). Time
  is never faked: expiry uses the short-expiry instance, grouped emails the
  short interval, and retention runs `run_worker --once` with
  `MESSAGE_RETENTION_DAYS=0`, `CONTACT_RETENTION_DAYS=0`, `FLAG_RETENTION_DAYS=0` or
  `AXES_LOG_RETENTION_DAYS=0` in its
  environment. Absence of an email is checked after a later email from the
  same single worker has arrived (jobs run in order; photo embedding, which
  waits for every other due job, keeps its own order): "has received no
  email" first sends a marker, an alert sign-up from a browser, connection
  and address of its own, and waits for its confirmation (`marker.py`).
  "Does not see" first waits for the page to load and fails on an empty
  tab, a browser error page or a 5xx answer.

## Unit tests of pure logic

`make test` runs Django's own test runner over `<app>/tests/test_<module>.py`
in about a second. Every test is a `SimpleTestCase`, which refuses database
queries, so no Postgres has to run (GDAL and GEOS still have to load, because
the settings and models import GeoDjango). Covered: in `reports/`, `links.py`, `donations.py`, `wording.py`,
`geo.py`, `districts.py` (against the shipped boundary file), `codes.py`,
`sharing.py`, `share_card.py` (sizes, bands, ETag), `search_plan.py`,
`nudges.py`, `public_text.py`, the scoring functions of `matching.py`,
what metadata of an upload reaches the stored JPEG (`images.py`, on
in-memory files), `PublicReport`'s map data and money tiles, `to_public`
dropping the phone of a report that is not active,
`Report.effective_status` and the "ago" template filter; in `contacts/`,
`phones.py`, the phone rule of `disclosure.py` and when a link confirms an
address (`confirmation.py`, `link_confirms`); in `messaging/`, `safety.py`,
`normalise_email`, the message warnings and names (`risk.py`), the advice
by reader (`advice.py`), the starter cookie's value and decoys
(`starters.py`) and which messages are held after a report
(`services.is_held`); in `alerts/`, the species filter, the radius label,
the signed links and who hears about a find nearby (`nearby.py`); in
`flags/`, the hide rule, the status a kept report returns to
(`decision.py`), the network key (`network.py`) and the text rule of the
site's own flags (`screening.py`); in `core/`, `characters.py`, `env.py`,
`links.py`, `net.py`, the counter key of `ratelimit.py`, the upload
handler of `uploads.py`, the donation settings (`site_donation.py`) and the
"e-mail" wrapping (`no_break.py`); the job queue's retry backoff and what becomes of
a job whose worker died (`jobs/queue.py`); the private folder and bucket
refused where they would be public (`adapters/storage.py`); whether a
place is open (`places/opening.py`). The only stand-in is the clock.

Left to the BDD suite on purpose: everything with a query or a request
(views, forms, services, jobs, the privacy boundary as a whole), the rate
limiter (its past bugs came from the database cache itself), the rest of
photo processing (files and pixels), and the vision models.

## Request limits

- `core.uploads.UploadRateLimitMiddleware` counts every POST that carries
  files, passed the CSRF check and reached a view that takes files
  (`FILE_VIEWS`: posting, editing, the contact form, a reply) against
  `UPLOAD_POST_RATE_LIMIT` (60 an hour) per connection, in `process_view`
  before the view decodes a photo, whether the form is then accepted or
  not; over it, `templates/uploads_limited.html` with status 429. A post
  without a token, to an address that does not exist or to a view without
  files is not counted, so it cannot use up a connection's hour.
- `core.uploads.PhotoSizeLimitHandler`, first in `FILE_UPLOAD_HANDLERS`,
  passes a file on to Django's memory and temporary-file handlers only up
  to `PHOTO_MAX_BYTES`; past that it drops the rest and gives the form an
  empty stand-in with the size reached, so `reports/images.py` refuses it
  with its "too large" sentence. The rest of the body is still read.
- `DATA_UPLOAD_MAX_NUMBER_FILES` is `REPORT_MAX_PHOTOS + 1`; more files are
  Django's 400.
- Photos are checked one by one (size, minimum side, pixel count, allowed
  formats); JPEGs are decoded reduced through Pillow's `draft`.
- The reverse proxy in front of the app should cap request bodies at about
  `REPORT_MAX_PHOTOS x PHOTO_MAX_BYTES` plus margin (around 70 MB with the
  defaults; README, "Deploying behind a proxy").

## Addresses

Every id in an address goes through a path converter registered in
`core/converters.py` (Django's `register_converter`), which accepts only the
alphabet and length the code makes: `report_id` (10 characters of
`PUBLIC_ID_ALPHABET`), `conversation_id` and `subscription_id` (16), and
`message_id` (1 to 18 digits). Anything else, a NUL byte included, is a 404
before a query runs. Tokens stay `<str:...>`: they are compared as hashes
or signatures and never reach a query.
