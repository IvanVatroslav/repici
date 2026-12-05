Feature: Sharing from an English page
  The people who may see a lost animal in Zagreb read Croatian, so the
  share block of an English page offers the Croatian texts, link, pictures
  and poster first, labelled in English as Croatian, and under them,
  folded, the same in English with the /en/ link (docs/DECISIONS.md, D6).
  QR codes and addresses to type never carry /en/ (D4). The poster and the
  images have English twins under /en/; the link preview follows the page's
  language.

  Croatian pages offer only their own set, as before: sharing.feature checks
  their texts, links, pictures, poster and filled buttons unchanged.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: The English report page offers the Croatian set first and the English set folded under it
    When Marko opens the English report page
    And he opens the section "More ways to share"
    Then the share block says "In Croatian" before its first set
    And the first set's text for a message is in Croatian, labelled "Text for a message (in Croatian)", and ends with the report's short address
    And the first set's pictures and poster are the Croatian ones, labelled as Croatian
    And the English set is folded under "In English"
    When he opens "In English"
    And he opens the section "More ways to share"
    Then the English set's text for a message begins "LOST CAT, Trešnjevka, Zagreb. Mrkva, ginger. Last seen" and ends with the report's short address under /en/
    And the English set's pictures and poster are the English ones

  Scenario: On the English manage page the Croatian set's "Share" stays the one filled button
    Given Ana's phone has a share sheet that takes pictures
    And Ana has confirmed her email address
    When Ana opens the English manage page of her report
    Then the one filled button on Ana's page is "Share"
    When she opens "In English"
    Then the one filled button on Ana's page is "Share"
    When she presses the English set's "Share" once the picture is ready
    Then Ana's share sheet got the English share image and a text that ends with the report's short address under /en/

  Scenario: The English page of a resolved report offers the news in Croatian first, then in English
    Given Ana's phone has a share sheet that takes pictures
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Ana opens the English manage page of her report
    Then the one filled button on Ana's page is "Share the news"
    And the Croatian set's WhatsApp link on Ana's page sends a text beginning "NOVOST: Mrkva je kod kuće!"
    When she opens "In English"
    Then the English set's update text begins "UPDATE: Mrkva is home!" and ends with the report's short address under /en/

  Scenario: The English poster has English labels and the one printed address
    When Marko opens the English poster page
    Then Marko sees "LOST CAT"
    And Marko sees "Have you seen this cat? Get in touch."
    And Marko sees "Please do not chase it. Note the exact place and get in touch."
    And the poster's date reads like "4 Dec 2026"
    And the poster prints the short address of the report
    And the QR code on the poster holds the address of the report page

  Scenario: The English images are pictures of their own
    Then the English share, story and preview images are pictures at addresses other than the Croatian ones

  Scenario: The English page's link preview is in English
    When a link-preview robot reads the English report page
    Then the preview is titled "Lost cat Mrkva · Trešnjevka, Zagreb"
    And the preview's description begins "Ginger. Last seen"
    And the preview's language is "en_GB"
    And the preview points to the English report page and its English picture

  Scenario Outline: English takes no gender from Croatian grammar
    Given Ivo has posted a <kind> report about a <animal>
    When Marko opens the English report page
    And he opens "In English"
    Then no English text in the share block says "he", "him", "she" or "her"
    And neither does the English poster, where the report has one

    Examples:
      | kind    | animal     |
      | lost    | tomcat     |
      | lost    | female cat |
      | found   | dog        |

  Scenario: The note on the Croatian set says how a reader gets the English page
    When Marko opens the English report page
    Then Marko sees "The link opens the report in Croatian; the EN switch at the top of the page shows it in English."
    And Marko does not see "is offered the English page"
