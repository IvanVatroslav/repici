Feature: Posters and sharing
  A report page helps people spread the word: a printable A4 poster with a QR
  code that leads back to the report page, a 1080 by 1350 image for social
  posts, and a preview and ready-made links for sharing. The poster and the
  image carry no phone number or address: the report page's contact form is
  the way to reach the person who posted.

  The image stays available as long as the report page is public, also after
  the report is resolved or has expired (the image then says so), so links
  shared earlier keep their picture. Only active reports offer it for
  download. Every report has at least one photo (the form requires one), so
  the text-only image for a report without a photo cannot be reached here.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: The poster shows the animal and a code that leads to the report page
    When Marko opens the report page
    And Marko follows "Ispiši plakat"
    Then Marko sees "Mrkva"
    And Marko sees "Jesi li vidio ovu životinju?"
    And the poster shows the report's photo
    And the poster prints the address of the report page
    And the QR code on the poster holds the address of the report page
    And the poster is the main content of its page
    And the poster prints on one A4 page

  Scenario: A found report has a poster that asks for the owner
    Given Ivo has posted a found dog report
    When Marko opens the report page
    And Marko follows "Ispiši plakat"
    Then Marko sees "Je li ovo tvoja životinja?"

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
    And Marko does not see "Podijeli na WhatsAppu"
    And Marko does not see "Preuzmi sliku za objavu"
    And the poster address leads Marko back to the report page
    And the report's share image is still served

  Scenario: The report page offers ready-made sharing links
    When Marko opens the report page
    Then Marko sees "Pomozi proširiti vijest"
    And the WhatsApp link carries the animal's name and the address of the report page
    And the Facebook link carries the address of the report page

  Scenario: The share preview names the animal and shows its share image
    Then the report page's share preview is titled "Nestao: Mrkva"
    And the share preview points to the report page
    And the share preview's picture is the report's share image, 1080 by 1350 pixels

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
