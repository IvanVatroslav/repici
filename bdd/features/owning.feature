Feature: Owning a report without an account
  The person who posted a report manages it through the private link in the
  email, or from the same browser. Nobody else can. Managing means editing,
  photos, marking as resolved, extending and deleting.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: The private link from the email opens the manage page in any browser
    Given Ana uses a different browser
    When she opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then she sees the manage page of her report

  Scenario: The browser that posted the report can manage it without the link
    When Ana opens the report page
    And she follows "Upravljaj oglasom"
    Then she sees the manage page of her report

  Scenario: A stranger cannot manage the report
    When a stranger opens the manage page of the report
    Then he is told "Ne možemo potvrditi da je ovo tvoj oglas"
    And he is offered no way to edit, resolve or delete the report
    When a stranger opens the manage page with a made-up private link
    Then he is told "Ne možemo potvrditi da je ovo tvoj oglas"
    And he is offered no way to edit, resolve or delete the report

  Scenario: The manage address of a report that was never posted answers like that of a real one
    # A 404 for a missing report told an outsider a hidden report from a deleted one.
    Then the manage addresses of the report and of a report that was never posted answer alike, with or without a made-up private link

  Scenario: A stranger cannot change the report by sending the forms directly
    When a stranger sends the "resolve" form of the report
    And a stranger sends the "delete" form of the report
    Then a visitor sees the report is still active

  Scenario: Editing the details
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Opis" with "Ima crvenu ogrlicu sa zvoncem."
    And she presses "Spremi promjene"
    Then she is told "Promjene su spremljene."
    And the report page shows "Ima crvenu ogrlicu sa zvoncem."

  Scenario: Marking the report as resolved
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    Then she sees "Kako je završila potraga?"
    And a visitor sees the report is still active
    When she presses "Kod kuće je"
    Then she is told "Drago nam je da je kod kuće!"
    And she does not see "Ako ti netko javi da je tvoj ljubimac pronađen"
    And a visitor sees the report is resolved
    And the report is not in the list of active reports
    And the report is in the list that includes resolved and expired reports

  Scenario: Extending the report
    When Ana opens the manage page of her report
    And she presses "Produlji za još 60 dana"
    Then she is told "Oglas je aktivan još 60 dana."

  Scenario: Deleting the report removes it everywhere
    Given Ana has received the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    When Ana opens the manage page of her report
    And she follows "Obriši oglas i moje podatke"
    And she presses "Da, obriši sve"
    Then she is told "Oglas, njegove fotografije i tvoji kontaktni podaci su obrisani."
    And the report's public page no longer exists
    And the report's photos are no longer served
    And the report's share image is no longer served
    And the list of reports is empty
    And the private link from the email no longer opens the manage page

  Scenario: Getting fresh links after losing the email and the browser
    Given Ana uses a different browser
    When she opens the home page
    And she follows "Pošalji mi moje poveznice"
    And she fills in "Tvoja e-mail adresa" with her email address
    And she presses "Pošalji poveznice"
    Then she is told "Provjeri e-mail"
    And she receives an email "Tvoje poveznice" containing "Mrkva"
    When she opens the link for "Mrkva" from that email
    Then she sees the manage page of her report
    And the private link from the first email no longer opens the manage page

  Scenario: Asking for links with an unknown address looks the same and sends nothing
    When a stranger asks for new links for "nitko.nepoznat@example.test"
    Then he is told "Provjeri e-mail"
    When Ana asks for new links for her own address
    Then she receives an email "Tvoje poveznice"
    And nobody else has been sent links

  Scenario: Asking for links without an address lists the error at the top
    When Marko opens the home page
    And he follows "Pošalji mi moje poveznice"
    And he presses "Pošalji poveznice"
    Then the list of errors at the top has the focus
    And the list of errors at the top reads:
      | error                      |
      | Upiši svoju e-mail adresu. |

  Scenario: Adding photos
    When Ana adds the photos "black-cat-2.jpg, white-cat-3.jpg" on the edit page
    Then she is told "Fotografije su dodane."
    And the report page shows 3 photos

  Scenario: One save keeps both the typed details and the chosen photos
    # The edit page used to have two buttons, and each threw the other half away.
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Opis" with "Ima crvenu ogrlicu sa zvoncem."
    And she chooses the photo "black-cat-2.jpg" on the edit page
    And she presses "Spremi promjene"
    Then she is told "Promjene su spremljene."
    And she is told "Fotografije su dodane."
    And the report page shows 2 photos
    And the report page shows "Ima crvenu ogrlicu sa zvoncem."

  Scenario: A refused photo keeps what was typed, and nothing is saved
    Given Ana has added the photos "red-2.jpg, green-3.jpg, blue-4.jpg, yellow-5.jpg" on the edit page
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Opis" with "Ima crvenu ogrlicu sa zvoncem."
    And she chooses the photos "purple-6.jpg, white-7.jpg" on the edit page
    And she presses "Spremi promjene"
    Then the edit page says "Možeš dodati najviše 1 fotografiju."
    And the field "Opis" on the edit page still holds "Ima crvenu ogrlicu sa zvoncem."
    And the report page shows 5 photos
    And the report page does not show "Ima crvenu ogrlicu sa zvoncem."

  Scenario: Choosing which photo is shown first
    Given Ana has added the photo "black-cat-2.jpg" on the edit page
    When she chooses to show photo 2 first
    Then she is told "Ova se fotografija sada prikazuje prva."
    And the first photo on the report page looks black
    And the report's card in the list shows the black photo

  Scenario: Removing a photo, but never the last one
    Given Ana has added the photo "black-cat-2.jpg" on the edit page
    When she removes photo 1
    Then she is told "Fotografija je uklonjena."
    And the report page shows 1 photo
    And the first photo on the report page looks black
    And the edit page offers no way to remove the last photo
    And the edit page explains "Oglas mora imati barem jednu fotografiju, pa zadnju ne možeš ukloniti."

  Scenario: A report has at most 6 photos
    When Ana adds the photos "red-2.jpg, green-3.jpg, blue-4.jpg, yellow-5.jpg, purple-6.jpg" on the edit page
    Then the report page shows 6 photos
    And the edit page explains "Ako želiš dodati novu fotografiju, prvo ukloni jednu."
    And the edit page offers no way to add photos

  Scenario: Adding more photos than there is room for is refused
    Given Ana has added the photos "red-2.jpg, green-3.jpg, blue-4.jpg, yellow-5.jpg" on the edit page
    When she adds the photos "purple-6.jpg, white-7.jpg" on the edit page
    Then the edit page says "Možeš dodati najviše 1 fotografiju."
    And the report page shows 5 photos

  Scenario: The same photo is not added twice
    When Ana adds the photo of "Mrkva" on the edit page
    Then she is told "Preskočili smo fotografije koje su već u oglasu."
    And the report page shows 1 photo

  Scenario: The contact form of a lost report cannot be turned off
    When Ana opens the manage page of her report
    Then she sees "Dok je oglas aktivan, obrazac se ne može isključiti."
    And she is offered no way to turn off the contact form
    When she sends the form that turns off the contact form anyway
    Then she is told "Kod oglasa o nestalim i pronađenim životinjama obrazac za kontakt ne može se isključiti."
    And a visitor of the report page is offered the contact form

  Scenario: The poster of a spotted report can turn the contact form on and off
    Given Ana has posted a spotted cat report without agreeing to be contacted
    When Ana opens the manage page of her report
    And she presses "Dopusti da mi ljudi pišu preko stranice"
    Then she is told "Sada ti ljudi mogu pisati preko stranice."
    And a visitor of the report page is offered the contact form
    When she presses "Isključi obrazac za kontakt"
    Then she is told "Obrazac za kontakt je isključen."
    And the report page offers no contact form

  Scenario: On her own report page the messages section is headed so and links to her manage page
    When Ana opens the report page
    Then the messages section on Ana's page is headed "Poruke"
    And its words "stranici za upravljanje oglasom" link to the manage page of her report
    When Ana opens the English report page
    Then the messages section on Ana's page is headed "Messages"
    And its words "your report's management page" link to the English manage page of her report
