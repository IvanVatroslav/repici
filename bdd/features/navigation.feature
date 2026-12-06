Feature: Finding your way around
  The header says which section of the site you are in, a page that does
  not exist offers the main ways on, and the keyboard focus is always
  visible.

  Marko is a visitor in these scenarios.

  Scenario Outline: The header marks the section you are in
    # On a desk: "Karta" is in the header from 768 px only.
    Given Marko uses a desk-sized browser window
    When Marko opens <page>
    Then the header marks "<section>" as the section he is in
    And the header marks no other section

    Examples:
      | page                 | section      |
      | the home page        | Objavi oglas |
      | the list of reports  | Oglasi       |
      | the map              | Karta        |

  Scenario: "Hitno" is the header's last item, the vets pages and first aid are inside it, and "Karta" is there from 768 px
    # docs/DECISIONS.md, "Hitno": on a phone the list page's own list and map
    # switch leads to the map.
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    And the first-aid entry "cokolada" is published as compared with its sources
    When Marko opens the home page
    Then the header's items read "Objavi oglas, Oglasi, Hitno" on a screen 320 px wide
    And the header's items read "Objavi oglas, Oglasi, Hitno" on a screen 767 px wide
    And the header's items read "Objavi oglas, Oglasi, Karta, Hitno" on a screen 768 px wide
    When Marko opens the emergency page
    Then the header marks "Hitno" as the section he is in
    And the header marks no other section
    When Marko opens the page of vets and shelters
    Then the header marks "Hitno" as the section he is in
    When Marko opens the first-aid entry "cokolada"
    Then the header marks "Hitno" as the section he is in
    And the header marks no other section

  Scenario: A report's page belongs to the reports section
    Given Ana has posted a lost cat report named "Mrkva"
    When Marko opens the report page of "Mrkva"
    Then the header marks "Oglasi" as the section he is in
    And the header marks no other section

  Scenario: Every page's footer says where to write to the people who run the site
    When Marko opens the home page
    Then the footer links "kontakt@bdd.example.test" as an email address
    When Marko opens a page that does not exist
    Then the footer links "kontakt@bdd.example.test" as an email address

  Scenario: The footer has two labelled groups, and the report links and "Hitno" only in the header
    # A place is published, so the emergency page exists (places.feature).
    # The owner's decision of 6 December 2026: posting, the reports, the map
    # and "Hitno" are in the header only, never twice on one page.
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    And the first-aid entry "cokolada" is published as compared with its sources
    And the guide's test entries are published as compared with their sources
    When Marko opens the home page
    Then the footer's navigation has these groups, in this order:
      | group      | links                                                                                                                  |
      | Pomoć      | Prva pomoć i otrovi, Što smije, a što ne, Obavijesti e-mailom, Pošalji mi moje poveznice |
      | O stranici | O nama, Podrži stranicu, Privatnost, kontakt@bdd.example.test                                                          |
    And the footer links to neither the home page, the list of reports nor the map

  Scenario: A page that does not exist offers the main ways on
    When Marko opens a page that does not exist
    Then he sees the heading "Ovdje nema oglasa"
    And Marko sees "Oglas je uklonjen ili adresa nije točna."
    And he sees the choices "Nestao mi je ljubimac, Pronašao/la sam životinju, Vidio/la sam životinju, Pogledaj sve oglase"

  Scenario: A form whose security cookie is gone gets a page in Croatian that says what to do
    When Marko opens the home page
    And he follows "Pošalji mi moje poveznice"
    And he fills in "Tvoja e-mail adresa" with "marko@example.test"
    And Marko's browser forgets the site's cookies
    And he presses "Pošalji poveznice"
    Then he sees the heading "Obrazac nije poslan"
    And the page is in Croatian, with the site's header and footer

  Scenario: The keyboard focus on a report card is not cut off
    Given Ana has posted a lost cat report named "Mrkva"
    When Marko opens the home page
    And he moves the keyboard focus to the report "Mrkva"
    Then the focus ring is fully visible

  Scenario: The keyboard focus on a chosen chip shows
    When Marko opens the form for a lost report
    And he chooses "Mačka"
    And he moves the keyboard focus to the choice "Mačka"
    Then the focus ring is fully visible
