Feature: The site in English, from posting to "back home"
  An English reader can do everything under /en/: post, open the emailed
  link, follow the search plan, write and answer messages and end the
  report, and every page and email they get is English. What is Croatian
  on purpose on an English page (the Croatian share set, the switch to
  Croatian) is marked lang="hr". Emma's browser
  prefers English. The reports here are posted in Maksimir, whose district
  name has no Croatian letters, and their own text has none either, so a
  Croatian letter on an English page or in an English email is the site's
  own words (docs/DECISIONS.md, "Croatian and English").

  Scenario: Emma loses her cat, hears from a finder and marks it home, all in English
    When Emma posts a lost cat report named "Biscuit" on the English site
    Then Emma is on the English page of her published report
    When she opens the private link from the email about her report
    Then Emma is on the English manage page of her report
    And her manage page shows today's part of the search plan, in English
    When Luka writes "I think I saw your cat by the bakery." to Emma from the English report page
    Then Luka receives the link to his conversation, in English
    When Luka opens the link to his conversation from that email
    Then Emma receives the email about a new message, in English, containing "I think I saw your cat by the bakery."
    When Emma replies "Thank you! Which bakery?" from that email
    Then Luka receives the email about a new message, in English, containing "Thank you! Which bakery?"
    When Luka replies "The one on the corner of the park." from that email
    Then Emma receives the email about a new message, in English, containing "The one on the corner of the park."
    When Emma marks her pet as home on the English manage page
    Then the English report page says "Biscuit is home"
    And every English page anyone saw in this scenario is in English
    And every email Emma and Luka received is in English

  Scenario: A Croatian finder writes to an English owner, and each reads their own language
    When Emma posts a lost cat report named "Biscuit" on the English site
    And she opens the private link from the email about her report
    And Marko writes "Vidio sam tvoju macu kod parka." to Emma from the Croatian report page
    Then Marko receives the link to his conversation, in Croatian
    When Marko opens the conversation from that email
    Then Emma receives the email about a new message, in English, containing "Vidio sam tvoju macu kod parka."
    When Emma replies "Thank you, where exactly?" from that email
    Then Marko receives the email about a new message, in Croatian
    When Marko opens the conversation from that email
    Then every page Marko saw is in Croatian
    And every English page anyone saw in this scenario is in English
    And every email Emma received is in English

  Scenario: Every English page a visitor can reach, and the error pages, are in English
    # A place is published, so the pages of vets and shelters exist (places.feature);
    # like the reports, its name and address have no Croatian letters.
    Given Emma has posted these reports on the English site:
      | kind    | animal | name    |
      | lost    | cat    | Biscuit |
      | found   | dog    |         |
      | spotted | cat    |         |
    And all the first-aid drafts are published as compared with their sources
    And the guide's test entries are published as compared with their sources
    And the moderator has added these places:
      | name            | address                   | hours           |
      | Test Vet Clinic | 1 Invented Street, Zagreb | round the clock |
    When a visitor whose browser prefers English follows every link of the English site from its home page
    Then the crawl reached the English home page, list, map, the three forms, alerts, "send me my links", about, support, privacy, the vets and the emergency page, each report's page and pictures, and the lost report's poster
    And the crawl reached the English first-aid list and every first-aid entry
    And the crawl reached the English guide list and every guide entry
    And every page the crawl reached is in English
    And the English map marks lost, found and spotted reports with the letters "L", "F" and "S"
    And the English "page not found", "no access" and "form expired" pages are in English
    When Emma posts a found cat report on the English site whose text asks for money
    Then the English page of that report says it is being checked, in English
