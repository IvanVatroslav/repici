Feature: Moderation
  Moderators work in the administration, on a computer. They can hide a
  report, read conversations that someone reported, and block a sender's
  address so it can no longer write to anyone.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: A moderator hides a report and it disappears from public pages
    # The image is drawn (and kept in the app's memory) before it is hidden.
    When a visitor downloads the report's share image
    Then it is a picture of 1080 by 1350 pixels
    When the moderator signs in to the administration
    And he hides the report "Mrkva"
    Then he is told "Sakriveno oglasa: 1."
    And the report's public page no longer exists
    And the report's share image is no longer served
    And the report is in no list, not even the one with resolved and expired reports
    And the report is not in the map data
    And Ana's manage page says "Moderator je sakrio ovaj oglas. Drugima nije vidljiv. I dalje ga možeš obrisati."

  Scenario: A moderator sees a reported conversation
    Given Marko has written "Vidio sam mačku." to the poster and reported the conversation because "Traži novac unaprijed."
    And Ivo has written "Ja sam je isto vidio." to the poster
    When the moderator signs in to the administration
    And he opens the conversations that were reported
    Then he sees only Marko's conversation in the list
    When he opens Marko's conversation
    Then he sees "Traži novac unaprijed."
    And he sees "Vidio sam mačku."

  Scenario: A moderator sees the photos of a reported conversation
    Given Marko has written "Je li ovo tvoja mačka?" with the photo "ginger-nadjena.jpg" to the poster and reported the conversation because "Provjera fotografije."
    When the moderator signs in to the administration
    And he opens the conversations that were reported
    And he opens Marko's conversation
    Then he sees "Je li ovo tvoja mačka?"
    And he sees a ginger photo among the messages

  Scenario: A moderator blocks a sender, who can then no longer write
    Given Ana has posted a lost cat report named "Crnka"
    And Marko has written "Pošalji mi kod iz SMS-a." to the poster
    And Ivo has written "Vidio sam Crnku." to the poster
    When the moderator signs in to the administration
    And he blocks the sender of Marko's conversation
    Then he is told "Pošiljatelji su blokirani, a razgovori zatvoreni."
    When Marko opens the conversation link from his email
    Then Marko sees "Moderator je zatvorio ovaj razgovor. Nove poruke više se ne mogu slati."
    And Marko is offered no way to reply
    When Marko tries to write "Opet ja, pošalji kod." to the poster of "Mrkva"
    Then Marko is told "Tvoju poruku nije moguće poslati."
    And Ana's manage page of "Mrkva" lists no conversations
    When Ivo opens the conversation link from his email
    And Ivo replies "Još je tamo."
    Then Ivo is told "Poruka je poslana."

  Scenario: After a poster reports a conversation, the other side's new messages wait for a moderator
    # A tester kept writing to an owner after she had reported him (5 December 2026).
    Given Ana has confirmed her email address
    And Marko has written "Imam tvoju mačku, pošalji mi kod iz SMS-a." to the poster
    When Ana opens the conversation from her manage page
    And Ana reports the conversation because "Traži mi kod."
    And Marko opens the conversation link from his email
    And Marko replies "Zašto ne odgovaraš? Pošalji kod."
    Then Marko is told "Poruka je poslana."
    When Ana opens the conversation from her manage page
    Then Ana does not see "Zašto ne odgovaraš?"
    # The one who reported it can still write.
    When Ana replies "Prvo mi pošalji sliku."
    Then Marko receives an email "Nova poruka o oglasu" containing "Prvo mi pošalji sliku."
    When the moderator signs in to the administration
    And he opens the conversations that were reported
    And he clears the report of Marko's conversation
    Then he is told "Prijave su uklonjene."
    And Ana receives an email "Nova poruka o oglasu" containing "Zašto ne odgovaraš? Pošalji kod."
    When Ana opens the conversation from her manage page
    Then Ana sees "Zašto ne odgovaraš? Pošalji kod."
