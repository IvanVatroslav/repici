Feature: Browsing reports
  Anyone can look through the reports as a list or on a map, narrow them down
  by type, animal and distance from a place, and open a report's page.

  Marko is a visitor looking for animals in these scenarios.

  Background:
    Given these reports were posted:
      | poster | kind    | animal | place      | name  |
      | Ana    | lost    | cat    | Trešnjevka | Mrkva |
      | Ivo    | found   | dog    | Jarun      |       |
      | Petra  | spotted | cat    | Maksimir   |       |
      | Luka   | lost    | dog    | Dubrava    | Rex   |

  Scenario: The list shows every active report
    When Marko opens the list of reports
    Then he sees 4 reports: Mrkva, "Pronađen pas · Jarun, Trešnjevka - jug", Viđena mačka · Maksimir, Rex
    And he is told "4 oglasa"

  Scenario Outline: Narrowing the list by type and animal
    When Marko opens the list of reports
    And he chooses "<type>" for "Vrsta oglasa" and "<animal>" for "Životinja"
    And he presses "Prikaži"
    Then he sees only these reports: <reports>

    Examples:
      | type      | animal        | reports                                       |
      | Nestali   | Sve životinje | Mrkva, Rex                                    |
      | Pronađeni | Sve životinje | "Pronađen pas · Jarun, Trešnjevka - jug"      |
      | Viđeni    | Sve životinje | Viđena mačka · Maksimir                       |
      | Sve vrste | Pas           | "Pronađen pas · Jarun, Trešnjevka - jug", Rex |
      | Sve vrste | Mačka         | Mrkva, Viđena mačka · Maksimir                |
      | Nestali   | Mačka         | Mrkva                                         |

  Scenario: On a phone the type is a row of chips and the other filters are folded away
    When Marko opens the list of reports
    Then the type filter is a row of choices "Sve vrste, Nestali, Pronađeni, Viđeni"
    And the filter "Životinja" is folded away under "Filtri"
    When he opens "Filtri"
    Then he sees the filter "Životinja"

  Scenario: On a desk the filters sit beside the results, unfolded
    Given Marko uses a desk-sized browser window
    When he opens the list of reports
    Then he sees the filter "Životinja"
    And he sees the filter "Udaljenost do"

  Scenario: Reports near me, then within a larger distance
    Given Marko is standing in Trešnjevka
    When he opens the list of reports
    And he presses "U mojoj blizini" and allows his location
    Then he sees only these reports: Mrkva
    And he is told "Prikazani su oglasi u blizini odabranog mjesta."
    When he chooses "5 km" for "Udaljenost do"
    And he presses "Prikaži"
    Then he sees only these reports: Mrkva, "Pronađen pas · Jarun, Trešnjevka - jug"
    When he chooses "25 km" for "Udaljenost do"
    And he presses "Prikaži"
    Then he sees only these reports: Mrkva, "Pronađen pas · Jarun, Trešnjevka - jug", Viđena mačka · Maksimir, Rex

  Scenario: Choosing the place on the small map
    When Marko opens the list of reports
    And he opens "Odaberi mjesto na karti" and taps the middle of the small map, the centre of Zagreb
    And he chooses "1 km" for "Udaljenost do"
    And he presses "Prikaži"
    Then he is told "Prikazani su oglasi u blizini odabranog mjesta."
    And he is told "Nema oglasa za odabrane filtre."
    And he is told "Pokušaj s većom udaljenošću"
    When he chooses "5 km" for "Udaljenost do"
    And he presses "Prikaži"
    Then he sees only these reports: Mrkva, Viđena mačka · Maksimir

  Scenario: The map shows every active report and leads to its page
    When Marko opens the map
    Then the map shows 4 places
    When he taps a place on the map
    Then a popup offers a link to that report
    When he follows the link in the popup
    Then he is on a report page

  Scenario: The map explains the colours of its places
    When Marko opens the map
    Then the map shows 4 places
    And the map's legend names "Nestali, Pronađeni, Viđeni", each in the colour of its places

  Scenario: The map can be narrowed down like the list
    When Marko opens the map
    And he chooses "Nestali" for "Vrsta oglasa" and "Sve životinje" for "Životinja"
    And he presses "Prikaži"
    Then the map shows 2 places

  Scenario: A report's page
    When Marko opens the report page of "Mrkva"
    Then he sees the badges "Nestala, Mačka, Aktivan"
    And he sees the heading "Mrkva"
    And he sees "Trešnjevka"
    And he sees "Riđa"
    And he sees "Riđi mačak s bijelim šapama, plašljiv."
    And he sees 1 photo
    And he sees the approximate place drawn as a circle on a map
    And he sees "Krug prikazuje područje s točnošću od oko 150 m. Točno mjesto se ne objavljuje."
    And he is offered the form to write to the person who posted it

  Scenario: The home page shows the latest reports
    When Marko opens the home page
    Then he sees the choices "Nestao mi je ljubimac, Pronašao/la sam životinju, Vidio/la sam životinju"
    And he sees 4 reports: Mrkva, "Pronađen pas · Jarun, Trešnjevka - jug", Viđena mačka · Maksimir, Rex
    And he sees "Objavi oglas za dvije minute. Pokazat ćemo ti što dalje."
    And he does not see "Diši."
