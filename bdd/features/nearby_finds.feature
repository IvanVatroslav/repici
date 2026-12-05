Feature: The owner of a lost pet hears about finds nearby
  The owner of a lost pet is the most motivated searcher. On the lost form,
  or later on the edit page, they can tick "Javi mi e-mailom kad netko u
  blizini prijavi pronađenu ili viđenu životinju iste vrste" (off unless
  ticked). Once they have confirmed their address, each found or spotted
  report of the same species within 2 km of their report's approximate
  public place, dated no more than a week before the loss, is emailed to
  them, several close together in one email; finds posted after they ticked
  the box but before they confirmed are emailed when they confirm. The
  email only says that something was reported nearby, never that it is
  their pet. It stops when they use its stop link, mark the report resolved
  or the report is no longer active, and nobody
  is told about a report from their own address. The test instance groups
  these emails within 15 seconds, as it does alerts (see bdd/run.py).

  Scenario: Only the lost form offers it, and it is not ticked
    When Petra opens the form for a lost report
    Then the form offers "Javi mi e-mailom kad netko u blizini prijavi pronađenu ili viđenu životinju iste vrste", not ticked
    When Petra opens the form for a found report
    Then the form does not offer to email her about finds nearby
    When Petra opens the form for a spotted report
    Then the form does not offer to email her about finds nearby

  Scenario: An owner who asked hears about a found cat nearby
    Given Petra has posted a lost cat report named "Mrkva" at Jarun, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    When Ana posts a found cat report at Jarun without naming the area
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    And the email links to the report Ana posted
    And the email says "Pronađena mačka"
    And the email says "Trešnjevka - jug"
    And the email says "Pogledaj je li to tvoj ljubimac"
    And the email names "Mrkva" as Petra's report
    And the email gives mail apps its stop link

  Scenario: Nothing about another species
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost dog report named "Rex" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Rex"
    When Ana posts a found dog report in Trešnjevka
    Then Ivo receives an email "Netko je u blizini prijavio psa"
    And Petra has received no email about finds nearby

  Scenario: Nothing about a find far away
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Maksimir, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Ana posts a found cat report in Maksimir
    Then Ivo receives an email "Netko je u blizini prijavio mačku"
    And Petra has received no email about finds nearby

  Scenario: Nothing about a find dated long before the loss
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    When Ana posts a found cat report from 30 days ago in Trešnjevka
    And Ivo posts a spotted cat report in Trešnjevka
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    And the email links to the report Ivo posted
    But it does not link to the report Ana posted

  Scenario: Nothing without the tick
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka without asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Ana posts a found cat report in Trešnjevka
    Then Ivo receives an email "Netko je u blizini prijavio mačku"
    And Petra has received no email about finds nearby

  Scenario: Nothing before the owner confirms; a find from before then comes once she does
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Ana posts a found cat report in Trešnjevka
    Then Ivo receives an email "Netko je u blizini prijavio mačku"
    And Petra has received no email about finds nearby
    Given Petra has opened the private link to "Mrkva"
    Then Petra receives an email about finds nearby linking to the report Ana posted

  Scenario: Nothing about a report from the owner's own address
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Petra posts a spotted cat report in Trešnjevka
    Then Ivo receives an email "Netko je u blizini prijavio mačku"
    And Petra has received no email about finds nearby

  Scenario: Finds that come close together arrive in one email
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    When Ana posts a found cat report in Trešnjevka
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    When Ivo posts a spotted cat report in Trešnjevka
    And Marko posts a found cat report in Trešnjevka
    Then Petra has received exactly 1 email about finds nearby
    And Petra then receives one email about finds nearby linking to the reports Ivo and Marko posted
    And the email does not link to the report Ana posted
    And it arrived no sooner than the grouping interval after the first one

  Scenario: At most three emails a day; later finds wait
    # Six reports: more than one connection may post in an hour here.
    Given Ana, Luka and Marko are each on a connection of their own
    And Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    When Ana posts a found cat report in Trešnjevka
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    When Luka posts a spotted cat report in Trešnjevka
    Then Petra receives an email about finds nearby linking to the report Luka posted
    When Marko posts a found cat report in Trešnjevka
    Then Petra receives an email about finds nearby linking to the report Marko posted
    # Ivo's second email is due later than a fourth one to Petra would be,
    # so once it is here, Petra's would be too.
    Given Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Ana posts a found cat report in Trešnjevka
    Then Ivo receives an email about finds nearby linking to the report Ana posted
    When Luka posts a spotted cat report in Trešnjevka
    Then Ivo receives an email about finds nearby linking to the report Luka posted
    And Petra has received exactly 3 emails about finds nearby

  Scenario: Nothing about a find that is being checked
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    When Ana posts a found cat report in Trešnjevka
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    When Ivo posts a spotted cat report in Trešnjevka
    And Marko, Luka and Ana each flag the report from a connection of their own
    And Marko posts a found cat report in Trešnjevka
    Then Petra receives an email about finds nearby linking to the report Marko posted
    And the email does not link to the report Ivo posted

  Scenario: Nothing while the lost report is being checked
    # Petra's report is the older one, so her email would go out before Ivo's.
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    And Marko, Luka and Ana each flag the report "Mrkva" from a connection of their own
    When Ana posts a found cat report in Trešnjevka
    Then Ivo receives an email "Netko je u blizini prijavio mačku"
    And Petra has received no email about finds nearby

  Scenario: The stop link asks first, then no more emails arrive
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Ana posts a found cat report in Trešnjevka
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    When Petra uses a different browser
    And she opens the stop link from the email about finds nearby
    Then she sees "Zaustaviti e-mailove o prijavama u blizini?"
    When she presses "Da, zaustavi te e-mailove"
    Then she sees "Ti e-mailovi su zaustavljeni"
    When Marko posts a spotted cat report in Trešnjevka
    Then Ivo receives an email about finds nearby linking to the report Marko posted
    And Petra has received exactly 1 email about finds nearby

  Scenario: Nothing once the lost pet is home
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Petra marks "Mrkva" as resolved
    And Ana posts a found cat report in Trešnjevka
    Then Ivo receives an email "Netko je u blizini prijavio mačku"
    And Petra has received no email about finds nearby

  Scenario: Nothing once the owner said home while the report was being checked, even after the moderator kept it
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    And Marko, Luka and Ana each flag the report "Mrkva" from a connection of their own
    When Petra marks "Mrkva" as resolved while it is being checked
    And the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    And Ana posts a found cat report in Trešnjevka
    Then Ivo receives an email "Netko je u blizini prijavio mačku"
    And Petra has received no email about finds nearby

  Scenario: The owner can turn it on and off on the edit page
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka without asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    And Ivo has posted a lost cat report named "Bubi" in Trešnjevka, asking to hear about finds nearby
    And Ivo has opened the private link to "Bubi"
    When Petra asks on the edit page of "Mrkva" to hear about finds nearby
    And Ana posts a found cat report in Trešnjevka
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    When Petra asks on the edit page of "Mrkva" not to hear about finds nearby
    And Marko posts a spotted cat report in Trešnjevka
    Then Ivo receives an email about finds nearby linking to the report Marko posted
    And Petra has received exactly 1 email about finds nearby
