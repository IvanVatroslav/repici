Feature: The pages hold their shape on every screen and in both languages
  The public pages are measured in a real browser at every common width,
  from a 320 px phone to a 1440 px desk, in Croatian and in English. Phone
  widths are measured in a browser that behaves like a phone. Nothing in
  a page's main part runs past the screen; every pill (a button, a chip,
  a choice) is one line, exactly its height, with its content inside its
  border; the four type chips of the list and the map are one row; the
  main action of a report page is on the first screen of a small phone;
  the colour and animal chips of a form stand in equal columns; the date
  and the time are level; the share block's app pills are one row or one
  column, never two and one; and pressing the language switch changes
  only the words. The header and the footer are measured in
  languages.feature.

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

  Scenario Outline: The colour chips of <page> stand in equal columns, and the animal chips in the same ones
    When Marko measures the chips of <page> at 320, 360, 375, 390 and 412 px, in Croatian and in English
    Then the colour chips stand in at least two columns of one width, each chip as wide as its column
    And the animal chips stand in the same columns, each as wide as one

    Examples:
      | page                        |
      | the form for a lost pet     |
      | the form for a found animal |
      | the form for a sighting     |

  Scenario Outline: The date and the time of <page> are level
    When Marko measures the date and time fields of <page> at 320, 375 and 768 px, in Croatian and in English
    Then at each width the two fields have the same top and the same height

    Examples:
      | page                        |
      | the form for a lost pet     |
      | the form for a found animal |
      | the form for a sighting     |

  Scenario: The app pills of the share block are one row or one column
    When Marko measures the app pills of the report page at every width from 320 to 480 px, in Croatian and in English
    Then in every set they are all on one row in equal widths, or each on its own row at the set's full width

  Scenario: The action row of the report page keeps its boxes in both languages
    When Marko measures the action row of the report page of "Mrkva" in Croatian and in English at 375 and 1280 px
    Then its 2 buttons have the same place and size in both languages

  Scenario: The action row with a number to call keeps its boxes in both languages
    Given Ana's phone number is "091 778 1234"
    And Ana has posted a lost cat report named "Luna"
    And Ana has confirmed her email address
    And Ana chooses to show her phone number on the report
    When Marko measures the action row of the report page of "Luna" in Croatian and in English at 375 and 1280 px
    Then its 3 buttons have the same place and size in both languages

  # The same kind of thing looks and stands the same everywhere: in both
  # languages, chosen or not, on every page.

  Scenario Outline: The controls of <page> keep their row, column and size in both languages
    When Marko measures the controls of <page> at phone and desk widths, in Croatian and in English
    Then each control has the same row, column and size in both languages

    Examples:
      | page                    |
      | the image page          |
      | the alerts page         |
      | the flag form           |
      | the form for a lost pet |

  Scenario Outline: A chosen chip of <page> keeps its size, its place and its weight
    When Marko chooses each chip of <page> in turn at 375 and 1280 px, in Croatian and in English
    Then no chip changes its size, its place or its weight

    Examples:
      | page                    |
      | the form for a lost pet |
      | the alerts page         |
      | the flag form           |
      | the list of reports     |

  Scenario: A chip shows the pointer the same way on the list and on a form
    When Marko points at a type chip of the list and at a colour chip of the form for a lost pet
    Then both chips draw their border in violet under the pointer

  Scenario: The pills of the ending choice and of a manage page after coming home are one line
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And Ana measures the pills of the page that asks how the search ended at every width from 320 to 450 px, in Croatian and in English
    Then every pill on it is one line, exactly its height, with its content inside its border
    When she presses "Kod kuće je"
    And Ana measures the pills of the manage page at every width from 320 to 450 px, in Croatian and in English
    Then every pill on it is one line, exactly its height, with its content inside its border

  Scenario: Notices are outlined and tiles have one heading style
    When Marko looks at the notices and tiles of the report page at 375 px, in Croatian and in English
    Then every notice is white with a thin line and a 4 px left rule, and every tile's heading is an h2 of 20/28
    When Marko looks at the notices and tiles of the alerts page at 375 px, in Croatian and in English
    Then every notice is white with a thin line and a 4 px left rule, and every tile's heading is an h2 of 20/28
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Marko looks at the notices and tiles of the report page at 375 px, in Croatian and in English
    Then every notice is white with a thin line and a 4 px left rule, and every tile's heading is an h2 of 20/28

  Scenario: The share block is one system on the report page and on the manage page
    When Marko measures the share block of the report page at 375 and 1280 px, in Croatian and in English
    And Ana measures the share block of the manage page at 375 and 1280 px, in Croatian and in English
    Then each set of it says each way once, in one order, its rows' words on one line and evenly spaced, its "Podijeli" as wide as the app pills, the group steps help text with room above, and no two rules closer than 24 px

  Scenario: A card's date never leaves its dot at the end or the start of a line
    When Marko reads the dates on the cards of the list at every phone width, in Croatian and in English
    Then no line of a date starts or ends with a dot

  Scenario: The line under the report page's map is on the spacing scale
    When Marko measures the line under the map of the report page at 375 and 1280 px, in Croatian and in English
    Then it starts a step of the spacing scale under the map

  Scenario: Small links are large enough to tap
    When Marko taps around the brand, the contact address and the report's place at 320 and 330 px, in Croatian and in English
    Then each is reached 21 px from its middle in every direction

  Scenario: No link of the footer takes two lines
    When Marko reads the footer's links at every width from 320 to 480 px, in Croatian and in English
    Then every link's label is one line

  Scenario: The h1 stands in one place, a report without a photo included
    Given Ivo has posted a spotted cat report without a photo
    When Marko finds the h1 of the about page, a page that does not exist and the report page at 375 and 1280 px, in Croatian and in English
    Then each h1 starts where the list's does, and the report's date comes right after its title

  Scenario: The conversation's own pieces follow the site's rules
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka." to the poster
    And Ana opens the conversation from her manage page
    And Ana checks that "the link under the title is an action on its own line" on the conversation at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it
    When Ana checks that "every summary is 16 px" on the conversation and the report page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it
    When Ana checks that "every gap between the parts of the page is on the spacing scale" on the conversation at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: A date outside a card breaks only between its parts
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka." to the poster
    And Ana opens the conversation from her manage page
    And Ana checks that "no date breaks inside itself" on the conversation, the report page and the manage page at 320, 375 and 390 px, in Croatian and in English
    Then nothing breaks it
    When Marko opens the conversation link from his email
    And Marko checks that "no date breaks inside itself" on the conversation, the home page and the list of reports at 320, 375 and 390 px, in Croatian and in English
    Then nothing breaks it

  Scenario: "e-mail" never breaks at its hyphen and keeps the space before it
    When Marko checks that "no e-mail breaks at its hyphen or loses its space" on the form for a lost pet and the privacy page at 320 and 375 px, in Croatian and in English
    Then nothing breaks it

  Scenario: A help line stands 8 px under the button it belongs to
    Given Ana has confirmed her email address
    When Ana checks that "a help line stands 8 px under its button" on the manage page, the page that asks how the search ended, the map of reports, the report page and the form for a lost pet at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Ana checks that "a help line stands 8 px under its button" on the manage page at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: Every ruled block of the manage page ends at the column's edge, active or resolved
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka." to the poster
    And Ana checks that "every ruled block ends at the column's edge" on the manage page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Ana checks that "every ruled block ends at the column's edge" on the manage page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: One rule stands between the share block and what follows it on the poster's own pages
    When Ana checks that "one rule stands between the share block and what follows" on the manage page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: Every chip on the cards is one height, with a photo or without
    Given Ivo has posted a spotted cat report without a photo
    When Marko checks that "every chip is one height" on the home page and the list of reports at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: Every gap between the parts of a page is on the spacing scale
    When Ana checks that "every gap between the parts of the page is on the spacing scale" on the report page, the manage page and the form for a lost pet at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: The language switch can be tapped 44 px wide
    When Marko checks that "the language switch is reached 21 px from its middle" on the home page and a page that does not exist at 320, 390, 600 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: The share block's app pills are buttons like the others, on every page that has them
    When Ana checks that "the app pills are 16 px with 12 px beside each label" on the report page and the manage page at 320, 375, 390, 412 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: The group text's steps are a list on the poster's own page
    When Ana checks that "the group steps are a lead line and a list" on the manage page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: The manage page's share buttons and actions end at one edge
    When Ana checks that "the share buttons and the actions end at one edge" on the manage page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: Every copy row of a resolved report's update carries its icon
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Ana checks that "every copy row has its icon" on the manage page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: The image page's formats are choice chips
    When Marko checks that "the format pills are choice chips" on the image page at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: The not-found page sets its second choice apart on the scale
    When Marko checks that "Ili objavi oglas has 24 px above it and 8 px below it" on a page that does not exist at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it
