Feature: A search plan and reminders for a lost pet
  Someone whose cat has just gone missing gets a calm plan, day by day:
  search close to home, at night, basements and garages, neighbours, a humane
  trap, the Dumovec shelter, a chip scan, posters. Dogs travel farther and get
  a shorter plan of their own. Reminders by email follow on days 1, 3, 7 and
  30, each with the next steps and two links: "still looking" keeps the report
  active, "home" marks it resolved. Both links first ask for a confirmation.

  Scenario: The owner of a lost cat sees the cat plan right after posting and on the manage page
    Given Ana has posted a lost cat report named "Mrkva"
    Then she sees the cat search plan
    And the plan links to the poster of her report
    When Ana opens the manage page of her report
    Then she sees the cat search plan
    And a visitor of the report page sees no search plan

  Scenario: On the manage page the plan opens at today's part and folds the rest
    Given Ana has posted a lost cat report named "Mrkva"
    When Ana opens the manage page of her report
    Then the search plan shows "Danas" and folds the other days under "Cijeli plan"
    And the messages come after the search plan
    When Marko writes "Vidio sam je kod tržnice." to the poster
    And Ana opens the manage page of her report
    Then the messages come before the search plan

  Scenario: The owner of a lost dog sees the dog plan
    Given Ana has posted a lost dog report named "Rex"
    Then she sees the dog search plan
    When Ana opens the manage page of her report
    Then she sees the dog search plan

  Scenario Outline: A <kind> report gets no search plan
    Given Ana has posted a <kind> cat report
    Then she sees no search plan
    When Ana opens the manage page of her report
    Then she sees no search plan

    Examples:
      | kind    |
      | found   |
      | spotted |

  # The reminder scenarios run on the instance whose reports expire after
  # about 26 seconds and whose reminders come 10, 18, 19 and 20 seconds after
  # posting instead of days (see bdd/run.py).

  @short_expiry
  Scenario: "Still looking" from a reminder keeps the report active, after a confirmation
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    Then the reminder has the steps for days 2 and 3 of the cat plan
    And it has a "still looking" link and a "home" link
    When the report's active period has passed
    And Ana uses a different browser
    And she opens the "still looking" link from the reminder
    Then a visitor sees the report has expired
    When she presses "Da, produlji oglas"
    Then she is told "Oglas je aktivan još 60 dana."
    And a visitor sees the report is still active

  @short_expiry
  Scenario: "Home" from a reminder resolves the report, and the reminders stop
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    And Ana uses a different browser
    And she opens the "home" link from the reminder
    Then a visitor sees the report is still active
    And she sees "Zatvori oglas"
    When she presses "Kod kuće je"
    Then she is told "Drago nam je da je kod kuće!"
    And a visitor sees the report is resolved
    Given Marko has posted a lost cat report named "Crnka"
    When Marko opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    And Marko receives the first reminder
    Then Ana has received exactly 1 email "potrage"

  @short_expiry
  Scenario: While the report is being checked, "home" from a reminder is noted, the report stays off public pages and no reminder follows
    # The later reminders come 8, 9 and 10 seconds after the first one.
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    And Marko, Ivo and Petra each flag the report from a connection of their own
    And Ana uses a different browser
    And she opens the "still looking" link from the reminder
    Then she sees "Ovaj oglas upravo provjeravamo, pa ništa nije promijenjeno."
    When she opens the "home" link from the reminder
    And she presses "Kod kuće je"
    Then she is told "Hvala što si javio/la. Oglas još provjeravamo, pa se neće prikazivati dok provjera ne završi."
    And the report's public page says it is being checked and shows nothing of the report
    Given Luka has posted a lost cat report named "Crnka"
    When Luka opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then Luka receives 2 reminders
    And Ana has received exactly 1 email "potrage"

  @short_expiry
  Scenario: A reminder that falls due while the report is being checked is not sent
    # The later reminders come 8, 9 and 10 seconds after the first one.
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    And Marko, Ivo and Petra each flag the report from a connection of their own
    Given Luka has posted a lost cat report named "Crnka"
    When Luka opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then Luka receives 2 reminders
    And Ana has received exactly 1 email "potrage"

  @short_expiry
  Scenario: No reminders for a resolved report or an address nobody confirmed
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana marks "Mrkva" as resolved
    Given Ivo has posted a lost dog report named "Rex"
    And Marko has posted a lost cat report named "Crnka"
    When Marko opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then Marko receives 2 reminders
    And Ana has received no email "potrage"
    And Ivo has received no email "potrage"

  @short_expiry
  Scenario: The owner of a lost dog gets the dog steps by email
    Given Ana has posted a lost dog report named "Rex"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    Then the reminder has the steps of the dog plan

  @short_expiry
  Scenario: A "home" link from a reminder ends nothing after the report is made active again
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    And she opens the "home" link from the reminder
    And she presses "Kod kuće je"
    Then she is told "Drago nam je da je kod kuće!"
    When Ana opens the manage page of her report
    And she presses "Ponovno aktiviraj oglas"
    Then she is told "Oglas je ponovno aktivan. Razgovori, poveznice i otisnuti kod rade kao prije."
    When she opens the "home" link from the first reminder again
    Then she sees "Ova poveznica više ne radi"
    And she sees "Pošalji mi moje poveznice"
    And a visitor sees the report is still active

  @short_expiry
  Scenario: Reminder links stop working once fresh links are sent
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    And Ana asks for new links for her own address
    Then Ana receives an email "Tvoje poveznice" containing "Mrkva"
    When she opens the "home" link from the first reminder again
    Then she sees "Ova poveznica više ne radi"
    And a visitor sees the report is still active

  Scenario: A reminder link that was changed does not work
    Given Ana has posted a lost cat report named "Mrkva"
    When a stranger opens a made-up "home" link for the report
    Then he is told "Ne možemo potvrditi da je ovo tvoj oglas"
    And a visitor sees the report is still active

  Scenario: On her own report page the plan also opens at today's part
    Given Ana has posted a lost cat report named "Mrkva"
    When Ana opens the report page
    Then the search plan shows "Danas" and folds the other days under "Cijeli plan"
