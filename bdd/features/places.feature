Feature: Vets and shelters for emergencies
  Staff keep a short list of vets and shelters in the administration and
  check each one by phone. Visitors see it on the emergency page and, with
  filters and a map, on the page of vets and shelters. The pages say only
  what the site's data says, and data that is old never says "open".

  Every place, address and phone number here is invented. Marko is a
  visitor. The app's clock is real: a place that is "open now" has hours from
  an hour ago to an hour ahead, entered for every day of the week.

  Scenario: Staff add an emergency vet and it appears on the emergency page
    When the moderator signs in to the administration
    And he adds the vet "Izmišljena ambulanta Šapa", open round the clock, in the administration
    Then the administration's list of places has "Izmišljena ambulanta Šapa"
    When Marko opens the emergency page
    Then he sees the heading "Hitno: veterinari"
    And the emergency page offers only these counties: Grad Zagreb (1 veterinar)
    When he picks the county "Grad Zagreb"
    Then the vets listed are headed "Grad Zagreb"
    And he sees only these places: Izmišljena ambulanta Šapa
    And the place "Izmišljena ambulanta Šapa" shows "Izmišljena ulica 1, Zagreb"
    And the place "Izmišljena ambulanta Šapa" is not marked "Veterinar"
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    Then the place "Izmišljena ambulanta Šapa" is marked "Veterinar"

  Scenario: The administration refuses a phone number that cannot be one
    When the moderator signs in to the administration
    And he tries to add the vet "Izmišljena ambulanta Šapa" with the phone number "12345"
    Then he is told "Upiši ispravan broj telefona, na primjer 091 123 4567."
    And the emergency page, the page of vets and shelters and their map data do not exist

  Scenario: The administration refuses hours that open and close at the same time
    When the moderator signs in to the administration
    And he tries to add the vet "Izmišljena ambulanta Šapa" with hours from "08:00" to "08:00"
    Then he is told "Vrijeme otvaranja i zatvaranja je isto."

  Scenario: A place that is not published is not shown
    Given the moderator has added these places:
      | name                      | hours           | published |
      | Izmišljena ambulanta Šapa | round the clock | yes       |
      | Probna ambulanta Brk      | round the clock | no        |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then he sees only these places: Izmišljena ambulanta Šapa
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    Then he sees only these places: Izmišljena ambulanta Šapa
    And the map data of vets and shelters has only these places: Izmišljena ambulanta Šapa

  Scenario: A place that is open at this moment says so, with the time it closes
    Given the moderator has added these places:
      | name                      | hours    |
      | Izmišljena ambulanta Šapa | open now |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Izmišljena ambulanta Šapa" says it is open now, until the time its hours end
    And the emergency page's parts are, in this order: the county's places, the as-of line, the call-first tile

  Scenario: A place that is closed at this moment says so
    Given the moderator has added these places:
      | name                      | hours      |
      | Izmišljena ambulanta Šapa | closed now |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Izmišljena ambulanta Šapa" shows "Prema našim podacima: zatvoreno"
    And no place says it is open

  Scenario: A place without hours says that its hours are not confirmed
    Given the moderator has added these places:
      | name                      | hours |
      | Izmišljena ambulanta Šapa | none  |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Izmišljena ambulanta Šapa" shows "Radno vrijeme nije potvrđeno, nazovi prvo"
    And no place says it is open
    And the page does not say what time its state is from

  Scenario: A round-the-clock place is marked 0-24 and comes first
    Given the moderator has added these places:
      | name                      | hours           |
      | Ambulanta Abeceda probna  | closed now      |
      | Izmišljena ambulanta Šapa | open now        |
      | Probna ambulanta Zvono    | round the clock |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Probna ambulanta Zvono" is marked "0-24"
    And the place "Probna ambulanta Zvono" shows "Prema našim podacima: otvoreno sada"
    And the place "Izmišljena ambulanta Šapa" is not marked "0-24"
    And the places are in this order: Probna ambulanta Zvono, Izmišljena ambulanta Šapa, Ambulanta Abeceda probna

  Scenario: A place checked more than 60 days ago is never shown as open
    Given the moderator has added these places:
      | name                      | hours           | checked     |
      | Izmišljena ambulanta Šapa | round the clock | 61 days ago |
      | Probna ambulanta Brk      | open now        | 61 days ago |
      | Probna ambulanta Zvono    | open now        | 60 days ago |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Izmišljena ambulanta Šapa" shows "Radno vrijeme nismo nedavno provjerili, nazovi prvo"
    And the place "Izmišljena ambulanta Šapa" is not marked "0-24"
    And the place "Probna ambulanta Brk" shows "Radno vrijeme nismo nedavno provjerili, nazovi prvo"
    And the place "Probna ambulanta Zvono" says it is open now, until the time its hours end
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    And he ticks "Otvoreno sada"
    And he presses "Primijeni"
    Then he sees only these places: Probna ambulanta Zvono
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    And he ticks "0-24"
    And he presses "Primijeni"
    Then he is told "Nema mjesta za odabrane filtre."

  Scenario: Every place shows when it was checked, and the page says to call first
    Given the moderator has added these places:
      | name                      | hours    | checked    | note                           |
      | Izmišljena ambulanta Šapa | open now | 3 days ago | Noću se naplaćuje hitni dolazak. |
      | Probna ambulanta Brk      | none     | today      |                                |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then he sees "Uvijek nazovi prije dolaska."
    And the page says what time its state is from
    And the place "Izmišljena ambulanta Šapa" says it was checked by phone 3 days ago
    And the place "Probna ambulanta Brk" says it was checked by phone 0 days ago
    And the place "Izmišljena ambulanta Šapa" shows "Noću se naplaćuje hitni dolazak."
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    Then he sees "Uvijek nazovi prije dolaska."
    And the place "Izmišljena ambulanta Šapa" says it was checked by phone 3 days ago

  Scenario: The call button dials the number and the directions are a plain link
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Izmišljena ambulanta Šapa" has the button "Nazovi 091 555 0101" that dials "tel:+385-91-555-0101"
    And the place "Izmišljena ambulanta Šapa" has the link "Upute" to Google's directions for its coordinates
    And his browser has asked no other site for anything
    When Marko measures the action rows of the emergency page for Grad Zagreb at every width from 320 to 480 px and at 768 and 1280 px, in Croatian and in English
    Then each place's call and "Upute" share one row from 368 px and stand one under the other below it, every label fits its button, and nothing in the row moves between the languages

  Scenario: Without a county, the page of vets and shelters offers the counties, and its map has every place
    # Hundreds of places in Croatia: rows only for a chosen county. The
    # places are invented.
    Given the moderator has added these places:
      | name                      | kind    | hours           | county            |
      | Izmišljena ambulanta Šapa | vet     | round the clock | Grad Zagreb       |
      | Probna ambulanta Brk      | vet     | none            | Istarska županija |
      | Izmišljeno sklonište Rep  | shelter | round the clock | Grad Zagreb       |
    When Marko opens the page of vets and shelters
    Then he sees no places
    And the page offers only these counties: Grad Zagreb (2 mjesta), Istarska županija (1 mjesto)
    And every county's whole row, at least 48 px tall, is its link
    And the map of places shows 3 squares
    When he picks the county "Istarska županija"
    Then he sees only these places: Probna ambulanta Brk
    And the map of places shows 1 square

  Scenario: The "open now" filter hides closed places in the list and on the map
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | open now        |
      | Probna ambulanta Brk      | closed now      |
      | Probna ambulanta Zvono    | round the clock |
      | Izmišljeno sklonište Rep  | none            |
    When Marko opens the page of vets and shelters and chooses "Grad Zagreb"
    Then he sees only these places: Probna ambulanta Zvono, Izmišljena ambulanta Šapa, Izmišljeno sklonište Rep, Probna ambulanta Brk
    And the map of places shows 4 squares
    When he ticks "Otvoreno sada"
    And he presses "Primijeni"
    Then he sees only these places: Probna ambulanta Zvono, Izmišljena ambulanta Šapa
    And the map of places shows 2 squares
    And the map data of vets and shelters, filtered the same way, has only these places: Probna ambulanta Zvono, Izmišljena ambulanta Šapa

  Scenario: The "0-24" filter leaves only round-the-clock places
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | open now        |
      | Probna ambulanta Zvono    | round the clock |
    When Marko opens the page of vets and shelters and chooses "Grad Zagreb"
    And he ticks "0-24"
    And he presses "Primijeni"
    Then he sees only these places: Probna ambulanta Zvono
    And the map of places shows 1 square

  Scenario: The kind filter separates vets from shelters
    Given the moderator has added these places:
      | name                      | kind    | hours           |
      | Izmišljena ambulanta Šapa | vet     | round the clock |
      | Izmišljeno sklonište Rep  | shelter | round the clock |
    When Marko opens the page of vets and shelters and chooses "Grad Zagreb"
    And he chooses "Skloništa" for "Vrsta mjesta"
    And he presses "Primijeni"
    Then he sees only these places: Izmišljeno sklonište Rep
    And the place "Izmišljeno sklonište Rep" shows "Sklonište"
    And the map of places shows 1 square

  Scenario: The page of vets and shelters shows a county a few places at a time, keeping its filters, and its map has them all
    # Grad Zagreb alone has dozens of places: one list was a 20,000 px page
    # on a phone. The same paging as the emergency page (places/views.py).
    Given the moderator has added these places:
      | name               | kind    | hours |
      | Probna ambulanta 1 | vet     | none  |
      | Probna ambulanta 2 | vet     | none  |
      | Probna ambulanta 3 | vet     | none  |
      | Probna ambulanta 4 | vet     | none  |
      | Probna ambulanta 5 | vet     | none  |
      | Probna ambulanta 6 | vet     | none  |
      | Probna ambulanta 7 | vet     | none  |
      | Probno sklonište   | shelter | none  |
    When Marko opens the page of vets and shelters and chooses "Grad Zagreb"
    And he chooses "Veterinari" for "Vrsta mjesta"
    And he presses "Primijeni"
    Then the places are in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5
    And the page's one filled button is "Nazovi 091 555 0101"
    And the map of places shows 7 squares
    When he follows "Prikaži još"
    Then the places are in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5, Probna ambulanta 6, Probna ambulanta 7
    And he sees no link "Prikaži još"
    And the page's one filled button is "Nazovi 091 555 0101"
    And the map of places shows 7 squares

  Scenario: The map shows a square for every place, with a legend, unlike the round places of reports
    Given Ana has posted a lost cat report named "Mrkva"
    And the moderator has added these places:
      | name                      | hours      |
      | Probna ambulanta Brk      | closed now |
      | Izmišljena ambulanta Šapa | open now   |
    When Marko opens the page of vets and shelters
    Then the map of places shows 2 squares
    And 1 square is filled and 1 is only outlined
    # The open place is north of the closed one, so the map's own order
    # (south above north) would draw it under.
    And the filled squares are drawn above the outlined ones
    And the legend of the map of places names "Otvoreno sada, Zatvoreno ili nepotvrđeno" with square marks like the places
    When he taps the filled square
    Then a popup names "Izmišljena ambulanta Šapa" with a link that dials "tel:+385-91-555-0102"
    When he opens the map
    Then the map shows 1 places
    And the places of reports are round, with round marks in the legend

  Scenario: The list and the filters work without JavaScript
    Given Marko's browser has JavaScript switched off
    And the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | open now        |
      | Probna ambulanta Brk      | closed now      |
      | Probna ambulanta Zvono    | round the clock |
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then he sees only these places: Probna ambulanta Zvono, Izmišljena ambulanta Šapa, Probna ambulanta Brk
    And the place "Probna ambulanta Zvono" has the button "Nazovi 091 555 0103" that dials "tel:+385-91-555-0103"
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    Then he sees only these places: Probna ambulanta Zvono, Izmišljena ambulanta Šapa, Probna ambulanta Brk
    And he sees no map, and is told "Karta treba JavaScript. Popis radi i bez njega."
    When he ticks "Otvoreno sada"
    And he presses "Primijeni"
    Then he sees only these places: Probna ambulanta Zvono, Izmišljena ambulanta Šapa
    When he ticks "0-24"
    And he presses "Primijeni"
    Then he sees only these places: Probna ambulanta Zvono

  Scenario: A visitor who lets the site know where he is sees the nearest vets first, with how far they are
    # Distances are in a straight line from where his browser says he is;
    # the position stays in his browser (privacy.feature).
    Given Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name                      | hours | away   |
      | Probna ambulanta Zvono    | none  | 5 km   |
      | Izmišljena ambulanta Šapa | none  | 1 km   |
      | Probna ambulanta Brk      | none  | 260 km |
    When Marko opens the emergency page
    Then the nearest vets are, in this order: Izmišljena ambulanta Šapa, Probna ambulanta Zvono, Probna ambulanta Brk
    And the nearest vets come under the headings "Najbliži veterinari"
    And the place "Izmišljena ambulanta Šapa" shows "1,0 km zračnom linijom"
    And the place "Probna ambulanta Zvono" shows "5,0 km zračnom linijom"
    And the place "Probna ambulanta Brk" shows "260 km zračnom linijom"
    And the page's one filled button is "Nazovi 091 555 0102"
    And the place "Izmišljena ambulanta Šapa" has the button "Nazovi 091 555 0102" that dials "tel:+385-91-555-0102"
    And the place "Izmišljena ambulanta Šapa" has the link "Upute" to Google's directions for its coordinates
    And the place "Izmišljena ambulanta Šapa" says it was checked by phone 0 days ago
    And no place says it is open
    And his browser has asked no other site for anything

  Scenario: A nearer vet that is closed does not hide one that is open, and a closed one comes last
    Given Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name                      | hours      | away |
      | Probna ambulanta Brk      | closed now | 1 km |
      | Izmišljena ambulanta Šapa | open now   | 3 km |
      | Probna ambulanta Zvono    | none       | 2 km |
    When Marko opens the emergency page
    Then the nearest vets come under the headings "Najbliži otvoreni, prema našim podacima", "Ostali najbliži veterinari"
    And the nearest vets are, in this order: Izmišljena ambulanta Šapa, Probna ambulanta Zvono, Probna ambulanta Brk
    And the place "Izmišljena ambulanta Šapa" says it is open now, until the time its hours end
    And the page's one filled button is "Nazovi 091 555 0102"
    And the emergency page's parts are, in this order: the nearest vets, the as-of line, the call-first tile, the counties

  Scenario: The nearest five come first, and "Prikaži još" shows more
    Given Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name               | hours | away |
      | Probna ambulanta 1 | none  | 1 km |
      | Probna ambulanta 2 | none  | 2 km |
      | Probna ambulanta 3 | none  | 3 km |
      | Probna ambulanta 4 | none  | 4 km |
      | Probna ambulanta 5 | none  | 5 km |
      | Probna ambulanta 6 | none  | 6 km |
      | Probna ambulanta 7 | none  | 7 km |
    When Marko opens the emergency page
    Then the nearest vets are, in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5
    When he presses "Prikaži još" on the page
    Then the nearest vets are, in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5, Probna ambulanta 6, Probna ambulanta 7
    And the focus is on the place "Probna ambulanta 6"
    And the page's one filled button is "Nazovi 091 555 0101"

  Scenario: "Prikaži još" never hides a single vet: six are shown whole
    Given Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name               | hours | away |
      | Probna ambulanta 1 | none  | 1 km |
      | Probna ambulanta 2 | none  | 2 km |
      | Probna ambulanta 3 | none  | 3 km |
      | Probna ambulanta 4 | none  | 4 km |
      | Probna ambulanta 5 | none  | 5 km |
      | Probna ambulanta 6 | none  | 6 km |
    When Marko opens the emergency page
    Then the nearest vets are, in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5, Probna ambulanta 6
    And he sees no button "Prikaži još"
    When he picks the county "Grad Zagreb"
    Then the places are in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5, Probna ambulanta 6
    And he sees no link "Prikaži još"

  Scenario: An open vet more than 30 km away is never first; it is shown once, after the nearest five
    # 30 km is a guess (docs/DECISIONS.md, "Hitno"). From Gospić a Zagreb
    # clinic 144 km away was first, the practice 0.5 km away third.
    Given Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name                      | hours    | away  |
      | Probna ambulanta 1        | none     | 1 km  |
      | Probna ambulanta 2        | none     | 2 km  |
      | Probna ambulanta 3        | none     | 3 km  |
      | Probna ambulanta 4        | none     | 4 km  |
      | Probna ambulanta 5        | none     | 5 km  |
      | Probna ambulanta 6        | none     | 6 km  |
      | Probna ambulanta 7        | none     | 7 km  |
      | Izmišljena ambulanta Šapa | open now | 31 km |
    When Marko opens the emergency page
    Then the nearest vets come under the headings "Najbliži veterinari", "Najbliži otvoreni, prema našim podacima"
    And the nearest vets are, in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5, Izmišljena ambulanta Šapa
    And the page's one filled button is "Nazovi 091 555 0101"
    When he presses "Prikaži još" on the page
    Then the nearest vets are, in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5, Izmišljena ambulanta Šapa, Probna ambulanta 6, Probna ambulanta 7
    And the focus is on the place "Probna ambulanta 6"
    Given the moderator has added these places:
      | name                 | hours    | away  |
      | Probna ambulanta Brk | open now | 29 km |
    When Marko opens the emergency page
    Then the nearest vets come under the headings "Najbliži otvoreni, prema našim podacima", "Ostali najbliži veterinari"
    And the nearest vets are, in this order: Probna ambulanta Brk, Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4
    And the page's one filled button is "Nazovi 091 555 0109"

  Scenario: With the nearest vets shown, the first call button is on a phone's first screen, before the tile
    Given Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name                                                                  | hours | away |
      | Izmišljena veterinarska ambulanta za male i velike životinje Šapica   | none  | 1 km |
      | Probna ambulanta Brk                                                  | none  | 2 km |
    When Marko opens the emergency page
    Then on a phone 375 and 320 px wide and 667 px tall, in Croatian and in English, the filled call button ends inside the first screen
    And the emergency page's parts are, in this order: the nearest vets, the call-first tile, the counties

  Scenario: A visitor who does not let the site know where he is picks his county instead
    Given Marko's browser knows he is in the centre of Zagreb, but he does not let the site know
    And the moderator has added these places:
      | name                      | kind    | hours           | county            |
      | Izmišljena ambulanta Šapa | vet     | round the clock | Grad Zagreb       |
      | Probna ambulanta Brk      | vet     | none            | Istarska županija |
      | Izmišljeno sklonište Rep  | shelter | round the clock | Grad Zagreb       |
    When Marko opens the emergency page
    Then the page's one filled button is "Pronađi najbliže veterinare"
    And the emergency page offers only these counties: Grad Zagreb (1 veterinar), Istarska županija (1 veterinar)
    When he presses "Pronađi najbliže veterinare" on the page
    Then the page says, where the button was, "Bez tvog položaja ne znamo koji su ti veterinari blizu. Odaberi županiju." with no link in it
    And the focus is on that sentence, which is read out as a status
    And every county's whole row, at least 48 px tall, is its link
    When he picks the county "Istarska županija"
    Then the vets listed are headed "Istarska županija"
    And he sees only these places: Probna ambulanta Brk
    And the page's one filled button is "Nazovi 091 555 0102"
    When he opens the emergency page and chooses "Grad Zagreb"
    Then he sees only these places: Izmišljena ambulanta Šapa

  Scenario: Without JavaScript the emergency page works from the counties, a few vets at a time
    Given Marko's browser has JavaScript switched off
    And the moderator has added these places:
      | name               | hours |
      | Probna ambulanta 1 | none  |
      | Probna ambulanta 2 | none  |
      | Probna ambulanta 3 | none  |
      | Probna ambulanta 4 | none  |
      | Probna ambulanta 5 | none  |
      | Probna ambulanta 6 | none  |
      | Probna ambulanta 7 | none  |
    When Marko opens the emergency page
    Then the page offers no button to find the nearest vets
    And the emergency page's parts are, in this order: the counties, the call-first tile
    When he picks the county "Grad Zagreb"
    Then the places are in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5
    And the emergency page's parts are, in this order: the county's places, the call-first tile
    And the place "Probna ambulanta 1" has the button "Nazovi 091 555 0101" that dials "tel:+385-91-555-0101"
    When he follows "Prikaži još"
    Then the places are in this order: Probna ambulanta 1, Probna ambulanta 2, Probna ambulanta 3, Probna ambulanta 4, Probna ambulanta 5, Probna ambulanta 6, Probna ambulanta 7
    And he sees no link "Prikaži još"

  Scenario: A county without a vet is not offered, and its address says so
    Given the moderator has added these places:
      | name                      | kind    | hours           |
      | Izmišljena ambulanta Šapa | vet     | round the clock |
      | Izmišljeno sklonište Rep  | shelter | round the clock |
    When Marko opens the emergency page
    Then the emergency page offers only these counties: Grad Zagreb (1 veterinar)
    When Marko opens the emergency page for the county "istarska"
    Then the vets listed are headed "Istarska županija"
    And he sees "Za ovu županiju još nemamo nijednog veterinara."
    And he sees no places
    When Marko opens the emergency page for the county "nema-je"
    Then the emergency page offers only these counties: Grad Zagreb (1 veterinar)

  Scenario: Staff see which places need to be checked again
    Given the moderator has added these places:
      | name                      | hours           | checked     |
      | Izmišljena ambulanta Šapa | round the clock | 61 days ago |
      | Probna ambulanta Brk      | round the clock | today       |
    When the moderator opens the list of places in the administration
    Then the row of "Izmišljena ambulanta Šapa" says "Istekla: nazovi ponovno"
    And the row of "Probna ambulanta Brk" says "Vrijedi do"
    And the row of "Izmišljena ambulanta Šapa" comes before the row of "Probna ambulanta Brk"

  Scenario: A draft loaded from a file waits unpublished in the administration, with its sources
    # Drafts are collected from each place's own website (manage.py
    # load_places); nothing of them is public until someone has phoned the
    # place. Every place and source here is invented.
    Given these draft places are loaded from a file:
      | name                   |
      | Probna nacrt ambulanta |
    Then the emergency page, the page of vets and shelters and their map data do not exist
    And the administration's list of places has exactly these places: Probna nacrt ambulanta
    And the row of "Probna nacrt ambulanta" says "Nije provjereno telefonom"
    When the moderator opens "Probna nacrt ambulanta" in the administration
    Then the page links each source of "Probna nacrt ambulanta", to open in a new tab without a referrer
    And the page shows the day the sources of "Probna nacrt ambulanta" were read and what they say
    And the page links the point of "Probna nacrt ambulanta" on OpenStreetMap, to open in a new tab

  Scenario: A draft published from its website alone says so and never claims a phone call
    Given these draft places are loaded from a file:
      | name                   |
      | Probna nacrt ambulanta |
    When the moderator publishes "Probna nacrt ambulanta" without a phone call
    Then the administration has saved "Probna nacrt ambulanta" as published
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Probna nacrt ambulanta" shows "Prema njihovoj stranici, pročitano 30. 11. 2026. Nazovi prije dolaska."
    And no place says it was checked by phone
    And no place says it comes from the register
    And the page does not credit the register
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    Then the place "Probna nacrt ambulanta" shows "Prema njihovoj stranici, pročitano 30. 11. 2026. Nazovi prije dolaska."
    And no place says it was checked by phone
    And the page does not credit the register

  Scenario: A place known only from the register says so, never more, and the page credits the register
    # Register drafts come from the Ministry of Agriculture's registers
    # (manage.py convert_vet_registers). Nobody phoned the place or read its
    # website. The place and its register row are invented.
    Given these register places are loaded from a file:
      | name                         |
      | Probna ambulanta iz upisnika |
    And the moderator has published "Probna ambulanta iz upisnika" without a phone call
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Probna ambulanta iz upisnika" shows "Prema Upisniku Ministarstva poljoprivrede, preuzeto 30. 11. 2026. Nazovi prije dolaska."
    And no place says it was checked by phone
    And no place says it was read on its own website
    And the page credits the register, with a link to its dataset
    And the emergency page's parts are, in this order: the county's places, the call-first tile, the register's credit
    When he opens the page of vets and shelters and chooses "Grad Zagreb"
    Then the place "Probna ambulanta iz upisnika" shows "Prema Upisniku Ministarstva poljoprivrede, preuzeto 30. 11. 2026. Nazovi prije dolaska."
    And the page credits the register, with a link to its dataset

  Scenario: A place from the register has no hours, so it says to call and never that it is closed
    Given these register places are loaded from a file:
      | name                         |
      | Probna ambulanta iz upisnika |
    And the moderator has published "Probna ambulanta iz upisnika" without a phone call
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Probna ambulanta iz upisnika" shows "Radno vrijeme nije potvrđeno, nazovi prvo"
    And no place says it is open
    And no place says it is closed

  Scenario: A place read on its website and also found in the register gives the website line and credits the register
    Given the draft place "Probna nacrt ambulanta", read on its website and also found in the register, is loaded from a file
    And the moderator has published "Probna nacrt ambulanta" without a phone call
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then the place "Probna nacrt ambulanta" shows "Prema njihovoj stranici, pročitano 30. 11. 2026. Nazovi prije dolaska."
    And no place says it comes from the register
    And the page credits the register, with a link to its dataset

  Scenario: Staff publish many places at once; those that cannot be published yet are skipped, with the reason
    # Nothing is published by the loader: staff choose what to publish.
    Given these register places are loaded from a file:
      | name                         | point |
      | Probna ambulanta iz upisnika | yes   |
      | Probna klinika iz upisnika   | yes   |
      | Probna stanica bez točke     | none  |
    When the moderator runs "Objavi odabrana mjesta" on every place in the administration's list
    Then the administration says "Objavljena su 2 mjesta."
    And the administration says "Preskočeno je 1 mjesto koje se još ne može objaviti: nema točke na karti (1)."
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then he sees only these places: Probna ambulanta iz upisnika, Probna klinika iz upisnika
    When the moderator runs "Objavi odabrana mjesta" on every place in the administration's list
    Then the administration says "Objavljeno je 0 mjesta."
    And the administration says "2 mjesta su već bila objavljena."
    And the administration says "Preskočeno je 1 mjesto koje se još ne može objaviti: nema točke na karti (1)."

  Scenario: Staff filter the places by county, by how they are known and by whether they are published
    Given these draft places are loaded from a file:
      | name                   |
      | Probna nacrt ambulanta |
    And these register places are loaded from a file:
      | name                         | county            |
      | Probna ambulanta iz upisnika | Istarska županija |
      | Probna klinika iz upisnika   | Grad Zagreb       |
    And the moderator has published "Probna klinika iz upisnika" without a phone call
    When the moderator filters the places in the administration by "županija": "Istarska županija"
    Then the administration lists only these places: Probna ambulanta iz upisnika
    When the moderator filters the places in the administration by "županija": "Grad Zagreb"
    Then the administration lists only these places: Probna nacrt ambulanta, Probna klinika iz upisnika
    When the moderator filters the places in the administration by "kako je poznato": "Samo Upisnik, nije nazvano"
    Then the administration lists only these places: Probna ambulanta iz upisnika, Probna klinika iz upisnika
    When the moderator filters the places in the administration by "kako je poznato": "Vlastita stranica, nije nazvano"
    Then the administration lists only these places: Probna nacrt ambulanta
    When the moderator filters the places in the administration by "objavljeno": "Da"
    Then the administration lists only these places: Probna klinika iz upisnika

  Scenario: A place with neither a phone check nor sources cannot be published
    When the moderator signs in to the administration
    And he tries to add the vet "Izmišljena ambulanta Šapa", published with neither a phone check nor sources
    Then he is told "Mjesto se može objaviti tek nakon što ga je netko nazvao ili s pročitanim izvorima. Upiši dan poziva i tko je nazvao." at the field "Zadnja provjera telefonom"
    And the emergency page, the page of vets and shelters and their map data do not exist

  Scenario: A phone check needs both the day of the call and who called
    When the moderator signs in to the administration
    And he tries to add the vet "Izmišljena ambulanta Šapa" with the day of a call but not who called
    Then he is told "Upiši tko je nazvao mjesto ili ostavi dan poziva prazan." at the field "Provjerio/la"

  Scenario: A place anywhere in Croatia can be published, a place abroad cannot be saved
    When the moderator signs in to the administration
    And he adds the vet "Izmišljena ambulanta Split" in Split, open round the clock, in the administration
    And he tries to add the vet "Izmišljena ambulanta Beč" in Vienna
    Then he is told "Mjesto je izvan područja koje ova stranica pokriva." at the field "Geografska širina"
    When Marko opens the emergency page and chooses "Splitsko-dalmatinska županija"
    Then he sees only these places: Izmišljena ambulanta Split

  Scenario: After the phone call, and with its point, a draft is published on the emergency page
    Given these draft places are loaded from a file:
      | name                   | point |
      | Probna nacrt ambulanta | none  |
    When the moderator publishes "Probna nacrt ambulanta" with today's phone check by "Probna Provjera"
    Then he is told "Mjesto se može objaviti samo s točkom na karti. Upiši obje koordinate." at the field "Geografska širina"
    And the emergency page, the page of vets and shelters and their map data do not exist
    When he enters the point of "Probna nacrt ambulanta" and saves
    Then the administration has saved "Probna nacrt ambulanta" as published
    When Marko opens the emergency page and chooses "Grad Zagreb"
    Then he sees only these places: Probna nacrt ambulanta
    And the place "Probna nacrt ambulanta" says it was checked by phone 0 days ago

  Scenario: Loading the file again adds only what is new and never overwrites an edited draft
    Given these draft places are loaded from a file:
      | name                   |
      | Probna nacrt ambulanta |
    When the moderator changes the address of "Probna nacrt ambulanta" to "Ispravljena probna ulica 5, Zagreb"
    And the same file is loaded again with one more draft "Probni nacrt skloništa"
    Then the administration's list of places has exactly these places: Probna nacrt ambulanta, Probni nacrt skloništa
    And the administration has "Ispravljena probna ulica 5, Zagreb" as the address of "Probna nacrt ambulanta"

  Scenario: The administration refuses a check dated in the future
    When the moderator signs in to the administration
    And he tries to add the vet "Izmišljena ambulanta Šapa" checked tomorrow
    Then he is told "Provjera ne može biti u budućnosti."

  Scenario: With no place to show, the pages do not exist and nothing links to them
    # No page is an empty shell: switched on but with nothing published,
    # the pages answer as if switched off, and every link goes with them.
    Given the moderator has added these places:
      | name                 | hours           | published |
      | Probna ambulanta Brk | round the clock | no        |
    Then the emergency page, the page of vets and shelters and their map data do not exist
    When Marko opens the home page
    Then he sees no link to the emergency page
    Given Ana has posted a found dog report
    When Ana opens the report page
    Then she sees "Što sada?"
    And she sees no link to the emergency page
    Given Ivo has posted a lost dog report named "Rex"
    When Ivo opens the report page
    Then he sees "Tvoj plan potrage"
    And he sees no link to the emergency page
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When Marko opens the home page
    Then the header's last item links "Hitno" to the emergency page
    When he follows "Hitno" in the header
    Then the emergency page offers only these counties: Grad Zagreb (1 veterinar)

  Scenario: The emergency page is "Hitno" in the header, once on the home page, in the finder's box and in a lost dog's search plan
    # One place per function: the header on every page, the home page's line
    # under its buttons, never the footer (docs/DECISIONS.md, "Hitno").
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When Marko opens the home page
    Then the header's last item links "Hitno" to the emergency page
    And the line right under the three buttons says "Ozlijeđena životinja?" and links "Najbliži veterinari" to the emergency page
    And the page's main part links to the emergency page only from that line
    And the footer has no link to the emergency page
    And the footer says "Besplatna, nekomercijalna stranica za ljubimce u nevolji."
    When he follows "Hitno" in the header
    Then he sees the heading "Hitno: veterinari"
    And the header marks "Hitno" as the section he is in
    When Marko opens the English home page
    Then the header's last item links "Urgent" to the emergency page
    When he follows "Urgent" in the header
    Then he sees the heading "Emergency: vets"
    Given Ana has posted a found dog report
    When Ana opens the report page
    Then the box "Što sada?" links "Veterinari i skloništa" to the emergency page
    Given Ivo has posted a lost dog report named "Rex"
    When Ivo opens the report page
    Then the box "Tvoj plan potrage" links "Veterinari i skloništa" to the emergency page

  Scenario: Where the pages are switched off, they do not exist and nothing links to them
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    Then the emergency page, the page of vets and shelters and their map data do not exist where they are switched off
    When Marko opens the home page where the pages are switched off
    Then he sees no link to the emergency page
    Given Ana has posted a found dog report
    When Ana opens her report page where the pages are switched off
    Then she sees "Što sada?"
    And she sees no link to the emergency page
    Given Ivo has posted a lost dog report named "Rex"
    When Ivo opens his report page where the pages are switched off
    Then he sees "Tvoj plan potrage"
    And he sees no link to the emergency page

  Scenario: The vets pages keep their controls in place between the languages and their places in line with the tile
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
      | Probna ambulanta Brk      | round the clock |
    When Marko measures the controls of the vets page at phone and desk widths, in Croatian and in English
    Then each control has the same row, column and size in both languages
    When Marko measures the controls of the emergency page for Grad Zagreb at phone and desk widths, in Croatian and in English
    Then each control has the same row, column and size in both languages
    When Marko checks that "the filters and the buttons end at one edge" on the vets page at 768 and 1280 px, in Croatian and in English
    Then nothing breaks it
    When Marko measures the kind chips of the vets page at phone and desk widths, in Croatian and in English
    Then they are three of one width on one row
    When Marko chooses each chip of the vets page in turn at 375 and 1280 px, in Croatian and in English
    Then no chip changes its size, its place or its weight
    When Marko measures the right edges of the emergency page for Grad Zagreb at 1280 px
    Then every place ends where the tile above them ends
    When Marko measures the right edges of the vets page at 1280 px
    Then every place ends where the tile above them ends
