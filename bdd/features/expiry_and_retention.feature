Feature: Expiry and retention
  Reports stop being active after a while unless their owner extends them.
  Conversations, and the poster's contact details, are deleted some time after
  a report has ended; the report itself stays as an anonymous archive entry.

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
    Then Ivo receives an email "Poveznice za upravljanje tvojim oglasima"
    And Ana has received no email "Poveznice za upravljanje tvojim oglasima"
    And a visitor sees that "Mrkva" is resolved
    And Ana's manage page of "Mrkva" offers no way to extend the report
    And Ana's edit page of "Mrkva" shows no microchip number
