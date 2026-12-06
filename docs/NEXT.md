# Next slices, in order

Every numbered slice below is built and no next slice is chosen yet; each
keeps what it left open. Work built after them (nearby finds, districts,
message photos, report text rules, security headers, the 5 December
reviews) is logged in `CLAUDE.md`, "State of the project".

Each slice ships with BDD scenarios (`bdd/features/`, Gherkin, run against
the live app with `make bdd`) for the behaviour it adds, and the whole suite
must pass. Pure logic (values in, values out, no database) also gets unit
tests, run with `make test`. If a slice adds a page, an email or a public
field, extend the privacy scenarios so the new output is checked too: no
public or participant page, GeoJSON or email may contain the other side's
email, phone or the secret mark.

## 1. Poster and share image (built, poster not printed yet)

Built on 2 December 2026 (`bdd/features/sharing.feature`): the printable A4
poster at `/oglas/<id>/plakat/` for active lost and found reports (HTML with
a print stylesheet, QR code to the report page, the poster's number only
when ticked and confirmed), Open Graph
tags on the report page, WhatsApp and Facebook links with prewritten Croatian
text. The poster has only been seen as a phone-size screenshot: nobody has
printed it or scanned its code with a phone yet.

Also built on 2 December 2026: the 1080x1350 share image at
`/oglas/<id>/slika.jpg` (`reports/share_card.py`), drawn with Pillow on
request from the `PublicReport` only: the cover photo cropped to fill the top
(never stretched), the type as a coloured word (plus the status once the
report is resolved or expired), the name or species, species and area, the
date, and a solid violet band with the call to action, the site name and
the short report address.
Figtree comes from a TTF in `reports/fonts/` (Pillow cannot read woff2). It is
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
  report. Sent only while the report is active and only to a confirmed
  address (`docs/ARCHITECTURE.md`, "Confirming an address").

Not verified: the plan's wording has not been read by anyone who rescues
cats or by a vet; nobody has checked that "the Dumovec shelter" is how
Zagreb people would look it up. The reminders have only been seen in the
BDD mail catcher with delays of seconds, never with real day-long delays or
in a real mailbox. With `JOBS_RUN_INLINE=1` no reminders are queued at all.

Open questions for the owner:

- Reminders go only to confirmed addresses (the documented rule that an
  unconfirmed address gets the "report published" email and, since
  4 December 2026, one notice of a first message, nothing else). An owner
  who manages the report only through the browser cookie gets none. Sending
  them unconfirmed instead is a one-line change in `reports/tasks.py`.
- The plan's vet and shelter steps link to `/hitno/` while `PLACES_VISIBLE`
  is on. The reminder emails do not carry that link yet.

## 4. Emergency page and vets map (built, switched off)

Built on 4 December 2026 (`places/`, `docs/ARCHITECTURE.md` "Places"):
`/hitno/` and `/veterinari/` from a list staff keep in the admin, with
"open now" from structured hours, click-to-call, directions and "call
before you go". Off until `PLACES_VISIBLE=1`.

Left for later:

- The list is empty. The owner phones each place and enters it
  (`docs/NEEDS_OWNER.md`).
- A red-flag checklist and poison do/don't: only after a vet writes or
  reviews them.
- Slice C: OpenStreetMap pins for ordinary vets, after a legal read of the
  ODbL duties for a stored copy.
- A way for visitors to report a wrong number or wrong hours.
- A reminder to staff when a check is about to expire (today the admin
  list only shows it).

## 5. Detect-crop-embed worker and look-alike matching (built, switched off for owners)

