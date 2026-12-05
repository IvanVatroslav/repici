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

  Scenario: A moderator sees a hidden report as visitors saw it, and visitors still do not
    When the moderator signs in to the administration
    And he hides the report "Mrkva"
    And he opens the report's public page
    Then he sees the banner for staff "Samo za moderatore: ovaj oglas nije javno vidljiv."
    And he sees the banner for staff "Status: Sakriven."
    And he sees "Mrkva"
    And the page asks search engines not to index it and offers no link preview
    And the report's public page no longer exists

  Scenario: A report being checked also opens for a moderator, with its status
    Given Marko, Ivo and Petra each flag the report from a connection of their own
    When the moderator signs in to the administration
    And he opens the report's public page
    Then he sees the banner for staff "Status: Na provjeri."
    And he sees "Mrkva"
    And the report's public page says it is being checked and shows nothing of the report

  Scenario: An active report shows the moderator no banner
    When the moderator signs in to the administration
    And he opens the report's public page
    Then he does not see "Samo za moderatore"

  Scenario: Hiding a report asks first, and going back leaves it public
    When the moderator signs in to the administration
    And he runs the hide action on the report "Mrkva"
    Then he is asked "Sakriti ove oglase?" about the report "Mrkva"
    When he answers "Ne, vrati me natrag"
    Then a visitor sees the report is still active

  Scenario: "Mark as resolved" in the list of reports skips a hidden report and says so
    # A resolved report is public: on a hidden one the action would put it
    # back on the site, and its owner could then make it active again.
    When the moderator signs in to the administration
    And he hides the report "Mrkva"
    And he runs "Označi odabrane oglase kao riješene" on the report "Mrkva" in the list of reports
    Then he is told "Preskočeno oglasa: 1 (sakriveni, na provjeri ili već riješeni)."
    And the report's public page no longer exists
    And the report is in no list, not even the one with resolved and expired reports

  Scenario: A report hidden after its owner ended it can be made active again only by a moderator
    When Ana marks "Mrkva" as resolved
    And the moderator signs in to the administration
    And he hides the report "Mrkva"
    And the moderator sets the status of the report to "Aktivan" on the report's own page
    Then he is told "Vlasnik ga je bio označio kao riješen, pa je sada riješen."
    And a visitor sees the report is resolved
    And Ana's manage page offers no way to make the report active again
    When Ana sends the reactivation form of her report directly
    Then a visitor sees the report is resolved
    When the moderator sets the status of the report to "Aktivan" on the report's own page
    Then a visitor sees the report is still active

  Scenario: A moderator finds the reports of one poster by their email address
    Given Ana has posted a lost cat report named "Crnka"
    And Marko has posted a found cat report named "Tigar"
    When the moderator signs in to the administration
    And he searches the reports for Ana's email address written in capitals
    Then he sees the reports "Mrkva" and "Crnka" in the list, and no email address

  Scenario: A moderator sees which reports share a photo
    Given Marko has posted a lost cat report named "Tigar" with the photo "blue-tigar.jpg"
    # The site holds the copy for a moderator (flags/screening.py); the
    # column names the twin either way.
    And Ivo has posted a lost cat report named "Kopija" with the photo "blue-tigar.jpg", which the site held
    When the moderator signs in to the administration
    Then in the list of reports "Kopija" has the same photo as "Tigar"
    And in the list of reports "Tigar" has the same photo as "Kopija"
    And in the list of reports "Mrkva" has the same photo as no other report
    When he opens the report "Kopija" in the administration
    And he follows the link to the report with the same photo
    Then he is on the page of the report "Tigar" in the administration

  Scenario: The administration names everything in Croatian
    When the moderator signs in to the administration
    Then the front page of the administration lists "Oglasi", "Razgovori", "Poruke", "Kontakti osoba koje su objavile oglase", "Mogući parovi sličnih oglasa", "Poslovi u pozadini" and "Pokušaji prijave"
    And the list of reports offers the action "Izbriši odabrano: oglasi"
    When he opens the report "Mrkva" in the administration
    Then he sees "Istječe"
    And he sees "Bilješka moderatora"

  Scenario: A moderator sees a reported conversation
    Given Marko has written "Vidio sam mačku." to the poster and reported the conversation because "Traži novac unaprijed."
    And Ivo has written "Ja sam je isto vidio." to the poster
    When the moderator signs in to the administration
    And he opens the conversations that were reported
    Then he sees only Marko's conversation in the list
    When he opens Marko's conversation
    Then he sees "Traži novac unaprijed."
    And he sees "Vidio sam mačku."

  Scenario: The front page of the administration counts what waits for a decision
    Given Ana has posted a lost cat report named "Crnka"
    And Marko has written "Vidio sam mačku." to the poster and reported the conversation because "Traži novac unaprijed."
    And Ivo flags the report "Mrkva" as "Prijevara ili traženje novca"
    And Petra flags the report "Crnka" as "Nije oglas o životinji"
    # A flag the site writes itself waits like a visitor's.
    And Luka has posted a lost cat report named "Tigar" with the photo "blue-tigar.jpg"
    And Ivo has posted a lost cat report named "Kopija" with the photo "blue-tigar.jpg", which the site held
    When the moderator signs in to the administration
    Then the front page of the administration says "Oglasi s dojavama koje čekaju odluku: 3"
    And the front page of the administration says "Prijavljeni razgovori: 1"
    When he follows "Prijavljeni razgovori" on the front page of the administration
    Then he sees only Marko's conversation in the list
    When he follows "Oglasi s dojavama koje čekaju odluku" on the front page of the administration
    Then he sees 3 flags in the list

  Scenario: A moderator sees the warnings the conversation page shows
    # Marko wrote to the poster: the page also warns of his phone number,
    # which is checked when the page is built and never stored.
    Given Marko has written "Pošalji mi kod iz SMS-a i javi se na 091 234 5678." to the poster
    When the moderator signs in to the administration
    And he finds Marko's conversation in the administration
    Then the message "Pošalji mi kod iz SMS-a i javi se na 091 234 5678." warns of "kodovi, broj telefona od osobe koja je pisala"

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

  Scenario: A reported writer who reports back still waits for the moderator, and both reports stay
    # A tester lifted the hold on his own messages by reporting the owner
    # back, which also erased her report (5 December 2026).
    Given Ana has confirmed her email address
    And Marko has written "Imam tvoju mačku." to the poster
    When Ana opens the conversation from her manage page
    And Ana reports the conversation because "Traži mi novac."
    And Marko opens the conversation link from his email
    And Marko replies "Prva poruka nakon prijave."
    And Marko reports the conversation because "Ona laže."
    And Marko replies "Druga poruka nakon prijave."
    Then Marko is told "Poruka je poslana."
    When Ana opens the conversation from her manage page
    Then Ana does not see "Prva poruka nakon prijave."
    And Ana does not see "Druga poruka nakon prijave."
    And Ana sees "Prijavio/la si ovaj razgovor."
    # Both sides have reported: now the owner's words wait too.
    When Ana replies "Ne piši mi više."
    And Marko opens the conversation link from his email
    Then Marko does not see "Ne piši mi više."
    When the moderator signs in to the administration
    And he finds Marko's conversation in the administration
    Then he sees "Traži mi novac."
    And he sees "Ona laže."
    When he opens the conversations that were reported
    And he clears the report of Marko's conversation
    Then Ana receives an email "Nova poruka o oglasu" containing "Prva poruka nakon prijave."
    And Ana receives an email "Nova poruka o oglasu" containing "Druga poruka nakon prijave."
    And Marko receives an email "Nova poruka o oglasu" containing "Ne piši mi više."
    When Ana opens the conversation from her manage page
    Then Ana sees "Druga poruka nakon prijave."
