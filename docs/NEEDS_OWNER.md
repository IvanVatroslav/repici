# Waiting for the owner

Things that were decided or left open while the owner was away. Nothing here
blocks the work that continues; each item says what was done in the meantime.
Newest section first. Remove an item once it is answered.

## Hitno (6 December 2026): read the new Croatian, decisions to confirm

Built: `/hitno/` finds the nearest vets in the visitor's browser, or by
county without a position; "Hitno" in the header (`docs/DECISIONS.md`,
"Hitno").

1. **"U mojoj blizini" on the list of reports sends where a person is.**
   It puts the position, to five decimals (about a metre), in the page's
   address, so our server receives it and the browser's history keeps it
   (`static/js/near-filter.js`). Hitno does the opposite. The privacy page
   now says so in one sentence. Should that filter work in the browser
   too, or at least round the position to a few hundred metres? Nothing
   was changed.
2. **The new Croatian sentences** (the page, the first-aid tile, the
   privacy page's "Tvoj položaj") were written by an AI builder and read
   by no native speaker.
3. Never seen: a real phone, a real GPS fix indoors (the 8-second wait is
   a guess), iOS Safari's prompt, an app's own browser (Facebook and
   Instagram often refuse the position; the page then offers counties).
4. **A place known to be open comes first only within 30 km** (the
   orchestrator's decision, the number is a guess). A design reviewer saw
   the filled "Nazovi" call a Zagreb clinic 144 km away from Gospić, with
   the Gospić practice 0.5 km away third. Now the nearest place is first
   unless an open one is within 30 km in a straight line, and the nearest
   open place anywhere shows once after the first five. Say if 30 km is
   wrong.
5. **What the site says it is for.** The about page's first sentence and
   the page description still say Zagreb; the footer now says pets in
   trouble ("Besplatna, nekomercijalna stranica za ljubimce u nevolji.",
   the orchestrator's wording, because the old sentence stood under vets
   in Lika). Your own words decide all three.
6. **What "Hitno" in the header costs.** While the vets pages are shown,
   "Karta" is not in the header below 768 px (the map is reached from the
   switch on the list of reports), the site's name shows from 360 px
   instead of 340 px, and the full "Objavi oglas" from 400 px. In English
   the item is "Urgent". The home page's line now says "Najbliži
   veterinari", because the page does not know who is on duty.
7. **Three register numbers carry another county's area code.** Of 442
   register drafts with a fixed-line number: BOSGEN d.o.o. (Branimirova
   65, Zagreb, 031 859 056, Osijek's code), ISTRAVET (Draga 8, Kutjevo,
   052 452 976, Istria's code) and VETERINARSKA AMBULANTA PAG d.o.o.
   (Obilaznica 86, Novalja, 023 600 438, Zadar's code, which may be right
   on Pag). They are as the register wrote them. Call before publishing
   any of the three: from one point in the centre of Zagreb BOSGEN was
   among the five nearest.
8. **The faculty hospital would lead the list in Zagreb.** As drafted
   (0-24), it is the first "open now" place with the filled "Nazovi 01
   2390 111", and its own page says the emergency staff do not answer
   calls (item 1 of the register section below). Settle that before
   publishing it.
9. A design reviewer's other findings, seen and not built, are in
   `docs/NEXT.md`, "Left open by the design review of 6 December 2026".

## The sources' terms of use (6 December 2026): six letters for you to send

The first-aid drafts and the food guide were written by an AI builder from
the pages of other sites, in our own words, each entry naming its pages.
The sites' terms were read only afterwards (their words are in
`.dev/evidence/sources-terms.md` on your machine). No lawyer has read them.

You decided on 6 December 2026 ("Traži dopuštenje"): ask for permission
and show nothing until the answers come. With that, the orchestrator
stopped using the sources whose terms forbid automated tools, and told you
so the same day; you did not decide that part. vcahospitals.com,
merckvetmanual.com (and msdvetmanual.com), aspca.org and esccap.org are
withdrawn (`docs/DECISIONS.md`, "Sources that forbid automated tools are
not used"). ESCCAP's terms, read that day, forbid gathering the site's
content by any manual or automatic device without written consent. RSPCA's
terms, also read that day, forbid reproduction without written permission
and do not mention automated tools; it is no longer a source.

The sources that stay, pending the answers: pdsa.org.uk, cats.org.uk,
dogstrust.org.uk and icatcare.org (they forbid reuse without permission
and do not mention automated tools), fda.gov (public domain),
vet.cornell.edu and petpoisonhelpline.com (no terms page found), and
zakon.hr. Nothing of either part is shown to visitors
(`FIRST_AID_VISIBLE=0`, no entry published).

1. **Send the letters.** Six drafts in English are on your machine, in the
   file permission-letters.md of the folder .dev/letters (not in the
   repository): PDSA, Cats Protection, Dogs Trust and International Cat
   Care, whose terms ask for written permission, and Pet Poison Helpline
   and Cornell, where no terms page was found. Each lists the pages of
   theirs that the entries rest on. Read each one first: it speaks in your
   name and says that an AI assistant wrote the entries and that no vet
   has read them. No letter has been sent.
2. **The first-aid drafts on GitHub meanwhile.** `firstaid/data/drafts.json`
   is public as a data file the site does not show. Since 6 December 2026
   it names only the sources that stay; the versions before that, which
   named the withdrawn ones, remain in the repository's history. The
   letters offer to take out what rests on a source's pages if it asks.
   Removing the file, or its history, is yours to ask for.

## Vets from the Ministry's registers (6 December 2026): call, then publish

`places/data/register-drafts.json` holds 464 vets from the Ministry of
Agriculture's registers (`places/data/REGISTER.md`), all unpublished. To
load them: `python manage.py load_places --file
places/data/register-drafts.json`. In the admin, "Veterinari i skloništa"
filters them by county and by "kako je poznato", and "Objavi odabrana
mjesta" publishes the selected ones that have a point and skips the rest,
saying why (95 have no point). A published one says "Prema Upisniku
Ministarstva poljoprivrede, preuzeto 6. 12. 2026. Nazovi prije dolaska."
Nobody has phoned any of them, and the register gives no hours.

1. **Calls for the 21 Zagreb drafts**, from the reviewer's list, most
   dangerous first:
   - Veterinarski fakultet: is the emergency reception really walk-in
     0-24 (now `is_round_the_clock` true)? Its phone `+385 1 2390 111` is
     the switchboard, and the page says the emergency staff do not answer
     calls. Write a public note ("come in without calling, entrance from
     Ulica Charlesa Darwina") or drop the number. The page's words are in
     the draft's `source_note`.
   - Buba clinic: the phone is now the clinic's `+385 1 2310 537`; the 060
     duty line (nights, weekends, holidays) is in `source_note`. Should the
     duty line go in a public note?
   - Dumovec: the stored hours are winter visiting hours; the phone is the
     Infocentar line, whose hours differ.
   - Vet-svijet: an undated notice says it is shut at weekends during
     holidays; the Saturday row may be wrong.
   - Sesvete (both): the .com pages could not be read; Mala ambulanta's
     hours rest on a page from 2008.
   - Points: Dumovec and Ambulanta Sesvete are 202 m and 233 m from the
     register's points; the faculty's point is on Heinzelova, its emergency
     entrance on Darwinova. Five drafts (Dubrava, Fabela, Nera, Vet-iva,
     LunimirVet) now have the register's point, marked in `source_note`;
     Nera's is given for "151a", the site says 149.
   - Numbers the register and the sites disagree on (Vet-iva, LunimirVet,
     DON, Vet-svijet, Fabela, Dubrava, Špansko): which ones are answered?
   - Vet-point and Buba ambulanta once had other addresses; Klinika
     Kreszinger joined Buba (its register row has a note).
2. **Names in capitals.** Many names and addresses are written in capitals
   ("VETERINARSKA STANICA VARAŽDIN d.o.o.", "TRG IVANA PERKOVCA 24"). The
   page shows them as the register wrote them and says so. Keep, or let
   staff retype them when they call (then the note "as the register wrote
   them" is still true only for the others)?
3. **"Službe" left out.** The register of veterinary services (70 rows) was
   not converted: nobody has checked what they are (one row is the Zagreb
   zoo's veterinary service at Dumovec). Include any of them?
4. **Farm-animal practices.** Only "prakse" have a type in the register;
   ambulante, stanice, klinike and bolnice do not say whether they treat
   pets. Some on the list may treat only farm animals. Ask when you call.
5. **One row left unmatched.** Prakse row 166 (Br. 863) has the address of
   Veterina Branimir Prečko and the phone of Vet-point. It is neither a
   new place nor a source of either draft until you say which it is.
6. **35 rows without a usable number** (no phone, or digits that are not a
   whole number) are left out; the converter's output lists them.
7. **Publish at most a county until "Hitno" is rebuilt.** `/hitno/` and
   `/veterinari/` show every published place on one page: with 63 places
   published on a private instance (Grad Zagreb and Ličko-senjska, through
   the admin's action), the page was 25,000 px tall on a 375 px phone. The
   page that leads to the nearest places and a county choice is the next
   build.

## What already exists in Croatia (6 December 2026): two questions

A planner looked for similar services that day. Front pages only, most
through a fetch tool that summarises; only the law was read as raw text.
Not read: Facebook groups, Njuškalo, the subpages of ŠAPICE.HR, the by-laws.

- Lost and found exists: vratisekuci.com (free, map, sightings, QR poster,
  email notices; its page names one private person behind it),
  izgubljenpas.com (free, no ads, alerts by area), nestaopas.com (dogs).
- sapice.hr comes closest to several jobs in one: adoption search, lost
  and found, pages for associations, donations, a guide to safe food.
  Operator not named, sponsorship packages offered.
- Not found: a current page for an emergency with the nearest vet to call,
  first aid for owners in Croatian, and a place where private people offer
  or look for a home for an animal.

1. The lost and found sites: leave them alone, link to them from a report
   ("post it there too"), or write to the people behind them? Nothing on
   the site mentions them until you decide.
2. Homes and the law (Zakon o zaštiti životinja, NN 102/17, 32/19, 78/24):
   Art. 66(3) asks anyone who houses abandoned or lost dogs for rehoming to
   meet the conditions of Art. 61 (Art. 61 itself was not read); Art. 74(3)
   asks an ad for a dog "u svrhu prodaje ili promjene vlasništva" to give
   the microchip numbers of the dog and its mother; Art. 55(1) asks the
   same Art. 61 conditions of a keeper of more than nine dogs or cats older
   than six months kept for rehoming. Cats first and dogs after a lawyer's
   read, or both at once? Nothing of homes is built.

## The about page in your words (6 December 2026): read it as your statement

From your words of 6 December 2026 ("da nemam namjeru monetizirati ovo
..."), the about page `/o-nama/` now speaks as you, in the first person,
and the Croatian does not show your gender. Please read it as your own
statement and say what to change. Nothing else was added to it.

1. After the first paragraph: "Ovu stranicu gradim iz jedne želje:
   pomoći životinjama što više mogu. Ne namjeravam na njoj zarađivati."
   ("I build this site out of one wish: to help animals as much as I can.
   I do not intend to make money from it.")
2. "Tko stoji iza stranice": "Iza stranice nema ni tvrtke ni udruge.
   Gradim je i vodim kao privatna osoba." ("There is no company and no
   association behind the site. I build and run it as a private person.")
3. "Što košta": "Stranica košta: poslužitelj, domena i slanje e-mailova.
   To plaćam iz svog džepa." and "Ako stranica jednog dana naraste toliko
   da to više ne mogu, zamolit ću za donacije ili potražiti drugi način da
   se plate poslužitelji. Zarada nije cilj." ("Running the site costs
   money: a server, a domain and sending email. I pay for them myself."
   and "If the site ever grows so much that I cannot, I will ask for
   donations or find another way to pay for the servers. Making money is
   not the aim.")

The support page (`/podrzi/`, hidden until set up) said donations also
pay for "vrijeme osobe koja je vodi". It now says only: "Stranica je
besplatna i nema reklama. Donacije plaćaju samo poslužitelj, domenu i
slanje e-mailova." ("The site is free and has no ads. Donations pay only
for the server, the domain and sending email.")

The tile ("Besplatno, i tako ostaje"), the privacy line and "Piši nam"
still say "we" ("Ako ikad dodamo", "Što o tebi čuvamo"); they were left
as they are.

## Intent (6 December 2026): two questions

The intent is the short section at the top of `CLAUDE.md`. It leaves two
things open. Nothing was built on a guess for either.

1. "Donacije": only a fundraiser on a report and support for the site (both
   built, both switched off), or also a place that lists animals or
   associations that need help?
2. Reports are Zagreb first, while the vets database covers Croatia. Should
   reports open to the whole country too?

Answered the same day: homes. People who have room, for good or for a
while, and people looking for a place for an animal are to find each other
on the site. Nothing of it is built or planned yet; a plan comes after the
survey of what already exists in Croatia.

## First aid for staff, and no empty section (6 December 2026): read the new Croatian

Built from your decisions of 6 December 2026. Visitors get no first-aid
page and no link to one until `FIRST_AID_VISIBLE=1` and an entry is
published (in English only once an entry has English text). Signed in to
the admin, you can open `/prva-pomoc/` and every draft on the real pages,
whatever the switch says, under a red band; a draft shows no "read by a
vet" line. To look: run `python manage.py load_first_aid`, sign in at
`/admin/`, then open `/prva-pomoc/`. Please read the new Croatian as a
native speaker:

1. On a draft: "Samo za osoblje: nacrt. Veterinar ovo nije pročitao.
   Posjetitelji ne vide ovu stranicu."
2. On the list: "Samo za osoblje: popis pokazuje i nacrte koje veterinar
   nije pročitao. Posjetitelji ih ne vide."
3. While visitors get a 404: "Prva pomoć je za posjetitelje isključena."
4. The chip on a draft's row: "Nacrt".

## Third design review (5 December 2026): read two labels

Two pill labels took two lines on a phone. They are shorter now, and the
rest of the sentence moved to a line under the button. Please read them as
a native speaker; the second is read by someone whose pet died.

1. The page that asks how the search ended, a lost report's way of ending
   with a dead animal. Button: "Ljubimac više nije živ" ("My pet is no
   longer alive"). The line under it now starts "Tvoj ljubimac je
   pronađen, ali više nije živ." ("Your pet was found, but is no longer
   alive.") before the sentence that was already there. Before: one
   button, "Ljubimac je pronađen, ali više nije živ".
2. The manage page of a report that came home. Button: "Ponovno aktiviraj
   oglas" ("Make the report active again"), the same as after any other
   ending, with "Ako ipak nije kod kuće." ("If it is not home after
   all.") under it. Before: "Ipak nije kod kuće: ponovno aktiviraj oglas".

## Second design review (5 December 2026): one question for you

A design reviewer used the site in a browser after the layout fixes, in
both languages from 320 to 1440 px. The header and footer did not move on
any page when the language was switched.

1. **Switching language on a half-filled form empties it.** Someone who
   has typed an address and ticked the animal on the posting form, then
   presses EN, lands on the English form with nothing filled in and no
   warning. Not built yet, because each way has a cost:
   - carry what was typed to the other language's form (best for the
     person; photos and the map pin cannot be carried, and the typed
     values would sit in the browser tab's storage until it is closed);
   - the browser's own "leave this page?" question (no data kept; it
     does not work reliably on iPhones);
   - leave it (rare: it needs a change of mind in the middle of a form).

   Recommendation: carry the typed values. Say which you want.

## First aid and poisons (5 December 2026, your idea): only you can settle

Built and switched off (`FIRST_AID_VISIBLE=0`; `docs/ARCHITECTURE.md`,
"First aid and poisons"). 42 drafts wait unpublished, in Croatian and
English, written from two research passes (UK and US veterinary bodies,
the Croatian Animal Protection Act and Zagreb pages) and then rewritten
line by line against the pages that stay a source (see "The sources'
terms of use"). The question box or
chatbot stays in the backlog, as you said.

**How an entry is published** (changed on 6 December 2026, your words:
"ne piši da je veterinar pregledao kada nije"). Run `python manage.py
load_first_aid` and `python manage.py load_guide` once on the server
(they add the drafts and never change an entry that is already there;
`--replace-drafts` also replaces drafts nobody has changed since, for
corrected files). In the admin, "Unosi prve pomoći" and "Unosi vodiča o
hrani" list them. There are two ways to publish an entry, and the page
says which: fill in "Veterinar pročitao" after a vet has read both
languages and the "Bilješka za urednika i veterinara" box, and the page
says "Veterinar je ovo pročitao <datum>."; or fill in "Uspoređeno s
izvorima" after someone who did not write it compared every line with
its sources, and the page says "Sastavljeno iz navedenih izvora.
Veterinar ovo nije pročitao." Then tick "Objavljeno". The admin refuses
"Objavljeno" without its sources and one of the two dates. A data file
may carry the second date (`sources_checked_on`), never the first.
When enough entries are
published, set `FIRST_AID_VISIBLE=1`; until one is published the section
stays a 404 for visitors either way. An entry shows in English only when
its English name, summary and "do" are filled; empty them to keep an entry
Croatian only.

Decided for you, say if you want otherwise: one section with a search
rather than two pages (poisons and first aid); no doses, amounts, phone
numbers, clinic names or brands in any entry; "go to a vet now" is the
default urgency where a source said "urgent" without a time; the page
says it is first aid until a vet is reached, not treatment, and that the
site is not a veterinary service (have this read with the privacy page).

Decided for you about the food guide (6 December 2026), say if you want
otherwise: it lives at `/sto-smije/`, headed "Što smije, a što ne", in the
footer's "Pomoć" group after first aid; its verdict chips read "Ne smije",
"Oprezno" and "Smije" ("Not safe", "Careful", "Safe"), red only for "Ne
smije" and nothing green; the list is grouped by verdict, "Ne smije"
first; one search answers from first aid and the guide on both lists; a
source's link text is its web address's host (for example
"pdsa.org.uk"), not a name typed by hand; the guide's test
entries for the suite are obviously labelled "probni unos" and live only
in `firstaid/tests/data/`, never in a real database.

Facts only you or a Croatian vet can confirm (the research notes are not
in the repository; this list stands on its own):

1. **Every phone number**, before any number appears anywhere: the
   Dumovec shelter's info centre (01/2008-354, daily 8 to 19, from a
   January 2023 newspaper and search snippets), whether 112 passes an
   injured animal to the shelter's field team after hours, the Zoo's
   field team, a Zagreb 24-hour vet, whether the Veterinary Faculty's
   "0-24" service takes animals that are not already its patients, the
   city veterinary office, and the human Poison Control Centre (+385 1
   2348 342, snippet only; it reportedly takes 10 to 20 animal calls a
   year and tells owners to call a vet first). Numbers belong in the
   places list, not in entries.
2. **Who collects and who pays for an injured stray** in Zagreb, nights
   and holidays included, and whether a finder pays the vet. The Animal
   Protection Act (2017 text) says whoever injures an animal must help it
   (Art. 7), local government pays when the injurer is unknown, the finder
   must tell a shelter within three days (Art. 67), and local government
   pays for strays' care in shelters (Arts. 62 to 63). It does not say who
   pays a finder's vet bill. Does the Constitutional Court's 2024 change to
   Art. 62 matter?
3. **Free microchip reading** for a finder: no source says any vet or the
   shelter does it free.
4. **Time limits the sources disagree on**: a seizure is an emergency
   after two minutes (PDSA) or five (Cornell); the entry follows PDSA. The
   minoxidil entry gives no time window, only "do not wait for signs".
5. **Heatstroke cooling**: ice packs, cold-water immersion and water on
   the head (the sources read earlier disagreed). The entry now rests on
   PDSA's heatstroke page alone and leaves those methods out; the vet
   writes the rest. Whether one may break a car
   window to free a dog in Croatia is a legal question.
6. **Snakes**: the horned viper (poskok) and the common viper, local
   antivenom advice, and whether a wrapped ice pack belongs on a bite
   (PDSA's bite-wound page says yes; its snake bite pages do not mention
   it, and the entry leaves it out).
7. **Ticks**: whether babesiosis is common in continental Croatia, which
   ticks, and how fast a sick dog needs a vet. No Croatian source was read.
8. **Wording the sources did not quite say**: "male" cat straining to
   urinate, a "hard" belly in bloat, a fall from "more than one storey",
   "balcony or window", "the onion family" for leek, "no butter or oil" on
   a burn, "do not feed milk to cats", "do not make it vomit" for
   nicotine. Each is in the entry's note.
9. **Croatian names and products**: the Croatian names people use for the
   poisons (brezov šećer, kikiriki maslac s ksilitolom, antifriz, otrov za
   štakore, pužomor are in the search words only); which flea and tick
   products sold in Croatia contain permethrin; which painkillers are sold
   over the counter here.
10. **Amounts left out**: chocolate, paracetamol, painkiller, cream and
    salt-water amounts were in the sources but read only through a
    summarising tool; the entries say "a small amount" or nothing.
11. **Outside sources**: whether the entries may link to UK and US pages
    in English (they do now, as "Izvori"), and whether to name US or UK
    poison lines (they charge, in English; the drafts do not).
12. **Missing topics** the research did not cover well enough to draft:
    pine processionary caterpillars, eye injuries, lily of the valley,
    zinc oxide creams, cat fight abscesses, nicotine pouches and patches,
    CPR and the choking technique (the entries send the reader to a vet's
    phone instead).
13. **Gaps no staying source fills** (6 December 2026, each in its
    entry's note): what to do with an object stuck in a wound
    (`krvarenje`); an amount or a time for paracetamol in dogs; raw eggs
    and raw fish for dogs (the guide's entries are for cats only).

## An animal found dead (5 December 2026): read and confirm

Built (`docs/NEXT.md`, approved list, item 4; `docs/DECISIONS.md`, "An
animal found dead"). Decided for you, say if you want otherwise:

1. **A tick on found and spotted reports**, not a new type: "Životinja je,
   nažalost, uginula", in plain sight, off by default. Lost reports never
   have it. Unticking it later makes an ordinary report again.
2. **The words**: "Pronađena uginula mačka", "Viđen uginuli pas", the grey
   chip "Uginula"/"Uginuo"; English "Cat found dead", "Dog seen dead".
   Never in capitals or with "!". The asks in share texts stay as for a
   found or seen animal ("Je li vaša? Javite se:").
3. **Photos**: never on cards, the map, share pictures, link previews or a
   poster; on the report page folded behind "Prikaži fotografiju". Photos
   are optional for these reports. No poster at all (its address is a 404).
4. **The owner's ending** "Ljubimac je pronađen, ali više nije živ": the
   report ends quietly (grey band, no exclamation) and is never counted
   among pets back home.
5. **Kept**: the map dot keeps the type's colour and letter (P, V).

Every new Croatian sentence a person in grief may read; please read them
all (a native speaker's read, like the one of 4 December):

- Form: "Životinja je, nažalost, uginula" and its help "Oglas će to jasno
  reći, da vlasnik može prestati tražiti. Fotografije se prikazuju samo na
  stranici oglasa, onima koji ih odluče pogledati, i fotografija nije
  obavezna."; photos: "Ako je životinja uginula, fotografija nije
  obavezna; vlasniku najviše pomaže fotografija šara ili ogrlice."
- Titles and chips: "Pronađena uginula mačka", "Pronađen uginuli mačak",
  "Pronađen uginuli pas", "Pronađena uginula životinja", "Viđena uginula
  mačka", "Viđen uginuli mačak", "Viđen uginuli pas", "Viđena uginula
  životinja"; "Uginula", "Uginuo"; in a closed report's preview "Oglas o
  pronađenoj uginuloj mački (...) je zatvoren."
- Report page: "Prikaži fotografiju" / "Prikaži fotografije", "Fotografije
  mogu biti uznemirujuće. Mogu pomoći vlasniku da prepozna svog
  ljubimca."
- The finder's "Što sada?": "Ako ima ogrlicu ili pločicu, zapiši što na
  njoj piše.", "Veterinar ili sklonište mogu očitati mikročip. Čip može
  dovesti do vlasnika.", "Ostavi oglas otvorenim: vlasnik možda još
  traži."
- Finds-nearby email: "Žao nam je što ti ovo moramo reći: životinja iz
  ovog oglasa više nije živa."
- The owner's ending: the button "Ljubimac je pronađen, ali više nije
  živ" with "Stranica oglasa, njegove slike i pregledi poveznice reći će
  to jednostavno, bez slavlja. Ne ubraja se među ljubimce koji su se
  vratili kući."; then "Jako nam je žao. Hvala što si nam javio/la."; the
  band "Mrkva je pronađena, ali više nije živa." (and "Mačka je
  pronađena, ali više nije živa", "Pas je pronađen, ali više nije živ"...)
  with "Hvala svima koji su dijelili i tražili."; the status "Pronađena,
  nije živa" / "Pronađen, nije živ" (the admin and the manage page say
  "Ljubimac pronađen, nije živ"); the text for the places shared in
  "Novost: Mrkva je pronađena, ali više nije živa (nestala mačka, ...).
  Hvala svima koji su dijelili i tražili, oglas više ne treba dijeliti.";
  the moderator's email "Na stranici piše da je tvoj ljubimac pronađen,
  ali više nije živ, kako si nam javio/la."

Only you can find out:

6. **Whom to call in Zagreb about a dead animal in the street** (the city's
   utility service, the shelter, the veterinary inspection?). Until you
   know, the site names nobody and says nothing about who collects a body.
7. **Whether vets and the Dumovec shelter read a chip for a finder of a
   dead animal**, and whether they then tell the owner. The finder's box
   says "a vet or the shelter can read a microchip", as the live-find box
   already does; change it if that is not so.
8. **Whether a law says what a finder must do** with a dead pet (report
   it, not bury it). The site makes no legal claim.

## Croatian and English (5 December 2026): confirm

All of it is built (`docs/DECISIONS.md`, "Croatian and English"). Please
confirm or change:

1. **English under `/en/`**, Croatian at today's addresses; path words stay
   Croatian (`/en/oglas/...`). Printed addresses and QR codes open the
   Croatian page.
2. Answered on 5 December 2026, evening: no remembered choice (no cookie,
   no redirect), and the browser's language changes nothing on a page; the
   line offering the other language is gone.
3. Answered the same evening: one switch, at the far right of the header
   on every screen, "EN" or "HR", heard as "English" or "Hrvatski"; the
   footer no longer has one.
4. **English dates** with the month's name ("4 Dec 2026", "4 Dec at
   19:11"), British English for the copy.
5. **The admin and the emails to you stay Croatian.**
6. **`.mo` files** are compiled and committed only at merges.
7. **Sharing from an English page** offers the Croatian text, link,
   pictures and poster first, under "In Croatian", for neighbours and
   local groups, and the English set folded under "In English", with an
   `/en/` link. Say if English readers should see their own set first.
8. **"This pet" and "it"** in English share texts, the share image and the
   poster ("Seen this pet? Get in touch:", "Please do not chase it."),
   because the Croatian words give a female dog "him". "Them" or the
   animal's word ("this cat") are the other choices; "this cat" would need
   new msgids. The green band on an English picture says "BACK HOME".
9. **Emails follow the page, not a setting.** An owner gets English emails
   after posting or saving the edit page in English, and Croatian ones
   again after saving it in Croatian. A person who writes to a poster keeps
   the language of the page they first wrote from. "Send me my links" comes
   in the language of the form's page, whatever the reports were posted
   in. English email wording (`locale/en`, "Slice B: emails") was written
   by a builder, not a native speaker: read it once.
10. **The English pages' wording** (`locale/en`, "Slice E: pages") was
    written by a builder, not a native speaker. Read these first:
    - **The privacy page's top line**, English only: "This is a
      translation. If it differs from the Croatian text, the Croatian text
      applies." Whether that holds legally is for the legal read of the
      privacy page.
    - **The about page's promise** was left as written: "Free, and it stays
      free" and "Everything needed to get a pet home is free and stays
      free ... No ads." Say if the English should promise less or more.
    - **"Text message" for SMS**, "premium-rate number" for a special
      tariff, "pet passport" for "knjižica" (a Croatian pet's booklet is
      not quite a British pet passport).
    - **The examples**: "name@example.com", and the phone field's errors
      add a foreign example, "+44 20 7946 0000" (a number set aside for
      drama in the UK).
    - **The chat-app warning** in English says "another app, such as
      WhatsApp, Viber, Telegram or Instagram, or to a direct message",
      because the rules also warn on Instagram, Discord and "DM me"; the
      Croatian sentence still lists five apps (item 6 under "Text rules in
      English" below).
    - **"It's home"** on the button that ends a search, and "Back home" for
      the status that Croatian calls "Kod kuće".
    - **The map's letters** are L, F and S on English pages.
    - **Place examples**: the area field's help says "For example:
      Maksimir, near the park entrance." instead of the Croatian
      "Trešnjevka, near the Cvjetni market".

## Emails to the person who runs the site (5 December 2026): confirm

Built from your approval of item 1 in `docs/NEXT.md`; backups wait for the
server. Seen only in the BDD mail catcher; the request error alert was seen
once by hand.

1. **The address in `OPERATOR_EMAIL`.** The site now refuses to start in
   production without it. It may be the same as `CONTACT_EMAIL`.
2. **How often "Čeka te odluka" may come**: at most one every 15 minutes
   (`OPERATOR_EMAIL_INTERVAL_SECONDS=900`), the first at once. It carries
   only two numbers (reports with open flags, reported conversations) and
   links into the admin. Held messages are not counted on their own: they
   are always in a reported conversation.
3. **Error alerts**: one email per distinct error an hour, with the time,
   the route or task name, the error's class and the file, line and
   function names of the traceback, never its message or anything from the
   request. A database that is down sends nothing; only the health address
   tells. The hourly flag ceiling still only writes to the log.
4. **An uptime checker** (any service that calls an address every minute)
   pointed at `https://<domain>/stanje-sustava/`: "ok" with 200, else 503
   with "database" or "worker" (no periodic task for 10 minutes). Which
   service, and who it alerts, is yours to choose.
## Search engines and the count of pets home (5 December 2026): please confirm

Built as approved; these choices were made for you (`docs/DECISIONS.md`).

1. **Only active reports are indexed.** Resolved and expired report pages
   say noindex, so a search for an old report finds nothing. Say if a
   resolved "home" page should stay findable.
2. **Everything else says noindex** through a header, including filtered
   lists (`/oglasi/?type=lost`) and later list pages. Only `/admin/` is
   blocked in robots.txt.
3. **The sentence**: "2 ljubimca ponovno su kod kuće, kako su nam javili
   vlasnici kad su zatvorili oglase." on the about page and under the
   latest reports on the home page, from 5 pets on
   (`HOME_COUNT_SHOWN_FROM`). Check the Croatian and whether the home page
   should carry it.
4. **What counts**: a report ended "Kod kuće je" by a confirmed poster,
   never hidden by a moderator; a report hidden once and put back never
   counts. A poster who deletes the report later stays counted.
5. **Before launch**: submit `https://<domain>/sitemap.xml` in Google
   Search Console and Bing Webmaster Tools (needs your account).

## Paying for the site (5 December 2026): only you can settle

From the funding research of 5 December 2026. The report is with you and
is not in the repository. It is not legal or tax advice.

1. **Before the support page is switched on, ask a tax adviser or the tax
   office** how donations to a private person are declared. The closest
   opinion found (2018) treats them as gifts taxed at 4%, paid by the one
   who receives them; how many small online gifts are declared was not
   found. Never call it a "humanitarna akcija": that law does not cover
   animals or running costs, and an action without a permit is fined.
2. **Which route to offer.** A bank account, GitHub Sponsors and Patreon
   pay out to a private person in Croatia; Stripe's Croatian terms do not.
3. **A licence** (also known problem 3 in `CLAUDE.md`). Apache-2.0 or MIT
   would also open the free plans some services give open-source projects.
4. **An association, your own or a partner.** Nearly every grant found
   needs one, among them the City of Zagreb's animal-protection call (its
   2027 deadline is probably early March, inferred from 2025 and 2026).
   For hosting of under 200 EUR a year a grant is more paperwork than
   money.
5. **Naming who runs the site** is set aside (`docs/NEXT.md`, backlog).

## Map tiles in production (5 December 2026): only you can settle

- **Choose a tile provider before launch.** The maps load their images
  from OpenStreetMap's own tile server (`MAP_TILE_URL`). It is free and run
  on donations. Its policy
  (https://operations.osmfoundation.org/policies/tiles/) lets it block or
  withdraw access at any time. It tells services that seek donations to be
  especially aware of that, so the fundraiser links could count against us. Since today the tiles send the site's address as their Referer, as
  that policy requires (before, they sent none). Kinds of alternative, none
  checked or recommended: a commercial tile provider with a free tier or a
  paid plan (an OSM-based one keeps the same look and credit), tiles you
  host yourself (a tile server, or a single file of vector tiles served by
  the site, which needs a different map script), or a public body's map
  service. A new provider needs its address in `MAP_TILE_URL`, its credit
  in `MAP_TILE_ATTRIBUTION`, and possibly its key, and the privacy page
  then names its host by itself.
## About and support pages (5 December 2026): confirm or change

Built from your asks (`docs/DECISIONS.md`, "About and support pages").
`/o-nama/` is live in the footer; `/podrzi/` stays hidden until you set
`DONATION_URL` or `DONATION_IBAN` with `DONATION_RECIPIENT`.

1. **The promise, as the about page says it.** Confirm or reword:
   "Sve što treba da se ljubimac vrati kući besplatno je i ostaje
   besplatno: objava oglasa, pretraživanje popisa i karte, dopisivanje,
   obavijesti e-mailom, plakat i slike za dijeljenje. Bez reklama." and
   "Ako ikad dodamo nešto što nas košta novca, bit će to dodatak. Ništa od
   gore navedenog neće se naplaćivati." It does not say "zauvijek" and
   promises nothing about data (it links to the privacy page).
2. **Your name.** Neither page names you: the about page speaks as "I"
   (since 6 December 2026), the support page says "Donacija ide
   osobi koja vodi stranicu." Say if they should name you.
3. **Which donation route to set up.** It depends on the research into
   Croatian tax rules that is running separately. Until you choose, the
   support page stays hidden. It says the site is not a registered charity
   or association, that the donation goes to the person who runs it and
   that there is no receipt for tax purposes; check that against the
   research.
4. **Publishing the costs.** Whether the pages should show the yearly
   costs and the donations received.
5. **The Croatian text** of both pages was written by a builder, not a
   native speaker; please read it.

## Left open at the end of 5 December 2026: read, then decide

Found by the reviews and the last runs. Nothing here was changed unless
the item says so.

1. **A share image whose photo cannot be read** is still drawn, without
   the photo, so a person sharing always gets an image. Since today the
   error is logged with the report's id and the file name, and that image
   is kept in no cache (before, up to an hour). No test covers the view's
   no-cache branch: the BDD steps may not break the app's storage. With S3,
   any storage error but "not found" answers 500.
2. **Four places in `reports/images.py` catch every error and log nothing**
   (lines 64, 71, 148 and 169 on 5 December): reading a photo's own GPS,
   and decoding an upload, which the form then calls "not an image". A real
   fault in the decoder would look like a bad photo. Narrowing them is a
   small job: say if you want it.
3. **On Linux a shard that ignores SIGTERM for 60 s is killed alone**
   (`bdd/shards.py`, `_kill`): its web server, worker and mail catcher
   could outlive it. The Linux path has never run, so it was not changed
   blind.
4. **A reviewer's note that was not proven:** a held message released
   after a later message was emailed might never be emailed
   (`messaging/tasks.py`, `_messages_to`). Read against `clear_reports`:
   one side's messages are held from the report on and released together,
   so none of that side's later messages is emailed first. No scenario
   covers it, and a moderator's clear racing a new message was never run.
5. **The status race has no scenario.** The reviewer's script (not in the
   repository) showed a hidden report public again before the fix and 0 of
   20 times after it. It was not run again on the final commit.
6. **Step code written twice again** in the BDD suite: posting without an
   area (districts and nearby finds), posting with a typed address (privacy,
   beside `post_as`), and the "being checked" answers at the short address
   (flags and common steps). Test code only.
7. **The design fixes were made without Anthropic's `frontend-design`
   skill**, which you asked for: it is not installed in this environment.
8. **New Croatian nobody fluent has read:** the page "Ova poveznica više
   ne radi", the flag "Ponovno aktiviran nakon provjere" and the admin's
   sentences about skipped reports, beside the texts listed under "Wording
   pass".

## Text rules in English (5 December 2026): confirm or change

Decided for you (`docs/DECISIONS.md`, "Text rules read English too").

1. **The English rules are guesses.** A builder wrote them from no real
   English message or report: the fees (fuel, courier, travel costs, "in
   advance"), the codes ("the 6 digits you get by text"), the office names
   (shelter, clinic, rescue, official, support, staff, team...), the chat
   apps (Instagram, Discord, Snapchat, WeChat, Threema, Skype, iMessage,
   "DM me") and "official notice" / "verified by the team". Tune them on
   the first English messages and reports the moderators see.
2. **A report is held only for a request.** "Uplati", "uz naknadu",
   "pošaljite kod", "pay", "send me 50 euros", "cover my expenses", a
   payment service's name. This changes Croatian too: a found report that
   only says "nagrada", "novac", "benzin" or "trošak" without asking is no
   longer held (messages with those words still warn). A request in a
   clause with "ne", "nemoj", "don't", "never" and the like holds nothing,
   so "ne šalji novac nikome" is public; so is a scammer who writes "I
   want no reward but pay 50 euros" (a negation within four words).
3. **Narrowed message warnings.** "Bank", "wire", "transfer", "pin",
   "paid", "wise", "steam", "petrol" and "fuel" warn only in context ("bank
   account", "wire me", "your PIN", "via Wise", "Steam card", "get paid",
   not "petrol station"). In Croatian, "PIN" warns after a verb or in "Koji
   ti je PIN?", not alone.
4. **Phones.** Any country's number written with "+" or "00" and its
   country code is accepted in the phone field and refused in report text
   (it already was; now tested). Not recognised: a foreign number in its
   own national form without the code ("07911 123456" for a British
   mobile), which is read as Croatian and refused in the field, missed in
   text.
5. **Names refused on purpose:** a person called Charity, or with the
   surname Warden, cannot use that name on the contact form.
6. **Half done by the English copy slice:** the warning "Poziva te u
   drugu aplikaciju (WhatsApp, Viber, Telegram, Signal ili Messenger)" now
   also shows for Instagram, Discord and "DM me", which it does not name.
   The English text now says "such as"; the Croatian one is unchanged,
   because the English slices may not change a Croatian page. The phone
   field's errors in English add a foreign example.
7. **Not fixed:** English text with "No." before a chip number ("house no.
   12, chip 941000012345678") is refused as a bank account number, because
   "no 12" reads as a Norwegian IBAN's start. "Microchip 941000012345678"
   alone now passes (it was refused before this change).

## Who may change a report's status (5 December 2026): confirm or change

Fixes of a security review of sharing part 2 (`docs/ARCHITECTURE.md`,
"Lifecycle"); each decision was made for you.

1. **A report that was checked once waits for a moderator after its owner
   reactivates it.** Any flag on the report, in any state (a visitor's or
   the site's own), sends the reactivated report to "Na provjeri" with the
   site's flag "Ponovno aktiviran nakon provjere", every time. The cost:
   an honest owner whose report was once flagged and kept, and whose cat
   ran off again, waits for a moderator before the report is public. Since
   5 December 2026 `OPERATOR_EMAIL` is emailed when that happens; the wait
   still lasts until somebody acts on the email.
2. **Only a moderator brings back a report hidden after it ended.** If
   moderation hid a report at or after the moment its owner ended it (or
   at any time, if the owner never ended it), the owner's "Ponovno
   aktiviraj oglas" is gone, even after a moderator kept it as resolved.
   A moderator does it by saving "Aktivan" on the report's admin page.
3. **"Označi odabrane oglase kao riješene"** in the admin now skips hidden,
   checked and already resolved reports and says how many it skipped.
4. **"Aktivan" saved on a resolved report** in the admin is the owner's
   reactivation: the day it ended is cleared, so the clean-up no longer
   deletes the contact details of an active report. Without a contact
   record it stays resolved and the admin says why.

## Flags, held messages and hidden photos, fifth security review (5 December 2026): confirm or change

Seen only in the BDD suite, with photos on disk.

1. **At most 10 reports an hour go off the site by visitors' flags**
   (`FLAG_HOLDS_PER_HOUR`), site-wide; later flags are listed but take
   nothing down until the hour has passed, and an error is logged. Nobody
   is emailed when that happens (see "Flagging a report", item 1).
2. **Flags and new conversations about one report count an IPv6 visitor by
   /48** (see "The visitor's address", item 3).
3. **When both sides of a conversation report each other, both wait** for
   a moderator (see "Scam safeguards", the held messages).
4. **A hidden report's photos get new names; with S3 copies outlive that.**
   Old addresses answer 404 on our own storage. With S3 the photos are sent
   with a one-year `immutable` cache header, so a browser or a CDN in front
   of the bucket may keep serving a copy under the old address until it
   expires. Purging the CDN on hide, or a shorter header, is your call.
   Renaming has never run against S3.
5. **A crash in the middle of renaming leaves files behind**: an unused copy
   (copy done, row not yet changed) or the old file at its old address (row
   changed, old file not yet deleted). Neither is cleaned up later.
## Security review 5: links, same photos, uploads, names (5 December 2026): confirm or change

Fixes of a reviewer who attacked a running copy over HTTP, decided by your
coordinator (`docs/DECISIONS.md`, "Security review 5: links, same photos,
uploads, oracles, names"). Seen only in the
BDD suite, the unit tests and the reviewer's scripts on the Windows laptop.

### Only you can settle

- **Which locale the production database is created with matters less
  now.** "Pošalji mi moje poveznice" sent one person's fresh links to a
  look-alike address ("gmaıl.com" with a dotless i) on a database that
  compares by Unicode rules (an ICU locale; probably glibc UTF-8 in the
  Docker image). Now each stored address gets only its own links. The
  proof (the reviewer's script before and after) was made on an ICU
  database on Windows, never on the Docker image.
- **Two active reports with one photo: the second waits.** Only active
  reports count for the same photo now, so a repost after resolving or
  expiry is not held. A person who posts the same photo on two reports at
  once (a lost report and, say, a second try in another district) has the
  second held until a moderator looks; the same email address is no
  exemption, because anyone can type it.
## Wording pass (5 December 2026): confirm or change

One pass over pages, emails and the catalogue; nothing a person does
changed. The Croatian was written by the builder, not a native speaker.

1. **Email subjects, for you to reword.** Each now says what happened or
   what to do, and the four reminders differ:
   - alert confirmation: "Potvrdi obavijesti" became "Potvrdi obavijesti o
     novim oglasima u blizini";
   - alerts: "Novo u tvojoj blizini" became "<title of the report> u
     blizini mjesta koje pratiš" (for example "Nestala mačka u blizini
     mjesta koje pratiš"), or "3 nova oglasa u blizini mjesta koje pratiš";
   - reminders, all four "Kako ide potraga?": "Dan nakon objave: sljedeći
     koraci potrage", "Tri dana potrage: što sada pomaže", "Tjedan dana
     potrage: ne odustaj", "Mjesec dana potrage: produlji oglas ako još
     tražiš";
   - a message from an unknown browser: "Nova poveznica na tvoj razgovor"
     became "Poruka s tvojom e-mail adresom nije poslana";
   - "Tvoj razgovor o oglasu" had already become "Otvori da dobiješ
     odgovor o oglasu „…”" before this pass.
2. **"Kod kuće", not "doma".** The review asked to keep "doma", but sharing
   part 2 had put "kod kuće" in fifteen places (the endings, the band, the
   images), so the last "Ljubimac je doma" sentences became "kod kuće" too.
   A resolved report's chip now says "Kod kuće" or "Zatvoren" instead of
   "Riješen"; the manage page's badge too. "Riješen" stays only in the
   admin and the filters.
3. **The finder's "Što sada?" box** was looked at on a 375 px screen for
   the first time: plain bullets, as meant.
4. **A design question.** On a 375 by 812 phone, on a report with a
   portrait photo, the "Napiši poruku" row starts just below the first
   screen (at about 811 px), so a visitor sees no way to write without
   scrolling. Shorter photo, a button over the photo, or leave it?

## Design and accessibility fixes, first batch (5 December 2026): confirm or change

A reviewer measured the site at 320, 375, 768 and 1280 px; your coordinator
decided each item. Looked at in headless Chrome at 375, 768 and 1280 px,
never on a real phone.

### Chosen for you

1. **Photos are shown whole, not cropped**, on the soft tint, so a tall photo
   has bands beside it. Markings on legs and tail identify an animal; the
   bare file is still not linked.
2. **"Napiši poruku" is the report page's filled button**, and the contact
   form's "Pošalji poruku" stays filled too (one per form).
3. **The type chips' arrow keys no longer reload the page**; Space, Enter
   or a tap does. Someone used to arrows reloading will see nothing happen
   until they press Space.
4. **Only the first vet's "Nazovi" is filled** on /hitno/ and /veterinari/.
   The first place is the first in the list's own order, not the nearest.
5. **The owner's notice on the report page is "Ovo je tvoj oglas.
   Upravljaj oglasom"** (the link is the last two words) instead of a link
   with the whole sentence "Ovo je tvoj oglas. Uredi ga, označi kao riješen
   ili obriši".
6. **The home page shows 4 latest reports on a desk**, as a grid; the fifth
   and sixth are left out there (still in the strip on a phone).
7. **Leaflet's own link and flag are gone from the map credit**; the
   OpenStreetMap credit stays, as its licence requires.
8. **"Provjeri e-mail" after a message** is one bold sentence, with the
   cases under "Zašto e-mail?". Still word for word the same for every case.
9. **Second batch.** The resolve button is shortened to "Ljubimac je doma"
   (outlined, no longer green); since the wording pass it reads
   "Označi oglas kao riješen" ("Sharing in layers", item 10). Your own messages in a conversation are
   lavender with a violet left rule instead of filled violet. The manage
   page opens the search plan at the part for the days since posting (day
   0, days 1 and 2, days 3 to 6, then later; dogs: day 0, then later) and
   folds the rest under "Cijeli plan". The safety advice in a conversation
   moved under the messages: open while there is one message, folded after.
10. **"Podijeli" is the filled button for the poster**, on the page right
    after posting and on the manage page of an active report ("Uredi
    podatke" stays outlined); where the phone has no share sheet nothing
    there is filled. While the manage page asks "Je li ovo tvoj oglas?",
    that question's button stays the filled one. On the public report page
    "Napiši poruku" stays filled and "Podijeli" outlined.

### Still open

- **The native "Choose file" button on the contact form** shows the
  browser's language (English in the test browser).

## The moderators' admin (5 December 2026): confirm or change

Built from your decisions on U16 to U18 (`docs/DECISIONS.md`, "The
moderators' admin"). Seen only by the suite's headless browser and in its
failure screenshots: no moderator has used it on a screen.

1. **Saving "Riješen" or "Istekao" on the page of a report being checked**
   changes only the status: its flags stay open, and since it is public
   again, more flags can send it back to "Na provjeri". Only "Aktivan" is
   the keep decision, as you decided. Say if the other public statuses
   should keep it too.
2. **Setting "Sakriven" on the report's own page** hides at once and does
   not mark its open flags accepted (the hide actions do). It is not a
   one-click action, so it got no confirmation page.
3. **The admin's own sentences now read "Izbriši odabrano: oglasi",
   "Odaberi za izmjenu: oglas", "Spremljeno: oglas „…”"**, with "ti". The
   site header still says "Django administracija" and the axes section
   "Axes": neither was asked for.
4. **"Ista fotografija kao" lists every match**, so twenty copies of one
   photo show nineteen links on each row. A cap with "and N more" is easy if
   it gets in the way.
5. **Staff see a hidden report's page as an ended report** (no contact
   form, since it is not active) with the "Sumnjiv oglas?" link, whose form
   answers 404 as for visitors.

## Sharing in layers, parts 1 and 2 (5 December 2026): confirm or change

Built from the sharing audit's design (`docs/ARCHITECTURE.md`, "Sharing";
`docs/DECISIONS.md`, "Sharing in layers"). Seen only in headless Chrome
with a stubbed share sheet and clipboard, in screenshots at 375, 768 and
1280 px, and as image files: never on a real phone, in a real app or in a
real link preview.

### Decided for you on 5 December 2026, yours to reverse

1. **Short address** `domena/KOD` at the top level: six characters printed
   in capitals, lookup by the start of the report's id, case ignored. Pick
   the shortest domain you can: the typed address is the domain plus seven
   characters.
2. **A lost report ends "Kod kuće je" or "Zatvori oglas"**, chosen on a
   page after the resolve button; found and spotted reports only close.
   Reports resolved before this was stored count as home when lost.
3. **Not built: links to ordinary Facebook and Instagram posts** on a
   report, and the wording for posting on someone else's behalf. A linked
   post can show a phone number that the site's own text rules refuse; the
   wording needs the same lawyer as the privacy page.
4. **The "open in your browser" line**, chosen by the app's name in the
   User-Agent (`core/in_app.py`), on the posting form, the edit page and
   the two image pages only. An app missing from the list gets no line.
5. **`?v=` on the preview picture's address**, a cache version that
   identifies nobody.
6. **No paste button, no installable web app with a share target, no QR
   code on the 4:5 picture.**
7. **An expired lost report links to posting a sighting**, contact form
   stays closed.
8. **Compression for Facebook's crawler is the proxy's job** (README,
   deployment notes).
9. **Instagram came first**: the story picture, the caption with the
   address to type and the Link-sticker steps are in part 1.
10. **The resolve button reads "Označi oglas kao riješen"** on every report
    (since the wording pass, on the manage page too): it opens the choice
    "Kod kuće je" or "Zatvori oglas", so it no longer says home first.
11. **After a report ends, "Javi i tamo gdje si dijelio/la"** is the manage
    page's main action: the share sheet with the picture and its band
    (its button is the page's filled one), WhatsApp, Viber, Facebook and
    the update text, then the honest sentences (sent messages cannot be
    changed, take the posters down). Reactivation is outlined under it,
    "Ipak nije kod kuće: ponovno aktiviraj oglas" after "home".
12. **The QR codes hold `HTTPS://DOMENA/<full id>` in capitals at level Q**:
    fewer, bigger modules than the lower-case address. "Pokaži QR kod" on
    the report page shows one on screen, also for sightings.
13. **An outlined "Podijeli" pill in the report's first screen** jumps to
    the share block; "Napiši poruku" stays the filled button.

### Ten-minute phone checklist (only your phone can test this)

Needs the site on a public HTTPS address.

1. Post a test report with a photo from Chrome or Safari. Tap "Podijeli".
   You should see the phone's share sheet. Choose WhatsApp, send to
   yourself. You should see the picture and the text with the link in one
   message. Note if the text is missing.
2. Tap the "WhatsApp" pill. You should see the chat picker with the text
   filled in. Send. You should see a large card with a landscape picture
   and the title.
3. Tap the link in that chat. Note whether it opens Chrome or Safari, or
   stays inside WhatsApp.
4. Tap "Viber". You should see Viber's chat picker with the text. Send to
   "Moje bilješke". Check that the link at the end is whole.
5. Tap the link inside Viber. Note whether it opens inside Viber. There:
   tap "Nazovi" if the number is shown (does the dialler open?), tap
   "Kopiraj poveznicu" and paste it somewhere, open "Vidio/la sam
   životinju" and tap the photo field (does the gallery open?).
6. Tap "Kopiraj tekst za grupu". Open the Facebook app, a test group,
   paste, wait five seconds. You should see a card with the photo. Post it.
   Before you do this on the live site, run the address through Facebook's
   Sharing Debugger (developers.facebook.com/tools/debug) once.
7. Tap that card. You are now in Facebook's own browser. Check: does the
   page load, does "Podijeli" show or only the app buttons?
8. Still there, open "Slika za objavu". Tap "Preuzmi sliku": note what
   happens. Press and hold the picture: is "Spremi sliku" offered?
9. Back in Chrome or Safari: open "Instagram", "Podijeli sliku za priču",
   choose Instagram, then "Priča". You should see the story editor with
   the tall picture and nothing important under Instagram's top and bottom
   bars.
10. On the site tap "Kopiraj poveznicu". In the story: stickers,
    "Poveznica", paste, put it on the marked box. Publish to close friends.
11. Open your story and tap the sticker. In Instagram's browser check the
    page, "Nazovi" and the message form with its photo field.
12. Make a feed post with "Slika za objavu" and "Kopiraj opis". Then,
    looking only at the picture, type the address by hand in a browser. It
    should take under 20 seconds.
13. Print the poster and scan its QR code from one metre. Type the short
    address printed under it. Then open "Pokaži QR kod" on the report page
    and scan it with a second phone from 30 cm.
14. Mark the report resolved. Send the link to yourself on WhatsApp again:
    the new card should say the animal is home. The old message and the
    old Facebook post keep the old picture (expected); tapping them should
    show "kod kuće" at the top of the page.

## Someone to write to, moderation emails and advice by role (5 December 2026): confirm or change

Seen only in the BDD suite and its mail catcher on the Windows laptop.

### Only you can settle

- **The address in `CONTACT_EMAIL`.** The site refuses to start in
  production without it; nothing was invented. It is shown in the footer,
  on the privacy page, on the manage page of a hidden or checked report and
  in every email that says "do not reply", so it will receive mail from
  posters, writers and people who want their data deleted.
- **The mailbox's archive has no end date.** People who only wrote
  messages or flagged a report are told to write there to have them
  deleted; how long those requests are kept is yours to decide, and the
  privacy page does not say.
- **"Pošalji mi moje poveznice" now also replaces conversation links**
  (problem 1 under "Open problems that need a product decision").

### Chosen for you

1. **The owner of a report being checked, hidden or kept is emailed** only
   at a confirmed address, with no owner link (a new one would end the
   old) and nothing about who flagged or how many.
2. **The advice by role.** Whoever writes about a found or spotted report
   is treated as a likely owner and reads "never pay"; a page that names no
   report (after sending a first message) shows only "never pass on SMS
   codes".
3. **Edit page photos.** When the details have an error, chosen photos are
   not kept (a browser never sends files again); the page says to choose
   them again.

## Scam safeguards after the user review (5 December 2026): confirm or change

Your decisions on the scammer's and spammer's findings are built
(`docs/DECISIONS.md`, "Contact and scams"). Seen only in the BDD suite and
its mail catcher on the Windows laptop, never on a screen or a phone.

### Decided for you on 5 December 2026, yours to reverse

- **Warnings no longer depend on a confirmed address.** This changes what
  you approved on 4 December ("warn on first messages"). A phone number or
  a chat app in a message from the person who wrote to you always gets the
  "Oprezno" box, worded as advice; a special-tariff number warns whoever
  writes it; "nepotvrđena adresa" is gone. Reversing it is a change in
  `messaging/risk.py` (`warning_signs`) and its two templates.

### Only you can judge

- **Whether the wider rules guess honest text well enough.** Each rule was
  checked only against the honest sentences and names in the unit tests
  (`messaging/tests/test_safety.py`, `test_risk.py`,
  `reports/tests/test_public_text.py`, `flags/tests/test_screening.py`).
  Known to warn or hold although honest: "trošak", "troškovi", "pare",
  "benzin" and "gorivo" in any message ("pokrit ću troškove veterinara
  sama" gets the money box); a found report whose text mentions a reward,
  money or a code is held for a moderator; a number from a special-tariff
  range warns even when a business uses it honestly. Known to pass
  although a scam: a fee in other words, a code asked for over two
  messages, text in another language. Refused names now include any word
  starting with "admin", "moder", "podršk", "služb", "redar", "ambulant",
  "veterin", and "vet", "dr", "skl" and "mup" as words (since review 5):
  a person named that way must write another name, and "Dr. Ana" must
  drop the title.
- **The site's name in a report's text counts only with a capital
  letter.** "Repići" also means "little tails": "mačak s kratkim repićem"
  would otherwise be refused. A scammer writing "repića podrška" in small
  letters gets through that rule (the moderator words still catch
  "moderator", "službena obavijest").
- **When the copy comes first, the original waits.** A report whose photo
  is already on another active report is held, whichever is honest. If a
  scammer posts a copied photo before the owner posts her own report, her
  report waits for a moderator. The moderator's list names the other report
  in the note, so the two can be compared.
- **Messages held after a report wait for a moderator however long that
  takes.** No email tells moderators; the admin list of conversations has
  the "reported" filter. A wrongly reported finder's messages are unseen
  until then, and the finder is not told. When both sides report each
  other, both wait (since the fifth security review): an owner who reports
  back a scammer who reported her first is held too until a moderator
  clears the conversation.
- **The limit of 3 new conversations per report per connection a day** also
  stops a family or an office on one connection after three people.

## Emails, the job queue and reports being checked (5 December 2026): confirm or change

Seen only in the BDD suite and in scratch runs of the worker on the
Windows laptop.

1. **A job that kills its worker five times is given up** (marked failed
   and logged as an error), where it used to rerun every 15 minutes for
   ever. Five is the jobs' `max_attempts`; nothing retries it later.
   `manage.py embed_photos` catches up a photo whose embedding was given
   up.

## Privacy fixes after the security review (5 December 2026): confirm or change

Your decisions on the review are built (`docs/DECISIONS.md`). Seen only in
the BDD suite on the Windows laptop: never with S3, never on a server.

### Only you can settle

- **The new report-text rules guess at honest sentences.** Each new rule
  was checked against the honest sentences in
  `reports/tests/test_public_text.py` only. Still not caught: words for
  digits, a letter for a digit, a Cyrillic look-alike letter, "at" for
  "@", an app name without a colon. The flag link is the backstop.
- **A shown phone number is not checked.** Confirming the address proves
  that the poster reads that mailbox, not that the number is theirs: a
  throwaway address has a working mailbox, and the number can be changed
  after confirming. So someone can still put a stranger's number on a
  report page and poster. The two real fixes: (a) a code by SMS to the
  number before it is shown, through a provider behind `adapters/` (costs
  money per message, needs a provider contract and a new dependency or
  HTTP calls); (b) a moderator approves each shown number (costs your
  time, and the number waits until someone looks). A cheap partial step:
  when a shown number is changed, ask for a fresh email confirmation
  before the new one appears (stops changing the number after confirming,
  not the throwaway address). Nothing built meanwhile.
- **"On servers in the European Union"** on the privacy page is a promise
  with nothing deployed yet. It is left as it was; check it with the
  hosting choice and in the legal read below.

### Chosen for you

1. **When a hidden report's clock starts.** Retention counts from the
   earliest of resolved, its date and the day it went off public pages
   (new `Report.taken_down_at`). Reports already hidden or being checked
   get their last change time as that day (migration `reports/migrations/0006_report_taken_down_at.py`).
2. **A hidden or checked report loses its photos** with its contact record
   (`CONTACT_RETENTION_DAYS` after it ended): it has no public archive
   entry to keep. Its row (text, exact pin, dates) stays, like an archived
   public report's. Say if hidden reports should be deleted whole instead.
3. **A report still being checked when its flags are deleted becomes
   hidden**, not public again: nobody checked it, and without flags the
   moderators' list would never show it. It is listed under "Sakriven" in
   the reports admin.
4. **Report text error wording**: "E-mail adrese ovdje se ne mogu
   objaviti. Ukloni adresu: ljudi ti mogu pisati preko stranice, a da je ne
   vide." and "Korisnička imena poput @ime ovdje se ne mogu objaviti.
   Ukloni ime: ljudi ti mogu pisati preko stranice." Only the first problem
   in a field is shown, as before.
5. **Private photos**: `PRIVATE_MEDIA_ROOT` has a default only in
   development (`private-media/` next to `media/`); a production start
   without it, or with it inside `MEDIA_ROOT`, is refused. With S3,
   `S3_PRIVATE_BUCKET` is required and must differ from `S3_BUCKET`.
   Message photos stored before this change (development data only) stay
   under `media/private/` and are no longer found; delete that folder.
   Back up the private folder or bucket together with the public one.
6. **Sign-in records**: kept 30 days after the last wrong password
   (`AXES_LOG_RETENTION_DAYS`). The browser name is stored because axes
   keys its rows on it; it cannot be switched off. Successful sign-ins are
   no longer logged at all.

## Security fixes: confirming an address, the contact form, hidden reports (5 December 2026): confirm or change

Your four decisions after the security review are built
(`docs/DECISIONS.md`, 5 December 2026). Seen only by the BDD suite's
headless browser and mail catcher, never on a screen or a phone.

### Chosen for you

1. **The finder's question** is "Je li prva poruka u ovom razgovoru tvoja?"
   with the button "Da, poruka je moja" and no "not mine" button (the page
   says that someone who did not write it need not do anything; an
   unconfirmed sender is never emailed about replies).
2. **"Nije moj oglas" on the manage page** leads to the usual delete page
   ("Obrisati oglas i moje podatke?"), whose text speaks to the report's
   owner ("tvoji kontaktni podaci"). On the poster's conversation page it
   leads to its own page, "Obrisati oglas koji nije tvoj?". Say if the
   manage page should use that page too.
3. **The posting browser is remembered by a new cookie** (`posted_reports`),
   not by the ownership cookie, because opening the link sets the ownership
   cookie too. A poster who posted before this change has no such cookie
   and confirms with the button.
4. **The manage page opened without the link** (cookie only) keeps the tile
   "Potvrdi svoju e-mail adresu" (tap the first link of the email) and offers no button:
   that browser may have typed somebody else's address.
5. **Putting a hidden report back does not reopen its conversations.**
   Nothing reopens a closed conversation; a finder who wrote before cannot
   write again about that report (same address, closed conversation).
6. **A message notification already queued when a report is hidden still
   goes out** (the message was written before the hiding). Skipping it is
   one condition in `messaging.notify`.

### Still open

- **The contact form's remaining differences**, invisible to whoever fills
  it in: what the site emails (a real message reaches the poster and is
  stored, with its photo) and the time that takes. A stranger who clears
  cookies between tries still makes the site email a finder a fresh link
  each time, within the daily limits (item 2 of "Open problems" below).
- **The per-address daily limit still counts every use of an address.**
  `CONTACT_START_EMAIL_LIMIT` (5 a day) is spent by the address's own first
  messages too, so someone who probes an address from several browsers
  gets one try fewer if that address has written about any report that
  day. That says "this address used the contact form today", not which
  report or whether it posted one. Closing it would mean not counting real
  first messages per address, which is what the limit is for. Left as is.
- **Not checked by any scenario**: that reminders and emails about finds
  nearby follow the new rule (they read the same field the phone and the
  message emails do, which scenarios check); a real mail gateway opening a
  link.

## The visitor's address, limits and uploads (5 December 2026): confirm or change

Fixes of the 5 December security review, decided by your coordinator
(`docs/DECISIONS.md`, "The visitor's address, limits and uploads"). Seen
only in the BDD suite and the unit tests; never behind a real proxy.

### Chosen for you

1. **5 reports a day per email address** (`POST_EMAIL_DAILY_LIMIT`), on any
   connection. A shelter that enters more than 5 animals a day with one
   address will hit it; the page says "Previše oglasa s ove mreže ili
   e-mail adrese" for both this and the connection limit.
2. **60 forms with photos an hour per connection** (`UPLOAD_POST_RATE_LIMIT`),
   refused ones included. Many phones behind one mobile address share it.
   The page: "Previše fotografija s ove mreže ili uređaja".
3. **IPv6**: limits and the admin lockout count the /64; flags and the limit
   on new conversations about one report count the /48 (since the fifth
   security review; the /56 before). Households inside one /48 (a provider
   gives a home a /56 or a /48 of its own, rarely less) count as one
   flagging network and share the three conversations a day per report.
4. **A wrong `NUM_PROXIES` now breaks forms loudly** (400 and an error in
   the log) instead of quietly counting the wrong address. After deploying,
   sign in to the admin and check "Adresa s koje te stranica vidi" against
   your real address (README, "Deploying behind a proxy").
5. **The proxy must cap request bodies** (about 70 MB); the app keeps at
   most `PHOTO_MAX_BYTES` of each file but still reads the whole body.
6. **`.env.example` no longer sets the four production variables**; they are
   commented out with what to choose, so a copied file stops in production
   until you set them.

### Still open

- **Email a stranger can still cause**: up to 72 lost-link emails a day to
  one poster, each replacing their older links (problem 1 under "Open
  problems that need a product decision"), and a stream of new-message
  emails to a poster, at most one per report every
  `MESSAGE_NOTIFY_INTERVAL_SECONDS` (10 minutes). Counts in
  `docs/DECISIONS.md`.
- **A burst of parallel posts can pass a limit together** (security
  review 5, logged, not fixed): `core/ratelimit.py` checks, does the work,
  then records, so requests that arrive at the same moment all see the
  old count. Bounded by the number of worker threads.

## Fixes after the design, user and engineering reviews (4 December 2026): confirm or change

Seen only in headless Chrome at 375, 768 and 1280 px on the Windows laptop,
never on a real phone.

### Only you can settle

- **The home photo still needs replacing**: one calm cat in the right third,
  plain on the left and at the bottom, at least 1600x1000, with a licence
  that allows it (CC0 or your own).
- **The mark at 16 px** (`static/img/mark.svg`, the favicon
  `static/img/favicon.svg`): you saw the redrawn tapered tail and approved
  it on 5 December 2026. Only its smallest size is open: it reads as a tail
  at 28 and 64 px, but at 16 px it is a violet hook.
- **"Upiši koordinate ručno" is still shown** under every map. The reviewer
  asked to hide it unless the map fails to load; the BDD suite places pins
  to the metre through those two fields (the privacy scenarios depend on
  it), so hiding it needs another precise way to place a pin in the tests.
  Not done.

### Chosen for you

1. **The report page's left column on a desk is not sticky.** The gallery
   and the contact form together are taller than a screen, so a sticky
   column would hide the form's button until the right column ended.
2. **Titles carry no place**: "Viđena mačka" or the name. The browser tab
   and the link preview still add the area ("Viđena mačka · Jarun,
   Trešnjevka - jug"), so a shared link says where.
3. **Brindle is "Tigrasto (psi)"** and tabby "Tigrasto (pruge)": the
   reviewer said a brindle dog is "tigrast", and two identical choices
   would confuse. Patterns and ages are now neuter ("Jednobojno", "Odrasla
   životinja").
4. **Map letters N, P, V** inside the dots and the legend, because the three
   type colours are about equally dark.
5. **Obsolete catalogue entries** (the `#~` block of `django.po`) were
   deleted: nothing used them.

## Finds near a lost report (4 December 2026): confirm or change

Built as you approved ("Tell owners of nearby finds"), email only. Seen
only in the BDD mail catcher, with a 15-second grouping interval.

### Chosen for you

1. **Radius 2 km** between the two public points (`NEARBY_FINDS_RADIUS_M`),
   one value for cats, dogs and other animals. The cat alert default is
   500 m; 2 km also covers dogs and the ~200 m error of two snapped points.
   Smaller means fewer, better emails for cats.
2. **Window**: a find dated up to 7 days before the loss still counts
   (`MATCH_DAYS_BEFORE`, shared with look-alike matching); no upper limit,
   because the lost report must still be active.
3. **Species**: the same species only. "Other animal" hears about "other
   animal" (radius alerts never send those), so a lost rabbit's owner may
   hear about a found tortoise. There is no "unknown species": the form
   requires cat, dog or other.
4. **Grouping and cap**: at most one email per `ALERT_MIN_INTERVAL_SECONDS`
   (1 hour) per lost report, and at most 3 per 24 hours
   (`NEARBY_FINDS_DAILY_LIMIT`); finds over the cap wait, none are dropped.
   So a spammer posting fake finds next to a known lost report can make the
   site email its owner at most 3 times a day, and is also held by the
   posting limits (`POST_RATE_LIMIT`, 20 an hour per connection;
   `POST_EMAIL_DAILY_LIMIT`, 5 a day per address) and flags.
   One email can still list many fake finds.
5. **Only finds posted after the tick.** Ticking it later does not send
   finds that were already there.
6. **Confirmed owners only**, as with reminders. Since 5 December 2026,
   finds posted after the tick but before the owner confirmed are emailed
   once they confirm.

## Security headers, admin lockout, dependency audit (4 December 2026): confirm or change

Built with maintained libraries, as you asked: django-csp 4.0,
django-permissions-policy 4.34.0, django-axes 9.1.0, pip-audit 2.10.1
(licences in `THIRD_PARTY_NOTICES.md`, reasons in `docs/DECISIONS.md`).
Seen only in headless Chrome on the Windows laptop.

### Only you can settle

- **HSTS preload** (`DJANGO_HSTS_PRELOAD`, off): `make deploy-check` passes
  with Django's warning about it silenced. Joining the browsers' preload
  list covers every subdomain of the domain and takes months to undo.
- **CI will fail at "Translations compile"**, and then at "Django checks",
  until those steps set the four variables below (for example all to 0),
  `CONTACT_EMAIL` (any address, for example `kontakt@example.invalid`) and
  `PRIVATE_MEDIA_ROOT`, or simply `DJANGO_DEBUG=1`. I may not edit
  `.github/`.

### Chosen for you

1. **The app no longer starts in production without four variables**:
   `DJANGO_BEHIND_TLS_PROXY`, `DJANGO_SSL_REDIRECT`, `DJANGO_HSTS_SECONDS`
   and `NUM_PROXIES` (with `DJANGO_DEBUG=0`; `.env.example` lists them,
   commented out, with what to choose).
   Before, a forgotten one meant no HTTPS redirect, silently.
2. **Lockout**: 5 wrong passwords for one user name from one address lock
   that pair for 15 minutes, the right password included; each try during
   the lockout starts the 15 minutes again. Page text: "Prijava je
   zaključana. Previše pogrešnih lozinki za ovo korisničko ime. Prijava je
   neko vrijeme zaključana, i s ispravnom lozinkom. Pričekaj pa pokušaj
   ponovno. Svaki pokušaj prije isteka čekanja pokreće ga iznova." An
   attacker with many addresses still gets 5 tries from each; locking by
   user name alone would let anyone lock you out.
3. **The exact pin is a text field in the admin** ("SRID=4326;POINT (15.98
   45.81)", longitude first), not a map. Django's map widget loads
   OpenLayers from a CDN and runs an inline script, which the policy
   refuses. Admin thumbnails lost their square crop for the same reason.
   The admin shows three new English lists under "Axes".
4. **Facebook's player now runs sandboxed** (seen playing). **TikTok's does
   not**: TikTok answered "rate limited" on every try from this machine,
   sandboxed or not. Please open a report with a TikTok in your own browser.
5. **Images from `data:` and `blob:` addresses are allowed** by the policy
   (Leaflet and the photo preview need them). Scripts and styles are not.
6. **The dev server on port 8000** needs `manage.py migrate` before it runs
   this code (axes, flags, places and newer migrations in other apps).

## Report text rules and the confirmed phone (4 December 2026): confirm or change

The two protections approved after the fake-report review.

1. **Fields checked**: the name, description, area and the donation
   holder's name (every free text `PublicReport` shows). They refuse links
   and IBANs (the message rules) and phone numbers (libphonenumber's
   matcher). You asked for phones in name, area and description; I added
   the holder's name too, since it is public and has no reason to hold a
   number. Say if it should not.
2. **What counts as a phone**: any number libphonenumber calls valid when
   read as Croatian, premium-rate and foreign ones included, also when
   written with ",", "*" or "_" between the groups, with keycap emoji or
   other digits, or glued to a word ("mob0917781234"; since 5 December
   2026, which also added email addresses and "@name" user names). Not
   caught: a number without its leading 0 ("91 778 1234"), with a letter
   for a digit ("O91", "l234") or spelled out in words. The "Sumnjiv
   oglas?" link is the backstop for those. Ages, weights, house numbers,
   postcodes, dates with or without a time and a 15-digit chip-like run
   pass (unit tests).
3. **Errors** name where the thing belongs: "Poveznica na video" for links,
   "IBAN za donacije" for an IBAN when fundraising is on (otherwise only
   "people can write to you through the site"), "Telefon" and its tick for
   phones. Only the first problem in a field is shown.
4. **Not checked**: staff edits in the admin, private fields, and reports
   saved before this change (nothing is deployed, so no command lists them;
   one would be about 20 lines if a copy of real data ever needs checking).
5. **Phone after confirmation**: a ticked number shows only once the poster
   has confirmed their address for that report (since 5 December 2026: a
   private link opened in the browser that posted the report, or the
   "Da, ovo je moj oglas" button on the page any such link opens; see the
   5 December section). Confirmation is per report: posting a second report
   with the same address needs its own confirmation.

## Phone kinds, links and IBANs in messages (4 December 2026): confirm or change

Fixes after the third review. Unit-tested; the new BDD scenarios in
`posting.feature`, `contact.feature` and `links.feature` passed on native
Windows later the same day, unchanged.

1. **Which phone numbers are accepted** (`contacts/phones.py`,
   `CALLABLE_KINDS`): mobile, landline, VoIP and toll-free (0800: the caller
   pays nothing, so nobody earns from it). Refused, by libphonenumber's own
   classification: premium rate (060, 061, 064, 065, 069, foreign 900
   numbers), shared cost, universal access (072, 062), personal numbers
   (074, 075, British 070), pagers and voicemail. The last three kinds are
   more than the review asked for; say if any should be allowed. A stored
   number of a refused kind is never shown publicly, and its poster must
   replace it the next time they save the edit form.
2. **Letters and extensions** in a phone number are refused with one
   message ("Upiši broj samo znamenkama, bez slova i bez lokala, na primjer
   091 123 4567."); "lokal" is my word for an extension.
3. **Domain endings read as sentence starts** (`messaging/safety.py`,
   `SENTENCE_WORD_TLDS`): to, su, si, me, ba, at, de. "ga.To je" is let
   through when one word stands before the dot, the ending has a capital
   and small letters, and no path follows; also after the abbreviations
   npr, tj, itd, sl, tzv, ul, br ("npr.to"). The price: a bare "example.To"
   gets through, while "example.to", "EXAMPLE.TO" and "t.Me/x" stay
   blocked. Still refused as links: "Javi se.Net mi ne radi", "ga.to je"
   in small letters, and a message all in capitals ("DA.TO JE ON").
4. **No link-detection library was added.** linkify-it-py (MIT, 2.2.0 of
   August 2026) and urlextract (MIT, 1.10.0 of October 2026) are
   maintained, but both match every country ending without regard to case,
   so "doma.To" is a link for them too; the sentence rule would still be
   ours.
5. **Still not blocked in messages**: look-alike letters of other
   alphabets, "example dot com", endings missing from the list, an IBAN
   with words between its groups (listed in `blocked_reasons`).

## Flagging a report and the raised limits (4 December 2026): confirm or change

Built from your approval of the user review. Seen only in the BDD suite's
headless Chrome and one phone-size screenshot of the form; nobody has
used it on a phone or looked at the admin list on a real screen.

1. **Someone must look at the flags.** Moderators see flags in the admin
   list "Dojave o sumnjivim oglasima" and, since 5 December 2026, as a
   count on the admin's front page, next to the count of reported
   conversations. A report that three
   networks flagged stays off the site until a moderator opens that list.
   Decide who looks, and how often. Since 5 December 2026 `OPERATOR_EMAIL`
   gets "Čeka te odluka" when a report goes to "being checked", a
   conversation is reported or a message is held (see the section at the
   top); the hourly ceiling below still only writes an error to the log.
2. **Three networks hide a report** (`FLAGS_TO_HIDE=3`). Three honest
   neighbours on one mobile address count as one. One determined person
   counts as one network per IPv4 address or IPv6 /48 they control: three
   for home, phone and work, hundreds for someone who rents addresses or
   uses a VPN. What bounds that since the fifth security review: visitors'
   flags take at most `FLAG_HOLDS_PER_HOUR` (10) reports an hour off the
   site, site-wide; later flags are listed but hide nothing until the hour
   has passed. Raise or lower either number, or set `FLAGS_TO_HIDE=0` to
   only list flags.
3. **A report a moderator kept is never hidden by flags again**, however
   many arrive later. They are still listed. If a kept report is later
   edited into a scam, only a moderator can hide it.
4. **The poster is emailed** when their report goes to "Na provjeri",
   only at a confirmed address (since 5 December 2026; section "Someone to
   write to"). They also see it on the manage page: "Provjeravamo ovaj oglas jer ga je više
   posjetitelja označilo kao sumnjiv. Dok ga moderator ne pogleda, drugi
   ga ne vide. Oglas nije obrisan i pogledat ćemo ga što prije." While it is being checked they can
   edit it, delete it or (since 5 December 2026) mark it resolved, but not
   extend it. Marked resolved, it stays off public pages until a moderator
   decides. Its reminder emails are skipped.
5. **What a flag stores**: the reason, up to 500 characters of text, the
   time, and an HMAC of the visitor's network (IPv4 address, or IPv6 /48)
   that is emptied when a moderator decides. Kept `FLAG_RETENTION_DAYS=90`
   days after the report ended (resolved, expired or off public pages). An
   undecided flag on a long-running report keeps its network hash that
   long. The privacy page (still a draft) says so; it needs the legal read
   with the rest.
6. **Limits per connection, raised**: reports 5 to 20 an hour,
   new conversations 10 to 60 a day, lost-link requests 5 to 20 an hour,
   alert sign-ups 10 to 30 a day; new: 20 flags a day. The limits per
   email address and per report are unchanged. Reasons in
   `docs/DECISIONS.md`, "Limits per connection".
7. **`NUM_PROXIES` must be right in production.** Behind a reverse proxy
   with `NUM_PROXIES=0` every visitor has the proxy's address: all limits
   then apply to everybody together and no report is ever hidden by flags.
   Since 5 December 2026 the app logs an error when it sees such an
   address, and refuses requests that do not fit a value set too high
   (section "The visitor's address, limits and uploads").
8. **Wording**: link "Sumnjiv oglas? Javi nam"; reasons "Prijevara ili
   traženje novca", "Uvredljiv ili lažan sadržaj", "Nije oglas o
   životinji"; button "Pošalji moderatorima"; thank-you "Hvala što si nam
   javio/la"; moderators' word for a flag is "dojava". The link is not
   shown to the browser that posted the report.

## Vets and shelters for emergencies (4 December 2026): confirm or change

Built: `/hitno/` and
`/veterinari/` (`docs/ARCHITECTURE.md`, "Places"). Switched off
(`PLACES_VISIBLE=0`) and the list is empty: no real clinic, address or
number is in the repository.

### Only you can do, before switching it on

- **Draft places wait for you in the admin** (since 6 December 2026, your
  decisions of that day). Vets collected from each place's own website,
  Zagreb first and then all of Croatia, are loaded with `python manage.py
  load_places` (from places/data/drafts.json, which another builder
  writes), every one unpublished. Until you publish one it is
  unconfirmed and on no page. For each draft, in "Veterinari i
  skloništa": open its sources (the links under "Odakle je nacrt
  (interno)"), read what they say and do not say, check the pin with
  "Otvori spremljenu točku na openstreetmap.org", correct what differs,
  then publish in one of two ways:
  - **after a phone call**: fill in "Zadnja provjera telefonom" and
    "Provjerio/la"; the page says "Provjereno telefonom: <date>";
  - **without a call**: just tick "Objavljeno"; the page says "Prema
    njihovoj stranici, pročitano <date> Nazovi prije dolaska." and never
    claims a call. Its hours count as old 60 days after the sources were
    read.
  A place without its point, or with neither a call nor sources, cannot
  be published. The public notes ("napomena") are yours to write; the
  file never fills them.
- **Or enter a place by hand**: name, address, the point, the number, the
  hours as they tell you, what holds on holidays, any night surcharge.
  The date of the call goes in "Zadnja provjera telefonom"; a place
  entered by hand has no sources, so it needs the call.
- **Chosen for you, change if you like:** the website line's wording; a
  place may be anywhere in `PLACES_AREA_BBOX` (a rough box round Croatia
  that also takes in parts of the neighbours, Sarajevo included); the
  file may not carry the public notes or any field it does not name.
- **Have a vet read the wording** of both pages. They say only "always call
  before you go" and one sentence why; there is no medical advice.
- Then set `PLACES_VISIBLE=1`.
- **Asked on 5 December 2026; (a) answered on 6 December 2026** (drafts
  from each clinic's own website, above), (b) still open: you opened `/hitno/` in the
  local preview (the local launcher switches it on) and asked "where is
  the map". The page shows an empty list and only a link to a map. Two
  things to decide: (a) fill the list from public sources (OpenStreetMap
  and each clinic's own website), shown as "not checked by phone" with a
  call button and no "open now" claim, so the page is useful before you
  have phoned anyone; (b) put the map on `/hitno/` itself instead of
  behind a link. Nothing was changed.

### Chosen for you

- **Directions open Google Maps** through a plain link (nothing loads from
  Google before the click). Alternatives: an OpenStreetMap link, or a
  `geo:` URI that opens the phone's own maps app but does nothing on most
  desktops.
- **A phone check counts for 60 days** (`PLACES_CHECK_VALID_DAYS`; for a
  place not phoned, from the day its website was read). After
  that the place shows "Radno vrijeme nismo nedavno provjerili, nazovi prvo", never
  "open", and stays on the page with its number. Shorter is safer and more
  work for you.
- **Holidays**: each place has a rule (Sunday's hours by default, closed,
  or open all day), applied on Croatian public holidays from the
  `holidays` library. A place with special hours on one holiday cannot be
  entered; use the public note.
- **No OpenStreetMap pins yet.** Keeping a copy of OSM data brings ODbL
  duties (attribution, share-alike for a derived database) that need a
  legal read.
- **No correction channel yet.** A visitor who finds a wrong number can
  only tell you some other way.
- **Wording**: "Prema našim podacima: otvoreno sada (do 22:00)" and the
  other lines are yours to change in `locale/hr/LC_MESSAGES/django.po`.
- **Order**: 0-24 first, then open now, then the rest by name. Not by
  distance from the visitor: that needs their location.

## Messages: notice, second message, photos, warnings (4 December 2026)

Your four decisions are built. These are the choices made inside them.

1. **Private photos have their own storage** since 5 December 2026 (a
   folder outside the media folder, or a private bucket with S3; section
   "Privacy fixes after the security review"). A message photo is served only by a page address that
   checks the conversation's rights.
2. **The browser that started a conversation can add messages, not read.**
   A finder who has not opened the emailed link can write again from the
   same browser, but cannot see the conversation, your replies or photos
   there. Reading needs the link. The other choice (let that browser read
   too) would show an owner's replies to whoever typed someone's address.
3. **The one notice says nothing about the message.** Subject "Netko ti je
   pisao o oglasu", the report's name and the link. One per report, ever:
   if the poster ignores it, a second finder sends nothing. One per
   conversation instead is a small change.
4. **The warning looked at the address, not at the words.** Changed on
   5 December 2026 (section "Scam safeguards after the user review"): it
   now looks at the words and who wrote
   them, and the label "nepotvrđena adresa" is gone.
5. **Refused names**: veterinar, sklonište, azil, policija, udruga,
   moderator, administrator and the site's name, anywhere in the name. A
   real vet who writes as "Veterinarska stanica X" is refused too and must
   use a personal name. So is any name with a word that starts with one of
   these stems. The list grew on 5 December 2026 (section "Scam safeguards
   after the user review").
6. **One photo per message, same limits as report photos.** The photo's
   GPS is dropped, not kept.
7. **Not seen by anybody**: the new pages and emails on a screen or a real
   phone (only by the headless browser of the BDD suite), the photo field on
   a real phone's camera picker, the notice in a real mailbox, and any of it
   with S3 storage. No test shows that a photo's file is gone from storage
   after its conversation is deleted (only that its address answers 404).
8. **The privacy page** has two new paragraphs (message photos, the one
   notice). It is still a draft for the lawyer.

## The district from the pin (4 December 2026): confirm or change

Built from your decision (the 17 gradske četvrti, official names, the
City's own file). Details: `docs/ARCHITECTURE.md`, "Where a report is".

1. **How the typed text and the district are joined.** Nothing typed: the
   district. Typed text that does not name it: both, "Kod Cvjetnog placa,
   Donji grad". Typed text that names the district or a place in its name
   ("Trešnjevka", "Žitnjak", any case, with or without diacritics): only
   what was typed, so "Trešnjevka" stays less exact than "Trešnjevka -
   sjever". Typed text the district only completes ("Dubrava"): the district
   alone, "Gornja Dubrava". The match is by letters, so "Maksimirska cesta"
   counts as naming Maksimir.
2. **A pin near a boundary can show the neighbouring district**, because
   the district is that of the 150 m public place (the privacy rule). A
   poster who minds can type the area.
3. **Computed on every page view, not stored.** No migration and no
   backfill; old reports show a district at once. The cost: the list cannot
   be filtered by district until it is stored.
4. **The date in the credit.** The file's data is dated 3 February 2025
   (shown as "stanje 3. 2. 2025."); the portal's record was last changed on
   15 April 2026. The licence asks for "the date of the last change"; say
   if you read that as the portal's date.
5. **Where the credit is shown.** A new "Izvori podataka" section at the
   end of the privacy page, and `THIRD_PARTY_NOTICES.md`. Not in the footer.
6. **Not seen by a person.** The district on cards, the report page, the
   poster and the share image was checked by the BDD suite as text; nobody
   has looked at how a long line ("Kod Cvjetnog placa, Gornji grad -
   Medveščak") wraps on a phone, on the poster or on the share image.
7. **Known places were checked against the City's file and common
   knowledge** (Zrinjevac in Donji grad, lake Jarun in Trešnjevka - jug),
   not against the City's map viewer.

## Visual pass after the design review (4 December 2026): confirm or change

Built from the designer's and the engineer's review, on branch
`review-fixes`. Seen only in headless Chrome at 375, 768 and 1280 px.

1. **Home photo**: the chickens behind the cat cannot be cropped out with
   `object-position`; they sit right behind its ears. Replace
   `static/img/hero-cat-*.jpg` with your own photo when you can.
2. **Brand mark**: redrawn and approved since (section "Fixes after the
   design, user and engineering reviews").
3. **One lavender tile per page**: kept for the "what to do" tile (the next
   step for visitors, the search plan or the finder's "Što sada?" for the
   poster) and the secret-mark reminder in a conversation. The contact form,
   sharing, the fundraiser, notices and the "Dodaj više detalja" fold are
   now plain or outlined, separated by thin lines.
4. **One filled button per page or form**: "Napiši poruku" and the video
   button are outlined; on the manage page "Uredi podatke" is the filled one
   and "Ljubimac je doma" is outlined in green (it was filled green).
   "Nazovi ..." stays filled. Deleting moved to the end of the manage page.
   Changed on 5 December 2026: "Napiši poruku" is filled again, "Podijeli"
   is the poster's filled button and "Ljubimac je doma" is no longer green
   (section "Design and accessibility fixes, first batch").
5. **Footer**: a new "Obavijesti e-poštom" link to the alerts page, next to
   the two links it had.
6. **Filters on a phone**: the four type chips scroll sideways at 375 px
   ("Viđeni" is half off screen until you swipe). On a desk the folded
   filters are shown open with CSS (`::details-content`); a browser without
   it (Firefox before 143, older Safari) shows "Filtri" closed there too.
7. **The 500 page** now loads the site's stylesheet instead of its own
   inline style (the Content-Security-Policy refuses it). If the stylesheet
   cannot be served, it is plain text, still readable.

## Review fixes (4 December 2026, branch `review-fixes`): confirm or change

Built from your two decisions ("add opt-in phone on report and poster, photo
optional for sightings") and three reviews.

### Planned for the next round, not built

- An "O nama" / contact page. It needs your name and a way to reach you.
- The city shelter's phone number in the search plan and the finder's "Što
  sada?" box. Nobody has verified one, so the texts name the shelter only.
- A "Moji oglasi" page for people who post often (rescuers, shelters).

### Reviewers' advice you may want to follow

- Keep `FUNDRAISING` off at launch; later allow it only for rescue groups
  you have verified by hand.
- One reviewer suggested fewer consent checkboxes and moving fields out of
  "Dodaj više detalja". Both are your settled decisions, so nothing was
  changed then. The nearby-finds checkbox, added later that day, sits
  outside the fold next to the consents.

### Chosen for you

1. **Home page line**: "Diši. Zajedno ćemo to riješiti." read as
   patronising to a reviewer; it is now "Objavi oglas za dvije minute.
   Pokazat ćemo ti što dalje."
2. **The public phone**: checkbox "Prikaži moj broj na oglasu i plakatu",
   help "Svatko tko otvori oglas ili vidi plakat moći će te nazvati, pa i
   prevaranti. Bez kvačice tvoj se broj nikad ne prikazuje." The report page
   shows a "Nazovi 091 778 1234" button above the contact form (never to the
   poster's own browser); the poster prints "Nazovi ..." in large type above
   the QR code. Numbers are now checked and stored with libphonenumber
   (`phonenumbers`, Apache-2.0): an unreadable number is refused with an
   example. Older free-text numbers are read the same way and never shown if
   unreadable.
3. **Grammatical gender**: a cat of unknown sex is "mačka", a male one
   "mačak"; a dog is "pas" whatever its sex; other animals "životinja". The
   list filters say "Nestali / Pronađeni / Viđeni" (plural, for many
   reports). Sentences in the past tense to the reader use "-o/la".
4. **Finder's "Što sada?"**: water and safety, do not let it go, any vet can
   read the microchip (no claim that it is free), tell the Dumovec shelter
   within the time the law sets (wording from `docs/DECISIONS.md`), ask for
   older photos or the health booklet before handing the animal over.
5. **Text for Facebook groups**, from public fields only, for example
   "NESTALA MAČKA, Trešnjevka. Mrvica, siva. Zadnji put viđena 4. 12. oko
   9:30. Ako je vidite, javite se ovdje: <link>". WhatsApp sends the same
   text. A dog's colours read "boja: smeđa", because the colour words are
   feminine.
6. **Share image**: a call to action above the address ("Vidiš li je? Javi
   se:", "Je li tvoj? Javi se:"), and "Zagreb" under the area name unless
   the area already names Zagreb. A sighting without a photo gets a text-only
   image; cards and the report page show a lavender "Bez fotografije" box.
7. **New libraries**: `phonenumbers` (phones) and `django-localflavor`
   (Croatian IBAN check, replacing the hand-written mod-97). Both BSD or
   Apache, maintained, no network.
8. **Video players**: YouTube's and Instagram's players run in a sandboxed
   frame (checked to load and play in Chrome on 4 December 2026). Facebook's
   and TikTok's: see "Security headers, admin lockout, dependency audit".

## Video, fundraiser links and donation IBANs (4 December 2026): confirm or change

Built as you asked (links only, never hosted, never fetched, fixed rules, no
paid service; IBANs because "usually people in Croatia just give IBAN").

### Open, only you can settle (before switching fundraising on)

- **Nobody has checked Croatian law** on publicly collecting donations (the
  rules on humanitarian collections) or on publishing a named person's IBAN
  on a public page. A lawyer should read this together with the privacy page.
- **The site cannot verify that an IBAN belongs to the poster**, or that a
  fundraiser is honest. The warning says so; nothing more is checked.
- **A found report with an IBAN looks like the documented fake-finder scam**
  ("pay me and I return your pet"), and the report page of a found report
  tells visitors "never pay anyone to get an animal back". The fields are on
  lost and found reports because rescuers who found an injured animal do
  collect for vet bills; limiting them to lost reports is a one-line change
  in `reports/forms.py` (`FUNDRAISER_TYPES`). The message rules in
  `messaging/safety.py` (no links or IBANs in messages) are unchanged.

### Chosen for you

1. **Accepted video sites:** Instagram (reel, post, IGTV), TikTok (only
   full `tiktok.com/@name/video/<number>` links; `vm.tiktok.com` short
   links are refused, because only TikTok knows where they lead), YouTube
   (`watch`, `shorts`, `youtu.be`) and Facebook (videos, `watch`, reels,
   `/share/` links, `fb.watch`). Facebook reels, `/share/` and `fb.watch`
   links are shown as a plain link to Facebook, without a player.
2. **One video link, one fundraiser link and one IBAN per report**, all
   optional, all public, editable by the owner on the edit page. The video
   field is on every report type; the fundraiser link and IBAN only on lost
   and found reports (a sighting has nobody collecting money for the
   animal). A report may have a link, an IBAN, or both.
3. **One switch for both, off:** `FUNDRAISER_LINKS` was renamed
   `FUNDRAISING` (`FUNDRAISING=0`). Accepted fundraiser hosts when on:
   `4fund.com` and `gofundme.com` (`FUNDRAISER_HOSTS`). Both are shown only
   while the report is active, never on resolved or expired ones.
4. **IBAN rules:** Croatian only (`HR` and 19 digits, 21 characters), ISO
   13616 mod-97 check, typed with or without spaces and in any case, stored
   upper case without spaces, shown grouped in fours ("HR12 1001 0051 8630
   0016 0") with a "Kopiraj IBAN" button (only where the browser can copy;
   otherwise the number is plain selectable text). The account holder's name
   (up to 70 characters) is required with an IBAN and the other way round.
   Errors: "Ovo nije hrvatski IBAN. Hrvatski IBAN počinje s HR i ima 21 znak
   (HR i 19 znamenki)." and "Ovaj IBAN nije ispravan: kontrolni broj se ne
   slaže. Provjeri jesi li točno prepisao/la sve znamenke." No payment
   barcode (it would need a new library).
5. **The warning next to a fundraiser or IBAN:** "Repići ne vodi i ne
   provjerava ovo prikupljanje novca. Daj novac samo ako poznaješ osobu ili
   udrugu koja ga vodi. Repići od tebe nikad ne traži novac." (the name
   comes from `SITE_NAME`). The tile is headed "Prikupljanje novca".
6. **The line under the video button:** "Video dolazi s Instagrama i
   učitava se tek kad pritisneš gumb." (and the same for the other sites).
7. **Visitors can flag a report** since 4 December 2026 (section "Flagging
   a report and the raised limits").
   Moderators can empty any of these fields on a report's admin page,
   remove all of them from many reports with the new "Ukloni video,
   poveznicu na prikupljanje novca i IBAN ..." action, or hide the report as
   before.
8. **The privacy page** (still a draft) now says that a video link is
   public and that pressing play loads content from that site, which may
   set cookies; with fundraising on, it also says the fundraiser link, IBAN
   and holder's name are public, that the site never handles money and
   does not check whose account an IBAN is. The IBAN field's help text says
   it will be shown publicly.
9. **Nothing was played for real.** The suite checks which address the
   page asks for and that it asks nothing before the press, with every
   outside request blocked. Please open a report with a reel, a YouTube
   video, a TikTok and a Facebook video in your own browser and press play.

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
   list shows filters beside the results. On a phone the type is a row of
   chips and the other filters fold under "Filtri" (4 December 2026).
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
   conversation. The page after sending is now "Provjeri e-mail" for
   everyone. (`docs/ARCHITECTURE.md`, "Starting".)
2. **Who gets reminder emails.** Only owners who confirmed their address
   (since 5 December 2026, see "Security fixes: confirming an address")
   after opening the private link from
   the first email. An owner who only uses the browser gets none. One
   condition in `reports/tasks.py` (`send_nudge`).
3. **Reminder links.** Signed, valid 60 days, can only extend or resolve that
   one report. Since 5 December 2026 they also stop working when the report
   is made active again and when "Pošalji mi moje poveznice" sends fresh
   links for its address (`Report.reminder_links_run`); a dead link opens
   "Ova poveznica više ne radi" with that button. One link cannot be
   revoked on its own.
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

1. **Lost-link form** ("Pošalji mi moje poveznice"). 3 requests per hour
   per address: up to 72 link emails a day to a poster, and each request
   kills the older links to the address's reports and, since 5 December
   2026, to every open conversation in which it is a confirmed participant
   (the new email still arrives).
2. **Contact form, a finder's address from a stranger's browser.** Since the
   message is dropped and a fresh link is emailed (decision 1 above), anyone
   who knows a finder's address and the report can, by filling in the form
   with that address, (a) make the site email the finder "A new link to your
   conversation" and (b) rotate the finder's token, so every link in the
   finder's earlier emails stops working. The finder's browser cookie keeps
   working and the new email has a working link. Bounded by the daily limits
   (`CONTACT_START_EMAIL_LIMIT`, 5 per address, across all reports, and
   `CONTACT_START_IP_LIMIT`, 60 per connection, both per day). Each attempt also spends the
   finder's own daily allowance, so the stranger can stop the finder from
   starting a conversation about another report until the window ends.
   Since 5 December 2026 only the first try from a browser sends the email
   and spends the allowance; a stranger who clears cookies between tries
   still can. The stranger cannot read or add messages, learn the link, or
   learn whether the address wrote about the report: the page, the status,
   the cookie (its decoy differs per browser) and the limits are the same
   as for a first message (`docs/ARCHITECTURE.md`, "Starting"). Options: keep it; do not rotate (send the existing link, which
   needs storing it unhashed); or send a fresh link at most once a day per
   conversation. Nothing changed meanwhile.
3. **Confirmed alert subscriptions have no time limit.** Kept until the stop
   link is used.
4. **There is no limit per poster.** New conversations are limited per
   connection (60 a day, 3 a day about one report) and per sender address
   (5 a day), so many connections and addresses can each start a
   conversation with one poster.
5. **Two quiet defaults** (seen on 8 December 2026, left as they are): a
   "near" search on the reports list with a place and no distance uses
   5 km without saying so (`reports/forms.py`, `DEFAULT_NEAR_KM`), and a
   photo whose GPS lacks its N/S or E/W tag is read as north and east
   (`reports/images.py`, `extract_gps`). Say it on the page, refuse the
   input, or keep them.

## Things only you can do

1. **Choose a LICENSE.**
2. **Legal read of the privacy page** (it now also covers alerts, flags,
   message photos, the data sources, admin sign-in records, the rate
   limiter's counters and cookies). It says the data is kept "on servers in
   the European Union", which nothing deployed backs yet.
3. **Vets and shelters pages (slice 4):** built and switched off; they
   need phone-verified numbers and a vet's review before
   `PLACES_VISIBLE=1` (section "Vets and shelters for emergencies").
4. **Docker and CI:** there is no Docker on the Windows machine, and Docker
   has never been run. CI runs only by hand; it ran twice by accident on
   push, failed both times, and has not been fixed or run since
   (`CLAUDE.md`, known problem 1).
5. **Real-world checks nobody has done:** the site on a real phone; the
   poster printed on paper and its QR code scanned; the share image posted to
   a social network; any email in a real inbox; a native speaker's read of
   the new Croatian texts; a run on Linux.
6. **Photo matching (slice 5):** built, but needs your private evaluation
   photos (50 to 100 animals, photos from different days) before matches are
   shown to anyone; see "Photo matching (slice 5, 2 December 2026)".
