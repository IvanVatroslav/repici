# Next slices, in order

Each slice ships with BDD scenarios (`bdd/features/`, Gherkin, run against
the live app with `make bdd`) for the behaviour it adds, and the whole suite
must pass. Never unit tests. If a slice adds a page, an email or a public
field, extend the privacy scenarios so the new output is checked too: no
public or participant page, GeoJSON or email may contain the other side's
email, phone or the secret mark.

## 1. Poster and share image

- Printable A4 poster (HTML print stylesheet first, PDF later if needed) with
  the cover photo, type, short description, approximate area and a QR code to
  the report page. No phone number on the poster: the QR code leads to the
  report page, whose contact form is the way to reach the owner.
- 1080x1350 share image for social posts, plus "share" buttons with
  prewritten Croatian text. Open Graph tags on the report page.

## 2. Radius alerts

- `AlertSubscription`: email, geography point, radius (default 500 m for cats,
  about 2 km for dogs), species filter, double opt-in, one-click unsubscribe
  token, created/confirmed timestamps.
- On new report: job that finds subscriptions whose circle contains the
  report's public point and sends grouped emails. Web push later.

## 3. Cats-first 7-day search plan and nudges

- Shown right after posting a lost report: search 3 to 5 houses each way, at
  night, basements (podrumi) and garages, ask neighbours, humane traps, call
  the Dumovec shelter and check its found animals, chip scan.
- Separate dog plan.
- Nudges by email on days 1, 3, 7 and 30 (queue jobs with `delay_seconds`),
  each with "still missing? / found!" links that extend or resolve.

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

- A recovery path for a sender who lost both the first email and the browser
  cookie (for example: include verified conversation links in the
  "lost link" email).
- Tune `messaging/safety.py` `RISK_RULES` on real (moderated) messages, and
  consider holding the first message of a sender whose address is not yet
  confirmed if spam to posters becomes a problem.
- Decide whether a deleted report's conversations should really be kept for
  the retention period, or deleted at once with the report.
