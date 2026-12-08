Feature: Being found by search engines, and the count of pets back home
  Being found is what an active report is for, so its page is open to
  search engines and listed in /sitemap.xml. Nothing else of a report is:
  a resolved or expired report's page asks search engines not to index it,
  and hidden and checked reports answer 404. Every page that is not for
  search engines (manage pages, conversations, pages behind a private
  link, answers to forms, a filtered list) sends "X-Robots-Tag: noindex".
  robots.txt names the sitemap and keeps crawlers only out of the
  administration: a page a crawler may not read never shows it its noindex.

  The about and home pages say how many pets their owners marked home,
  from HOME_COUNT_SHOWN_FROM on (2 in this suite). It counts lost and found
  reports ended with "Kod kuće je" by a poster with a confirmed address,
  that moderation never hid, once each.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: The sitemap lists the site's pages and an active report, and robots.txt names it
    Then the sitemap lists these pages:
      | address           |
      | /                 |
      | /oglasi/          |
      | /oglasi/karta/    |
      | /prijava/nestao/  |
      | /prijava/pronaden/|
      | /prijava/viden/   |
      | /obavijesti/      |
      | /o-nama/          |
      | /privatnost/      |
    And the sitemap lists the report "Mrkva"
    And the robots file names the sitemap and keeps crawlers out of the administration
    And search engines may index the report page of "Mrkva"
    And search engines may index the list of reports, but not a filtered one
    And search engines are asked not to index Ana's manage page

  Scenario: A resolved report leaves the sitemap and asks not to be indexed
    When Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    Then the sitemap does not list the report "Mrkva"
    And search engines are asked not to index the report page of "Mrkva"

  Scenario: A hidden report is not in the sitemap
    When the moderator signs in to the administration
    And he hides the report "Mrkva"
    Then the sitemap does not list the report "Mrkva"

  Scenario: A report being checked is not in the sitemap
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then the report "Mrkva" is not public
    And the sitemap does not list the report "Mrkva"

  @short_expiry
  Scenario: An expired report leaves the sitemap and asks not to be indexed
    # This scenario runs on an instance whose reports stay active for about 26 seconds.
    Then the sitemap lists the report "Mrkva"
    When the report's active period has passed
    Then a visitor sees the report has expired
    And the sitemap does not list the report "Mrkva"
    And search engines are asked not to index the report page of "Mrkva"

  Scenario: Two confirmed owners say their pets are home and the pages say 2
    Given Ana has confirmed her email address
    And Ivo has posted a lost dog report named "Rex"
    And Ivo has confirmed his email address
    When Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    # One is under the threshold of this suite: nothing is said yet.
    Then neither the about page nor the home page counts pets back home
    When Ivo opens the manage page of "Rex"
    And he presses "Označi oglas kao riješen"
    And he presses "Kod kuće je"
    Then the about page says "Dosad su se kući vratila 2 ljubimca, kako su javili vlasnici kad su zatvorili oglase."
    And the home page says "Dosad su se kući vratila 2 ljubimca"

  Scenario: An owner who never confirmed the address is not counted
    Given Ana has confirmed her email address
    And Ivo has posted a lost dog report named "Rex"
    And Marko has posted a lost cat report named "Crnka"
    And Marko has confirmed his email address
    When Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Ivo opens the manage page of "Rex"
    And he presses "Označi oglas kao riješen"
    And he presses "Kod kuće je"
    Then neither the about page nor the home page counts pets back home
    When Marko opens the manage page of "Crnka"
    And he presses "Označi oglas kao riješen"
    And he presses "Kod kuće je"
    Then the about page says "Dosad su se kući vratila 2 ljubimca"

  Scenario: A report made active again, or hidden by a moderator, leaves the count
    Given Ana has confirmed her email address
    And Ivo has posted a lost dog report named "Rex"
    And Ivo has confirmed his email address
    When Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And Ivo opens the manage page of "Rex"
    And he presses "Označi oglas kao riješen"
    And he presses "Kod kuće je"
    Then the about page says "Dosad su se kući vratila 2 ljubimca"
    When Ana opens the manage page of "Mrkva"
    And she presses "Ponovno aktiviraj oglas"
    Then neither the about page nor the home page counts pets back home
    When Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    Then the about page says "Dosad su se kući vratila 2 ljubimca"
    When the moderator signs in to the administration
    And he hides the report "Rex"
    Then neither the about page nor the home page counts pets back home