Built on 2 December 2026 (`adapters/vision.py`, `reports/matching.py`,
`bdd/features/matching.feature`; details in `docs/ARCHITECTURE.md`, "Look-alike
matching"):

- Worker job per new photo (`reports.embed_photo`): RF-DETR Small crop of
  the cat or dog, whole photo when none is found; 512-d embedding with
  open-noodle pet-recognition-base; both ONNX on CPU through onnxruntime.
  Writes `Photo.embedding`, model name, version and `embedded_at`.
  Idempotent; deleted photos are skipped. `manage.py embed_photos` re-embeds
  stale or all photos. Weights: `make models` (about 460 MB, pinned
  revisions, SHA-256 checked on download and load), never in git.
- Candidate search both ways (lost against found and spotted, and back):
  same species, public points within 10 km, the other date 7 days before to
  90 days after the loss, pgvector cosine over photo pairs, best pair per
  report pair, same-picture pairs (hash or dHash) skipped, only active,
  publicly visible reports.
- One fusion formula (`matching.fuse`, `scorer_version` "fusion-1"), kept
  only when the photo similarity is at least 0.4. Dismissals are permanent,
  also against new photos on either side.
- "Slični oglasi u blizini" on the manage page of an active lost report:
  public cards, "Ovo nije moja životinja", honest wording, a "still
  comparing" notice. Behind `MATCHES_VISIBLE_TO_OWNERS` (off by default; on
  in the BDD main instance, off in its second instance). Staff see all
  candidates with scores in the admin.
- `manage.py evaluate_matching <folder>` prints Recall@1/5/10 for the
  owner's evaluation set.
- Scenarios (12, about 30 seconds) with four public-domain cat photos (see
  `THIRD_PARTY_NOTICES.md`), since drawn animals did not work with the real
  model (`docs/DECISIONS.md`).

Not verified: the models have only been run on the development laptop
(Windows, CPU), never in the Linux container or on the planned home
worker. The threshold 0.4 and the fusion weights come from 19 photos of four
cats; nobody has measured Recall@10 on a real evaluation set. Whether the
detector finds cats in typical night, blurry or partly hidden photos from
Zagreb streets is unknown. Dogs have not been tried at all, beyond the
dog report that is never compared with a cat. The look-alike section has
only been seen as a phone-size screenshot.

Open questions for the owner:

- When to switch `MATCHES_VISIBLE_TO_OWNERS` on: after `evaluate_matching`
  on 50 to 100 animals reaches an agreed Recall@10, and with what threshold.
- Should found and spotted posters also see possible lost owners later, and
  should matches ever be emailed? Neither is built.

Still to do:

- The owner's evaluation set, then tuning `MATCH_MIN_VISUAL`, the radius,
  the date window and the weights.
- If a second model must coexist, move embeddings to a `PhotoEmbedding`
  table (see the data model note in `docs/ARCHITECTURE.md`).

## 6. Video and fundraiser links, donation IBAN (built, fundraising switched off)

Built on 4 December 2026 (`reports/links.py`, `bdd/features/links.feature`,
plus a scenario in `privacy.feature`; details in `docs/ARCHITECTURE.md`,
"Video and fundraiser links"): one optional video link per report
(Instagram, TikTok, YouTube, Facebook) and, on lost and found reports
behind `FUNDRAISING` (off by default), one optional fundraiser link and a
Croatian IBAN with the account holder's name. Links are checked by fixed
rules, stored without tracking codes and never fetched; the video's player
loads only when the visitor presses the button; the IBAN must pass the
mod-97 check and is shown grouped in fours with a copy button.

Not verified: no player has been seen playing a real video on this site
(the suite blocks every outside request). The Instagram and Facebook embed
addresses are not in those providers' current documentation; they answered
a live request once. Facebook reels are shown as plain links because
nobody checked whether the video plugin plays them. The look has only been
seen in the scenarios' headless browser, not on a phone.

Open questions for the owner: see `docs/NEEDS_OWNER.md` (accepted sites,
one link each, fundraiser hosts and switch, the warning text, the IBAN
rules, and the legal questions about
publishing IBANs and collecting donations).

Still to do:

- Open a report with each kind of video in a real browser and press play.
- Decide how fundraiser links and IBANs are checked, and settle the legal
  questions, before switching fundraising on.

## 7. Flagging a report (built)

Built on 4 December 2026 (`flags/`, `bdd/features/flags.feature`): the
"Sumnjiv oglas? Javi nam" link on every report page, a form with three
reasons and an optional note, automatic "being checked" after open flags
from `FLAGS_TO_HIDE` (3) networks, the moderators' list with "hide" and
"keep" actions, retention, and higher limits per connection. Rules and
reasons: `docs/ARCHITECTURE.md` and `docs/DECISIONS.md`, "Flagging a
report".

