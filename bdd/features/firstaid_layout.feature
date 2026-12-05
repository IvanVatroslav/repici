Feature: The first-aid pages hold their shape on a phone and on a desk
  The list is long and read in a panic, so nothing on it may be uneven:
  every row has the same shape, the chips line up, the page is one column,
  no page is wider than the phone it is read on, and the search and the
  vet's button stay where they are when the language changes. The
  measurements are also written to bdd/artifacts/first-aid-layout.json.

  Background:
    Given a vet has read and published all the first-aid drafts

  Scenario: No first-aid page is wider than a phone's screen
    When a phone visitor opens the first-aid list, a search that finds entries, a search that finds nothing and an entry, in Croatian and in English, on screens 320, 360, 375, 390, 412 and 430 px wide
    Then no part of any of those pages below the header reaches past the screen's right edge

  Scenario: Every row has the same shape on a phone and on a desk
    When a phone visitor opens the first-aid list in Croatian and in English on screens 320 and 375 px wide
    Then every row shows its name on its own line and the animal and the chip together on the line under it
    And the chips line up under each other
    And every chip is one line
    When a desk visitor opens the first-aid list in Croatian and in English
    Then every row shows its name at the left and the animal and the chip in columns at the right
    And the chips line up under each other
    And every chip is one line

  Scenario: The list is one column
    When a desk visitor opens the first-aid list in Croatian and in English
    Then the vet tile, the search, the rows and the closing line share the same left and right edges
    When a desk visitor searches the first-aid list for "pas pojeo cokoladu" in Croatian and for "dog ate chocolate" in English
    Then the vet tile, the search, the rows and the closing line share the same left and right edges

  Scenario: The search field is on the first screen of a phone, under the vet tile
    When a phone visitor opens the first-aid list in Croatian and in English on a screen 375 by 812 px
    Then the vet tile ends above the search field, and the whole field and its button are on the first screen

  Scenario: The search and the vet's button keep their place between Croatian and English
    # The button is there only while a place is published (places.public.places_shown).
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When a visitor opens the first-aid list in Croatian and in English on a phone 375 px wide and on a desk 1280 px wide
    Then the search field, the "Search" button and the vet tile's button have the same left edge in both languages
    And the search field has the same top in both languages

  Scenario: The first-aid search label has the weight of every other form label
    When Marko checks that "every form label is 500" on the first-aid page and the form for a lost pet at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: The first-aid urgency chips are one height
    When Marko checks that "every chip is one height" on the first-aid page at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it
