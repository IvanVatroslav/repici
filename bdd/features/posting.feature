Feature: Posting a report
  Anyone can post a lost, found or spotted report, without an account: photos,
  a pin on the map, the date and time, a few details about the animal and an
  email address for the private link. Lost and found reports must accept
  messages through the site and need a photo; spotted reports need neither.

  Ana is the person posting in these scenarios.

  Scenario Outline: Posting a <kind> report from start to finish
    Given Ana opens the form for a <kind> report
    When she adds the photo "ginger-cat.jpg"
    And she enters the coordinates of Trešnjevka
    And she fills in "Kvart ili ulica" with "Trešnjevka, kod tržnice"
    And she sets the time to yesterday evening
    And she chooses "Mačka"
    And she chooses "Riđa / narančasta"
    And she fills in "<description field>" with "Riđi mačak, plašljiv."
    And she enters her email address
    And she agrees that the report is published
    And she agrees to be contacted through the site
    And she publishes the report
    Then she sees the public page of her report marked "<badge>"
    And she is told "Oglas je objavljen"
    And the report page shows "Riđi mačak, plašljiv."
    And the report page shows "Trešnjevka, kod tržnice"
    And she receives an email "Još jedan korak: potvrdi e-mail za svoj oglas" with her private link

    Examples:
      | kind    | badge    | description field |
      | lost    | Nestala   | Opis              |
      | found   | Pronađena | Opis              |
      | spotted | Viđena    | Kratka napomena   |

  Scenario: While the photos upload the button says so and cannot be pressed twice
    Given Ana has filled in a complete lost report
    When she keeps an eye on the button that sends the form
    And she publishes the report
    Then she sees the public page of her report marked "Nestala"
    And while the form was sent its button said "Šaljem..." and could not be pressed again

  Scenario Outline: What a <kind> report cannot be posted without
    Given Ana opens the form for a <kind> report
    When she publishes the report
    Then the report is not published
    And the form says "Označi mjesto na karti."
    And the form says "Oglas možemo objaviti samo uz tvoj pristanak."
    And the form marks these fields as missing: <missing>
    And the form does not mark these fields as missing: <optional>

    Examples:
      | kind    | missing                                                                  | optional                                                      |
      | lost    | Životinja, Boje, Tvoja e-mail adresa, Ljudi mi se mogu javiti       | Opis, Ime životinje, Broj čipa, Tajni detalj, Telefon, Kvart ili ulica |
      | found   | Životinja, Boje, Tvoja e-mail adresa, Ljudi mi se mogu javiti       | Opis, Broj čipa, Telefon, Kvart ili ulica                     |
      | spotted | Životinja, Tvoja e-mail adresa                                       | Boje, Kratka napomena, Telefon, Ljudi mi se mogu javiti      |

  Scenario Outline: A <kind> report needs a photo
    Given Ana opens the form for a <kind> report
    When she publishes the report
    Then the report is not published
    And the form says "Dodaj barem jednu fotografiju."

    Examples:
      | kind  |
      | lost  |
      | found |

  Scenario: A sighting can be posted without a photo
    Given Ana opens the form for a spotted report
    Then the form explains "Nemaš fotografiju? Viđenu životinju možeš prijaviti i bez nje."
    When she fills in a complete spotted report without a photo
    And she publishes the report
    Then she sees the public page of her report marked "Viđena"
    And the report page shows 0 photos
    And the report page starts with its title "Viđena mačka" and says "Bez fotografije" under it
    When Marko opens the list of reports
    Then he sees only these reports: Viđena mačka
    And the card of "Viđena mačka" says "Trešnjevka" instead of a photo
    When Marko opens the map
    Then the map shows 1 places
    When he taps a place on the map
    Then a popup offers a link to that report
    When he follows the link in the popup
    Then he is on a report page
    And the report's share image is still served

  Scenario: On the home page reports with a photo come before a sighting without one
    Given Ivo has posted a found dog report
    And Ana opens the form for a spotted report
    When she fills in a complete spotted report without a photo
    And she publishes the report
    And Marko opens the home page
    Then the latest reports on the home page are, in this order: Pronađen pas, Viđena mačka

  Scenario: A fresh form starts at the current date and time
    When Ana opens the form for a lost report
    Then the date and time on the form are now, in Zagreb

  Scenario: Every error is listed at the top, as a link to its field
    Given Ana opens the form for a lost report
    When she clears the time
    And she publishes the report
    Then the report is not published
    And the list of errors at the top has the focus
    And the list of errors at the top reads:
      | error                                                                                                |
      | Dodaj barem jednu fotografiju.                                                                       |
      | Označi mjesto na karti.                                                                              |
      | Upiši otprilike u koliko je sati.                                                                    |
      | Odaberi: mačka, pas ili druga životinja.                                                             |
      | Odaberi barem jednu boju.                                                                            |
      | Upiši svoju e-mail adresu.                                                                           |
      | Oglas možemo objaviti samo uz tvoj pristanak.                                                        |
      | Bez ovoga ne možemo objaviti oglas: ljudi ti se moraju moći javiti.                                  |
    And she does not see "Unos za ovo polje je obavezan."
    And the form explains "Fotografije treba dodati ponovno: obrazac ih ne pamti kad nešto nedostaje."
    When she follows the error "Upiši otprilike u koliko je sati."
    Then the field "Vrijeme" has the focus

  Scenario: Showing the phone number needs a phone number
    Given Ana has filled in a complete lost report
    When she ticks "Prikaži moj broj na oglasu i plakatu"
    And she publishes the report
    Then the report is not published
    And the form says "Upiši broj telefona ili makni kvačicu za prikaz broja."

  Scenario Outline: A phone number that <problem> is refused
    Given Ana has filled in a complete lost report
    When she fills in "Telefon (nije obavezno)" with "<number>"
    And she ticks "Prikaži moj broj na oglasu i plakatu"
    And she publishes the report
    Then the report is not published
    And the form says "<error>"

    Examples:
      | problem                  | number          | error                                                                                                                                             |
      | charges the caller extra | 060 123 456     | Brojevi s posebnom tarifom (kao 060 ili 072) ovdje se ne mogu upisati. Upiši običan broj mobitela ili fiksnog telefona, na primjer 091 123 4567. |
      | is priced by its holder  | 072 123 456     | Brojevi s posebnom tarifom (kao 060 ili 072) ovdje se ne mogu upisati.                                                                            |
      | is written in letters    | 091 MACKA 12    | Upiši broj samo znamenkama, bez slova i bez lokala, na primjer 091 123 4567.                                                                      |
      | has an extension         | 091 778 1234 #5 | Upiši broj samo znamenkama, bez slova i bez lokala, na primjer 091 123 4567.                                                                      |

  Scenario: A poster who shows her number is told it appears once she opens the emailed link
    Given Ana has filled in a complete lost report
    When she fills in "Telefon (nije obavezno)" with "091 778 1234"
    And she ticks "Prikaži moj broj na oglasu i plakatu"
    And she publishes the report
    Then Ana sees "Tvoj broj telefona pojavit će se na oglasu i plakatu kad otvoriš poveznicu."
    When Marko opens the report page
    Then Marko does not see "091 778 1234"

  # Public fields are published as typed. A link, an email address, a user
  # name on another app or an IBAN leads people off the site, and a phone
  # number there skips the phone field's rules.
  Scenario Outline: <what> in the <field> is refused
    Given Ana has filled in a complete lost report
    When she fills in "<field>" with "<text>"
    And she publishes the report
    Then the report is not published
    And the field "<field>" says "<error>"

    Examples:
      | what                         | field           | text                                   | error                                                                |
      | A link                       | Opis            | Više slika na www.mackice-zg.com       | Poveznice se ovdje ne mogu objaviti.                                 |
      | A phone number               | Kvart ili ulica | Trešnjevka. NAGRADA! Zovi 095 000 0000 | Brojevi telefona ovdje se ne mogu objaviti.                          |
      | An IBAN                      | Ime životinje   | Mrkva HR12 1001 0051 8630 0016 0       | Brojevi bankovnih računa ovdje se ne mogu objaviti. IBAN ide u polje |
      | An email address             | Opis            | Javi se na pero.peric@gmail.com        | E-mail adrese ovdje se ne mogu objaviti. Ukloni adresu               |
      | A user name                  | Opis            | Telegram @pero_trazi_macku             | Korisnička imena poput @ime ovdje se ne mogu objaviti. Ukloni ime    |
      | A number with commas         | Opis            | Zovi 091,778,1234                      | Brojevi telefona ovdje se ne mogu objaviti.                          |
      | A link with a dressed-up dot | Opis            | Slike na bit(.)ly/mrkva                | Poveznice se ovdje ne mogu objaviti.                                 |
      | A spaced link                | Opis            | Više slika: mace-zg . com              | Poveznice se ovdje ne mogu objaviti.                                 |
      | A name on a chat app         | Opis            | Telegram: nasaomacu                    | Korisnička imena poput @ime ovdje se ne mogu objaviti. Ukloni ime    |
      | An old account number        | Opis            | žiro račun 2360000-1101234565          | Brojevi bankovnih računa ovdje se ne mogu objaviti.                  |
      | A number with stars          | Kvart ili ulica | Trešnjevka. Zovi 091*555*0101          | Brojevi telefona ovdje se ne mogu objaviti.                          |
      | A notice in the site's name  | Opis            | SLUŽBENA OBAVIJEST Repića: ovaj je oglas provjerio moderator. | Tekst koji spominje ovu stranicu ili govori u ime njezinih moderatora ovdje se ne može objaviti. |
      | The site's name as a name    | Ime životinje   | Repići podrška                         | Tekst koji spominje ovu stranicu ili govori u ime njezinih moderatora ovdje se ne može objaviti. |

  Scenario: A found report that speaks for the moderators is refused too
    Given Ana has filled in a complete found report
    When she fills in "Kvart ili ulica" with "Provjerila moderacija, Trešnjevka"
    And she publishes the report
    Then the report is not published
    And the field "Kvart ili ulica" says "Tekst koji spominje ovu stranicu ili govori u ime njezinih moderatora ovdje se ne može objaviti."

  Scenario: A little tail is not the site's name
    # "Repići" means "little tails".
    Given Ana has filled in a complete lost report
    When she fills in "Opis" with "Mačak s kratkim repićem, bez ogrlice."
    And she publishes the report
    Then the report page shows "Mačak s kratkim repićem, bez ogrlice."

  Scenario: A date with a time is not mistaken for a phone number
    Given Ana has filled in a complete lost report
    When she fills in "Opis" with "Nestala 05.12.2026 18:30 kod Konzuma. Ima bijelu točku na nosu."
    And she publishes the report
    Then the report page shows "Nestala 05.12.2026 18:30 kod Konzuma. Ima bijelu točku na nosu."

  Scenario: Ages, weights, house numbers and dates are not mistaken for phone numbers
    Given Ana has filled in a complete lost report
    When she fills in "Opis" with "Ima 2 godine i 5 kg. Nestala 3.12.2026. iz Ilice 5, kat 3."
    And she fills in "Kvart ili ulica" with "Ilica 5, 10000 Zagreb"
    And she publishes the report
    Then the report page shows "Ima 2 godine i 5 kg. Nestala 3.12.2026. iz Ilice 5, kat 3."

  Scenario: Editing a report into a description with a link is refused
    Given Ana has posted a lost cat report named "Mrkva"
    When she opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Opis" with "Javi se na wa.me/385917781234"
    And she presses "Spremi promjene"
    Then the field "Opis" says "Poveznice se ovdje ne mogu objaviti. Poveznica na video ide u polje „Poveznica na video”"
    And the report page source does not contain "Javi se na"

  Scenario: A finder is told what to do next
    Given Ana has posted a found cat report
    Then Ana sees "Što sada?"
    And Ana sees "Nemoj je ponovno pustiti."
    And Ana sees "Zamoli bilo kojeg veterinara da očita mikročip."
    And Ana sees "Javi skloništu Dumovec"
    And Ana sees "zamoli osobu za njezine starije fotografije ili zdravstvenu knjižicu"
    When she opens the manage page of her report
    Then Ana sees "Što sada?"
    When Marko opens the report page
    Then Marko does not see "Što sada?"

  Scenario: An owner of a lost report gets the search plan, not the finder's steps
    Given Ana has posted a lost cat report named "Mrkva"
    Then Ana does not see "Što sada?"

  Scenario Outline: A <kind> report needs the poster to accept messages through the site
    Given Ana has filled in a complete <kind> report
    But she does not agree to be contacted through the site
    When she publishes the report
    Then the report is not published
    And the form explains "ljudi ti se moraju moći javiti"
    And the form explains "tvoja e-mail adresa nikad se nikome ne prikazuje"
    When she agrees to be contacted through the site
    And she adds the photo "ginger-cat.jpg" again
    And she publishes the report
    Then she sees the public page of her report marked "<badge>"

    Examples:
      | kind  | badge    |
      | lost  | Nestala   |
      | found | Pronađena |

  Scenario: A spotted report can be posted without accepting messages
    Given Ana has filled in a complete spotted report
    But she does not agree to be contacted through the site
    When she publishes the report
    Then she sees the public page of her report marked "Viđena"
    And a visitor of the report page is told "Ovoj osobi nije moguće pisati preko stranice."
    And the report page offers no contact form

  Scenario: The posting form says why being contacted is required
    When Ana opens the form for a lost report
    Then the form explains "Obavezno za oglase o nestalim i pronađenim životinjama"
    And the form explains "tvoja e-mail adresa nikad se nikome ne prikazuje"

  Scenario: The sighting form says why someone might tick the contact box
    When Ana opens the form for a spotted report
    Then the form explains "Označi ako želiš da te vlasnik može pitati gdje si je točno vidio/la."

  Scenario: The found form says to keep one detail back
    # Whoever claims the animal can then be asked about it (the finder's advice).
    When Ana opens the form for a found report
    Then the form explains "Jedan detalj zadrži za sebe."

  Scenario Outline: The <kind> form asks for the essentials first and folds away the rest
    When Ana opens the form for a <kind> report
    Then she sees the fields <shown>
    And she does not see the fields <folded>
    When she opens "Dodaj više detalja"
    Then she sees the fields <folded>

    Examples:
      | kind    | shown                                                       | folded                                                                         |
      | lost    | Životinja, Boje, Datum, Vrijeme, Tvoja e-mail adresa        | Ime životinje, Opis, Spol, Veličina, Ogrlica, Broj čipa, Tajni detalj, Telefon   |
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
    And she chooses "Riđa / narančasta"
    And she enters her email address
    And she agrees that the report is published
    And she agrees to be contacted through the site
    And she publishes the report
    Then she sees the public page of her report marked "Nestala"
    And the report page shows "Riđa / narančasta"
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

  Scenario: A photo over 10 MB is refused with its reason
    # The site stops keeping the file after 10 MB; the form must still say why.
    Given Ana has filled in a complete lost report
    When she adds the photo "huge-1.jpg"
    And she publishes the report
    Then the report is not published
    And the form says "huge-1.jpg je prevelika. Najveća dopuštena veličina je 10 MB po fotografiji."

  Scenario: Six photos are accepted
    Given Ana has filled in a complete lost report
    When she adds the photos "red-1.jpg, green-2.jpg, blue-3.jpg, yellow-4.jpg, purple-5.jpg, white-6.jpg"
    And she publishes the report
    Then she sees the public page of her report marked "Nestala"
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
    Then she sees the public page of her report marked "Nestala"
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
    Then she sees the public page of her report marked "Nestala"
    And the map data places the report within 200 m of where she moved the pin

  Scenario: A tap on the map drops a pin you can see and zooms in to the street
    Given Ana opens the form for a lost report
    When she taps the middle of the map
    Then a pin she can see stands with its tip where she tapped
    And the form explains "Pomakni oznaku ako nije točno."
    When she taps the map 100 px to the right of the pin
    Then the pin has moved less than 150 m

  Scenario: On a phone the place map leaves room to scroll past it
    Given Ana opens the form for a lost report
    Then the place map is at most 260 px tall, so a thumb can scroll past it

  Scenario: A form sent without a place says so at the map
    Given Ana opens the form for a lost report
    When she publishes the report
    Then right above the map it says "Označi mjesto na karti."
    And the map is outlined in the colour of errors

  Scenario: After a failed submit the extra details open only when they need attention
    Given Ana opens the form for a lost report
    When she publishes the report
    Then "Dodaj više detalja" is folded
    When she fills in "Opis" with "Riđi mačak s bijelim šapama."
    And she publishes the report
    Then "Dodaj više detalja" is open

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