Not built: an email to moderators about flags (since 5 December 2026 the
admin's front page counts them), flagging from a card or the list. Built
on 5 December 2026: an email to a confirmed poster when their report is
being checked, hidden or kept.
Owner items: `docs/NEEDS_OWNER.md`.

## Follow-ups from the 4 December 2026 reviews

- Keep the chosen photos when the posting form comes back with an error
  (today the form says "Fotografije treba dodati ponovno"). This needs the
  uploads stored for a short time under a signed token, and cleaned up.
- Done on 4 December 2026: the visual pass after the design review (brand
  mark, current section, footer, folded filters, map legend, one lavender
  tile and one filled button per page; `CLAUDE.md`, "Design"). Still to
  do: replace the home photo (chickens behind the cat, `docs/NEEDS_OWNER.md`).

## Follow-ups from the messaging slice

Smaller items noticed while building contact through the site; none blocks
the slices above.

- Tune `messaging/safety.py` `RISK_RULES` on real (moderated) messages, and
  consider holding the first message of a sender whose address is not yet
  confirmed if spam to posters becomes a problem.
- Decide whether a deleted report's conversations should really be kept for
  the retention period, or deleted at once with the report.

## Asked for by the owner on 5 December 2026

- An "about" page: what the site is for, that the important things stay
  free, no ads. Built (`/o-nama/`, footer "O nama"). Left open: the owner's
  reading of the promise and the Croatian text (`docs/NEEDS_OWNER.md`).
  Naming the owner is in the backlog below.
- A page for donations towards the hosting and the owner's costs. Built
  (`/podrzi/`), hidden until `DONATION_URL` or `DONATION_IBAN` with
  `DONATION_RECIPIENT` is set. Left open: which donation route to set up,
  after the research into Croatian tax rules, and whether to publish the
  yearly costs and donations.
- The site in Croatian and English. The owner's answer of 5 December
  2026: the whole site (every page, form, email, poster and share image,
  with a language switch), as a slice of its own after the two pages
  above. Built in slices on 5 December 2026 (`docs/ARCHITECTURE.md`,
  "Languages"): the `/en/` addresses, the switch (one, in the header, since the owner's
  decision of 5 December 2026, evening),
  alternates, dates and the catalogues (slice 0); every email in the
  recipient's language (B); sharing, the poster, the images and the link
  preview in English, with the Croatian set offered first on English pages
  (C); the text rules in English (D); the English copy of every page, the
  English privacy page and the failure page in both languages (E); the
  English journey and the crawl over the English pages and emails
  (`bdd/features/english.feature`, F). Left open: no native British
  speaker has read the English, and no English page, share text, image or
  poster has been seen on a real phone or in a real app; the English
  wording choices for the owner are in `docs/NEEDS_OWNER.md`.
- Whether a grant (the EU, Croatia, a foundation) or free hosting can cover
  the running costs. Researched on 5 December 2026; the report went to the
  owner and is not in the repository. What it leaves the owner to decide is
  in `docs/NEEDS_OWNER.md`.

## Approved by the owner on 5 December 2026, in this order

The owner asked what the site was missing and approved these. None is
built unless its line says so.

1. An email to the moderator when something waits for them (a report held
   for review, a reported conversation, a held message), error alerts, a
   backup of the database and the photos, and a health address for an
   uptime check. Built on 5 December 2026, except the backups, which wait
   for the choice of server: `OPERATOR_EMAIL`, "Čeka te odluka", error
   alerts and `/stanje-sustava/` (`docs/ARCHITECTURE.md`, "Telling the
   person who runs the site"). Not yet set up: an outside uptime checker
   that calls the health address.
2. A sitemap and a robots file, with only active reports open to search
   engines, and a count of pets that got home. Built on 5 December 2026
   (`docs/ARCHITECTURE.md`, "Search engines and the count of pets home");
   never seen by a real search engine.
3. The English version (above).
4. A report for an animal found dead, so an owner can stop searching.
   Needs care with photos, wording, cards and emails. Built on 5 December
   2026 (`docs/ARCHITECTURE.md`, "Animals no longer alive"): a tick on
   found and spotted reports, its photos only behind a press on its page,
   no poster, and an owner's ending "found, but no longer alive". Never
   seen on a phone or by a person in grief; the Croatian sentences wait
   for the owner's read (`docs/NEEDS_OWNER.md`).
5. A first-aid page (the owner's idea of 5 December 2026, evening): what
   to do in the first minutes when a pet is hurt or poisoned or when
   someone finds an injured animal, what never to do, and the common
   poisons (chocolate, minoxidil on cats and the like), always pointing to
   a vet. Built on 5 December 2026 and switched off (`FIRST_AID_VISIBLE`,
   `docs/ARCHITECTURE.md`, "First aid and poisons"), with unpublished
   drafts waiting for a vet's read. The owner's choice of 5 December 2026: entries we
   write and keep ourselves and add to over time, each with its own
   address, and a fast search that finds an entry by its words and by
   the words people type for it. Every entry needs a source from a
   veterinary body, and a vet's read before it is shown
   (`docs/NEEDS_OWNER.md`). The question box or chatbot is in the
   backlog below.

Not code, the owner's own: one real run on a server with a real mailbox
and a real phone, and finding the first reports (the city shelter, vets,
the people who run the Facebook groups).

## Left open by the design review of 6 December 2026

A design reviewer looked at Hitno, the vets pages, first aid and the food
guide in a real Chrome (320 to 1280 px, both languages, first aid and the
guide as staff with every draft). These were seen and are not built:

Before first aid and the food guide are shown to visitors:

1. The search ranks badly for whole sentences. "dog is vomiting" shows
   "Cat grass (Safe)" first on both lists and does not find the bloat
   entry, which "pas povraća" finds first; "cat not breathing" shows "Cat
   grass" third; "snake bit my dog" shows "Alcohol and raw dough" second;
   "pas povraća" shows broccoli and carrot second and third. Earlier
   looks: "smije" matches "zmije", and a "can ... eat" question should
   favour the guide. A safe food must never stand above an emergency
   entry for a symptom.
2. Sources show the host name only, so one entry lists "cats.org.uk"
   three times and "pdsa.org.uk" three times with nothing to tell them
   apart.
3. On the first-aid list the search field starts at 790 px on a 375x800
   phone (466 px on the guide's list).
4. After its button is pressed, the first-aid entry's vet tile is 1028 to
   1140 px tall with three places and moves "Učini" down by 768 px at
   375 px.

Polish on the vets pages:

5. A county with six vets shows five and a "Prikaži još" for the sixth.
6. Each place says to call first three times (the hours line, the button,
   the known line) under a tile that says it too.
7. On a phone, while "Hitno" is in the header, the map page marks no
   header item ("Karta" is not shown there).
8. The staff band starts on the header's edge with no gap.
9. Many pins of one town overlap at the map's first zoom: 52 of Grad
   Zagreb's 57. Grouping pins needs a library, the owner's call.
10. On `/hitno/` with results, the register's credit stands between the
    list and the call-first tile, and the "Otvoreno i zatvoreno računamo
    za" line is about 2000 px under the "otvoreno sada" lines it explains
    (375 px). The line belongs right after the list and the credit at the
    page's end.
11. After "Prikaži još" the list is not in plain distance order, because
    places known to be closed come last within each group shown at once
    (a place 1.6 km away after ones 2.5 km away). It is the written rule;
    a reader may take it for a mistake.

## Backlog (ideas, not started)

- A question box or chatbot on the first-aid page that takes a whole
  sentence ("my cat is having tremors, what do I do") and answers with
  what to do and which clinic to go to (the owner's idea of 5 December
  2026, set aside by the owner the same evening). If it is built, it only
  picks from the vet-read entries and the vets on duty and never writes
  advice of its own. The choice left open: a small language model on our
  own server, or an outside AI service that only picks entries (the
  sentence leaves the site; a key, a spending cap and a line on the
  privacy page).

- Who runs the site, by name or as a legal entity, on the privacy and
  about pages. The GDPR (Article 13) asks a site to say who is responsible
  for the data. The owner is not sure about giving a name (5 December
  2026) and set it aside; it belongs with the legal read of the privacy
  page and with the choice of founding an association.

- A social page where people share pictures of their pets (the owner's
  idea of 5 December 2026, set aside by the owner for now). Nothing is
  designed. It would be the first public content that is not a report, so
  it needs its own moderation, photo rules and privacy scenarios.
