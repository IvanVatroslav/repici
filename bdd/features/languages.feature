Feature: The site in Croatian and in English
  Croatian pages keep their addresses; each has an English twin under /en/.
  The address is the language: nothing is remembered and nothing
  redirects. Every page links to its twin from one switch at the far right
  of the header, on every screen, and names both as alternates and itself
  as canonical. Pressing it changes only the words: the header and the
  footer stay where they are. Nothing else offers the other language, whatever language
  the browser prefers. Printed addresses and QR codes carry no /en/ and
  open the Croatian page. The administration stays Croatian.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: The English home page is in English
    # On a phone: "Map" is in the header from 768 px only.
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When a visitor opens the English home page
    Then the page is in English and its navigation reads "Post a report", "Reports" and "Urgent"
    And its header offers the Croatian home page as "HR", named "Hrvatski"

  Scenario: The switch leads to the same report in the other language and back
    When Marko opens the report page of "Mrkva"
    And he follows "English"
    Then he is on the English page of "Mrkva"
    And the page gives the report's date with the month's name, as in "4 Dec at 19:11"
    When he follows "Hrvatski"
    Then he is on the Croatian page of "Mrkva"

  Scenario Outline: Every page has one language switch, in the header, on one line with the navigation
    When Marko opens the <language> report page of "Mrkva" on a screen <width> px wide
    Then the page has one link to the other language, "<code>" in the header, named "<name>"
    And the header's brand, navigation and language switch sit on one line

    Examples:
      | language | width | code | name     |
      | Croatian | 320   | EN   | English  |
      | Croatian | 375   | EN   | English  |
      | Croatian | 1280  | EN   | English  |
      | English  | 320   | HR   | Hrvatski |
      | English  | 375   | HR   | Hrvatski |
      | English  | 1280  | HR   | Hrvatski |

  Scenario: In both of its states the header fits and the chrome stays where it is at every width, in both languages
    # First no published vet, so no "Hitno": the phone header keeps "Karta".
    When Marko opens the home page, the list of reports and the map in Croatian and in English at every width from 320 to 1280 px
    Then at every width the header is one line inside its margins on a page no wider than the screen, lined up with the page's content, the site's name seen from 360 px, "Karta" among its items at every width and no "Hitno", its first item at least 16 px from the brand and named in full, its words at least 14 px apart and no gap more than twice another, its tap targets at least 44 px tall, the contact address one line, and nothing in the header or the footer moves between the languages
    # Then a published vet, so the header has "Hitno" (places.feature).
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    When Marko opens the home page, the list of reports, the map and the emergency page in Croatian and in English at every width from 320 to 1280 px
    Then at every width the header is one line inside its margins on a page no wider than the screen, lined up with the page's content, the site's name seen from 360 px, "Karta" among its items from 768 px and "Hitno" last, its first item at least 16 px from the brand and named in full, its words at least 14 px apart and no gap more than twice another, its tap targets at least 44 px tall, the contact address one line, and nothing in the header or the footer moves between the languages

  Scenario: Whatever language the browser prefers, the switch is the only link to the other language
    Then a browser that prefers English finds one link to the other language on the Croatian page of "Mrkva"
    And a browser that prefers Croatian finds one link to the other language on the Croatian page of "Mrkva"
    And a browser that prefers Croatian finds one link to the other language on the English page of "Mrkva"
    And a browser that prefers English finds one link to the other language on the English page of "Mrkva"

  Scenario: A short address opens the report in the language of its address
    Then the short address of "Mrkva" under /en/ opens its English page
    And the printed short address of "Mrkva" opens its Croatian page

  Scenario: Both pages of a report name each other as alternates and themselves as canonical
    Then the Croatian and the English page of "Mrkva" name both addresses as alternates, the Croatian one as the default, and themselves as canonical

  Scenario: The administration stays Croatian for a browser that prefers English
    Then a browser that prefers English sees the administration's sign-in page in Croatian

  Scenario: Search engines learn of both languages, and private English pages stay unindexed
    Then the sitemap lists the English page of "Mrkva" with its Croatian page as the alternate
    And search engines may index the English page of "Mrkva"
    And search engines are asked not to index Ana's English manage page

  Scenario: The header is the same on every page
    When Marko measures the header on six pages at 375 and 1280 px, in Croatian and in English
    Then every item of the header has the same place and size on every page, within half a pixel

  Scenario: A page that does not exist switches to the same address in the other language
    When Marko opens the address "/nema-ovakve-stranice/"
    Then the language switch leads to "/en/nema-ovakve-stranice/"
    And he does not see "U kodu nema slova O, I i L"
    When he follows "English"
    Then the language switch leads to "/nema-ovakve-stranice/"
    When he opens the address "/QD7JMO"
    Then the page says "U kodu nema slova O, I i L"
