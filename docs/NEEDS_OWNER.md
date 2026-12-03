# Waiting for the owner

Things that were decided or left open while the owner was away. Nothing here
blocks the work that continues; each item says what was done in the meantime.
Newest section first. Remove an item once it is answered.

## New look after Petco Love Lost (3 December 2026): confirm or change

You approved the direction from the home page and the report page. These
were chosen for you while rolling it out to the rest:

1. **Typeface: Figtree** (SIL OFL) in place of Lexend, on the site and in
   the share image. Love Lost's own typeface is licensed and not used.
2. **Home page photo: a tabby on grass**, "Gaspard the too big cat" by Elsa
   Noblet, CC0 on Wikimedia Commons, mirrored so the cat sits on the right.
   Replace `static/img/hero-cat-800.jpg` and `-1600.jpg` with your own photo
   (a Zagreb cat would be better) whenever you have one.
3. **Colours:** violet `#5b2aa5` for actions, indigo `#23135c` for
   headings, lavender `#f3eefb` for tiles. Close to Love Lost's purple and
   navy on purpose, not identical.
4. **The home page buttons no longer carry a sentence each.** Only "Nestao
   mi je ljubimac", "Pronašao/la sam životinju" and "Vidio/la sam
   životinju" remain, as on Love Lost. The three sentences are still in the
   translation file, unused.
5. **WhatsApp and Facebook buttons use green and blue** like the networks'
   own; the poster and image buttons are outlined.
6. **Wide screens:** the report page shows photos beside the facts, and the
   list shows filters beside the results. On a phone the filters still come
   before the results, a whole screen of them; folding them away is not
   done.
7. **Not restyled:** the Django admin and the printed poster itself (black
   on white for cheap printers; only its screen chrome changed).

## Photo matching (slice 5, 2 December 2026): confirm or change

1. **Models: the ones the review named, no substitution.** RF-DETR Small
   (Apache-2.0) and open-noodle pet-recognition-base (Apache-2.0), both
   ONNX, about 460 MB, downloaded by `make models`, never committed. The
   RF-DETR ONNX file is a third-party export (open-noodle's, of the
   unmodified Roboflow weights), because Roboflow publishes none; the same
   account publishes AGPL code, which is not used. Details:
   `docs/DECISIONS.md`, `THIRD_PARTY_NOTICES.md`.
2. **Look-alikes are off for owners** (`MATCHES_VISIBLE_TO_OWNERS=0`).
   Turning them on in production waits for your evaluation set: 50 to 100
   animals, one folder each, photos from different days, then
   `manage.py evaluate_matching <folder>`. Tell me the Recall@10 you want.
3. **Threshold 0.4 photo similarity** (`MATCH_MIN_VISUAL`), radius 10 km,
   7 days before to 90 days after the loss, weights 70/10/10/10. Guesses
   from 19 public-domain photos of four cats; your set should replace them.
4. **Four public-domain (CC0) cat photos from Flickr are now in the
   repository** (`bdd/support/cc0/`, 470 KB) for the scenarios, because the
   real model cannot tell drawn animals apart. Sources in
   `THIRD_PARTY_NOTICES.md`.
5. **Only owners of lost reports** would see look-alikes; finders and
   spotters see nothing, and nobody gets a match email.
6. **"Not my animal" is final**, also when either side adds photos later.

## Decisions made without you (2 December 2026): confirm or change

1. **Contact form, same address from a new browser.** The message is dropped
   and the address gets a fresh link; the person retypes the message in the
   conversation. The page after sending is now "Provjeri e-poštu" for
   everyone. (`docs/ARCHITECTURE.md`, "Starting".)
2. **Who gets reminder emails.** Only owners who opened the private link from
   the first email. An owner who only uses the browser gets none. One
   condition in `reports/tasks.py` (`send_nudge`).
3. **Reminder links.** Signed, valid 60 days, can only extend or resolve that
   one report, cannot be revoked one by one.
4. **Search plan wording.** Written without a vet or a rescuer reading it.
   Names "sklonište Dumovec" with no phone number.
5. **Alerts, lost confirmation email.** Signing up again with an unconfirmed
   address sends nothing; the person waits up to 3 days.
6. **Alerts, stop links never expire.**
7. **Alerts never fire for "other animal" reports.**
8. **Share image stays available for resolved and expired reports** (it says
   so on the image). The link preview image is portrait, so some networks
   crop it.
9. **Over the limit, asking for a fresh conversation link shows "too many"**
   instead of a silent success.

## Open problems that need a product decision

1. **Lost-link form.** 3 requests per hour per address: up to 72 link emails
   a day to a poster, and each request kills their older links.
2. **Contact form, a finder's address from a stranger's browser.** Since the
   message is dropped and a fresh link is emailed (decision 1 above), anyone
   who knows a finder's address and the report can, by filling in the form
   with that address, (a) make the site email the finder "A new link to your
   conversation" and (b) rotate the finder's token, so every link in the
   finder's earlier emails stops working. The finder's browser cookie keeps
   working and the new email has a working link. Bounded by the daily limits
   (`CONTACT_START_EMAIL_LIMIT`, 5 per address, across all reports, and
   `CONTACT_START_IP_LIMIT`, 10 per connection, both per day). Each attempt also spends the
   finder's own daily allowance, so the stranger can stop the finder from
   starting a conversation about another report until the window ends. The
   stranger cannot read or add messages, learn the link, or learn whether the
   address wrote about the report (same page and same limits as a first
   message). Options: keep it; do not rotate (send the existing link, which
   needs storing it unhashed); or send a fresh link at most once a day per
   conversation. Nothing changed meanwhile.
3. **Confirmed alert subscriptions have no time limit.** Kept until the stop
   link is used.
4. **Messages to a poster are limited per IP only.** Many IPs can each start
   a conversation with one poster.

## Things only you can do

1. **Choose a LICENSE.**
2. **Legal read of the privacy page** (it now also covers alerts).
3. **Emergency vet page (slice 4):** needs phone-verified 0-24 numbers and a
   vet's review. Not started.
4. **Docker and CI:** there is no Docker on the Windows machine and GitHub
   Actions is forbidden for now, so neither has been run or fixed.
5. **Real-world checks nobody has done:** the site on a real phone; the
   poster printed on paper and its QR code scanned; the share image posted to
   a social network; any email in a real inbox; a native speaker's read of
   the new Croatian texts; a run on Linux.
6. **Photo matching (slice 5):** built, but needs your private evaluation
   photos (50 to 100 animals, photos from different days) before matches are
   shown to anyone; see the section at the top.
