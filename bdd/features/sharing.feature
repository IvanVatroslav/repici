Feature: Posters and sharing
  A report page helps people spread the word: a printable A4 poster with a QR
  code that leads back to the report page, a 1080 by 1350 image for social
  posts, and a preview and ready-made links for sharing. The image never
  carries a phone number or address; the poster carries the poster's phone
  number only if they chose to show it (privacy.feature). Otherwise the
  report page's contact form is the way to reach the person who posted.

  The image stays available as long as the report page is public, also after
  the report is resolved or has expired (the image then says so), so links
  shared earlier keep their picture. Only active reports offer it for
  download. A sighting may have no photo; its image is then text only
  (posting.feature).

  Right after posting, and on the manage page, the sharing comes first.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: The poster shows the animal and a code that leads to the report page
    When Marko opens the report page
    And Marko follows "Ispiši plakat"
    Then Marko sees "NESTALA MAČKA"
    And Marko sees "Mrkva"
    And Marko sees "Jeste li vidjeli ovu mačku? Javite se."
    And Marko sees "Molimo vas, ne lovite je. Zapamtite točno mjesto i odmah javite."
    And the button "Ispiši" is offered
    And the poster shows the report's photo
    And the poster prints the address of the report page
    And the QR code on the poster holds the address of the report page
    And the poster is the main content of its page
    And the poster prints on one A4 page

  Scenario: A found report has a poster that asks for the owner
    Given Ivo has posted a found dog report
    When Marko opens the report page
    And Marko follows "Ispiši plakat"
    Then Marko sees "Je li ovo vaša životinja?"

  Scenario: A spotted report offers no poster
    Given Petra has posted a spotted cat report
    When Marko opens the report page
    Then Marko does not see "Ispiši plakat"
    And the poster address leads Marko back to the report page

  Scenario: A resolved report has no poster and no sharing links
    When Ana opens the manage page of her report
    And she presses "Ljubimac je doma: označi kao riješeno"
    And Marko opens the report page
    Then Marko does not see "Ispiši plakat"
    And Marko does not see "WhatsApp"
    And Marko does not see "Preuzmi sliku za objavu"
    And the poster address leads Marko back to the report page
    And the report's share image is still served

  Scenario: The report page offers ready-made sharing links
    When Marko opens the report page
    Then Marko sees "Podijeli oglas"
    And the WhatsApp link carries the animal's name and the address of the report page
    And the Facebook link carries the address of the report page

  Scenario: While copying works, the link and the text are buttons, not fields
    When Marko opens the report page
    Then Marko sees "Kopiraj poveznicu"
    And the read-only link and text for Facebook groups are not shown

  Scenario: A browser that cannot copy shows the link, ready to copy by hand
    Given Marko's browser cannot copy to the clipboard
    When Marko opens the report page
    Then Marko does not see "Kopiraj poveznicu"
    When Marko moves into the field "Poveznica na ovaj oglas"
    Then the whole link in it is selected

  Scenario: The share preview names the animal and shows its share image
    Then the report page's share preview is titled "Nestala mačka: Mrkva"
    And the share preview points to the report page
    And the share preview's picture is the report's share image, 1080 by 1350 pixels

  Scenario: Right after posting, sharing comes first
    Then the sharing links come right after the notice that Ana's report is published
    And Ana sees "Kopiraj tekst za Facebook grupe"

  Scenario: The manage page offers the same sharing
    When Ana opens the manage page of her report
    Then Ana sees "Podijeli oglas"
    And Ana sees "WhatsApp"
    And Ana sees "Kopiraj tekst za Facebook grupe"
    And Ana sees "Preuzmi sliku za objavu"

  Scenario: A ready text for Facebook groups, from public details only
    When Ana opens the manage page of her report
    Then the text for Facebook groups begins "NESTALA MAČKA, Trešnjevka. Mrkva, riđa / narančasta. Zadnji put viđena "
    And it ends "Ako je vidite, javite se ovdje:" and the address of the report page
    And the WhatsApp link carries the same text
    When Ana presses the button "Kopiraj tekst za Facebook grupe"
    Then the text for Facebook groups is on Ana's clipboard

  Scenario: The share image is a 1080 by 1350 picture
    When a visitor downloads the report's share image
    Then it is a picture of 1080 by 1350 pixels
    And asking for it again with its ETag answers that nothing changed

  Scenario: The report page offers the share image for download
    When Marko opens the report page
    Then Marko sees "Preuzmi sliku za objavu"
    And the "Preuzmi sliku za objavu" link gives Marko the share image

  Scenario: A report with a very long name still gets a share image
    Given Ana has posted a lost cat report named "Čupko Ćiro Đurđević od Šalate, Ksaverske ceste i Mlinova sa žutom ogrlicom"
    When a visitor downloads the report's share image
    Then it is a picture of 1080 by 1350 pixels
