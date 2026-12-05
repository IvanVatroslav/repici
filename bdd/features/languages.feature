Feature: The site in Croatian and in English
  Croatian pages keep their addresses; each has an English twin under /en/.
  The address is the language: nothing is remembered and nothing
  redirects. Every page links to its twin in the footer (and in the header
  from 48rem up), names both as alternates and itself as canonical. A
  Croatian page offers its English twin in one line to a browser that
  prefers English, and an English page offers its Croatian twin to a
  browser that prefers Croatian. Printed addresses and QR codes carry no
  /en/ and open the Croatian page. The administration stays Croatian.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: The English home page is in English
    When a visitor opens the English home page
    Then the page is in English and its navigation reads "Post a report", "Reports" and "Map"
    And its footer links to the Croatian home page, named "Hrvatski"

  Scenario: The switch leads to the same report in the other language and back
    When Marko opens the report page of "Mrkva"
    And he follows "English"
    Then he is on the English page of "Mrkva"
    And the page gives the report's date with the month's name, as in "4 Dec at 19:11"
    When he follows "Hrvatski"
    Then he is on the Croatian page of "Mrkva"

  Scenario: A short address opens the report in the language of its address
    Then the short address of "Mrkva" under /en/ opens its English page
    And the printed short address of "Mrkva" opens its Croatian page

  Scenario: A browser that prefers the other language is offered the twin in one line
    Then a browser that prefers English sees on the Croatian page of "Mrkva" one line in English that links to its English page
    And a browser that prefers Croatian sees no such line on the Croatian page of "Mrkva"
    And a browser that prefers Croatian sees on the English page of "Mrkva" one line in Croatian that links to its Croatian page
    And a browser that prefers English sees no such line on the English page of "Mrkva"
    And both pages of "Mrkva" say they vary with the browser's language

  Scenario: Both pages of a report name each other as alternates and themselves as canonical
    Then the Croatian and the English page of "Mrkva" name both addresses as alternates, the Croatian one as the default, and themselves as canonical

  Scenario: The administration stays Croatian for a browser that prefers English
    Then a browser that prefers English sees the administration's sign-in page in Croatian

  Scenario: Search engines learn of both languages, and private English pages stay unindexed
    Then the sitemap lists the English page of "Mrkva" with its Croatian page as the alternate
    And search engines may index the English page of "Mrkva"
    And search engines are asked not to index Ana's English manage page
