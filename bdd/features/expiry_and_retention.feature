Feature: Expiry and retention
  Reports stop being active after a while unless their owner extends them.
  Conversations, and the poster's contact details, are deleted some time after
  a report has ended; the report itself stays as an anonymous archive entry.
  A report ends when it is resolved, when its date passes or when it goes off
  the public pages (hidden by a moderator, or being checked after flags),
  whichever comes first. Its status never stops the clock.

  @short_expiry
  Scenario: A report expires, and its owner can extend it
    # This scenario runs on an instance whose reports stay active for about 26 seconds.
    Given Ana has posted a lost cat report named "Mrkva"
    Then a visitor sees the report is still active
    When the report's active period has passed
    Then a visitor sees the report has expired
    And a visitor of the report page is told "Ovaj oglas više nije aktivan"
    And the report page no longer asks "Jesi li vidio/la ovu mačku?"
    And the report is not in the list of active reports
    And the report is in the list that includes resolved and expired reports
    # Its contact form is closed, so someone who just saw the cat posts a sighting.
    When Marko opens the report page
    And he follows "Vidio/la si ovu životinju? Objavi viđenje."
    Then Marko sees "Prijavi viđenu životinju"
    When Ana opens the manage page of her report
    Then next to extending it the manage page says when the report expired
    When she extends the report
    Then a visitor sees the report is still active

  Scenario: Conversations are deleted once their report has ended
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has posted a lost cat report named "Crnka"
    And Marko has written "Vidio sam Mrkvu." to the poster of "Mrkva"
    And Ivo has written "Vidio sam Crnku." to the poster of "Crnka"
    When Ana marks "Mrkva" as resolved
    And the daily clean-up runs with conversations kept for 0 days after a report ends
    Then Marko's conversation link no longer opens the conversation
    And Ana's manage page of "Mrkva" lists no conversations
    But Ivo's conversation about the active report "Crnka" still opens

  Scenario: Contact details are deleted once their report has ended
    Given Ana has posted a lost cat report named "Mrkva" with the microchip number "385098765432101"
    And Ivo has posted a found dog report in Jarun
    When Ana marks "Mrkva" as resolved
    And the daily clean-up runs with contact details kept for 0 days after a report ends
    And Ana asks for new links for her own address
    And Ivo asks for new links for his own address
    Then Ivo receives an email "Tvoje poveznice"
    And Ana has received no email "Tvoje poveznice"
    And a visitor sees that "Mrkva" is resolved
    And Ana's manage page of "Mrkva" offers no way to extend the report
    And Ana's edit page of "Mrkva" shows no microchip number

  Scenario: A resolved report a moderator makes active again keeps its contact details through the clean-up
    # "Aktivan" saved in the administration is the owner's reactivation:
    # the day it was resolved goes, so the clean-up has nothing to count from.
    Given Ana has posted a lost cat report named "Mrkva" with the microchip number "385098765432101"
    When Ana marks "Mrkva" as resolved
    And the moderator signs in to the administration
    And the moderator sets the status of the report to "Aktivan" on the report's own page
    And the daily clean-up runs with contact details kept for 0 days after a report ends
    Then a visitor sees the report is still active
    And Ana's edit page of "Mrkva" shows the microchip number "385098765432101"
    When Marko writes "Vidio sam je jutros kod tržnice." to the poster
    Then Ana's manage page lists 1 conversation

  Scenario: A hidden report's conversations and their photos are deleted on the same schedule
    Given Ana has posted a lost cat report named "Mrkva"
    When Marko writes "Je li ovo Mrkva?" to the poster with the photo "ginger-u-dvoristu.jpg"
    And Marko opens the conversation link from his email
    Then Marko can download the photo in his conversation
    When the moderator signs in to the administration
    And he hides the report "Mrkva"
    And the daily clean-up runs with conversations kept for 0 days after a report ends
    Then Marko's conversation link no longer opens the conversation
    And Marko can no longer download that photo

  Scenario: A hidden report's contact details and photos are deleted on the same schedule
    Given Ana has posted a lost cat report named "Mrkva"
    And Ivo has posted a found dog report in Jarun
    When the moderator signs in to the administration
    And he hides the report "Mrkva"
    And the daily clean-up runs with contact details kept for 0 days after a report ends
    And Ana asks for new links for her own address
    And Ivo asks for new links for his own address
    Then Ivo receives an email "Tvoje poveznice"
    And Ana has received no email "Tvoje poveznice"
    And the photo files of "Mrkva" are no longer served

  @short_expiry
  Scenario: A report left being checked after its date is cleaned up like any other
    # This scenario runs on an instance whose reports stay active for about 26 seconds.
    Given Ana has posted a lost cat report named "Mrkva"
    And Marko has written "Vidio sam Mrkvu." to the poster
    When the report's active period has passed
    And Ivo, Petra and Luka each flag the report from a connection of their own
    Then the report's public page says it is being checked and shows nothing of the report
    And Ana's manage page says "Na provjeri"
    When the daily clean-up runs with conversations kept for 0 days after a report ends
    Then Marko's conversation link no longer opens the conversation
