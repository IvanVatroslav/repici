# Next slices, in order

Each slice should ship with tests and keep the privacy test passing.

## 1. Contact through the site, with scam safeguards

- Relay form on the report page; messages stored in a `Message` table that
  references `Report` and the recipient `PosterContact` id, never an email.
  Delivery by email through the job queue; replies by a reply link with a
  per-thread token (no raw addresses exchanged).
- Only for reports whose poster gave `consent_contact`.
- Safeguards: a visible "never pay in advance, never share SMS codes" banner;
  block links, IBANs and phone numbers in first messages; ask finders of a
  lost pet to describe the `secret_mark` and show the owner the answer
  side by side; rate limits per IP and per report; a "report this message"
  button; honeypot and a time-to-submit check.
- Retention: delete messages and contact data 30 to 90 days after a report is
  resolved, expired or deleted (decide the number).

## 2. Poster and share image

- Printable A4 poster (HTML print stylesheet first, PDF later if needed) with
  the cover photo, type, short description, approximate area and a QR code to
  the report page. No phone number on the poster.
- 1080x1350 share image for social posts, plus "share" buttons with
  prewritten Croatian text. Open Graph tags on the report page.

## 3. Radius alerts

- `AlertSubscription`: email, geography point, radius (default 500 m for cats,
  about 2 km for dogs), species filter, double opt-in, one-click unsubscribe
  token, created/confirmed timestamps.
- On new report: job that finds subscriptions whose circle contains the
  report's public point and sends grouped emails. Web push later.

## 4. Cats-first 7-day search plan and nudges

- Shown right after posting a lost report: search 3 to 5 houses each way, at
  night, basements (podrumi) and garages, ask neighbours, humane traps, call
  the Dumovec shelter and check its found animals, chip scan.
- Separate dog plan.
- Nudges by email on days 1, 3, 7 and 30 (queue jobs with `delay_seconds`),
  each with "still missing? / found!" links that extend or resolve.

## 5. Static emergency page

- "Hitno": verified 0-24 vet numbers with click-to-call (phone-verify each
  one), "call before you go", red-flag checklist, poison do/don't, night
  surcharge note. No AI. Plain template, reviewed by a vet before launch.

## 6. Detect-crop-embed worker and look-alike matching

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
- Show matches only to the developer until a private evaluation set (50 to
  100 animals, cross-session photos) reaches an agreed Recall@10, then expose
  as "look-alikes nearby" to lost-report owners first.
