Feature: Confirming an email address
  A confirmed address is what lets mail flow and a phone number go public:
  reminders, emails about finds nearby and about every new message, the
  phone the poster chose to show, and no "nepotvrđena adresa" label. An
  emailed link alone never confirms, because mail gateways open links on
  their own and anyone may click once to see what a strange email is. An
  address is confirmed when its link is opened in the browser that posted
  the report or wrote the first message, or when the person presses the
  button on the page the link opens.

  Ana posted the report, with her phone number and "show my number" ticked.
  "A link scanner" is a mail gateway that opens links without cookies.

  Background:
    Given Ana's phone number is "091 778 1234"
    And Ana has posted a lost cat report named "Mrkva"
    And Ana chooses to show her phone number on the report

  Scenario: A link scanner that opens the emailed link confirms nothing
    When a link scanner opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas" to Ana
    Then the page it got asks "Je li ovo tvoj oglas?"
    When a visitor opens the report page
    Then the report page does not offer to call "091 778 1234"
    And Ana's manage page asks her to confirm her email address

  Scenario: The browser that posted the report confirms by opening the link
    When Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then Ana does not see "Je li ovo tvoj oglas?"
    When a visitor opens the report page
    Then the report page offers to call "091 778 1234"

  Scenario: In another browser the link asks, and the button confirms
    When Ana uses a different browser
    And Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then Ana sees "Je li ovo tvoj oglas?"
    And Ana's page has one lavender tile, and it asks "Je li ovo tvoj oglas?"
    When a visitor opens the report page
    Then the report page does not offer to call "091 778 1234"
    When Ana presses "Da, ovo je moj oglas"
    Then Ana is told "Hvala. Tvoja e-mail adresa je potvrđena i oglas je tvoj."
    And Ana does not see "Je li ovo tvoj oglas?"
    When a visitor opens the report page
    Then the report page offers to call "091 778 1234"

  Scenario: The browser that posted the report is not asked, and cannot confirm without the link
    When Ana opens the manage page of her report
    Then Ana does not see "Je li ovo tvoj oglas?"
    And Ana's manage page asks her to confirm her email address
    When Ana sends the confirmation form of her report without the link
    When a visitor opens the report page
    Then the report page does not offer to call "091 778 1234"

  Scenario: "Not my report" deletes the report, so nothing more is sent for it
    When Ana uses a different browser
    And Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    And Ana follows "Nije moj oglas"
    And she presses "Da, obriši sve"
    Then she is told "Oglas, njegove fotografije i tvoji kontakt podaci su obrisani."
    And the report's public page no longer exists

  Scenario: A link scanner that opens the notice of a first message confirms nothing
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    And a link scanner opens the conversation link from the email "Netko ti je pisao o oglasu" to Ana
    Then the page it got asks "Je li ovo tvoj oglas?"
    When a visitor opens the report page
    Then the report page does not offer to call "091 778 1234"
    When Marko opens the conversation link from his email
    And Marko replies "Bio je kod tržnice oko šest."
    And Ivo writes "Javljam se da je netko pita." to the poster
    Then Ivo receives an email "Otvori da dobiješ odgovor o oglasu"
    And Ana has received no email "Nova poruka o oglasu"

  Scenario: The poster confirms on the conversation page of that notice
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    And Ana uses a different browser
    And Ana opens the conversation link from the email "Netko ti je pisao o oglasu"
    Then Ana sees "Je li ovo tvoj oglas?"
    When Ana presses "Da, ovo je moj oglas"
    Then Ana is told "Hvala. Tvoja e-mail adresa je potvrđena."
    When a visitor opens the report page
    Then the report page offers to call "091 778 1234"
    When Marko opens the conversation link from his email
    And Marko replies "Bio je kod tržnice oko šest."
    Then Ana receives an email "Nova poruka o oglasu" containing "Bio je kod tržnice oko šest."

  Scenario: The poster can delete a report that is not hers from the conversation page
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    And Ana uses a different browser
    And Ana opens the conversation link from the email "Netko ti je pisao o oglasu"
    And Ana presses "Nije moj oglas"
    And she presses "Da, obriši oglas"
    Then she is told "Oglas je obrisan. Više ti nećemo pisati o njemu."
    And the report's public page no longer exists

  Scenario: A finder's link opened by a link scanner leaves his address unconfirmed
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka." to the poster
    And a link scanner opens the conversation link from the email "Otvori da dobiješ odgovor o oglasu" to Marko
    Then the page it got asks "Je li prva poruka u ovom razgovoru tvoja?"
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Vidio sam riđeg mačka." from "Marko"
    And that message is labelled "nepotvrđena adresa"

  Scenario: The browser that wrote the first message confirms the finder by opening his link
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka." to the poster
    And Marko opens the conversation link from his email
    Then Marko does not see "Je li prva poruka u ovom razgovoru tvoja?"
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Vidio sam riđeg mačka." from "Marko"
    And that message is not labelled

  Scenario: On another device the finder confirms with the button
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka." to the poster
    And Marko uses a different browser
    And Marko opens the conversation link from his email
    Then Marko sees "Je li prva poruka u ovom razgovoru tvoja?"
    When Marko presses "Da, poruka je moja"
    Then Marko is told "Hvala. Tvoja e-mail adresa je potvrđena."
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Vidio sam riđeg mačka." from "Marko"
    And that message is not labelled
