# Waiting for the owner

Things that were decided or left open while the owner was away. Nothing here
blocks the work that continues; each item says what was done in the meantime.
Newest section first. Remove an item once it is answered.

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
2. **Confirmed alert subscriptions have no time limit.** Kept until the stop
   link is used.
3. **Messages to a poster are limited per IP only.** Many IPs can each start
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
6. **Photo matching (slice 5):** needs your private evaluation photos (50 to
   100 animals, photos from different days) before matches are shown to
   anyone. The pipeline is being built without them.
