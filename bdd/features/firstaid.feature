Feature: First aid and poisons
  A person in a panic finds what to do until they reach a vet: first a vet
  to call, then the three rules every source agrees on, then a search and
  the entries. Staff keep the entries in the administration. Nothing is
  public before a vet has read it: an entry needs the date a vet read it to
  be published, and only published entries show, each only in the
  languages its text is filled in.

  The entries are the repository's drafts, loaded with the app's own
  loader; "published" means a scenario marked them read by a vet yesterday.
  Marko is a visitor. The section is switched on in the main test instance
  and off in the second one.

  Scenario: Where the section is switched off, it does not exist and nothing links to it
    Given a vet has read and published the first-aid entries "cokolada" and "ljiljani"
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
    Given a vet has read and published the first-aid entry "ljiljani" without its English text
    Then the English first-aid list does not exist
    When Marko opens the English home page
    Then he sees no link to the first-aid section
    When Marko opens the first-aid list
    Then the page offers no English twin
    And the sitemap lists the first-aid list only in Croatian

  Scenario: The list and every link to it, with a vet to call first
    Given a vet has read and published the first-aid entries "cokolada" and "udario-ga-auto"
    And the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When Marko opens the home page
    Then the footer links "Prva pomoć i otrovi" to the first-aid list
    And the home page's line about injured animals links "Prva pomoć" to the first-aid list
    When Marko opens the emergency page
    Then the box about calling first links to the first-aid list
    When Marko opens the first-aid list
    Then the first thing under the heading is "Prvo nazovi veterinara" with the link "Dežurni veterinari" to the emergency page
    And the page says "Ne izazivaj povraćanje, osim ako ti veterinar to kaže."
    And the page says "Ne daj mu nikakav lijek za ljude."
    And the page says "Ne čekaj da vidiš što će biti: znakovi mogu doći satima kasnije."
    And the list has these entries under these kinds:
      | kind              | entry                   | animal      | urgency          |
      | Otrovi            | Čokolada, kava i kofein | Psi         | Odmah veterinaru |
      | Ozljede i bolesti | Udario ga je auto       | Mačke i psi | Odmah veterinaru |

  Scenario: With no place published, the vet tile says to call your own vet
    Given a vet has read and published the first-aid entry "cokolada"
    When Marko opens the first-aid list
    Then the vet tile says "Nazovi svog veterinara." and nothing on the page links to the emergency page

  Scenario: A draft never shows, a published entry does
    Given a vet has read and published the first-aid entry "cokolada"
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

  Scenario: Staff see the drafts in the list and the search, visitors only what a vet read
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

  Scenario: Staff see the section where it is switched off for visitors
    Given a vet has read and published the first-aid entry "cokolada"
    When the moderator signs in to the administration
    And the moderator opens the first-aid entry "cokolada" where the section is switched off
    Then the staff band says "Prva pomoć je za posjetitelje isključena."
    And the entry says a vet read it yesterday
    And the first-aid list and the entry "cokolada" do not exist where the section is off

  Scenario: Publishing is refused until a vet has read the entry
    Given the first-aid drafts are loaded
    When the moderator signs in to the administration
    And he ticks "Objavljeno" on the first-aid entry "Ljiljani" and saves it
    Then he is told "Unos se može objaviti tek kad ga veterinar pročita. Prvo upiši datum."
    And the entry "ljiljani" does not exist, in Croatian or in English
    When he fills in yesterday as the day a vet read it, ticks "Objavljeno" and saves it
    Then the entry "ljiljani" exists

  Scenario Outline: The search finds "<phrase>"
    Given a vet has read and published all the first-aid drafts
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
    Given a vet has read and published all the first-aid drafts
    When Marko opens the first-aid list
    And he types "udario ga auto" into the first-aid search without pressing the button
    Then the first entry found is "Udario ga je auto"
    And the page told screen readers how many entries it shows
    And the address of the page has the search in it

  Scenario: The search works without JavaScript
    Given a vet has read and published all the first-aid drafts
    And Marko's browser has JavaScript switched off
    When Marko opens the first-aid list
    And he types "krpelj" into the first-aid search and presses "Traži"
    Then the first entry found is "Krpelj"

  Scenario: A search that finds nothing says so, keeps the vet first and shows the whole list
    Given a vet has read and published the first-aid entries "cokolada" and "krpelj"
    When Marko searches the first-aid list for "nogomet"
    Then he is told "Ništa nije pronađeno za „nogomet”"
    And the page says "Prvo nazovi veterinara"
    And the list has the entries "Čokolada, kava i kofein" and "Krpelj"

  Scenario: An entry shows what to do, its sources and when a vet read it
    Given a vet has read and published the first-aid entry "cokolada"
    When Marko opens the first-aid entry "cokolada"
    Then he sees the heading "Čokolada, kava i kofein"
    And the entry is marked "Odmah veterinaru" and "Psi" before the box "Prvo nazovi veterinara"
    And the entry has the parts "Učini", "Nemoj", "Koliko brzo", "Ponesi ili reci veterinaru" and "Izvori", in this order
    And under "Učini" it says "Odmah nazovi veterinara, i ako se pas čini dobro."
    And the sources link to "merckvetmanual.com" and "aspca.org" outside the site
    And the entry says a vet read it yesterday
    And the page says "Ovo je prva pomoć dok ne stigneš do veterinara, a ne liječenje."

  Scenario: The English pages show English text, and an entry without English is not there
    Given a vet has read and published the first-aid entry "cokolada"
    And a vet has read and published the first-aid entry "ljiljani" without its English text
    When Marko opens the English first-aid list
    Then the list has only the entry "Chocolate, coffee and caffeine"
    When Marko opens the English first-aid entry "cokolada"
    Then he sees the heading "Chocolate, coffee and caffeine"
    And the page says "Call a vet now, even if your dog seems fine."
    And the English entry "ljiljani" does not exist
    When Marko opens the first-aid entry "ljiljani"
    Then he sees the heading "Ljiljani"
    And the page offers no English twin
    And the sitemap lists the entry "ljiljani" only in Croatian

  Scenario: Search engines may index the list and the entries, not a search
    Given a vet has read and published the first-aid entry "cokolada"
    Then search engines may index the first-aid list and the entry "cokolada", in both languages
    And search engines are asked not to index the first-aid search for "cokolada"
