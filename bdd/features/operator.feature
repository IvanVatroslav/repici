Feature: The person who runs the site hears when something waits
  The person who runs the site (OPERATOR_EMAIL, here the moderator's
  address) gets an email when a report goes to "being checked", a
  conversation is reported or a message is held for a moderator: at most
  one every interval (20 seconds here), counting what waits when it is
  sent, and nothing when nothing waits any more. The email has only numbers
  and links into the administration. An uptime checker asks the health
  address whether the site and its worker run.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: Three flags tell the moderator by email, with numbers and links only
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then the moderator receives an email "Čeka te odluka" containing "Oglasi s dojavama koje čekaju odluku: 1"
    And that email links to the flags waiting for a decision in the administration
    And that email does not contain "Mrkva"
    And that email does not contain "Riđi mačak"
    And that email names neither Ana nor her address

  Scenario: No email when the moderator has decided before the interval passed
    Given Ana has posted a lost cat report named "Crnka"
    And the moderator has signed in to the administration
    When Marko, Ivo and Petra each flag the report "Mrkva" from a connection of their own
    Then the moderator receives an email "Čeka te odluka"
    When Marko, Ivo and Petra each flag the report "Crnka" from a connection of their own
    And the moderator opens the flags waiting for a decision
    And the moderator keeps the reports of all the listed flags
    And the interval between emails to the moderator has passed
    Then the moderator has received exactly 1 email "Čeka te odluka"

  Scenario: A reported conversation tells the moderator
    Given Marko has written "Vidio sam mačku." to the poster and reported the conversation because "Traži novac unaprijed."
    Then the moderator receives an email "Čeka te odluka" containing "Prijavljeni razgovori: 1"
    And that email links to the reported conversations in the administration
    And that email does not contain "Vidio sam mačku."
    And that email does not contain "Traži novac unaprijed."
    And that email names neither Marko nor his address

  Scenario: The health address says the site and its worker run
    When an uptime checker asks the health address
    Then it is answered 200 with "ok", which search engines are asked not to index
