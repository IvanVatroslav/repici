Feature: About the site, and supporting it
  The about page says what the site is for and, in its owner's own words,
  why it exists and that it is not there to make money; promises that what
  it takes to get a pet home stays free and without ads, says that a
  private person runs it and where to write. The support page, for donations towards the running
  costs, exists only where donations are set up: bdd/run.py sets them up
  with made-up values on the main instance and not on the second one, where
  the support address is the ordinary "not found" page and nothing links to
  it.

  Marko is a visitor in these scenarios.

  Scenario: The footer leads to the about page, which makes the promise
    When Marko opens the home page
    And he follows "O nama" in the footer
    Then he sees the heading "O nama"
    And Marko's page has one lavender tile, and it says "Besplatno, i tako ostaje"
    And Marko sees "Sve što treba da se ljubimac vrati kući besplatno je i ostaje besplatno"
    And Marko sees "Bez reklama."
    And Marko sees "Ništa od gore navedenog neće se naplaćivati."
    And Marko sees "Gradim je i vodim kao privatna osoba."
    And Marko's page links "kontakt@bdd.example.test" as an email address
    And nothing on Marko's page is a filled button

  Scenario: The about page says why the site exists and that it is not there to make money
    When Marko opens the about page
    Then Marko sees "Ovu stranicu gradim iz jedne želje: pomoći životinjama što više mogu. Ne namjeravam na njoj zarađivati."
    And Marko sees "Iza stranice nema ni tvrtke ni udruge. Gradim je i vodim kao privatna osoba."
    And Marko sees "Stranica košta: poslužitelj, domena i slanje e-mailova. To plaćam iz svog džepa."
    And Marko sees "Ako stranica jednog dana naraste toliko da to više ne mogu, zamolit ću za donacije ili potražiti drugi način da se plate poslužitelji. Zarada nije cilj."
    When Marko opens the English about page
    Then Marko sees "I build this site out of one wish: to help animals as much as I can. I do not intend to make money from it."
    And Marko sees "There is no company and no association behind the site. I build and run it as a private person."
    And Marko sees "Running the site costs money: a server, a domain and sending email. I pay for them myself."
    And Marko sees "If the site ever grows so much that I cannot, I will ask for donations or find another way to pay for the servers. Making money is not the aim."

  Scenario: Where donations are set up, the footer and the about page lead to the support page
    When Marko opens the home page
    And he follows "Podrži stranicu" in the footer
    Then he sees the heading "Podrži stranicu"
    When Marko opens the about page
    And he follows "kako podržati stranicu"
    Then he sees the heading "Podrži stranicu"

  Scenario: The support page says it is no charity, where the money goes and how to give
    When Marko opens the support page
    Then he sees the notice "Stranica nije registrirana humanitarna organizacija ni udruga."
    And he sees the notice "Donacija ide osobi koja vodi stranicu."
    And he sees the notice "Za donaciju ne dobivaš potvrdu za porezne svrhe."
    And Marko sees "Donacije plaćaju samo poslužitelj, domenu i slanje e-mailova."
    And Marko does not see "vrijeme osobe"
    And Marko sees "Donacijom ne kupuješ ništa"
    And the one filled button on Marko's page is "Doniraj"
    And "Doniraj" on Marko's page opens "https://example.org/repici/doniraj", named "example.org" under it
    And Marko's page gives the recipient "Ivo Izmišljeni" and the IBAN "LT52 9999 9000 0000 4242"
    And Marko sees "Nikad ne tražimo novac u poruci, e-mailu ni oglasu."
    When Marko opens the English support page
    Then Marko sees "Donations pay only for the server, the domain and sending email."
    And Marko does not see "the time of the person"

  Scenario: Where donations are not set up, the support page does not exist and nothing links to it
    Then the support page does not exist where donations are not set up
    When Marko opens the home page where donations are not set up
    Then nothing on Marko's page leads to the support page or mentions donations
    When Marko opens the about page where donations are not set up
    Then he sees the heading "O nama"
    And nothing on Marko's page leads to the support page or mentions donations, apart from the owner's "zamolit ću za donacije"

  Scenario: "Kopiraj IBAN" stands under the number at every width
    When Marko checks that "Kopiraj IBAN stands 8 px under the number" on the support page at 320, 375, 768 and 1280 px, in Croatian and in English
    Then nothing breaks it
