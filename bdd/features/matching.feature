@matching
Feature: Look-alikes nearby for the owner of a lost pet
  Every photo is compared by a real model (RF-DETR finds the animal,
  pet-recognition-base describes it) with the photos of found and spotted
  animals of the same species nearby and around the same time. The owner of
  a lost report sees the reports whose photos look like their pet on their
  private manage page, as ordinary report cards, with honest words that
  these are automatic guesses. Nobody else learns that two reports were
  paired: not the other poster, not a visitor, not by email.

  The photos are real: Myšinka, one grey cat photographed on film in 2014
  and digitally in 2015, and Tuffy, a tabby (public domain, see
  THIRD_PARTY_NOTICES.md). The model has to find Myšinka across those years
  and keep Tuffy apart; the scenarios check what the owner is shown, never
  the scores.

  Scenario: A found cat whose photo looks like the lost one is shown to its owner
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees Marko's report among the look-alikes
    And she is told "Ovo su automatske procjene na temelju fotografija i često su pogrešne"
    And she is told "Samo ti vidiš ovaj popis."

  Scenario: A look-alike posted after the lost report shows up too
    Given Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ivo posts a spotted cat report with the photo "myshinka-3.jpg"
    Then Ana sees Ivo's report among her look-alikes

  Scenario: A clearly different cat is not shown
    Given Marko has posted a found cat report with the photo "tuffy-1.jpg"
    And Ivo has posted a spotted cat report with the photo "myshinka-3.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees Ivo's report among the look-alikes
    But she does not see Marko's report among the look-alikes

  Scenario: A dog is never shown to the owner of a lost cat, whatever its photo
    Given Marko has posted a found dog report with the photo "myshinka-2.jpg"
    And Ivo has posted a spotted cat report with the photo "myshinka-3.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees Ivo's report among the look-alikes
    But she does not see Marko's report among the look-alikes

  Scenario: Reports far away or far apart in time are not shown
    Given these reports with photos were posted:
      | poster | kind    | animal | photo                   | place      | when              |
      | Marko  | found   | cat    | myshinka-2.jpg          | Split      | yesterday evening |
      | Ivo    | found   | cat    | myshinka-3.jpg          | Trešnjevka | 200 days ago      |
      | Petra  | spotted | cat    | myshinka-2-mirrored.jpg | Jarun      | an hour ago       |
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees Petra's report among the look-alikes
    But she does not see Marko's report among the look-alikes
    And she does not see Ivo's report among the look-alikes

  Scenario: The same photo posted again is not a look-alike
    # Two reports with the very same picture say nothing about two animals
    # looking alike (it is usually one person, or someone copying a photo).
    # Since 5 December 2026 the site holds the second report for a moderator
    # (flags.feature); kept, it is an ordinary report again.
    Given Marko has posted a found cat report with the photo "myshinka-1.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg", which the site held
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    And Ana opens the look-alikes on the manage page of her report
    Then she does not see Marko's report among the look-alikes
    And she is told "Zasad nema sličnih oglasa u blizini."

  Scenario: "Not my animal" removes a look-alike for good, even after new photos
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    And she says Marko's report is not her animal
    Then she is told "Hvala. Taj oglas ti više nećemo prikazivati."
    And she does not see Marko's report among the look-alikes
    When Marko adds the photo "myshinka-3.jpg" on the edit page
    Then he is told "Fotografije su dodane."
    When Ana adds the photo "myshinka-2-mirrored.jpg" on the edit page
    Then she is told "Fotografije su dodane."
    When Ana opens the look-alikes on the manage page of her report
    Then she does not see Marko's report among the look-alikes

  Scenario: "Not my animal" cannot be used to test which report ids exist
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    And she sends "not my animal" for the report id "nepostoji1" instead
    Then she is told "Hvala. Taj oglas ti više nećemo prikazivati."
    And she sees Marko's report among the look-alikes

  Scenario: Resolved, hidden and deleted reports drop out of the look-alikes
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ivo has posted a spotted cat report with the photo "myshinka-3.jpg"
    And Petra has posted a found cat report with the photo "myshinka-2-mirrored.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees the reports of Marko, Ivo and Petra among the look-alikes
    When Marko marks his report as resolved
    And the moderator signs in to the administration
    And the moderator hides Ivo's report
    And Petra deletes her report
    And Ana opens the look-alikes on the manage page of her report
    Then she does not see the reports of Marko, Ivo and Petra among the look-alikes

  Scenario: Owners see no look-alikes where the setting is off
    # The second app instance runs with MATCHES_VISIBLE_TO_OWNERS=0, the
    # production default until the evaluation set is good enough.
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees Marko's report among the look-alikes
    When Ana opens the manage page of her report where look-alikes are switched off
    Then she sees no look-alikes section

  Scenario: Look-alike cards show nothing private about the other poster
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg" and these private details:
      | detail    | value                             |
      | email     | marko.n.privatni4410@example.test |
      | phone     | 098 441 0077                      |
      | microchip | 191098765432109                   |
      | exact pin | 45.803311, 15.946677              |
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees Marko's report among the look-alikes
    And none of Marko's private details appear among the look-alikes, as shown or in the source

  Scenario: Nobody but the lost pet's owner learns that two reports were paired
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees Marko's report among the look-alikes
    And Marko's manage page and report page do not mention Ana's report or look-alikes
    And a visitor of either report page sees nothing about look-alikes or the other report
    And none of Marko's emails mention Ana's report

  Scenario: Staff see the candidates with their scores in the administration
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    And the moderator signs in to the administration
    And the moderator opens the look-alike candidates in the administration
    Then the moderator sees the pair of Ana's and Marko's reports with its scores
