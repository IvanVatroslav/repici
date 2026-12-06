# Intent

This is the first document behind all work on Repići. Read it before anything
else. Every brief to a builder or a reviewer starts by pointing here, and
every change is checked against it. When the owner says something new about
what the site is for, it is added here the same day, with the date and the
owner's own words.

## What the site is for

The owner, 6 December 2026: "intent je prvenstveno da bude uputa i mjesto za
ljude da se snađu oko nevolja oko ljubimaca i općenito da ljudi pomažu
međusobno, em s donacijama em s utočištima."

In plain words: Repići is where a person turns when something goes wrong with
a pet, and where people help each other. It has four jobs.

1. **A pet is lost or found: get it home.** Reports with a photo and a place,
   contact without showing anyone's details, sharing, alerts.
2. **A pet is hurt, poisoned or ill right now: say what to do this minute and
   lead to a vet who can be called now**, wherever in Croatia the person is.
   The owner: "hoću bazu veterinara i stranicu koja te prirodno i brzo navodi
   lako i jasno", "šta ako netko nije u Zagrebu?", and earlier: a search like
   "my cat is having tremors what do I do" that answers on the page and says
   which clinic to go to.
3. **Everyday questions, before there is trouble: what cats and dogs may and
   may not be given, and why.** The owner: "izbjegavaj davat pileće kosti
   mačkama jer ih može ozlijedit i zašto, i što im dat općenito, što da što
   ne, i za pse isto, što je ok što nije što vole".
4. **People help each other, with donations and with shelters.** What that
   covers beyond what exists today is an open question (below).

## Who it is built for

A person in a panic or in a hurry, on a phone, who has never seen the site.
They do not read a page, they look for the one thing to press. Everything is
judged from that person's seat, not from the code's.

## The tests every change must pass

1. **It leads.** From any page, count the taps to: post a report; the call
   button of the nearest vet; "what do I do now". A list the person has to
   search is not guidance. Where they stand decides what they see first.
2. **It is true.** Every sentence on the site is true and says how it is
   known: read by a vet, checked by phone, according to their own website,
   according to the Ministry's register, put together from the named sources.
   Never a stronger claim than the check that happened. No placeholder fact
   anywhere, the local preview and pictures included. The owner: "ako se
   usudiš napisat neku takvu lažnu ili neprovjerenu informaciju..." and
   "mogu pisati informacije pogotovo provjerene, ali ne piši da je veterinar
   pregledao kada nije".
3. **It fits the whole site.** A new part is designed together with the
   parts that exist: the same word for the same thing everywhere, links
   between the parts that belong together (first aid, vets, the guide,
   reports), nothing said twice. The owner: "naravno da bude smisleno s
   ostatkom stranice, imaj cijelu stranicu na umu."
4. **One place per function.** One language switch, one way to each page, no
   banner, the basics before secondary links, nothing that moves when the
   language changes. A page with nothing to show does not exist.
5. **Every step has a next-best path.** No location: choose a county. No
   JavaScript: plain links. No share sheet: copy the link. No vet nearby:
   say so and show the nearest ones with their distance.
6. **Privacy holds.** The exact pin, contact details, the microchip, the
   secret mark and a visitor's own location never become public or leave
   the browser without the person choosing it.
7. **It stays free and plain.** No ads, no accounts, non-commercial, built
   for a small number of visitors, cheap to run.

## How the parts fit

State on 6 December 2026. "Built" means covered by the BDD suite; nothing
has been seen on a real phone or a real server.

| Part | When a person needs it | State |
|---|---|---|
| Reports: lost, found, spotted, found dead | a pet is missing or was seen | built, Zagreb first |
| Contact through the site, sharing, poster, alerts, finds nearby | to bring owner and finder together | built |
| "Hitno": the nearest vet to call now | an emergency, anywhere in Croatia | planned; the database of places accepts drafts with their sources; the list is empty until the owner publishes |
| First aid and poisons | "what do I do this minute" | 42 drafts no vet has read; shown to visitors only after every line is compared with its source, with a label that says so (the owner's decision, 6 December 2026) |
| The guide: what they may and may not be given | everyday questions | not written yet |
| Shelters | a found animal with nowhere to go | one draft (the City of Zagreb's shelter); the places list has a kind for them |
| Donations | helping an animal or the site | a fundraiser link and an IBAN on a report (switched off, legal questions open); a page for supporting the site (off until set up) |

How they must connect, as each is built:

- A first-aid entry shows who to call on the same screen: the nearest vets,
  not a link to a list.
- A guide entry about something that is also a poison leads to its first-aid
  entry, and the first-aid search finds guide entries too.
- "Hitno" is in the header on every page. It and the first-aid pages share
  one block for the nearest vets.
- The first-aid entry for a found injured animal leads to posting a found
  report; a found report's "Što sada?" leads to vets (the microchip) and to
  shelters.
- A report that asks for help with a vet's bill is where donations between
  people belong, with the warning the site already shows.

## What the site is not

- Not a vet and not treatment: first aid until a vet is reached, and it says
  so.
- Not a shop, not a marketplace, not a social network.
- No chatbot for now (backlog). The search answers typed questions.

## Open questions for the owner

- "Utočišta": only registered shelters in the places list, or also people
  who offer a temporary home for a found animal, or associations that take
  animals in?
- "Donacije": only fundraisers on reports and support for the site, or also
  a place that lists animals or associations that need help?
- Lost-pet reports are Zagreb first while the vets database covers Croatia.
  Should reports open to the whole country too?

## How this document is kept

- It states intent, not status: what is built is in `CLAUDE.md` and
  `docs/NEXT.md`, decisions with their reasons are in `docs/DECISIONS.md`.
- The table above is corrected in the same change that makes it false.
- An answer to an open question moves it into the sections above, with the
  date and the owner's words.
