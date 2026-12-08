Feature: A report of an animal found or seen no longer alive
  Someone finds or sees a dead cat or dog while an owner may still be
  putting up posters. Found and spotted reports have one tick in plain
  sight, off by default: "Životinja je, nažalost, uginula". Such a report
  says so plainly wherever it is named ("Pronađena uginula mačka", "Cat
  found dead"), with a grey chip, never the green "Pronađena". Its photos
  are optional and appear only on its own page, folded behind one press:
  no card, map popup, share picture, link preview or poster shows them, and
  it has no poster. The finder gets three plain lines in "Što sada?". The
  owner of a lost pet can end the report with "Ljubimac je pronađen, ali
  više nije živ": said quietly, and never counted among pets back home.

  Scenario: Only the found and spotted forms have the tick, and it is not ticked
    When Petra opens the form for a found report
    Then the form offers "Životinja je, nažalost, uginula", not ticked
    And the tick comes after the animal and its colours, before "Dodaj više detalja"
    When Petra opens the form for a spotted report
    Then the form offers "Životinja je, nažalost, uginula", not ticked
    And the tick comes after the animal and its colours, before "Dodaj više detalja"
    When Petra opens the form for a lost report
    Then the form has no "Životinja je, nažalost, uginula" tick

  Scenario: A found cat no longer alive is posted without a photo and named plainly, with a grey chip
    When Ana posts that a cat was found dead in Trešnjevka, without a photo
    Then the report is titled "Pronađena uginula mačka"
    And its card on the home page and in the list shows no photo and a grey "Uginula" chip
    And Ana sees "Ako ima ogrlicu ili pločicu, zapiši što na njoj piše."
    And Ana sees "Ostavi oglas otvorenim: vlasnik možda još traži."

  Scenario: A dog seen no longer alive is named so
    When Ivo posts that a dog was seen dead in Maksimir
    Then the report is titled "Viđen uginuli pas"
    And its card on the home page and in the list shows no photo and a grey "Uginuo" chip

  Scenario: The photo stays folded on the report page and nowhere else
    When Ana posts that a cat was found dead in Trešnjevka, with a photo
    Then the report page keeps its photo folded under "Prikaži fotografiju", warning first "Fotografija može biti uznemirujuća. Može pomoći vlasniku da prepozna svog ljubimca."
    When a visitor opens "Prikaži fotografiju"
    Then the photo is shown, and the fold offers "Sakrij fotografiju"
    And its card on the home page and in the list shows no photo and a grey "Uginula" chip
    And the map gives its place no photo
    And none of its pictures carries the photo, the link preview's included
    And the report offers no poster, and its poster address answers 404

  Scenario: Unticking it on the edit page makes an ordinary found report again
    When Ana posts that a cat was found dead in Trešnjevka, with a photo
    Then the edit page has the tick after the colours and before the description
    When Ana unticks "Životinja je, nažalost, uginula" on the edit page
    Then the report is titled "Pronađena mačka"
    And the report page shows its photo unfolded
    And the report offers its poster again

  Scenario Outline: Ticked, a found report needs no photo, <how>
    Given Petra uses a browser <how>
    When Petra opens the form for a found report
    And she fills in a complete found report without a photo
    And she ticks "Životinja je, nažalost, uginula"
    And she publishes the report
    Then the report is titled "Pronađena uginula mačka"

    Examples:
      | how                |
      | with JavaScript    |
      | without JavaScript |

  Scenario: Ticked, the photo heading of a found report drops its star
    When Petra opens the form for a found report
    Then the photo heading reads "Dodaj od 1 do 6 fotografija" and is marked required
    When she ticks "Životinja je, nažalost, uginula"
    Then the photo heading reads "Dodaj do 6 fotografija (nije obavezno)" and is not marked required

  Scenario Outline: Not ticked, a found report still needs its photo, <how>
    Given Petra uses a browser <how>
    When Petra opens the form for a found report
    And she fills in a complete found report without a photo
    And she publishes the report
    Then the report is not published
    And the list of errors at the top reads:
      | error                          |
      | Dodaj barem jednu fotografiju. |

    Examples:
      | how                |
      | with JavaScript    |
      | without JavaScript |

  Scenario: The English page says it plainly too
    When Ana posts that a cat was found dead in Trešnjevka, without a photo
    And Emma opens the English report page
    Then the English report page is titled "Cat found dead"

  Scenario: An alert says it in the item's own line, and its subject does not shout it
    Given Ivo gets alerts for cats within 1 km of Trešnjevka
    When Ana posts that a cat was found dead in Trešnjevka, without a photo
    Then Ivo receives an alert about "Pronađena uginula mačka"
    And the email's subject says "Pronađena uginula mačka" without capitals or an exclamation

  Scenario: An English alert says it in English
    When Emma asks on the English site for alerts for cats within 1 km of Maksimir
    Then Emma receives the email to confirm her alerts, in English
    When she confirms her alerts from that email
    And Ana posts that a cat was found dead in Maksimir, without a photo
    Then Emma receives an alert about that report, in English
    And the email says "Cat found dead"

  Scenario: The owner of a lost pet hears it gently, and never that it is her pet
    Given Petra has posted a lost cat report named "Mrkva" in Trešnjevka, asking to hear about finds nearby
    And Petra has opened the private link to "Mrkva"
    When Ana posts that a cat was found dead in Trešnjevka, without a photo
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    And the email says "Žao nam je što ti ovo moramo reći: životinja iz ovog oglasa više nije živa."
    And the email says "Pronađena uginula mačka"
    And the email says "Znamo samo da je oglas iz tvoje blizine, ne i radi li se o istoj životinji."
    And the email does not say "to je tvoj ljubimac"

  Scenario: An owner says her pet was found no longer alive; it is said quietly and not counted as home
    Given Ana has posted a lost cat report named "Mrkva"
    And Ana has confirmed her email address
    And Ivo has posted a lost dog report named "Rex"
    And Ivo has confirmed his email address
    When Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Ljubimac više nije živ"
    Then the report page of "Mrkva" says quietly "Mrkva je pronađena, ali više nije živa."
    When Ivo opens the manage page of "Rex"
    And he presses "Označi oglas kao riješen"
    And he presses "Kod kuće je"
    # The threshold of this suite is two: counted, "Mrkva" would make it two.
    Then neither the about page nor the home page counts pets back home

  Scenario: The advice about it assumes no living animal, on the report page and in the conversation
    When Ana posts that a cat was found dead in Trešnjevka, with a photo
    And Marko opens the report page
    Then Marko sees "Nikad nikome ne plaćaj za vijesti o svom ljubimcu, bez obzira na razlog."
    And Marko sees "Nikad nikome ne šalji kod koji ti stigne SMS-om"
    And Marko does not see "Zatraži novu fotografiju životinje"
    And Marko does not see "plaćaj da ti vrati"
    And Marko does not see "Usporedi fotografije"
    When Marko writes "Mislim da je ovo moja mačka." to the poster
    And Marko opens the conversation link from his email
    Then Marko sees "Nikad nikome ne plaćaj za vijesti o svom ljubimcu, bez obzira na razlog."
    And Marko does not see "Zatraži novu fotografiju životinje"

  Scenario: The share block says sharing helps the owner know sooner, wherever it is shown
    When Ana posts that a cat was found dead in Trešnjevka, without a photo
    Then Ana sees "Što više susjeda ovo vidi, to će vlasnik prije saznati."
    And Ana does not see "to su veće šanse"
    When Ana opens the manage page of her report
    Then Ana sees "Što više susjeda ovo vidi, to će vlasnik prije saznati."
    And Ana does not see "to su veće šanse"
    When Marko opens the report page
    Then Marko sees "Što više susjeda ovo vidi, to će vlasnik prije saznati."
    And Marko does not see "to su veće šanse"
    When Emma opens the English report page
    Then Emma sees "The more neighbours see this, the sooner the owner will know."
    And Emma does not see "the better the chances"
