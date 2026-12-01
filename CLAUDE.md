# Repići: working notes for Claude

Repići ("little tails") is a free website for Zagreb, Croatia that helps lost
pets get home. Cats come first, dogs are included. People post lost, found or
spotted reports with photos and a map pin, with no accounts, and a finder and
an owner can write to each other through the site without seeing each other's
contact details.

Read `README.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md` and
`docs/NEXT.md` before changing anything.

## The owner's rules (do not bend these)

1. **Tests are BDD against the live app, or nothing.** The only tests in this
   repository are the Gherkin scenarios in `bdd/features/`, run through a real
   browser against the really running app with `make bdd`. Never write
   unit-style tests, never add pytest or unittest, never use Django's test
   client, and never make the BDD steps import the app's code or read its
   database. Every new behaviour ships with scenarios, and the whole suite
   must pass.
2. **Ask before assuming.** If it is unclear what a task involves or which
   deliverable is wanted, ask first.
3. **Pick tools on their merits**, not on what the owner already knows.
4. **Say what is true.** Report what was actually run and what was not. The
   containers and CI have never been run; do not describe them as working
   until they have been.

## Commands

```sh
make venv            # create .venv and install dependencies
make bdd-install     # install the BDD suite's dependencies
make run             # web server (needs DATABASE_URL)
make worker          # background worker
make bdd             # the whole BDD suite against a freshly started app
make bdd-tour        # phone-size screenshots of the main pages
make lint            # ruff check and format check
make check           # Django checks and migration check
```

`make bdd` needs Postgres with PostGIS and pgvector already running and a
`DATABASE_URL` that may create the `pet_bdd` database. It drops and recreates
that database on every run.

## Decisions that are settled

- Python, Django, Postgres with PostGIS and pgvector, server-rendered
  templates with a little JavaScript. Everything in containers.
- Every outside service sits behind `adapters/` (storage, email, maps) or
  `jobs/` (the Postgres-backed queue). No vendor SDK calls anywhere else.
- No user accounts. Ownership is an emailed private link plus a signed cookie.
- Email is required on every report. Agreeing to be contacted is required for
  lost and found reports and optional for spotted ones.
- The exact map pin, the poster's email and phone, the microchip number, the
  secret mark and the photo's own GPS are private. Public pages get only
  `reports.public.PublicReport` objects and a pin snapped to about 150 m.
  This privacy boundary is the most important property of the codebase. If
  you add a page, an email or a public field, extend `bdd/features/privacy.feature`.
- The UI is Croatian, informal "ti", through Django's translation system with
  English source strings. Code, comments, commits and docs are in English.
- The product name comes only from the `SITE_NAME` setting.
- Do not copy code from AGPL projects or from projects with no license. See
  `THIRD_PARTY_NOTICES.md`.

## State of the project

Built and covered by BDD scenarios: posting the three report types, managing
a report without an account, photo upload rules including HEIC, browsing with
filters and a map, contact through the site with scam safeguards, moderation
in the Django admin, expiry and data retention.

Known problems, most important first:

1. **The interface is unstyled scaffolding.** It works on a phone but has had
   no design work. It needs a real design pass before anyone sees it.
2. The lost-pet form is about five screens long on a phone. Cut it to photos,
   place, time and email, and put the rest behind "add more details".
3. The "required" star renders on its own line under several labels.
4. The report page lists every unknown field as "Ne znam". Hide those rows.
5. Anyone who knows a finder's email can add a message to that finder's
   conversation through the public contact form. The message is labelled, but
   it is a hole.
6. A finder who loses the first email and clears their browser cannot get
   back into a conversation until the owner replies.
7. The Dockerfile, `docker-compose.yml` and the CI workflow have never been
   run.
8. The privacy page is a draft and needs a legal read.
9. No LICENSE file has been chosen yet.

What comes next is in `docs/NEXT.md`.
