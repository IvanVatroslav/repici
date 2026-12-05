@small_limits
Feature: Limits against spam
  One connection or one email address can only do so much in a short time.
  The test instance runs with small limits (see bdd/run.py): 5 new reports per
  hour from one connection, 5 reports per day with one email address (the
  production default), 12 forms with photos per hour from one connection,
  3 new conversations per day from one connection, 2 of them about one
  report, 2 new conversations per day from one email address, and 8
  messages per conversation per hour.
  People share one connection unless a step puts them on another. An IPv6
  connection is its whole /64: one phone or home line can use any address
  in it. For new conversations about one report it is its whole /48.

  Scenario: Posting is limited per connection
    Given Ana has posted 5 reports
    When Ivo tries to post another report
    Then he is told "Previše oglasa s ove mreže ili e-mail adrese"
    And the list shows 5 reports

  Scenario: Posting is limited per email address, on any connection
    Given Ana has posted 5 reports
    When Ana moves to a connection of her own
    And she tries to post another report
    Then she is told "Previše oglasa s ove mreže ili e-mail adrese"
    And the list shows 5 reports
    And Ana has received exactly 5 emails

  Scenario: Addresses in one IPv6 /64 are one connection
    Given Ana is on the connection 2001:db8:5:6::1
    And Ana has posted 5 reports
    When Ivo is on the connection 2001:db8:5:6:a:b:c:d
    And he tries to post another report
    Then he is told "Previše oglasa s ove mreže ili e-mail adrese"
    And the list shows 5 reports

  Scenario: Forms with photos are limited per connection, refused forms included
    When Marko moves to a connection of his own
    And he sends 12 posting forms with a photo that are refused
    And he tries to post another report
    Then he is told "Previše fotografija s ove mreže ili uređaja"
    When Ana posts a lost cat report in Maksimir
    Then the list shows 1 report

  Scenario: Forms with photos that no view takes do not use up the limit
    # Before, 60 one-byte posts without a token to a made-up address used up
    # the hour for everyone on the connection.
    When Marko moves to a connection of his own
    And he sends 12 posting forms with a photo but without the security token
    And he sends 12 forms with a photo to an address that does not exist
    And he sends 12 forms with a photo to "Pošalji mi moje poveznice"
    And Marko posts a lost cat report in Maksimir
    Then the list shows 1 report

  Scenario: Starting conversations is limited per email address
    Given these reports were posted:
      | poster | kind | animal | place      | name  |
      | Ana    | lost | cat    | Trešnjevka | Mrkva |
      | Ivo    | lost | dog    | Jarun      | Rex   |
      | Petra  | lost | cat    | Maksimir   | Crnka |
    When Marko writes "Vidio sam Mrkvu." to the poster of "Mrkva"
    And Marko writes "Vidio sam Rexa." to the poster of "Rex"
    And Marko tries to write "Vidio sam i Crnku." to the poster of "Crnka"
    Then Marko is told "Previše poruka"
    And Petra's manage page of "Crnka" lists no conversations

  Scenario: Limits hold when the attempts are spread out
    # The test instance's cache forgets an entry after 2 seconds unless the
    # entry has its own lifetime (see bdd/run.py); every limit sets its own.
    Given these reports were posted:
      | poster | kind | animal | place      | name  |
      | Ana    | lost | cat    | Trešnjevka | Mrkva |
      | Ivo    | lost | dog    | Jarun      | Rex   |
      | Petra  | lost | cat    | Maksimir   | Crnka |
    When Marko writes "Vidio sam Mrkvu." to the poster of "Mrkva"
    And Marko writes "Vidio sam Rexa." to the poster of "Rex"
    And more time passes than the cache keeps an entry by default
    And Marko tries to write "Vidio sam i Crnku." to the poster of "Crnka"
    Then Marko is told "Previše poruka"
    And Petra's manage page of "Crnka" lists no conversations

  Scenario: Clearing out expired counters keeps the limits that still run
    # The worker deletes expired rows from the database cache every hour;
    # a counter whose day is not over must survive it.
    Given these reports were posted:
      | poster | kind | animal | place      | name  |
      | Ana    | lost | cat    | Trešnjevka | Mrkva |
      | Ivo    | lost | dog    | Jarun      | Rex   |
      | Petra  | lost | cat    | Maksimir   | Crnka |
    When Marko writes "Vidio sam Mrkvu." to the poster of "Mrkva"
    And Marko writes "Vidio sam Rexa." to the poster of "Rex"
    And more time passes than the cache keeps an entry by default
    And the worker's periodic clean-ups run
    And Marko tries to write "Vidio sam i Crnku." to the poster of "Crnka"
    Then Marko is told "Previše poruka"
    And Petra's manage page of "Crnka" lists no conversations

  Scenario: At the limit, the form does not tell who posted a report or who wrote about it
    # Two new conversations about one report per connection and day on the
    # test instance. Past that, a poster's address and a finder's address
    # must get the same answer as any other address.
    Given Ana has posted a lost cat report named "Mrkva"
    When Marko writes "Vidio sam je kod pekare." to the poster
    And Ivo writes "Vidio sam je u parku." to the poster
    And someone else tries to write "Je li ovo tvoja mačka?" to the poster with Ana's address
    Then he is told "Previše poruka"
    When someone else tries to write "Opet ja, o Mrkvi." to the poster with Marko's address
    Then he is told "Previše poruka"
    When someone else tries to write "Ja sam je vidio." to the poster with Luka's address
    Then he is told "Previše poruka"

  Scenario: A new conversation link counts against the same limit
    Given these reports were posted:
      | poster | kind | animal | place      | name  |
      | Ana    | lost | cat    | Trešnjevka | Mrkva |
      | Ivo    | lost | dog    | Jarun      | Rex   |
    When Marko writes "Vidio sam Mrkvu." to the poster of "Mrkva"
    And Marko uses a different browser
    And Marko writes "Opet ja, o Mrkvi." to the poster of "Mrkva"
    And Marko tries to write "Vidio sam i Rexa." to the poster of "Rex"
    Then Marko is told "Previše poruka"
    And Marko receives an email "Poruka s tvojom e-mail adresom nije poslana"
    And Marko has received exactly 2 emails

  Scenario: Starting conversations is limited per connection
    Given these reports were posted:
      | poster | kind | animal | place      | name  |
      | Ana    | lost | cat    | Trešnjevka | Mrkva |
      | Ivo    | lost | dog    | Jarun      | Rex   |
    When Marko writes "Vidio sam je kod pekare." to the poster of "Mrkva"
    And Petra writes "Vidjela sam je u parku." to the poster of "Mrkva"
    And Marko writes "Vidio sam i Rexa." to the poster of "Rex"
    And Luka tries to write "Rex je kod mene." to the poster of "Rex"
    Then Luka is told "Previše poruka"
    And Ivo's manage page of "Rex" lists 1 conversation

  Scenario: Starting conversations about one report is limited per connection
    # A tester sent 26 messages from 26 invented addresses to one report in
    # ten seconds on 5 December 2026, and its owner got 26 emails.
    Given these reports were posted:
      | poster | kind | animal | place      | name  |
      | Ana    | lost | cat    | Trešnjevka | Mrkva |
      | Ivo    | lost | dog    | Jarun      | Rex   |
    When Marko writes "Vidio sam je kod pekare." to the poster of "Mrkva"
    And Petra writes "Vidjela sam je u parku." to the poster of "Mrkva"
    And Luka tries to write "I ja sam je vidio." to the poster of "Mrkva"
    Then Luka is told "Previše poruka"
    When Luka writes "Rex je kod mene." to the poster of "Rex"
    And Luka moves to a connection of his own
    And Luka writes "I ja sam vidio Mrkvu." to the poster of "Mrkva"
    Then Ana's manage page of "Mrkva" lists 3 conversations

  Scenario: New conversations about one report from one IPv6 /48 count together
    # A tester wrote eight first messages about one report from eight /64s
    # of one /48 on 5 December 2026, past a limit of three.
    Given these reports were posted:
      | poster | kind | animal | place      | name  |
      | Ana    | lost | cat    | Trešnjevka | Mrkva |
    When Marko is on the connection 2001:db8:7:1::1
    And Marko writes "Vidio sam je kod pekare." to the poster of "Mrkva"
    And Petra is on the connection 2001:db8:7:2::1
    And Petra writes "Vidjela sam je u parku." to the poster of "Mrkva"
    And Luka is on the connection 2001:db8:7:ff00::1
    And Luka tries to write "I ja sam je vidio." to the poster of "Mrkva"
    Then Luka is told "Previše poruka"
    And Ana's manage page of "Mrkva" lists 2 conversations

  Scenario: Messages in one conversation are limited per hour
    Given Ana has posted a lost cat report named "Mrkva"
    When Marko writes "Poruka 1" to the poster
    And Marko opens the conversation link from his email
    And Marko replies 7 more times
    And Marko tries to reply "Poruka 9"
    Then Marko is told "Previše poruka u kratkom vremenu. Pričekaj malo pa pokušaj ponovno."
    When Ana opens the conversation from her manage page
    And Ana tries to reply "Odgovor koji ne prolazi"
    Then Ana is told "Previše poruka u kratkom vremenu."
    And Ana does not see "Odgovor koji ne prolazi"

  # The contact form must not tell whether an address posted the report,
  # has already written about it, or is new: not by the page, the status,
  # the cookie or the limits (docs/ARCHITECTURE.md, "Starting").
  # A finder's address that has written is left out here: the test
  # instance allows an address 2 uses of the form a day, and his own first
  # message is one of them (docs/NEEDS_OWNER.md). The unit tests of
  # messaging/starters.py check that the decoy differs per browser.
  Scenario Outline: Two browsers writing with <whose> address are given different cookie entries
    Given Ana has posted a lost cat report named "Mrkva"
    When Ivo writes "Je li još nestala?" to the poster with <owner>'s address
    And Luka writes "Je li još nestala?" to the poster with <owner>'s address
    Then Ivo's and Luka's browsers were given different entries

    Examples:
      | whose                           | owner |
      | the poster's                    | Ana   |
      | an address that has not written | Petra |

  Scenario Outline: One browser writing again and again with <whose> address meets the same limit
    Given Ana has posted a lost cat report named "Mrkva"
    And Marko has written "Vidio sam je kod tržnice." to the poster
    When Ivo writes "Je li još nestala?" to the poster 4 times with <owner>'s address
    And Ivo writes "Je li još nestala?" to the poster 4 times with <owner>'s address
    And Ivo tries to write "Još jednom." to the poster with <owner>'s address
    Then Ivo is told "Previše poruka"

    Examples:
      | whose                           | owner |
      | the poster's                    | Ana   |
      | a finder's who has written      | Marko |
      | an address that has not written | Petra |

  Scenario: Writing again with a finder's address from another browser sends him one new link, not one per try
    Given Ana has posted a lost cat report named "Mrkva"
    And Marko has written "Vidio sam je kod tržnice." to the poster
    When Ivo writes "Ja sam Marko." to the poster 3 times with Marko's address
    And Luka moves to a connection of his own
    And Luka writes "Vidio sam je i ja." to the poster
    Then Luka receives an email "Otvori da dobiješ odgovor o oglasu"
    And Marko has received exactly 1 email "Poruka s tvojom e-mail adresom nije poslana"
