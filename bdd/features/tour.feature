@tour
Feature: Screenshot tour
  Saves screenshots of the main pages, at phone size (the moderators' pages
  at desktop size, the vets and shelters at three sizes), to
  bdd/artifacts/tour/ for a person to review. It is not part of the normal
  run; start it with `make bdd-tour`. Map tiles from
  outside the site are replaced with blank images, so maps show no streets.

  Scenario: Taking the screenshots
    Given these reports were posted:
      | poster | kind    | animal | place      | name  |
      | Ivo    | found   | dog    | Jarun      |       |
      | Petra  | spotted | cat    | Maksimir   |       |
      | Ana    | lost    | cat    | Trešnjevka | Mrkva |
    And Ana has confirmed her email address
    When a visitor opens the home page
    Then the tour saves "01-home"
    When a visitor looks at the form for a lost report
    Then the tour saves "02-form-lost"
    When a visitor looks at the form for a found report
    Then the tour saves "03-form-found"
    When a visitor looks at the form for a spotted report
    Then the tour saves "04-form-spotted"
    When a visitor opens the report page
    Then the tour saves "05-report-page"
    When a visitor opens the poster page
    Then the tour saves "05b-poster"
    When Ana opens the report page
    Then the tour saves Ana's page as "05c-owner-search-plan"
    When a visitor opens the flag page
    Then the tour saves "05d-flag-form"
    When a visitor opens the list of reports
    Then the tour saves "06-list"
    When a visitor looks at the map with its places drawn
    Then the tour saves "07-map"
    When a visitor opens the contact page
    Then the tour saves "08-contact-form"
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice, sjedila je ispod klupe." to the poster
    And Ana opens the conversation from her manage page
    And Ana replies "Hvala ti! Možeš li mi reći koje je boje ogrlica?"
    And Marko opens the conversation link from his email
    And Marko replies "Nije imala ogrlicu. Ima mrlju na lijevom uhu."
    And Ana opens the manage page of her report
    Then the tour saves Ana's page as "09-manage-page"
    When Ana opens the conversation from her manage page
    Then the tour saves Ana's page as "10-conversation-owner"
    When Marko opens the conversation link from his email
    Then the tour saves Marko's page as "11-conversation-finder"
    When Marko tries to write "Slike su na www.mace-zagreb.hr" to the poster
    Then the tour saves Marko's page as "12-message-refused"
    When a visitor opens the privacy page
    Then the tour saves "13-privacy"
    When Marko opens the about page
    Then the tour saves Marko's page as "13b-about"
    When Marko opens the support page
    Then the tour saves Marko's page as "13c-support"
    When Marko opens a page that does not exist
    Then the tour saves Marko's page as "20-not-found"
    When a visitor marks Trešnjevka on the alerts page and chooses "Psi"
    Then the tour saves "17-alerts-signup"
    When Petra signs up for alerts for cats within 500 m of Trešnjevka
    Then the tour saves Petra's page as "18-alerts-check-email"
    When Petra opens the confirmation link from her email
    Then the tour saves Petra's page as "19-alerts-confirm"
    When the moderator signs in to the administration
    And the moderator opens the list of reports in the administration
    Then the tour saves the moderator's page as "14-admin-reports"

  @matching
  Scenario: Taking the screenshot of the look-alikes
    # Real photos and the real model (matching.feature); the owner's manage
    # page with two look-alikes found for her lost cat.
    Given Marko has posted a found cat report with the photo "myshinka-2.jpg"
    And Ivo has posted a spotted cat report with the photo "myshinka-3.jpg"
    And Ana has posted a lost cat report named "Myšinka" with the photo "myshinka-1.jpg"
    When Ana opens the look-alikes on the manage page of her report
    Then she sees the reports of Marko and Ivo among the look-alikes
    When Ana scrolls to the look-alikes
    Then the tour saves Ana's page as "09b-manage-lookalikes"

  Scenario: Taking the screenshots of the English pages
    # 375 px wide, the narrowest phone the design is checked at.
    When Emma opens the English form for a lost report with "Add more details" open
    Then the tour saves Emma's page as "30-en-form-lost" at 375 px wide
    When Emma posts a lost cat report named "Biscuit" on the English site
    Then the tour saves Emma's page as "31-en-report-page" at 375 px wide
    When she opens the private link from the email about her report
    Then the tour saves Emma's page as "32-en-manage-page" at 375 px wide
    When Luka writes "I think I saw your cat by the bakery." to Emma from the English report page
    Then Luka receives the link to his conversation, in English
    When Luka opens the link to his conversation from that email
    Then the tour saves Luka's page as "33-en-conversation" at 375 px wide
    When Emma opens the English privacy page
    Then the tour saves Emma's page as "34-en-privacy" at 375 px wide

  Scenario: Saving the share images
    # The images themselves, as served: a short name, a long name with
    # Croatian letters and a long area, and a found report without a name.
    Given these reports were posted:
      | poster | kind  | animal | place      | name                                                                         | area                                                                                   |
      | Luka   | lost  | cat    | Maksimir   | Čupko Ćiro Đurđević od Šalate, Ksaverske ceste i Mlinova sa žutom ogrlicom | Gornji grad, Medveščak, kod Ilice i Frankopanske ulice, uz Zrinjevac i Strossmayerov trg |
      | Ivo    | found | dog    | Jarun      |                                                                              | Jarun, kod jezera, uz biciklističku stazu prema Savi i Rukometnom centru u Novom Zagrebu |
      | Ana    | lost  | cat    | Trešnjevka | Mrkva                                                                        |                                                                                        |
    Then the tour saves the share image of "Mrkva" as "05d-share-image"
    And the tour saves the share image of "Čupko Ćiro Đurđević od Šalate, Ksaverske ceste i Mlinova sa žutom ogrlicom" as "05e-share-image-long-name"
    And the tour saves the share image of "Jarun, kod jezera, uz biciklističku stazu prema Savi i Rukometnom centru u Novom Zagrebu" as "05f-share-image-found"

  Scenario: Taking the screenshots of the vets and shelters
    # Invented places (places.feature), at phone size and at two wider sizes.
    Given the moderator has added these places:
      | name                      | kind    | hours           | checked     | note                             |
      | Probna ambulanta Zvono    | vet     | round the clock | today       | Noću se naplaćuje hitni dolazak. |
      | Izmišljena ambulanta Šapa | vet     | open now        | 3 days ago  |                                  |
      | Probna ambulanta Brk      | vet     | closed now      | 10 days ago |                                  |
      | Izmišljeno sklonište Rep  | shelter | none            | 61 days ago |                                  |
    When Marko opens the emergency page
    Then the tour saves Marko's page as "21-emergency"
    And the tour saves Marko's page as "21b-emergency-768" at 768 px wide
    And the tour saves Marko's page as "21c-emergency-1280" at 1280 px wide
    When Marko opens the page of vets and shelters
    Then the map of places shows 4 squares
    And the tour saves Marko's page as "22-vets"
    And the tour saves Marko's page as "22b-vets-768" at 768 px wide
    And the tour saves Marko's page as "22c-vets-1280" at 1280 px wide
    When Marko opens the home page
    Then the tour saves Marko's page as "01b-home-with-emergency-link"
    When the moderator opens the list of places in the administration
    Then the tour saves the moderator's page as "23-admin-places"

  Scenario: Taking the screenshots of the count of pets back home
    # Two confirmed owners say their pets are home: the threshold of this suite.
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    And Ivo has posted a lost dog report named "Rex"
    And Ivo has confirmed his email address
    When Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Ivo opens the manage page of "Rex"
    And he presses "Označi oglas kao riješen"
    And he presses "Kod kuće je"
    And Marko opens the about page
    Then the tour saves Marko's page as "13d-about-home-count"
    When Marko opens the home page
    Then the tour saves Marko's page as "01c-home-count"

  @short_expiry
  Scenario: Taking the screenshot of a reminder link's page
    # On the instance whose reminders come seconds after posting (bdd/run.py).
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana receives the first reminder
    And she opens the "home" link from the reminder
    Then the tour saves Ana's page as "15-reminder-home"
    When she opens the "still looking" link from the reminder
    Then the tour saves Ana's page as "16-reminder-still-looking"

  Scenario: Taking the screenshots of a report of an animal found dead
    When Ana opens the form for a found report
    And Ana ticks "Životinja je, nažalost, uginula"
    Then the tour saves Ana's page as "30-found-dead-form"
    When Ana posts that a cat was found dead in Trešnjevka, with a photo
    Then the tour saves Ana's page as "31-found-dead-finder-box"
    When a visitor opens the report page
    Then the tour saves "32-found-dead-folded"
    When a visitor opens "Prikaži fotografiju"
    Then the tour saves "33-found-dead-open"
    When a visitor opens the home page
    Then the tour saves "34-found-dead-card"

  Scenario: Taking the screenshots of first aid
    # From the staff's view of the drafts, under the staff band: no vet has
    # read them, so no picture may show a vet's date (firstaid.feature checks
    # the published pages without pictures).
    Given the first-aid drafts are loaded
    When the moderator signs in to the administration
    And the moderator opens the first-aid list
    Then the tour saves the moderator's page as "24-first-aid" at 375 px wide
    And the tour saves the moderator's page as "24b-first-aid-768" at 768 px wide
    And the tour saves the moderator's page as "24c-first-aid-1280" at 1280 px wide
    When the moderator opens the English first-aid list
    Then the tour saves the moderator's page as "24-first-aid-en" at 375 px wide
    And the tour saves the moderator's page as "24b-first-aid-en-768" at 768 px wide
    And the tour saves the moderator's page as "24c-first-aid-en-1280" at 1280 px wide
    When the moderator searches the first-aid list for "pas pojeo cokoladu"
    Then the tour saves the moderator's page as "25-first-aid-search" at 375 px wide
    And the tour saves the moderator's page as "25b-first-aid-search-768" at 768 px wide
    And the tour saves the moderator's page as "25c-first-aid-search-1280" at 1280 px wide
    When the moderator searches the English first-aid list for "dog ate chocolate"
    Then the tour saves the moderator's page as "25-first-aid-search-en" at 375 px wide
    And the tour saves the moderator's page as "25b-first-aid-search-en-768" at 768 px wide
    And the tour saves the moderator's page as "25c-first-aid-search-en-1280" at 1280 px wide
    When the moderator searches the first-aid list for "nogomet"
    Then the tour saves the moderator's page as "26-first-aid-nothing" at 375 px wide
    And the tour saves the moderator's page as "26b-first-aid-nothing-768" at 768 px wide
    And the tour saves the moderator's page as "26c-first-aid-nothing-1280" at 1280 px wide
    When the moderator searches the English first-aid list for "football"
    Then the tour saves the moderator's page as "26-first-aid-nothing-en" at 375 px wide
    And the tour saves the moderator's page as "26b-first-aid-nothing-en-768" at 768 px wide
    And the tour saves the moderator's page as "26c-first-aid-nothing-en-1280" at 1280 px wide
    When the moderator opens the first-aid entry "cokolada"
    Then the tour saves the moderator's page as "27-first-aid-entry" at 375 px wide
    And the tour saves the moderator's page as "27b-first-aid-entry-768" at 768 px wide
    And the tour saves the moderator's page as "27c-first-aid-entry-1280" at 1280 px wide
    When the moderator opens the English first-aid entry "cokolada"
    Then the tour saves the moderator's page as "27-first-aid-entry-en" at 375 px wide
    And the tour saves the moderator's page as "27b-first-aid-entry-en-768" at 768 px wide
    And the tour saves the moderator's page as "27c-first-aid-entry-en-1280" at 1280 px wide

  Scenario: Taking the screenshots of the food guide
    # From the suite's own test entries ("probni unos"), published as
    # compared with their sources, so the pictures show the visitors' pages
    # and their "No vet has read this" line, never a vet's date.
    Given the guide's test entries are published as compared with their sources
    When Marko opens the guide list
    Then the tour saves Marko's page as "35-guide" at 375 px wide
    And the tour saves Marko's page as "35c-guide-1280" at 1280 px wide
    When Marko opens the English guide list
    Then the tour saves Marko's page as "35-guide-en" at 375 px wide
    And the tour saves Marko's page as "35c-guide-en-1280" at 1280 px wide
    When Marko opens the guide entry "probna-cokolada"
    Then the tour saves Marko's page as "36-guide-entry" at 375 px wide
    And the tour saves Marko's page as "36c-guide-entry-1280" at 1280 px wide
    When Marko opens the English guide entry "probna-cokolada"
    Then the tour saves Marko's page as "36-guide-entry-en" at 375 px wide
    And the tour saves Marko's page as "36c-guide-entry-en-1280" at 1280 px wide
