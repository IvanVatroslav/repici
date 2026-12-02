# Next slices, in order

Each slice ships with BDD scenarios (`bdd/features/`, Gherkin, run against
the live app with `make bdd`) for the behaviour it adds, and the whole suite
must pass. Never unit tests. If a slice adds a page, an email or a public
field, extend the privacy scenarios so the new output is checked too: no
public or participant page, GeoJSON or email may contain the other side's
email, phone or the secret mark.

## 1. Poster and share image (built, poster not printed yet)

Built on 2 December 2026 (`bdd/features/sharing.feature`): the printable A4
poster at `/oglas/<id>/plakat/` for active lost and found reports (HTML with
a print stylesheet, QR code to the report page, no phone number), Open Graph
tags on the report page, WhatsApp and Facebook links with prewritten Croatian
text. The poster has only been seen as a phone-size screenshot: nobody has
printed it or scanned its code with a phone yet.

Also built on 2 December 2026: the 1080x1350 share image at
`/oglas/<id>/slika.jpg` (`reports/share_card.py`), drawn with Pillow on
request from the `PublicReport` only: the cover photo cropped to fill the top
(never stretched), the type as a coloured word (plus the status once the
report is resolved or expired), the name or species, species and area, the
date, and the site name with the short report address on a butter panel.
Lexend comes from a TTF in `reports/fonts/` (Pillow cannot read woff2). It is
the report page's `og:image` (with width and height) and is offered as
"Preuzmi sliku za objavu" in "Pomozi proširiti vijest" on active reports.
Served with an ETag over everything drawn on it and `max-age=600`; nothing
is stored on disk, and each app process keeps recently drawn images in
memory for an hour (keyed by the ETag), so a link going round is drawn once.
Hidden and deleted reports answer 404.

Not verified: the image has been looked at only as files from the tour and a
local render, never posted to Facebook, Instagram or WhatsApp. Facebook and
WhatsApp crop portrait preview pictures, so link previews may show only the
middle of it. A report without a photo gets a text-only image, but the forms
never allow such a report, so that case has only been rendered locally, not
through the suite. Text-based privacy checks cannot read pixels: the image's
privacy rests on `share_card.py` reading only `PublicReport`.

Open questions for the owner:

- The image stays available while the report page is public (also resolved
  and expired, saying so), so earlier shares keep a picture; only active
  reports offer the download link.
- Should the preview use a landscape (1.91:1) image instead, keeping the
  1080x1350 one for downloads?

Still to do:

- Print the poster on paper and adjust the layout if it does not fill one A4
  page well.

## 2. Radius alerts (built, email only)

Built on 2 December 2026 (`alerts/`, `bdd/features/alerts.feature`, plus an
alert scenario and two pages in `privacy.feature`):

- `AlertSubscription`: email (as typed) and the hash of the normalised
  address, geography point, radius in metres (250 m, 500 m, 1 km, 2 km,
  5 km; the form preselects 500 m for cats only and 2 km when dogs are
  included), animals (cats, dogs, or both), language, consent time, created
  and confirmed timestamps, the confirmation token as a hash. `PendingAlert`
  holds reports waiting for a subscription's next email.
- Sign-up page `/obavijesti/` (map picker with the circle drawn, animals,
  distance, email, consent, honeypot), linked quietly from the home page and
  the list. One confirmation email; nothing else until its link is opened
  and confirmed with a button (GET only shows the page, because mail
  scanners open links). The response is the same whether or not the address
  is known. Limits per IP and per normalised address per day.
- Every newly posted report queues `alerts.match_report`: confirmed
  subscriptions whose circle contains the report's PUBLIC point and whose
  animals match, one per address, never the poster's own address. Emails
  are grouped like message notifications: at most one per subscription per
  `ALERT_MIN_INTERVAL_SECONDS`; reports no longer public and active when the
  email is built are left out.
- One-click stop link in every alert (signed, GET asks, POST deletes the
  row). Unconfirmed subscriptions are deleted after `ALERT_UNCONFIRMED_DAYS`.
  Admin: read-only list, search by address or hash, delete.

