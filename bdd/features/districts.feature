Feature: The city district of a report
  Most people leave "Kvart ili ulica" empty, and a report that says only
  "Zagreb" is scrolled past. A report in Zagreb therefore names the city
  district (gradska četvrt) of its approximate public place wherever its
  area is shown: on its card, its page and link preview, the map, the
  poster, the texts for sharing, the share image and in alerts. What the
  poster typed stays, with the district after it unless they already named
  it. Outside Zagreb nothing is added.

  The district is that of the public place, never of the exact pin
  (privacy.feature).

  Marko is a visitor.

  Scenario: A report without a typed area names its district wherever its area is shown
    Given Ana has posted a lost cat report named "Mrkva" at Jarun without naming the area
    When Marko opens the list of reports
    Then the card of "Mrkva" names the place "Trešnjevka - jug"
    When Marko opens the map
    And he taps a place on the map
    Then the popup names the place "Trešnjevka - jug"
    When Marko opens the report page
    Then the place under the report's name is "Trešnjevka - jug"
    When a link-preview robot reads the report page
    Then the preview is titled "Nestala mačka Mrkva · Trešnjevka - jug, Zagreb"
    When Marko opens the section "Više načina dijeljenja"
    And Marko follows "Ispiši plakat"
    Then the poster names the place "Trešnjevka - jug"
    When Ana opens the manage page of her report
    Then the text for a message begins "NESTALA MAČKA, Trešnjevka - jug, Zagreb. Mrkva, riđa / narančasta. Zadnji put viđena "
    And the WhatsApp link carries the text for a message, ending with the report's short address

  Scenario: A report without a name shows its district beside the title, never in it
    Given Ivo has posted a found dog report at Jarun without naming the area
    When Marko opens the list of reports
    Then he sees only these reports: Pronađen pas
    And the card of "Pronađen pas" names the place "Trešnjevka - jug"
    When Marko opens the report page
    Then he sees the heading "Pronađen pas"
    And the report page says how long ago first, in the colour of headings
    And the place "Trešnjevka - jug" under the heading is a link to the map on the page
    And the browser tab is titled "Pronađen pas · Trešnjevka - jug"

  Scenario Outline: What the poster typed stays: "<typed>" in <place>
    Given Ana has posted a lost cat report named "Mrkva" at <place>, naming the area "<typed>"
    When Marko opens the report page
    Then the place under the report's name is "<shown>"

    Examples:
      | place      | typed                   | shown                          |
      | Zrinjevac  | Kod Cvjetnog placa      | Kod Cvjetnog placa, Donji grad |
      | Trešnjevka | Trešnjevka, kod tržnice | Trešnjevka, kod tržnice        |
      | Trešnjevka | tresnjevka sjever       | tresnjevka sjever              |
      | Dubrava    | Dubrava                 | Gornja Dubrava                 |

  Scenario: Moving the pin to another district changes the district
    # The share image is a picture: the suite cannot read the words on it,
    # only that it was drawn again when the district changed.
    Given Ana has posted a lost cat report named "Mrkva" at Jarun without naming the area
    When a visitor downloads the report's share image
    And Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she enters the coordinates of Maksimir
    And she presses "Spremi promjene"
    And Marko opens the report page
    Then the place under the report's name is "Maksimir"
    And Marko does not see "Trešnjevka - jug"
    And the report's share image is no longer the one downloaded before

  Scenario: Outside Zagreb no district is added
    Given Ivo has posted a found dog report at Split without naming the area
    When Marko opens the list of reports
    Then he sees only these reports: Pronađen pas
    When Marko opens the report page
    Then no place is named under the report's name
    And the page names none of Zagreb's districts

  Scenario: An alert names the district
    Given Petra gets alerts for cats within 5 km of Trešnjevka
    When Ana posts a lost cat report named "Mrkva" at Jarun without naming the area
    Then Petra receives an alert about "Mrkva"
    And the alert says "Trešnjevka - jug, "

  Scenario: The form says an empty area is filled in from the map
    When Ana opens the form for a lost report
    Then the form explains "Ako ostaviš prazno, upisat ćemo gradsku četvrt prema mjestu na karti."
