Feature: What's safe and what isn't
  An owner asks whether a cat or a dog may have something. The guide answers
  with a verdict first, then why, what to give instead and what to watch
  for, and sends someone whose pet has already eaten it to first aid. One
  search answers from first aid and from the guide. An entry is public on
  the same terms as first aid: with its sources and a vet's reading, or the
  day its lines were compared with its sources, and the page says which.

  The guide's entries here come from a test file whose every line says it
  is a test ("Tuna (probni unos)"); the first-aid entries are the
  repository's drafts. Marko is a visitor. The section is switched on in
  the main test instance and off in the second one.

  Scenario: With nothing of the guide published, it does not exist and nothing links to it
    Given the guide's test entries are loaded as drafts
    And the first-aid entry "cokolada" is published as compared with its sources
    Then the guide list and the guide entry "probna-tuna" do not exist, in Croatian or in English
    When Marko opens the first-aid list
    Then he sees no link to the guide
    When Marko opens the home page
    Then he sees no link to the guide
    And the sitemap lists no guide page

  Scenario: Where the section is switched off, the guide does not exist either
    Given the guide's test entries are published as compared with their sources
    Then the guide list and the guide entry "probna-tuna" exist where the section is on
    And the guide list and the guide entry "probna-tuna" do not exist where the section is off

  Scenario: The list by verdict, with a chip system for the animal
    Given the guide's test entries are published as compared with their sources
    When Marko opens the home page
    Then the footer links "Što smije, a što ne" to the guide list
    When Marko opens the guide list
    Then he sees the heading "Što smije, a što ne"
    And the guide list has these entries under these verdicts:
      | verdict  | entry                  | animal      | chip     |
      | Ne smije | Čokolada (probni unos) | Mačke i psi | Ne smije |
      | Oprezno  | Tuna (probni unos)     | Mačke       | Oprezno  |
      | Smije    | Mrkva (probni unos)    | Psi         | Smije    |
    And the animal chips are "Sve", "Mačke" and "Psi", with "Sve" chosen
    When he taps the animal chip "Psi"
    Then the list has the entries "Čokolada (probni unos)" and "Mrkva (probni unos)"
    And the address of the page has "zivotinja=pas" in it
    When he taps the animal chip "Mačke"
    Then the list has the entries "Čokolada (probni unos)" and "Tuna (probni unos)"

  Scenario: The animal filter works without JavaScript
    Given the guide's test entries are published as compared with their sources
    And Marko's browser has JavaScript switched off
    When Marko opens the guide list
    And he chooses the animal chip "Mačke" and presses "Traži"
    Then the list has the entries "Čokolada (probni unos)" and "Tuna (probni unos)"

  Scenario: An entry gives the verdict first, then why, and sends to first aid if it was eaten
    Given the guide's test entries are published as compared with their sources
    And the first-aid entry "cokolada" is published as compared with its sources
    When Marko opens the guide entry "probna-cokolada"
    Then he sees the heading "Čokolada (probni unos)"
    And the entry is marked "Ne smije" and "Mačke i psi" right under its heading
    And the entry has the parts "Zašto", "Na što paziti", "Ako je već pojeo" and "Izvori", in this order
    And under "Ako je već pojeo" the only link is "Čokolada, kava i kofein" to the first-aid entry "cokolada"
    And the sources link to "izvor-vodica.example.test/probna-stranica-2" and "drugi-izvor.example.test/probna-stranica-3" outside the site
    And every source opens in a new tab and is told nothing about the page
    And the entry says it was put together from its sources and no vet has read it

  Scenario: A first-aid entry that is not published is not linked from the guide
    Given the guide's test entries are published as compared with their sources
    And the first-aid drafts are loaded
    When Marko opens the guide entry "probna-cokolada"
    Then the entry has the parts "Zašto", "Na što paziti" and "Izvori", in this order
    And he sees no link to the first-aid section

  Scenario: First aid and the guide link to each other, each once
    Given the guide's test entries are published as compared with their sources
    And the first-aid entry "cokolada" is published as compared with its sources
    When Marko opens the first-aid list
    Then the page links "Što smije, a što ne" to the guide list once, outside the footer
    When Marko opens the guide list
    Then the page links "Prva pomoć i otrovi" to the first-aid list once, outside the footer
    When Marko opens the first-aid entry "cokolada"
    Then the page links "Čokolada (probni unos)" to the guide entry "probna-cokolada" once
    When Marko opens the home page
    Then the footer links "Prva pomoć i otrovi" to the first-aid list
    And the footer links "Što smije, a što ne" to the guide list

  Scenario: The guide without first aid does not point to first aid
    Given the guide's test entries are published as compared with their sources
    When Marko opens the guide list
    Then he sees no link to the first-aid section

  Scenario Outline: One search answers from both parts: "<phrase>" on the <list>
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the <list> for "<phrase>"
    Then the first entry found is "<entry>" with the chip "<chip>"
    And the address of the page has the search in it

    Examples:
      | list           | phrase                | entry                   | chip             |
      | first-aid list | pas pojeo čokoladu    | Čokolada, kava i kofein | Odmah veterinaru |
      | guide list     | pas pojeo čokoladu    | Čokolada, kava i kofein | Odmah veterinaru |
      | guide list     | smije li mačka tunu   | Tuna (probni unos)      | Oprezno          |
      | first-aid list | smije li mačka tunu   | Tuna (probni unos)      | Oprezno          |
      | guide list     | smije li pas čokoladu | Čokolada (probni unos)  | Ne smije         |

  # Whole sentences, from the design review of 6 December 2026. The test
  # carrot's hidden words have "vomiting" and the test tuna's "eating", as
  # a real food's words name what people type about it.

  Scenario: "dog is vomiting" finds the bloat entry first, before a safe food
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the English first-aid list for "dog is vomiting"
    Then the entries found are "A swollen belly and a dog retching with nothing coming up", "Carrot (test entry)" and "Salt"

  Scenario: A safe food never stands above first aid for a symptom, however much better it matches
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the English first-aid list for "my dog is vomiting carrots"
    Then the entries found are "A swollen belly and a dog retching with nothing coming up" and "Carrot (test entry)"

  Scenario: "pas povraća" does not find a vegetable ("povrće")
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the guide list for "pas povraća"
    Then the entries found are "Napuhan trbuh i pas pokušava povratiti" and "Što šteti, i kad je iz dobre namjere"

  Scenario: "cat not breathing" does not find a food through a word that only looks alike ("eating")
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the English first-aid list for "cat not breathing"
    Then the entries found are "Not breathing or collapsed", "A cat breathing with its mouth open or struggling to breathe" and "Broken leg or back injury"

  Scenario: "snake bit my dog" reads "bit" as bitten
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the English first-aid list for "snake bit my dog"
    Then the entries found are "Snake bite" and "Bites and fight wounds"

  Scenario: "smije" asks the question and is not read as "zmije"
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the guide list for "smije li pas mrkvu"
    Then the entries found are "Mrkva (probni unos)"

  Scenario: "može li pas jesti" asks the guide, like "smije li"
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko searches the guide list for "može li pas jesti čokoladu"
    Then the entries found are "Čokolada (probni unos)" and "Čokolada, kava i kofein"

  Scenario: The search on the guide works as you type, and the chosen animal holds
    Given the guide's test entries are published as compared with their sources
    And all the first-aid drafts are published as compared with their sources
    When Marko opens the guide list
    And he taps the animal chip "Psi"
    And he types "čokolada" into the first-aid search without pressing the button
    Then the entries found are "Čokolada, kava i kofein" and "Čokolada (probni unos)"
    And the address of the page has "zivotinja=pas" in it

  Scenario: English pages show English text, and an entry without English is not there
    Given the guide's test entries are published as compared with their sources, "probna-mrkva" without its English text
    And the first-aid entry "cokolada" is published as compared with its sources
    When Marko opens the English guide list
    Then he sees the heading "What's safe and what isn't"
    And the list has the entries "Chocolate (test entry)" and "Tuna (test entry)"
    When Marko opens the English guide entry "probna-cokolada"
    Then the entry is marked "Not safe" and "Cats and dogs" right under its heading
    And the entry has the parts "Why", "What to watch for", "If it has already eaten it" and "Sources", in this order
    And the English entry says it was put together from its sources and no vet has read it
    And the English guide entry "probna-mrkva" does not exist
    When Marko opens the guide entry "probna-mrkva"
    Then the page offers no English twin
    And the sitemap lists the guide entry "probna-mrkva" only in Croatian
    And the sitemap lists the guide list and the guide entry "probna-tuna", in Croatian and in English

  Scenario: Where no guide entry has English, the English footer leaves the guide out
    Given the guide's test entries are published as compared with their sources, every one without its English text
    And the first-aid entry "cokolada" is published as compared with its sources
    Then the English guide list does not exist
    When Marko opens the English home page
    Then the footer does not link to the guide
    When Marko opens the guide list
    Then the page offers no English twin

  Scenario: A guide entry a vet read says so
    Given a vet has read and published the guide entry "probna-tuna"
    When Marko opens the guide entry "probna-tuna"
    Then the entry says a vet read it yesterday

  Scenario: Staff read the guide's drafts under the staff band, with no reading claimed
    Given the guide's test entries are loaded as drafts
    Then the guide entry "probna-tuna" does not exist, in Croatian or in English
    When the moderator signs in to the administration
    And the moderator opens the guide list
    Then the staff band says "Samo za osoblje: popis pokazuje i nacrte. Posjetitelji ih ne vide." and "Posjetitelji ne vide stranice „Što smije, a što ne”."
    And the row "Tuna (probni unos)" is marked "Nacrt"
    And no cache may keep the moderator's page and search engines are asked not to index it
    When the moderator opens the guide entry "probna-tuna"
    Then the staff band says "Samo za osoblje: nacrt. Posjetitelji ne vide ovu stranicu." and "Posjetitelji ne vide stranice „Što smije, a što ne”."
    And the page says nothing about a vet having read it
    And the page says nothing about being put together from its sources

  Scenario: Publishing a guide entry is refused until it was read or compared with its sources
    Given the guide's test entries are loaded as drafts
    When the moderator signs in to the administration
    And he ticks "Objavljeno" on the guide entry "Tuna (probni unos)" and saves it
    Then he is told "Unos se može objaviti tek kad ga veterinar pročita ili kad se svaki redak usporedi s izvorima. Prvo upiši jedan od ta dva datuma."
    And the guide entry "probna-tuna" does not exist, in Croatian or in English
    When he fills in yesterday as the day it was compared with its sources, ticks "Objavljeno" and saves it
    Then the guide entry "probna-tuna" exists

  Scenario: A guide file never says a vet read an entry
    When a guide file whose entry "probna-tuna" says a vet read it is loaded, the loader refuses it
    Then the guide entry "probna-tuna" does not exist, in Croatian or in English

  Scenario: Search engines may index the guide list and its entries, not a search or a filter
    Given the guide's test entries are published as compared with their sources
    Then search engines may index the guide list and the guide entry "probna-tuna", in both languages
    And search engines are asked not to index the guide list for "tuna" or for dogs only
