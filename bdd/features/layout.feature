Feature: The pages hold their shape on every screen and in both languages
  The public pages are measured in a real browser at every common width,
  from a 320 px phone to a 1440 px desk, in Croatian and in English. Phone
  widths are measured in a browser that behaves like a phone. Nothing in
  a page's main part runs past the screen; every pill (a button, a chip,
  a choice) is one line, exactly its height, with its content inside its
  border; the four type chips of the list and the map are one row; the
  main action of a report page is on the first screen of a small phone;
  and pressing the language switch changes only the words. The header and
  the footer are measured in languages.feature.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario Outline: Nothing runs past the screen and no pill wraps or spills on <page>
    When Marko measures <page> at every width from 320 to 1440 px, in Croatian and in English
    Then nothing in its main part is wider than the screen
    And every pill on it is one line, exactly its height, with its content inside its border

    Examples:
      | page                        |
      | the home page               |
      | the list of reports         |
      | the map of reports          |
      | the report page             |
      | the form for a lost pet     |
      | the form for a found animal |
      | the form for a sighting     |
      | the alerts page             |
      | the lost-link page          |
      | the about page              |
      | the privacy page            |

  Scenario Outline: The four type chips are one row on <page>
    When Marko counts the type chips on <page> at every width from 320 to 1440 px, in Croatian and in English
    Then there are four, side by side on one row, at the same place in both languages

    Examples:
      | page                |
      | the list of reports |
      | the map of reports  |

  Scenario Outline: "Napiši poruku" is on the first screen of a <width> by <height> phone
    When Marko opens the <language> report page of "Mrkva" on a <width> by <height> phone
    Then the bottom of its "<button>" button is inside the first screen

    Examples:
      | language | width | height | button          |
      | Croatian | 375   | 667    | Napiši poruku   |
      | English  | 375   | 667    | Write a message |
      | Croatian | 320   | 640    | Napiši poruku   |
      | English  | 320   | 640    | Write a message |

  Scenario Outline: Pressing the language switch moves nothing on <page> at <width> px
    When Marko measures <page> in Croatian and in English at <width> px
    Then its main parts sit within 1 px of the same place in both

    Examples:
      | page                | width |
      | the home page       | 375   |
      | the home page       | 1280  |
      | the list of reports | 375   |
      | the list of reports | 1280  |
      | the map of reports  | 375   |
      | the map of reports  | 1280  |

  Scenario Outline: The first tick box of <page> lines up with its fields in both languages at <width> px
    When Marko finds the first tick box of <page> in Croatian and in English at <width> px
    Then it sits at the fields' left edge, within 1 px, in both

    Examples:
      | page                        | width |
      | the form for a lost pet     | 375   |
      | the form for a lost pet     | 1280  |
      | the form for a found animal | 375   |
      | the form for a found animal | 1280  |
      | the form for a sighting     | 375   |
      | the form for a sighting     | 1280  |
      | the alerts page             | 375   |
      | the alerts page             | 1280  |
      | the report page             | 375   |
      | the report page             | 1280  |
