Feature: Posting a report
  Anyone can post a lost, found or spotted report, without an account: photos,
  a pin on the map, the date and time, a few details about the animal and an
  email address for the private link. Lost and found reports must accept
  messages through the site; spotted reports may not.

  Ana is the person posting in these scenarios.

  Scenario Outline: Posting a <kind> report from start to finish
    Given Ana opens the form for a <kind> report
    When she adds the photo "ginger-cat.jpg"
    And she enters the coordinates of Trešnjevka
    And she fills in "Kvart ili ulica" with "Trešnjevka, kod tržnice"
    And she sets the time to yesterday evening
    And she chooses "Mačka"
    And she chooses "Riđa"
    And she fills in "<description field>" with "Riđi mačak, plašljiv."
    And she enters her email address
    And she agrees that the report is published
    And she agrees to be contacted through the site
    And she publishes the report
    Then she sees the public page of her report marked "<badge>"
    And she is told "Oglas je objavljen."
    And the report page shows "Riđi mačak, plašljiv."
    And the report page shows "Trešnjevka, kod tržnice"
    And she receives an email "Tvoj oglas je objavljen" with her private link

    Examples:
      | kind    | badge    | description field |
      | lost    | Nestao   | Opis              |
      | found   | Pronađen | Opis              |
      | spotted | Viđen    | Kratka napomena   |

  Scenario Outline: What a <kind> report cannot be posted without
    Given Ana opens the form for a <kind> report
    When she publishes the report
    Then the report is not published
    And the form says "Dodaj barem jednu fotografiju."
    And the form says "Označi mjesto na karti."
    And the form says "Oglas možemo objaviti samo uz tvoj pristanak."
    And the form marks these fields as missing: <missing>
    And the form does not mark these fields as missing: <optional>

    Examples:
      | kind    | missing                                                                  | optional                                                      |
      | lost    | Životinja, Boje, Datum, Vrijeme, Tvoja e-mail adresa, Ljudi mi se smiju javiti       | Opis, Ime životinje, Broj čipa, Tajni znak, Telefon, Kvart ili ulica |
      | found   | Životinja, Boje, Datum, Vrijeme, Tvoja e-mail adresa, Ljudi mi se smiju javiti       | Opis, Broj čipa, Telefon, Kvart ili ulica                     |
      | spotted | Životinja, Datum, Vrijeme, Tvoja e-mail adresa                                       | Boje, Kratka napomena, Telefon, Ljudi mi se smiju javiti      |

  Scenario Outline: A <kind> report needs the poster to accept messages through the site
    Given Ana has filled in a complete <kind> report
    But she does not agree to be contacted through the site
    When she publishes the report
    Then the report is not published
    And the form explains "oglas postoji upravo zato da ti se ljudi mogu javiti"
    And the form explains "Tvoja adresa e-pošte i broj telefona nikad se ne prikazuju"
    When she agrees to be contacted through the site
    And she adds the photo "ginger-cat.jpg" again
    And she publishes the report
    Then she sees the public page of her report marked "<badge>"

    Examples:
      | kind  | badge    |
      | lost  | Nestao   |
      | found | Pronađen |

  Scenario: A spotted report can be posted without accepting messages
    Given Ana has filled in a complete spotted report
    But she does not agree to be contacted through the site
    When she publishes the report
    Then she sees the public page of her report marked "Viđen"
    And a visitor of the report page is told "ne želi da joj se piše preko stranice"
    And the report page offers no contact form

  Scenario: The posting form says why being contacted is required
    When Ana opens the form for a lost report
    Then the form explains "Obavezno za oglase o nestalim i pronađenim životinjama"
    And the form explains "tvoja adresa e-pošte i broj telefona nikad se nikome ne prikazuju"

  Scenario Outline: The <kind> form asks for the essentials first and folds away the rest
    When Ana opens the form for a <kind> report
    Then she sees the fields <shown>
    And she does not see the fields <folded>
    When she opens "Dodaj više detalja"
    Then she sees the fields <folded>

    Examples:
      | kind    | shown                                                       | folded                                                                         |
      | lost    | Životinja, Boje, Datum, Vrijeme, Tvoja e-mail adresa        | Ime životinje, Opis, Spol, Veličina, Ogrlica, Broj čipa, Tajni znak, Telefon   |
      | found   | Životinja, Boje, Datum, Vrijeme, Tvoja e-mail adresa        | Opis, Spol, Veličina, Ogrlica, Broj čipa, Telefon                              |
      | spotted | Životinja, Datum, Vrijeme, Tvoja e-mail adresa              | Boje, Ogrlica, Kratka napomena, Telefon                                        |

  Scenario: Every required mark sits on the same line as its label
    When Ana opens the form for a lost report
    Then every required mark is on the same line as the end of its label
    When she publishes the report
    Then every required mark is on the same line as the end of its label

  Scenario: A lost report with only the essentials, and a page without blanks
    Given Ana opens the form for a lost report
    When she adds the photo "ginger-cat.jpg"
    And she enters the coordinates of Trešnjevka
    And she sets the time to yesterday evening
    And she chooses "Mačka"
    And she chooses "Riđa"
    And she enters her email address
    And she agrees that the report is published
    And she agrees to be contacted through the site
    And she publishes the report
    Then she sees the public page of her report marked "Nestao"
    And the report page shows "Riđa"
    And she does not see "Ne znam"
    And she does not see "Spol"
    And she does not see "Veličina"
    And she does not see "Ogrlica"

  Scenario: At most 6 photos
    Given Ana has filled in a complete lost report
    When she adds the photos "red-1.jpg, green-2.jpg, blue-3.jpg, yellow-4.jpg, purple-5.jpg, white-6.jpg, black-7.jpg"
    Then the form warns "Previše fotografija. Možeš dodati najviše 6." before it is sent
    When she publishes the report
    Then the report is not published
    And the form says "Možeš dodati najviše 6 fotografija."

  Scenario: Six photos are accepted
    Given Ana has filled in a complete lost report
    When she adds the photos "red-1.jpg, green-2.jpg, blue-3.jpg, yellow-4.jpg, purple-5.jpg, white-6.jpg"
    And she publishes the report
    Then she sees the public page of her report marked "Nestao"
    And the report page shows 6 photos

  Scenario: A photo that is too small is refused
    Given Ana has filled in a complete lost report
    When she adds the photo "tiny-cat.jpg"
    And she publishes the report
    Then the report is not published
    And the form says "tiny-cat.jpg je premala. Svaka stranica mora imati barem 400 piksela."

  Scenario: A file that is not a photo is refused
    Given Ana has filled in a complete lost report
    When she adds the photo "not-a-photo.jpg"
    And she publishes the report
    Then the report is not published
    And the form says "not-a-photo.jpg nije fotografija koju možemo pročitati. Koristi JPEG, PNG, WebP ili HEIC."

  Scenario: An iPhone HEIC photo is accepted and shown as a normal photo
    Given Ana has filled in a complete lost report
    When she adds the photo "grey-iphone-cat.heic"
    And she publishes the report
    Then she sees the public page of her report marked "Nestao"
    And the report page shows 1 photo
    And the photo a visitor downloads is a JPEG that looks grey
    And its thumbnail is a JPEG that looks grey

  Scenario: The pin is placed from the photo's location and can be moved
    Given Ana opens the form for a lost report
    When she adds the photo "teal-cat-gps-jarun.jpg"
    Then the pin is placed at Jarun
    And the form explains "Oznaka je postavljena prema lokaciji iz fotografije."
    When she taps the map a little above and to the right of the pin
    Then the pin has moved away from the photo's location
    When she completes the rest of the form
    And she publishes the report
    Then she sees the public page of her report marked "Nestao"
    And the map data places the report within 200 m of where she moved the pin

  Scenario: A place outside Croatia is refused
    Given Ana has filled in a complete lost report
    When she enters the coordinates of Vienna
    And she publishes the report
    Then the report is not published
    And the form says "Označeno mjesto je izvan područja koje ova stranica pokriva."

  Scenario: A date in the future is refused
    Given Ana has filled in a complete lost report
    When she sets the time to tomorrow
    And she publishes the report
    Then the report is not published
    And the form says "Datum i vrijeme ne mogu biti u budućnosti."

  Scenario: The hidden bot trap blocks a submission
    Given Ana has filled in a complete lost report
    When a bot fills in the hidden field "Ostavi ovo polje prazno"
    And she publishes the report
    Then the report is not published
    And the list of reports is empty
