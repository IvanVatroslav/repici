Feature: First aid and poisons
  A person in a panic finds what to do until they reach a vet: first a vet
  to call, then the three rules every source agrees on, then a search and
  the entries. Staff keep the entries in the administration. Nothing is
  public before someone has checked it: an entry is published only with
  its sources and the date a vet read it, or the date someone compared
  every line with its sources, and the page says which. Only published
  entries show, each only in the languages its text is filled in.

  The entries are the repository's drafts, loaded with the app's own
  loader. "Published as compared with its sources" means the file the
  scenario loads gives yesterday as the day of that check; "a vet has read
  and published" means the editor entered yesterday as a vet's reading in
  the administration, because a file never says a vet read anything.
  Marko is a visitor. The section is switched on in the main test instance
  and off in the second one.

  Scenario: Where the section is switched off, it does not exist and nothing links to it
    Given the first-aid entries "cokolada" and "ljiljani" are published as compared with their sources
    Then the first-aid list and the entry "cokolada" exist where the section is on
    And the first-aid list and the entry "cokolada" do not exist where the section is off
    When Marko opens the home page where the section is switched off
    Then he sees no link to the first-aid section
    And the sitemap where the section is off lists no first-aid page

  Scenario: With nothing published, the section does not exist and nothing links to it
    # No page is an empty shell (places.public.places_shown is the model).
    Given the first-aid drafts are loaded
    And the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    Then the first-aid list and the entry "cokolada" do not exist, in Croatian or in English
    When Marko opens the home page
    Then he sees no link to the first-aid section
    When Marko opens the emergency page
    Then he sees no link to the first-aid section
    When Marko opens the privacy page
    Then he sees no link to the first-aid section
    And he sees no heading "Pretraživanje prve pomoći"
    And the sitemap lists no first-aid page

  Scenario: Where no entry has English, the English section does not exist
    Given the first-aid entry "ljiljani" is published as compared with its sources, without its English text
    Then the English first-aid list does not exist
    When Marko opens the English home page
    Then he sees no link to the first-aid section
    When Marko opens the first-aid list
    Then the page offers no English twin
    And the sitemap lists the first-aid list only in Croatian

  Scenario: The list and every link to it, with a vet to call first
    Given the first-aid entries "cokolada" and "udario-ga-auto" are published as compared with their sources
    And the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When Marko opens the home page
    Then the footer links "Prva pomoć i otrovi" to the first-aid list
    And the home page's line about injured animals links "Prva pomoć" to the first-aid list
    When Marko opens the emergency page
    Then the box about calling first links to the first-aid list
    When Marko opens the first-aid list
    Then the first thing under the heading is "Prvo nazovi veterinara" with the link "Pronađi najbliže veterinare" to the emergency page
    And the page says "Ne izazivaj povraćanje, osim ako ti veterinar to kaže."
    And the page says "Ne daj mu nikakav lijek za ljude."
    And the page says "Ne čekaj da vidiš što će biti: znakovi mogu doći satima kasnije."
    And the list has these entries under these kinds:
      | kind              | entry                   | animal      | urgency          |
      | Otrovi            | Čokolada, kava i kofein | Mačke i psi | Odmah veterinaru |
      | Ozljede i bolesti | Udario ga je auto       | Mačke i psi | Odmah veterinaru |

  Scenario: The list follows the Croatian alphabet
    # Č after C, Lj a letter of its own after L.
    Given the first-aid entries "puzomor", "ljiljani", "luk-i-cesnjak", "deterdzenti", "cokolada" and "baterije" are published as compared with their sources
    When Marko opens the first-aid list
    Then the list has the entries "Baterije (i gumbaste)", "Čokolada, kava i kofein", "Deterdženti, kapsule za pranje i sredstva za čišćenje", "Luk, češnjak i vlasac", "Ljiljani" and "Sredstvo protiv puževa (metaldehid)"

  Scenario: The vet tile finds the three nearest vets on the page itself
    # The same script and data as the emergency page (places.feature); the
    # places are invented.
    Given the first-aid entry "cokolada" is published as compared with its sources
    And Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name                      | hours | away |
      | Probna ambulanta Zvono    | none  | 2 km |
      | Izmišljena ambulanta Šapa | none  | 1 km |
      | Probna ambulanta Brk      | none  | 4 km |
      | Probna ambulanta Rep      | none  | 3 km |
    When Marko opens the first-aid entry "cokolada"
    Then the page's one filled button is "Pronađi najbliže veterinare"
    When he presses "Pronađi najbliže veterinare" on the page
    Then the nearest vets are, in this order: Izmišljena ambulanta Šapa, Probna ambulanta Zvono, Probna ambulanta Rep
    And the place "Izmišljena ambulanta Šapa" shows "1,0 km zračnom linijom"
    And the page's one filled button is "Nazovi 091 555 0102"
    And each place in the vet tile shows only its name, its distance and one call button
    And the vet tile says once, under its places, "Radno vrijeme nije potvrđeno, nazovi prvo"
    And the vet tile links "Više veterinara" to the emergency page
    And the page does not credit the register

  Scenario: The vet tile says how a register place is known, and the page ends with the register's credit
    Given the first-aid entry "cokolada" is published as compared with its sources
    And Marko's browser knows he is in the centre of Zagreb and lets the site know
    And these register places are loaded from a file:
      | name                         |
      | Probna ambulanta iz upisnika |
    And the moderator has published "Probna ambulanta iz upisnika" without a phone call
    When Marko opens the first-aid entry "cokolada"
    And he presses "Pronađi najbliže veterinare" on the page
    Then the nearest vets are, in this order: Probna ambulanta iz upisnika
    And the vet tile says once, under its places, "Prema Upisniku Ministarstva poljoprivrede, preuzeto 30. 11. 2026. Nazovi prije dolaska."
    And the page ends with the register's credit, outside the vet tile

  Scenario: With no place published, the vet tile says to call your own vet
    Given the first-aid entry "cokolada" is published as compared with its sources
    When Marko opens the first-aid list
    Then the vet tile says "Nazovi svog veterinara." and nothing on the page links to the emergency page

  Scenario: A draft never shows, a published entry does
    Given the first-aid entry "cokolada" is published as compared with its sources
    And the first-aid drafts are loaded
    When Marko opens the first-aid list
    Then the list has only the entry "Čokolada, kava i kofein"
    When Marko searches the first-aid list for "ljiljan"
    Then he is told "Ništa nije pronađeno za „ljiljan”"
    And the entry "ljiljani" does not exist, in Croatian or in English
    And the sitemap lists the first-aid list and the entry "cokolada", in Croatian and in English
    And the sitemap does not list the entry "ljiljani"

  Scenario: Staff read a draft on the real page, under the staff band and with no vet's date
    Given the first-aid drafts are loaded
    Then the entry "ljiljani" does not exist, in Croatian or in English
    When the moderator signs in to the administration
    And the moderator opens the first-aid entry "ljiljani"
    Then he sees the heading "Ljiljani"
    And the staff band says "Samo za osoblje: nacrt. Veterinar ovo nije pročitao. Posjetitelji ne vide ovu stranicu." and "Prva pomoć je za posjetitelje isključena."
    And the page says nothing about a vet having read it
    And no cache may keep the moderator's page and search engines are asked not to index it
    When the moderator opens the English first-aid entry "ljiljani"
    Then he sees the heading "Lilies"
    And the page says nothing about a vet having read it

  Scenario: Staff see the drafts in the list and the search, visitors only what is published
    Given a vet has read and published the first-aid entry "cokolada"
    And the first-aid drafts are loaded
    When the moderator signs in to the administration
    And the moderator opens the first-aid list
    Then the staff band says "Samo za osoblje: popis pokazuje i nacrte koje veterinar nije pročitao. Posjetitelji ih ne vide."
    And the row "Ljiljani" is marked "Nacrt"
    And the row "Čokolada, kava i kofein" is not marked "Nacrt"
    And no cache may keep the moderator's page and search engines are asked not to index it
    When he types "ljiljan" into the first-aid search without pressing the button
    Then the first entry found is the draft "Ljiljani"
    When the moderator opens the first-aid entry "cokolada"
    Then the page has no staff band
    And the entry says a vet read it yesterday
    When Marko opens the first-aid list
    Then the list has only the entry "Čokolada, kava i kofein"
    And the page has no staff band
    And the sitemap does not list the entry "ljiljani"

  Scenario: On a phone, staff see the search begin on the first screen, under the staff band
    # The band's sentence about drafts is reading size on these pages, so the
    # band does not push the search off a 375x800 phone's first screen. With
    # nothing published the band is at its tallest: drafts, and the section
    # switched off for visitors.
    Given the first-aid drafts are loaded
    And the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When the moderator, signed in, opens the first-aid list on a phone 375 by 800 px
    Then the page has the staff band, and the search field starts on the first screen

  Scenario: Staff see the section where it is switched off for visitors
    Given a vet has read and published the first-aid entry "cokolada"
    When the moderator signs in to the administration
    And the moderator opens the first-aid entry "cokolada" where the section is switched off
    Then the staff band says "Prva pomoć je za posjetitelje isključena."
    And the entry says a vet read it yesterday
    And the first-aid list and the entry "cokolada" do not exist where the section is off

  Scenario: Publishing is refused until a vet has read the entry or its lines were compared with its sources
    Given the first-aid drafts are loaded
    When the moderator signs in to the administration
    And he ticks "Objavljeno" on the first-aid entry "Ljiljani" and saves it
    Then he is told "Unos se može objaviti tek kad ga veterinar pročita ili kad se svaki redak usporedi s izvorima. Prvo upiši jedan od ta dva datuma."
    And the entry "ljiljani" does not exist, in Croatian or in English
    When he fills in yesterday as the day a vet read it, ticks "Objavljeno" and saves it
    Then the entry "ljiljani" exists
    When he ticks "Objavljeno" on the first-aid entry "Krpelj" and saves it
    Then he is told "Unos se može objaviti tek kad ga veterinar pročita ili kad se svaki redak usporedi s izvorima. Prvo upiši jedan od ta dva datuma."
    When he fills in yesterday as the day it was compared with its sources, ticks "Objavljeno" and saves it
    Then the entry "krpelj" exists
    When Marko opens the first-aid entry "krpelj"
    Then the entry says it was put together from its sources and no vet has read it

  Scenario Outline: The search finds "<phrase>"
    Given all the first-aid drafts are published as compared with their sources
    When Marko searches the first-aid list for "<phrase>"
    Then the first entry found is "<entry>"
    And the address of the page has the search in it

    Examples:
      | phrase                        | entry                                     |
      | cokolada                      | Čokolada, kava i kofein                   |
      | pas pojeo čokoladu            | Čokolada, kava i kofein                   |
      | ljiljane                      | Ljiljani                                  |
      | grozdje                       | Grožđe i grožđice                         |
      | antifirz                      | Antifriz                                  |
      | mačak ne može piškiti         | Mačka pokušava mokriti, a ne ide          |

  Scenario: The search works as you type, under the site's Content-Security-Policy
    Given all the first-aid drafts are published as compared with their sources
    When Marko opens the first-aid list
    And he types "udario ga auto" into the first-aid search without pressing the button
    Then the first entry found is "Udario ga je auto"
    And the page told screen readers how many entries it shows
    And the address of the page has the search in it

  Scenario: The search works without JavaScript
    Given all the first-aid drafts are published as compared with their sources
    And Marko's browser has JavaScript switched off
    When Marko opens the first-aid list
    And he types "krpelj" into the first-aid search and presses "Traži"
    Then the first entry found is "Krpelj"

  Scenario: A search that finds nothing says so, keeps the vet first and shows the whole list
    Given the first-aid entries "cokolada" and "krpelj" are published as compared with their sources
    When Marko searches the first-aid list for "nogomet"
    Then he is told "Ništa nije pronađeno za „nogomet”"
    And the page says "Prvo nazovi veterinara"
    And the list has the entries "Čokolada, kava i kofein" and "Krpelj"

  Scenario: A search that finds entries counts them and leads back to the whole list
    Given the first-aid entries "cokolada" and "krpelj" are published as compared with their sources
    When Marko searches the first-aid list for "pas pojeo cokoladu"
    Then he is told "1 rezultat za „pas pojeo cokoladu”"
    When he follows "Natrag na cijeli popis"
    Then the list has the entries "Čokolada, kava i kofein" and "Krpelj"

  Scenario: A prevention entry shows no urgency
    # It says what to do before anything has happened.
    Given the first-aid entry "dobre-namjere" is published as compared with its sources
    When Marko opens the first-aid list
    Then the row "Što šteti i kad je iz dobre namjere" shows no urgency
    When Marko opens the first-aid entry "dobre-namjere"
    Then the entry shows no urgency, neither as a chip nor as a sentence

  Scenario: An entry shows what to do, its sources and when a vet read it
    Given a vet has read and published the first-aid entry "cokolada"
    When Marko opens the first-aid entry "cokolada"
    Then he sees the heading "Čokolada, kava i kofein"
    And the entry is marked "Odmah veterinaru" and "Mačke i psi" before the box "Prvo nazovi veterinara"
    And the entry has the parts "Učini", "Nemoj", "Koliko brzo", "Ponesi ili reci veterinaru" and "Izvori", in this order
    And under "Učini" it says "Odmah nazovi veterinara, i ako se ljubimac čini dobro."
    # Each source reads as its site and its address's last part, so two
    # pages of one site differ, with no page title nobody checked.
    And the sources link to "pdsa.org.uk/…/chocolate-poisoning-in-cats-and-dogs", "pdsa.org.uk/…/first-aid-for-poisons-and-toxins", "dogstrust.org.uk/…/toxic-foods" and "cats.org.uk/…/cats-and-human-foods" outside the site
    And the entry says a vet read it yesterday
    And the page says "Ovo je prva pomoć dok ne stigneš do veterinara, a ne liječenje."

  Scenario: An entry compared with its sources says so, and never that a vet read it
    # The owner, 6 December 2026: write what is checked, never that a vet
    # read it when no vet did.
    Given the first-aid entry "cokolada" is published as compared with its sources
    When Marko opens the first-aid entry "cokolada"
    Then the entry says it was put together from its sources and no vet has read it
    And the sources link to "pdsa.org.uk/…/chocolate-poisoning-in-cats-and-dogs", "pdsa.org.uk/…/first-aid-for-poisons-and-toxins", "dogstrust.org.uk/…/toxic-foods" and "cats.org.uk/…/cats-and-human-foods" outside the site
    When Marko opens the English first-aid entry "cokolada"
    Then the English entry says it was put together from its sources and no vet has read it

  Scenario: A file never says a vet read an entry, and publishes only what was compared with its sources
    When a first-aid file whose entry "ljiljani" says a vet read it is loaded, the loader refuses it
    Then the entry "ljiljani" does not exist, in Croatian or in English
    When a first-aid file whose entry "ljiljani" says only that it is published is loaded, the loader refuses it
    Then the entry "ljiljani" does not exist, in Croatian or in English

  Scenario: Loading again replaces only drafts nobody has changed since
    # Corrected drafts can be loaded again; what someone published or
    # edited in the administration stays as it is.
    Given the first-aid file is loaded with the name of "ljiljani" as "Ljiljani, prvi probni nacrt" and of "krpelj" as "Krpelj, prvi probni nacrt"
    And the first-aid entry "cokolada" is published as compared with its sources
    When the moderator signs in to the administration
    And he saves the first-aid entry "Krpelj, prvi probni nacrt" in the administration without changing it
    And the first-aid file is loaded again with --replace-drafts, the names of "ljiljani", "krpelj" and "cokolada" ending in "drugi probni nacrt"
    Then the first-aid entry "ljiljani" is named "Ljiljani, drugi probni nacrt" in the administration
    And the first-aid entry "krpelj" is named "Krpelj, prvi probni nacrt" in the administration
    And the first-aid entry "cokolada" is named "Čokolada, kava i kofein" in the administration
    When the first-aid file is loaded again without --replace-drafts, the name of "ljiljani" ending in "treći probni nacrt"
    Then the first-aid entry "ljiljani" is named "Ljiljani, drugi probni nacrt" in the administration

  Scenario: The English pages show English text, and an entry without English is not there
    Given the first-aid entry "cokolada" is published as compared with its sources
    And the first-aid entry "ljiljani" is published as compared with its sources, without its English text
    When Marko opens the English first-aid list
    Then the list has only the entry "Chocolate, coffee and caffeine"
    When Marko opens the English first-aid entry "cokolada"
    Then he sees the heading "Chocolate, coffee and caffeine"
    And the page says "Call a vet now, even if your pet seems fine."
    And the English entry "ljiljani" does not exist
    When Marko opens the first-aid entry "ljiljani"
    Then he sees the heading "Ljiljani"
    And the page offers no English twin
    And the sitemap lists the entry "ljiljani" only in Croatian

  Scenario: Search engines may index the list and the entries, not a search
    Given the first-aid entry "cokolada" is published as compared with its sources
    Then search engines may index the first-aid list and the entry "cokolada", in both languages
    And search engines are asked not to index the first-aid search for "cokolada"
