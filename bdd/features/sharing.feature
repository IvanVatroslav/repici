Feature: Posters and sharing
  Sharing must be trivial from any phone and any app, so the report page
  offers it in layers (docs/ARCHITECTURE.md, "Sharing"): the phone's own
  share sheet with the picture, then with the text and link; links that
  open WhatsApp, Viber, Facebook, Telegram or an email; copy buttons that
  say what they did; the texts themselves in fields that select themselves
  when copying cannot work or scripts are off; a page with the picture to
  press and hold when downloads do nothing; steps, a tall picture and a
  caption for Instagram; and a printable A4 poster.

  Every text ends with the report's short address, host/QD7JM8 (the first
  six characters of its id), which also works typed in small letters.
  Instagram captions carry it as text to type, because a link there cannot
  be tapped. The images and the poster never carry an email or an address;
  the poster carries the phone number only if the poster chose to show it
  (privacy.feature).

  The images stay available as long as the report page is public, also
  after the report is resolved or has expired, and then say so, so links
  shared earlier keep their picture. Only active reports offer sharing.

  The phone's share sheet, the clipboard and the apps cannot be driven from
  here: the scenarios give the browser a share sheet or a clipboard that
  behaves in a stated way and check what the page did with it.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  # --- The poster -----------------------------------------------------------------

  Scenario: The poster shows the animal and a code that leads to the report page
    When Marko opens the report page
    And Marko opens the section "Više načina dijeljenja"
    And Marko follows "Ispiši plakat"
    Then Marko sees "NESTALA MAČKA"
    And Marko sees "Mrkva"
    And Marko sees "Jeste li vidjeli ovu mačku? Javite se."
    And Marko sees "Molimo vas, ne lovite je. Zapamtite točno mjesto i odmah javite."
    And the button "Ispiši" is offered
    And the poster shows the report's photo
    And the poster prints the short address of the report
    And the QR code on the poster holds the address of the report page
    And the poster is the main content of its page
    And the poster prints on one A4 page

  Scenario: Without JavaScript the poster says how to print it
    Given Marko's browser has JavaScript switched off
    When Marko opens the poster page
    Then Marko reads "Za ispis otvori izbornik preglednika i odaberi „Ispis“."

  Scenario: A found report has a poster that asks for the owner
    Given Ivo has posted a found dog report
    When Marko opens the report page
    And Marko opens the section "Više načina dijeljenja"
    And Marko follows "Ispiši plakat"
    Then Marko sees "Je li ovo vaša životinja?"

  Scenario: A spotted report offers no poster
    Given Petra has posted a spotted cat report
    When Marko opens the report page
    Then Marko does not see "Ispiši plakat"
    And the poster address leads Marko back to the report page

  # --- Layers 1 and 2: the phone's share sheet -----------------------------------

  Scenario: A share sheet that takes pictures gets the picture and a text ending with the short address
    Given Marko's phone has a share sheet that takes pictures
    When Marko opens the report page
    And he presses "Podijeli" once the picture is ready
    Then the share sheet got the share image and a text that ends with the report's short address
    And Marko sees "Ako aplikacija nije prenijela tekst, kopiraj ga i zalijepi uz sliku."

  Scenario: A share sheet that takes no pictures gets the text and the link
    Given Marko's phone has a share sheet that takes no pictures
    When Marko opens the report page
    And he presses "Podijeli" once the picture is ready
    Then the share sheet got the text and the report's short address, and no picture

  Scenario: Cancelling the share sheet changes nothing
    Given Marko's phone has a share sheet that he cancels
    When Marko opens the report page
    And he presses "Podijeli" once the picture is ready
    Then the share sheet was opened once
    And the page shows no message about sharing
    And the button "Podijeli" is offered
    And Marko sees "WhatsApp"
    And Marko sees "Viber"

  Scenario: When sharing the picture fails, the next press shares the text and the link
    Given Marko's phone has a share sheet that refuses pictures
    When Marko opens the report page
    And he presses "Podijeli" once the picture is ready
    Then Marko sees "Dijeljenje slike nije uspjelo. Pritisni „Podijeli“ još jednom: podijelit ćemo tekst i poveznicu."
    When he presses "Podijeli" once the picture is ready
    Then the share sheet got the text and the report's short address, and no picture

  Scenario: For the poster "Podijeli" is the filled button, for a visitor "Napiši poruku"
    Given Ana's phone has a share sheet that takes pictures
    And Marko's phone has a share sheet that takes pictures
    And Ana has posted a lost cat report named "Maza"
    Then the one filled button on Ana's page is "Podijeli"
    Given Ana has confirmed her email address
    When Ana opens the manage page of her report
    Then the one filled button on Ana's page is "Podijeli"
    When Marko opens the report page
    Then on Marko's page "Napiši poruku" is filled and "Podijeli" is not
    # The share block is far down the page: the first screen has a way to it.
    When Marko presses the "Podijeli" link in the first screen
    Then the share block is in Marko's view

  Scenario: Without a share sheet nothing is filled right after posting
    Given Ana's phone has no share sheet
    And Ana has posted a lost cat report named "Maza"
    Then nothing on Ana's page is a filled button

  Scenario: Without a share sheet the app links are there and no "Podijeli" button
    Given Marko's phone has no share sheet
    When Marko opens the report page
    Then the page offers no "Podijeli" button
    And Marko sees "WhatsApp"
    And Marko sees "Viber"
    And Marko sees "Facebook"

  Scenario: The site lets its own pages open the share sheet
    Then the report page, the list and the home page allow the share sheet for the site itself

  # --- Layer 3: app links ----------------------------------------------------------

  Scenario: WhatsApp, Telegram and email get the ready texts and the short address
    When Marko opens the report page
    And Marko opens the section "Više načina dijeljenja"
    Then the WhatsApp link carries the text for a message, ending with the report's short address
    And the text for a message begins "NESTALA MAČKA, Trešnjevka, Zagreb. Mrkva, riđa / narančasta. Zadnji put viđena "
    And the Telegram link carries the report's short address
    And the email link's subject is "Nestala mačka Mrkva, Trešnjevka (Zagreb)"
    And the Facebook link carries the address of the report page

  Scenario: The Viber text stays within 200 characters and keeps the whole link, also for a long name
    Given Ana has posted a lost cat report named "Čupko Ćiro Đurđević od Šalate, Ksaverske ceste i Mlinova, 60"
    When Marko opens the report page
    Then the Viber text is at most 200 characters and ends with the report's whole short address

  Scenario: When Viber does not open, the text is offered to copy
    When Marko opens the report page
    And he follows the Viber link and the page stays in front
    Then Marko sees "Viber se nije otvorio? Kopiraj tekst i zalijepi ga u Viber."

  Scenario: A ready text for a Facebook group, with steps
    When Ana opens the manage page of her report
    Then Ana sees "Za grupu svog kvarta:"
    And she sees "Kopiraj tekst za grupu."
    And she sees "Otvori grupu i zalijepi ga."
    And the text for a Facebook group reads, line by line:
      | line                                                                                          |
      | NESTALA MAČKA, Trešnjevka (Zagreb)                                                            |
      | Mrkva, riđa / narančasta. Zadnji put viđena <date and time>                                   |
      | Ako je vidite, ne lovite je: zapamtite mjesto i javite se ovdje, besplatno i bez registracije: |
      | <short address>                                                                               |
      | Hvala svima koji podijele!                                                                    |
    When Ana presses the button "Kopiraj tekst za grupu"
    Then the text for a Facebook group is on Ana's clipboard

  # --- Layers 4 and 5: copy, or a field to copy by hand ----------------------------

  Scenario: "Kopiraj poveznicu" copies the short address and says so
    When Marko opens the report page
    Then the read-only texts are not shown while the copy buttons work
    When Marko presses the button "Kopiraj poveznicu"
    Then the report's short address is on Marko's clipboard
    And the button "Poveznica je kopirana" is offered

  Scenario: When the clipboard refuses, the link is shown selected and the explanation stays
    Given Marko's browser refuses to copy
    When Marko opens the report page
    And Marko presses the button "Kopiraj poveznicu"
    Then the field "Poveznica na ovaj oglas" is shown, focused, with all its text selected
    And after 3 seconds Marko still sees "Kopiranje nije uspjelo. Tekst je označen: odaberi „Kopiraj“."

  Scenario: Without a share sheet and a clipboard the link is in a field that selects itself
    Given Marko's phone has no share sheet
    And Marko's browser cannot copy to the clipboard
    When Marko opens the report page
    Then Marko does not see "Kopiraj poveznicu"
    When Marko taps the field "Poveznica na ovaj oglas"
    Then the whole link in it is selected

  Scenario: Without JavaScript every way to share that needs no script is on the page
    Given Marko's browser has JavaScript switched off
    When Marko opens the report page
    And Marko opens the section "Više načina dijeljenja"
    Then the page offers the links "WhatsApp, Viber, Facebook, Telegram, E-mail, Slika za objavu, Ispiši plakat"
    And the page shows the fields "Poveznica na ovaj oglas, Tekst za poruku, Tekst za Facebook grupu"
    And the page offers no "Podijeli" button

  # --- Layer 6: the image page -----------------------------------------------------

  Scenario: "Slika za objavu" opens a page with the picture and what to do when downloads do nothing
    When Marko opens the report page
    And Marko opens the section "Više načina dijeljenja"
    And Marko follows "Slika za objavu"
    Then he sees the heading "Slika za objavu"
    And the page shows the report's share image
    And Marko sees "Ne preuzima se? Pritisni i drži sliku pa odaberi „Spremi sliku“. Ako ni to ne ide, napravi snimku zaslona."
    And the "Preuzmi sliku" link downloads a 1080 by 1350 picture called "nestala-macka-mrkva-tresnjevka.jpg"
    When Marko follows "Priča (9:16)"
    Then he sees the heading "Slika za priču"
    And the "Preuzmi sliku" link downloads a 1080 by 1920 picture called "nestala-macka-mrkva-tresnjevka-prica.jpg"

  # --- Instagram ---------------------------------------------------------------------

  Scenario: The Instagram section gives a caption with the address to type
    When Marko opens the report page
    And Marko opens the section "Više načina dijeljenja"
    And Marko opens the section "Instagram"
    Then Marko sees "Instagram ne dopušta dijeljenje izravno s web-stranice, zato ide ručno."
    And Marko sees "U priči otvori naljepnice, odaberi „Poveznica“ i zalijepi je."
    And the caption for Instagram holds the report's short address as text to type, and no link
    And the caption for Instagram says the link in a caption cannot be tapped
    And the caption for Instagram ends with the hashtags "#nestalamacka #zagreb #tresnjevka"

  Scenario: The story picture keeps Instagram's bars empty and marks a place for the link sticker
    When a visitor downloads the report's story image
    Then it is a picture of 1080 by 1920 pixels
    And its top 250 and bottom 340 pixels are empty
    And it marks a place for the link sticker above the bottom bar

  # --- The short address ------------------------------------------------------------

  Scenario: The short address leads to the report, in capitals or small letters, short or whole
    Then typing the report's short address in capitals opens the report page
    And typing the report's short address in small letters opens the report page
    And typing the report's whole code in capitals opens the report page

  Scenario: A hidden, a deleted and a mistyped address give the same not-found page
    Given Ivo has posted a found dog report
    When the moderator signs in to the administration
    And the moderator hides Ana's report
    Then the report page, the short address and the share image of "Mrkva" give the not-found page
    And a mistyped short address gives the not-found page
    When Ivo deletes his report
    Then the report page, the short address and the share image of the latest report give the not-found page

  Scenario Outline: A link checker that asks with HEAD gets the same status as a browser
    # A HEAD request asks for the headers only. A page that answers it
    # with an error looks dead to whatever asked, even though it opens.
    Then asking for <page> with HEAD gives the same status as with GET, which is <status>

    Examples:
      | page                                       | status |
      | the home page                              | 200    |
      | the list of reports                        | 200    |
      | the map                                    | 200    |
      | the privacy page                           | 200    |
      | the emergency page                         | 404    |
      | the report page                            | 200    |
      | the poster                                 | 200    |
      | the image page                             | 200    |
      | the story image page                       | 200    |
      | the share image                            | 200    |
      | the story image                            | 200    |
      | the preview image                          | 200    |
      | the report's short address                 | 200    |
      | a short address that matches no report     | 404    |

  Scenario Outline: A link checker that asks the pages of vets and shelters with HEAD gets the same status as a browser
    # A place is published, so the pages exist (places.feature).
    Given the moderator has added these places:
      | name                      | hours           |
      | Izmišljena ambulanta Šapa | round the clock |
    Then asking for <page> with HEAD gives the same status as with GET, which is <status>

    Examples:
      | page                          | status |
      | the emergency page            | 200    |
      | the page of vets and shelters | 200    |

  # --- The link preview -------------------------------------------------------------

  Scenario: A link-preview robot gets a landscape picture, the language and short texts
    When a link-preview robot reads the report page
    Then the preview is titled "Nestala mačka Mrkva · Trešnjevka, Zagreb"
    And the preview's language is "hr_HR"
    And the preview's title is at most 60 characters and its description at most 110
    And the preview's picture is a 1200 by 630 JPEG under 300 KB, described as "Fotografija: nestala mačka Mrkva"
    And the preview points to the report page

  Scenario: After an edit that changes the picture, the preview picture's address changes
    When a link-preview robot reads the report page
    And Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Opis" with "Ima bijelu mrlju na repu."
    And she presses "Spremi promjene"
    And a link-preview robot reads the report page again
    Then the preview picture's address has changed

  Scenario: A resolved lost report says the animal is home on its page, its preview and its pictures
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Marko opens the report page
    Then Marko sees "Mrkva je kod kuće. Hvala svima koji su dijelili i tražili!"
    And Marko does not see "Ispiši plakat"
    And Marko does not see "WhatsApp"
    And the poster address leads Marko back to the report page
    When a link-preview robot reads the report page
    Then the preview is titled "Mrkva je kod kuće"
    And the preview's description begins "Mrkva je kod kuće ("
    And the preview's picture and the share image carry the green band of a closed report

  Scenario: Right after coming home the owner tells the places she shared in, with the green picture
    Given Ana's phone has a share sheet that takes pictures
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    Then she sees "Javi i tamo gdje si dijelio/la"
    And she sees "Poruke i objave koje su već poslane ne možemo promijeniti ni povući."
    And the one filled button on Ana's page is "Podijeli novost"
    And the WhatsApp link on Ana's page sends a text beginning "NOVOST: Mrkva je kod kuće! (nestala mačka,"
    When she presses "Podijeli novost" once the picture is ready
    Then Ana's share sheet got the share image with its green band and a text beginning "NOVOST: Mrkva je kod kuće!"

  Scenario: Not home after all: the owner makes the report active again
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And she presses "Ponovno aktiviraj oglas"
    Then she is told "Oglas je ponovno aktivan. Razgovori, poveznice i otisnuti kod rade kao prije."
    And she does not see "Javi i tamo gdje si dijelio/la"
    And a visitor sees the report is still active
    When Marko opens the report page
    Then Marko does not see "kod kuće"

  Scenario: A lost report closed without coming home never says home
    When Ana opens the manage page of her report
    And she presses "Označi oglas kao riješen"
    And she presses "Zatvori oglas"
    Then she is told "Oglas je zatvoren. Hvala što si nam javio/la."
    When Marko opens the report page
    Then Marko sees "Ovaj oglas je zatvoren."
    And Marko does not see "kod kuće"
    When a link-preview robot reads the report page
    Then the preview is titled "Oglas je zatvoren: nestala mačka Mrkva"
    And the preview's description begins "Oglas o nestaloj mački"
    And the preview's picture and the share image carry the green band of a closed report

  Scenario: A neighbour can scan the code of a sighting from the screen, or type its short address
    Given Ana has posted a spotted cat report
    When Marko opens the report page
    And Marko opens the section "Više načina dijeljenja"
    Then Marko is shown a QR code that holds the address of the report page
    And Marko sees the report's short address

  # --- Inside an app's own browser ----------------------------------------------

  Scenario: Inside an app's own browser, the posting form and the picture page say how to open them in the browser
    Given Marko opens the site inside Instagram's app
    When Marko opens the form for a spotted report
    Then Marko sees "Stranica ti je otvorena unutar aplikacije (Instagram, Facebook, Viber…)."
    And Marko sees "Kopiraj adresu stranice"
    And the answer to "/prijava/viden/" depends on the browser it was asked from
    When Marko opens the report page
    Then Marko does not see "otvorena unutar aplikacije"
    When Marko opens the section "Više načina dijeljenja"
    And Marko follows "Slika za objavu"
    Then Marko sees "Stranica ti je otvorena unutar aplikacije"

  Scenario: Inside an app's own browser, the edit page points to the emailed link, not to its own address
    # The edit page's address opens only with the owner's cookie or link: copied
    # into the phone's browser it would answer "no access".
    Given Marko opens the site inside Instagram's app
    And Marko has posted a spotted cat report
    When Marko opens the manage page of her report
    And he follows "Uredi podatke"
    Then he sees "otvori poveznicu iz e-maila o svom oglasu u pregledniku"
    And the app line on Marko's page offers no address to copy
    And the app line on Marko's page links to "Pošalji mi moje poveznice"

  Scenario: Opened through the emailed link inside an app, the edit page says the same
    Given Ana opens the site inside Facebook's app
    When Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    And she follows "Uredi podatke"
    Then she sees "otvori poveznicu iz e-maila o svom oglasu u pregledniku"
    And the app line on Ana's page offers no address to copy

  Scenario: In the phone's own browser, the posting form says nothing about apps
    When Marko opens the form for a spotted report
    Then Marko does not see "otvorena unutar aplikacije"

  Scenario: A found report can only be closed, never marked home
    Given Marko has posted a found cat report
    When Marko opens the manage page of the report
    And Marko presses "Označi oglas kao riješen"
    Then Marko sees "Zatvoriti oglas?"
    And Marko does not see "Kod kuće je"
    When Marko presses "Zatvori oglas"
    And Ivo opens the report page
    Then Ivo sees "Ovaj oglas je zatvoren."

  @short_expiry
  Scenario: An expired report's preview and page say it expired
    When the report's active period has passed
    And a link-preview robot reads the report page
    Then the preview's title begins "Istekao oglas: nestala mačka Mrkva"
    And the preview's description begins "Oglas je istekao"
    When Marko opens the report page
    Then Marko sees "Ovaj oglas je istekao."

  # --- The share image --------------------------------------------------------------

  Scenario: The share image is a 1080 by 1350 picture
    When a visitor downloads the report's share image
    Then it is a picture of 1080 by 1350 pixels
    And asking for it again with its ETag answers that nothing changed

  Scenario: A report with a very long name still gets its pictures
    Given Ana has posted a lost cat report named "Čupko Ćiro Đurđević od Šalate, Ksaverske ceste i Mlinova sa žutom ogrlicom"
    When a visitor downloads the report's share image
    Then it is a picture of 1080 by 1350 pixels
    When a visitor downloads the report's story image
    Then it is a picture of 1080 by 1920 pixels

  # --- Where sharing is offered ----------------------------------------------------

  Scenario: Right after posting, sharing comes first
    Then the sharing links come right after the notice that Ana's report is published
    And Ana sees "Kopiraj tekst za grupu"

  Scenario: The manage page offers the same sharing
    When Ana opens the manage page of her report
    Then Ana sees "Podijeli oglas"
    And Ana sees "WhatsApp"
    And Ana sees "Kopiraj tekst za grupu"
    And Ana sees "Slika za objavu"
