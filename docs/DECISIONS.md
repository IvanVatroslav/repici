# Decisions and why

This records the decisions made before and during the first builds, with the
reasoning, so a new contributor does not have to rediscover them. It
summarises a research review done on 30 November 2026. Figures quoted here
come from that review and should be re-checked before being repeated in
public.

## What the product is for

Help lost pets in Zagreb get home, cats first. Later phases reuse the same
data model: an emergency "my pet is sick, what do I do" page, a found-stray
and foster-home flow, a vet price comparison, and adoption.

The site only introduces people to each other. It never places an animal and
never handles money.

## Lead with the search, not with the AI

The strongest evidence found was about how lost cats are actually recovered:
most are found close to where they went missing (the main study put three
quarters within about 500 m), mostly in the first week, and mostly by people
physically searching. So the features that matter most are a clear
"first 7 days" search plan shown right after posting, alerts to people
nearby, and a poster with a QR code. Photo matching helps only once there are
enough reports, and it should be presented as "look-alikes nearby" for a
person to check, never as "we found your pet".

## Borrow designs, write the code

Nothing existing was worth forking. The most complete open-source lost-pet
platform found is AGPL-licensed, requires accounts and shows contact details
openly. Its design ideas were reused; its code was not. Permissively licensed
projects were used as references for a crop-then-embed matching pipeline and
for posting without accounts. See `THIRD_PARTY_NOTICES.md`.

## Photo matching (not built yet)

- Detect and crop the animal first, then embed the crop, then search by
  similarity among reports of the same species nearby and close in time.
- Use openly licensed models only. The review's pick was a pet
  re-identification model published under Apache-2.0 with openly licensed
  training data, plus an Apache-2.0 detector. Models trained on
  research-only datasets were ruled out.
- Published accuracy figures come from clean benchmarks. Before showing
  matches to the public, build a small private test set of the same animals
  photographed on different days, including look-alikes, and measure how
  often the right animal is in the top ten.
- Embeddings live in a pgvector column. At this scale plain similarity search
  in Postgres is enough.

## Contact and scams

Documented scams against owners of lost pets include fake finders asking for
money, requests to read back an SMS code, and fake transport or vet fees. So:
contact goes through the site, neither side sees the other's address, links
and bank account numbers are blocked in messages, a warning is always shown,
risky wording gets an extra warning, and the owner can keep one identifying
detail private (the "secret mark") to test a finder with.

## Hosting plan (nothing is deployed yet)

The app is containers plus Postgres, so it can run anywhere. The planned
near-zero-cost setup, all in the EU:

1. Web app on a scale-to-zero container service.
2. Managed Postgres with PostGIS and pgvector on a free tier that sleeps when
   idle.
3. Photos in S3-compatible object storage pinned to the EU.
4. The photo-matching worker on the owner's always-on home machine, pulling
   jobs from the queue so no ports are open.
5. A transactional email provider, not chosen yet.

The fallback is one EU server running the same containers. Free tiers change,
so check current limits before setting any of this up.

## Build order

1. Lost, found and spotted reports with contact through the site (built).
2. A design pass and the form shortening (done 1 December 2026).
3. Poster and share image, radius alerts, the 7-day search plan and nudges.
4. A static emergency page with phone-verified 24/7 clinics and a red-flag
   checklist, no AI.
5. The matching worker and "look-alikes nearby".
6. Found-stray flow and foster signup.
7. A triage questionnaire, only after a veterinarian has reviewed it.
8. Vet prices, clinic-published prices only.
9. Adoption, built around what rescue associations need.

Partners are contacted after there is something to show, not before.

## Constraints from Croatian law that shape features

- A person who finds an animal has a duty to report it to the shelter within
  a few days, and free-roaming cats are meant to be sterilised and returned.
  The found-stray flow has to send people to the city shelter's line first.
- Diagnosis and prescribing are reserved for licensed veterinarians. The
  emergency page must stay at "how urgent is this" and "which clinic is
  open", never a diagnosis or a dose.

## Open questions that need a Croatian lawyer before those features launch

1. Whether an online triage guide counts as veterinary activity.
2. Whether clinic prices may be republished, and prices taken from invoices.
3. What consent and retention rules apply to passing adopter or foster
   details to rescue associations.
4. A read of the privacy page.

## Name and domain

The name is Repići. On 1 December 2026 the .hr registry search showed
`repici.hr` as not registered. The registry's rules on who may hold a name
directly under .hr, and the price, have not been checked.
