Feature: Emails in the reader's language
  Every email to a visitor is in the language they use: the language of the
  page where an owner posted or last saved the edit page, of the page where
  an alert was asked for or a message was written, and for "send me my
  links" of the page the form was sent from. An English email's links are
  /en/ addresses that open the English pages; a Croatian email does not
  change. Emma reads the site in English. The reports here have no Croatian
  letters in their own text, so neither has an English email (the site's
  name aside).

  Scenario: An owner who posts in English gets her private link in English, and it opens the English manage page
    When Emma posts a lost cat report named "Biscuit" on the English site
    Then Emma receives the email with the private link to her report, in English
    When she opens the private link from that email
    Then she is on the English manage page of her report

  Scenario: An owner who posts in Croatian gets her private link in Croatian, with no English address
    Given Ana has posted a lost cat report named "Mrkva"
    Then Ana receives the email with the private link to her report, in Croatian

  Scenario: Alerts asked for on the English site come in English, and their stop link works
    When Emma asks on the English site for alerts for cats within 1 km of Maksimir
    Then Emma receives the email to confirm her alerts, in English
    When she confirms her alerts from that email
    And Ana posts a found cat report in Maksimir
    Then Emma receives an alert about that report, in English
    When she stops the alerts with the link from that email
    Then the English page says the alerts are stopped

  @short_expiry
  Scenario: The reminder to an owner who posted in English is in English, and its links open English pages
    When Emma posts a lost cat report named "Biscuit" on the English site
    And she opens the private link from the email about her report
    Then Emma receives the first reminder, in English
    And its "still looking" link opens an English page

  Scenario: "Send me my links" sent from the English form comes in English
    Given Ana has posted a lost cat report named "Mrkva"
    When Ana asks for her links on the English site
    Then Ana receives her links, in English
    When she opens the link to her report from that email
    Then she is on the English manage page of her report

  Scenario: A Croatian owner and an English finder each get the conversation's emails in their own language
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Emma writes "I think I saw your cat near the park." to Ana from the English report page
    Then Emma receives the link to her conversation, in English
    And Ana receives the email about a new message, in Croatian
    When Emma opens the link to her conversation from that email
    And Ana replies "Thank you, where exactly?" from the link in her email
    Then Emma receives the email about a new message, in English, containing "Thank you, where exactly?"

  Scenario: The email about finds nearby comes in the language the owner posted in, and its stop link works
    When Emma posts a lost cat report named "Biscuit" on the English site, asking to hear about finds nearby
    And she opens the private link from the email about her report
    And Ana posts a found cat report in Maksimir
    Then Emma receives the email about finds nearby, in English
    When she stops the emails about finds nearby with the link from that email
    Then the English page says the emails are stopped

  Scenario: An owner who saved the edit page in English gets later emails in English
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    When Ana saves the edit page of her report on the English site
    And Marko writes "I saw her near the market." to Ana from the Croatian report page
    Then Ana receives the email about a new message, in English, containing "I saw her near the market."
    And Marko receives the link to his conversation, in Croatian