Not verified: alerts have only been seen in the BDD mail catcher with a
15-second interval, never in a real mailbox or with the real one-hour
interval; nobody has checked how they look in Gmail or on a phone. The
Croatian texts have not been read by a native speaker other than the
author. Alert emails carry the stop link as a `List-Unsubscribe` header
(checked in the mail catcher); whether Gmail or other apps show their own
"unsubscribe" for it has not been seen. There is no one-click
`List-Unsubscribe-Post` (RFC 8058), because the stop page needs a button
press.

Open questions for the owner:

- Reports about "other animals" never trigger alerts (the filter is cats,
  dogs, or both).
- An address with an unconfirmed subscription gets nothing more until it is
  confirmed or deleted (after 3 days), so a lost confirmation email means
  waiting. An address whose subscriptions are all confirmed can add another
  place; each place needs its own confirmation.
- The stop link never expires (it names one subscription, which is deleted
  when used).
- Web push later.

## 3. Cats-first 7-day search plan and nudges (built)

Built on 2 December 2026 (`bdd/features/search_plan.feature`, plus a reminder
scenario in `privacy.feature`):

- The owner of an active LOST cat or dog report sees a search plan
  (`reports/search_plan.py`, `reports/_search_plan.html`) on the report page
  right after posting (for the browser that owns it) and on the manage page.
  Cats: today, days 2 and 3, days 4 to 7, after the first week (nearby houses,
  basements and garages, neighbours, night with a torch, familiar smells,
  the Dumovec shelter, posters with a link to the poster page, chip scan,
  humane trap). Dogs: a shorter plan (search wide, do not chase, shelter and
  vets at once, posters). Found, spotted and "other animal" reports get no
  plan.
- Reminder emails 1, 3, 7 and 30 days after posting a lost report
  (`reports.send_nudge`, delays from `NUDGE_DELAYS_SECONDS`), each with the
  plan steps for that point and two signed links, "still looking" (extend)
  and "home" (resolve), that open a confirmation page; the POST changes the
  report. Sent only while the report is active and only to an address
  confirmed by opening the private link.

Not verified: the plan's wording has not been read by anyone who rescues
cats or by a vet; nobody has checked that "the Dumovec shelter" is how
Zagreb people would look it up. The reminders have only been seen in the
BDD mail catcher with delays of seconds, never with real day-long delays or
in a real mailbox. With `JOBS_RUN_INLINE=1` no reminders are queued at all.

Open questions for the owner:

- Reminders go only to confirmed addresses (the documented rule that nothing
  but the "report published" email goes to an unconfirmed address). An owner
  who manages the report only through the browser cookie gets none. Sending
  them unconfirmed instead is a one-line change in `reports/tasks.py`.
- Should the plan link to a list of 0-24 vets once slice 4 exists?

## 4. Static emergency page

- "Hitno": verified 0-24 vet numbers with click-to-call (phone-verify each
  one), "call before you go", red-flag checklist, poison do/don't, night
  surcharge note. No AI. Plain template, reviewed by a vet before launch.

## 5. Detect-crop-embed worker and look-alike matching

- Worker job per new photo: RF-DETR (Apache-2.0) crop of the animal, with a
  whole-image fallback; 512-d embedding with open-noodle pet-recognition-base
  (Apache-2.0) via ONNX on CPU; write `Photo.embedding`, model name and
  version.
- Candidate search: same species, opposite type (lost vs found/spotted),
  radius and date window prefilter on `public_location` and `event_at`, then
  pgvector cosine ranking; best score over photo pairs; skip pairs that share
  a `sha256`/near-identical `phash`.
- Fusion score (visual + attributes + geo decay + time decay) written to
  `MatchCandidate`, `scorer_version` set; dismissals already permanent.
- Scenarios: matching needs real photo pairs; generate look-alike and
  different-animal photos in the suite's helpers and assert on what a lost
  report's owner is shown, not on scores.
- Show matches only to the developer until a private evaluation set (50 to
  100 animals, cross-session photos) reaches an agreed Recall@10, then expose
  as "look-alikes nearby" to lost-report owners first.

## Follow-ups from the messaging slice

Smaller items noticed while building contact through the site; none blocks
the slices above.

- Tune `messaging/safety.py` `RISK_RULES` on real (moderated) messages, and
  consider holding the first message of a sender whose address is not yet
  confirmed if spam to posters becomes a problem.
- Decide whether a deleted report's conversations should really be kept for
  the retention period, or deleted at once with the report.
