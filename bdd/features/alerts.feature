Feature: Alerts about reports nearby
  Anyone can ask for an email when a cat or dog is reported near a place
  they care about. Nothing is sent until the first email's link is
  confirmed; after that each new report inside the circle, for the chosen
  animals, is emailed, several reports close together in one email. The
  circle is tested against the report's approximate public place, never its
  exact pin, and nobody is told about their own report. The test instance
  groups alerts within 15 seconds (see bdd/run.py).

  Scenario: Signing up and confirming
    When Petra opens the home page
    And she follows "Javi mi kad se nešto pojavi u blizini"
    And she asks for alerts for cats within 500 m of Trešnjevka
    Then she is told "Provjeri e-mail"
    And Petra receives an email "Potvrdi obavijesti"
    When Petra opens the confirmation link from her email
    Then she sees "Mačke, do 500 m od odabranog mjesta."
    When she presses "Da, šalji mi obavijesti"
    Then she sees "Obavijesti su uključene"

  Scenario: An empty sign-up lists every error at the top
    When Petra opens the alerts page
    And she presses "Šalji mi obavijesti"
    Then the list of errors at the top has the focus
    And the list of errors at the top reads:
      | error                                          |
      | Označi mjesto na karti.                        |
      | Upiši svoju e-mail adresu.                     |
      | Obavijesti možemo slati samo uz tvoj pristanak. |
    When she follows the error "Upiši svoju e-mail adresu."
    Then the field "Tvoja e-mail adresa" has the focus

  Scenario: The distance follows the animals until it is chosen by hand
    When Petra opens the alerts page
    Then the distance is "500 m"
    When she chooses "Psi"
    Then the distance is "2 km"
    When she chooses "Mačke"
    Then the distance is "500 m"

  Scenario: A confirmed subscriber gets an alert about a new report nearby
    Given Petra gets alerts for cats within 500 m of Trešnjevka
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Petra receives an alert about "Mrkva"
    And the alert says "Nestala mačka: Mrkva"
    And the alert's link opens the report page of "Mrkva"

  Scenario: Nothing is sent before the alerts are confirmed
    Given Petra has asked for alerts for cats within 2 km of Trešnjevka
    And Ivo gets alerts for cats within 2 km of Trešnjevka
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Ivo receives an alert about "Mrkva"
    And Petra has received exactly 1 email
    And Petra has received no alert

  Scenario: No alert about a report outside the circle
    Given Petra gets alerts for cats within 500 m of Trešnjevka
    And Ivo gets alerts for cats within 500 m of Jarun
    When Ana posts a lost cat report named "Mrkva" in Jarun
    Then Ivo receives an alert about "Mrkva"
    And Petra has received no alert

  Scenario: Only the chosen animals
    Given Petra gets alerts for cats within 2 km of Trešnjevka
    And Ivo gets alerts for cats and dogs within 2 km of Trešnjevka
    When Ana posts a found dog report in Trešnjevka
    Then Ivo receives an alert containing "Pronađen pas"
    And Petra has received no alert

  Scenario: Nobody is alerted about their own report
    Given Ana gets alerts for cats within 2 km of Trešnjevka
    And Ivo gets alerts for cats within 2 km of Trešnjevka
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Ivo receives an alert about "Mrkva"
    And Ana has received no alert

  Scenario: Reports that come close together arrive in one email
    Given Petra gets alerts for cats within 2 km of Trešnjevka
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Petra receives an alert about "Mrkva"
    When Ana posts a lost cat report named "Crnka" in Trešnjevka
    And Ivo posts a lost cat report named "Bubi" in Trešnjevka
    Then Petra has received exactly 1 email "Novo u tvojoj blizini"
    And Petra then receives one alert with both "Crnka" and "Bubi"
    And the alert does not contain "Mrkva"
    And it arrived no sooner than the alert interval after the first one

  Scenario: A report that is being checked is left out of the next alert
    Given Petra gets alerts for cats within 2 km of Trešnjevka
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Petra receives an alert about "Mrkva"
    When Ana posts a lost cat report named "Crnka" in Trešnjevka
    And Marko, Ivo and Luka each flag the report from a connection of their own
    And Ivo posts a lost cat report named "Bubi" in Trešnjevka
    Then Petra receives an alert about "Bubi"
    And the alert does not contain "Crnka"

  Scenario: The stop link asks first, then no more alerts arrive
    Given Petra gets alerts for cats within 5 km of Trešnjevka
    And Ivo gets alerts for cats within 500 m of Jarun
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Petra receives an alert about "Mrkva"
    When Petra opens the stop link from the alert
    Then she sees "Zaustaviti obavijesti?"
    When she presses "Da, zaustavi obavijesti"
    Then she sees "Obavijesti su zaustavljene"
    When Ana posts a lost cat report named "Crnka" in Jarun
    Then Ivo receives an alert about "Crnka"
    And Petra has received exactly 1 email "Novo u tvojoj blizini"
    When Petra opens the stop link from the alert
    Then she sees "Obavijesti su zaustavljene"

  Scenario: A confirmation email the mail server turned away is sent again
    Given the mail server turns away the next email to Petra
    When Petra signs up for alerts for cats within 500 m of Trešnjevka
    Then Petra receives an email "Potvrdi obavijesti" once the mail server takes it
    When Petra opens the confirmation link from her email
    And she presses "Da, šalji mi obavijesti"
    Then she sees "Obavijesti su uključene"

  Scenario: Mail apps offer the same stop link
    Given Petra gets alerts for cats within 500 m of Trešnjevka
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Petra receives an alert about "Mrkva"
    And the alert gives mail apps its stop link
    When Petra opens the stop link that her mail app offers
    Then she sees "Zaustaviti obavijesti?"

  Scenario: Asking twice looks the same and sends one confirmation
    When Petra signs up for alerts for cats within 500 m of Trešnjevka
    And Petra remembers the page
    And Petra signs up for alerts for cats and dogs within 2 km of Jarun
    Then the page is the same as the one Petra remembered
    When Ivo signs up for alerts for cats within 500 m of Jarun
    Then Ivo receives an email "Potvrdi obavijesti"
    And Petra has received exactly 1 email

  @small_limits
  Scenario: A confirmed subscriber can add another place, a few times a day
    # Two sign-ups per address and day on the test instance.
    Given Petra gets alerts for cats within 500 m of Trešnjevka
    When Petra signs up for alerts for dogs within 2 km of Jarun
    Then she is told "Provjeri e-mail"
    And Petra has received exactly 2 emails "Potvrdi obavijesti"
    When Petra signs up for alerts for cats within 1 km of Maksimir
    Then she is told "Provjeri e-mail"
    When Ivo signs up for alerts for cats within 500 m of Maksimir
    Then Ivo receives an email "Potvrdi obavijesti"
    And Petra has received exactly 2 emails "Potvrdi obavijesti"

  @small_limits
  Scenario: Sign-ups are limited per connection
    # Five sign-ups per connection and day on the test instance.
    When Ana, Marko, Ivo, Petra and Luka each sign up for alerts for cats within 500 m of Trešnjevka
    And Ana signs up for alerts for dogs within 2 km of Jarun
    Then she is told "Previše prijava s ove mreže ili uređaja"

  Scenario: Alerts nobody confirms are deleted after a few days
    Given Petra has asked for alerts for cats within 500 m of Trešnjevka
    And Petra has received the email "Potvrdi obavijesti"
    When the daily clean-up runs with unconfirmed alerts kept for 0 days
    And Petra opens the confirmation link from her email
    Then she sees "Ova poveznica više ne radi"

  Scenario: The approximate public place decides, not the exact pin
    # The second report's exact pin is about 92 m from the middle of its
    # ~150 m map square, which is its public place. Ivo's 250 m circle
    # covers the pin but not the public place; Petra's covers the public
    # place but not the pin.
    Given Ana has posted a lost cat report named "Prva" to learn where its map square is
    And Ivo gets alerts for cats within 250 m of a place that covers the exact pin but not the public place
    And Petra gets alerts for cats within 250 m of a place that covers the public place but not the exact pin
    When Ana posts a lost cat report named "Mrkva" at the exact pin
    Then its public place is the middle of that square
    And Petra receives an alert about "Mrkva"
    And Ivo has received no alert

  Scenario: A subscriber's address and place are never shown to anyone else
    Given Petra gets alerts for cats within 2 km of her home at 45.806789, 15.951234
    When Ana posts a lost cat report named "Mrkva" in Trešnjevka
    Then Petra receives an alert about "Mrkva"
    And nothing Ana was shown or emailed contains Petra's address or her home
    And no public page or map data contains Petra's address or her home
