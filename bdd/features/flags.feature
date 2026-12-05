Feature: Telling the moderators about a suspicious report
  Every report page has a quiet link "Sumnjiv oglas? Javi nam". A visitor
  picks a reason and may add a few words; nobody asks who they are. When
  visitors on three different connections flag one report, it goes off the
  public pages until a moderator has decided. A moderator can hide it for
  good, or keep it; a report a moderator kept is not taken down by flags
  again. The test instance allows 3 flags per connection and day, and flags
  alone take at most 2 reports an hour off the public pages (bdd/run.py).
  People in these scenarios share one connection unless a step says they are
  on connections of their own.

  Background:
    Given Ana has posted a lost cat report named "Mrkva"

  Scenario: A visitor flags a report and the moderator sees why
    When Marko flags the report as "Prijevara ili traženje novca" and adds "Traži 50 eura za povrat."
    Then Marko is thanked for the flag
    # The thank-you page does not tell an attacker how many flags take a report down.
    And Marko sees "Moderator će pogledati oglas."
    And Marko does not see "Ako nam više ljudi javi"
    And a visitor sees the report is still active
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    Then he sees 1 flag in the list
    And the flag gives the reason "Prijevara ili traženje novca" and the text "Traži 50 eura za povrat."
    When he opens the report "Mrkva" in the administration
    Then he sees "Traži 50 eura za povrat."

  Scenario: A flag needs a reason
    When Marko sends the flag form without choosing a reason
    Then Marko is told "Odaberi što nije u redu s oglasom."
    And the list of errors at the top has the focus
    And the list of errors at the top reads:
      | error                              |
      | Odaberi što nije u redu s oglasom. |
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    Then he sees 0 flags in the list

  Scenario: The poster is not offered to flag their own report
    When Ana opens the report page
    Then Ana does not see "Sumnjiv oglas? Javi nam"

  Scenario: A second flag from the same connection changes nothing and says nothing
    When Marko flags the report as "Prijevara ili traženje novca"
    And Marko flags the report as "Uvredljiv ili lažan sadržaj"
    Then Marko is thanked for the flag
    When Ivo flags the report as "Nije oglas o životinji"
    Then Ivo is thanked for the flag
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    Then he sees 1 flag in the list
    And the flag gives the reason "Prijevara ili traženje novca" and the text ""

  Scenario: Two connections are not enough to take a report down
    When Marko and Ivo each flag the report from a connection of their own
    Then a visitor sees the report is still active
    And the report is in the list that includes resolved and expired reports

  Scenario: The short address on a poster of a report being checked says it is being checked
    # Posters and share images print the short address. A neighbour who
    # types it must not read "removed" and stop looking.
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then the report's short address says it is being checked and shows nothing of the report
    And the report's whole code typed as a short address says the same
    # Only the printed six letters and the whole id (the QR code) say so: any
    # other length would let the id be walked letter by letter.
    And the start of the report's id typed as a short address answers:
      | letters | case    | answer        |
      | 6       | capital | being checked |
      | 6       | small   | being checked |
      | 10      | capital | being checked |
      | 10      | small   | being checked |
      | 4       | small   | not found     |
      | 5       | capital | not found     |
      | 7       | small   | not found     |
      | 9       | capital | not found     |

  Scenario: One IPv6 /48 counts as one network, however many /56s and /64s it uses
    # A provider may give one customer a whole /48; a tester took five
    # reports down from one /48 in about a second on 5 December 2026.
    When Marko, Ivo and Petra each flag the report from another /56 of one IPv6 /48
    Then the report is in the list that includes resolved and expired reports

  @small_limits
  Scenario: Flags alone take only a few reports an hour off the public pages
    # Past the ceiling flags are still kept and listed for the moderators,
    # but they take nothing more down until the hour has passed.
    Given Ana has posted a lost cat report named "Crnka"
    And Ana has posted a lost cat report named "Pahulja"
    When Marko, Ivo and Petra each flag the report "Mrkva" from a connection of their own
    And Marko, Ivo and Petra each flag the report "Crnka" from a connection of their own
    And Marko, Ivo and Petra each flag the report "Pahulja" from a connection of their own
    Then the report "Mrkva" is not public
    And the report "Crnka" is not public
    And the report "Pahulja" is public
    When the moderator signs in to the administration
    Then the front page of the administration says "Oglasi s dojavama koje čekaju odluku: 3"
    When he opens the flags waiting for a decision
    Then he sees 9 flags in the list

  @small_limits
  Scenario: A report checked again after its reactivation does not use up the hour's flag holds
    # The site's own hold, like the ones for a copied photo or money wording.
    When Marko flags the report as "Prijevara ili traženje novca"
    And Ana opens the manage page of "Mrkva"
    And she presses "Označi oglas kao riješen"
    And she presses "Kod kuće je"
    And she presses "Ipak nije kod kuće: ponovno aktiviraj oglas"
    Then she is told "Ovaj oglas smo već provjeravali, pa ga provjeravamo ponovno prije nego što ga drugi vide."
    Given Ana has posted a lost cat report named "Crnka"
    And Ana has posted a lost cat report named "Pahulja"
    When Marko, Ivo and Petra each flag the report "Crnka" from a connection of their own
    And Marko, Ivo and Petra each flag the report "Pahulja" from a connection of their own
    Then the report "Mrkva" is not public
    And the report "Crnka" is not public
    And the report "Pahulja" is not public

  Scenario: Flags from three connections take the report off the public pages until a moderator decides
    # The image is drawn (and kept in the app's memory) before the flags.
    When a visitor downloads the report's share image
    Then it is a picture of 1080 by 1350 pixels
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then Petra is thanked for the flag
    And the report's public page says it is being checked and shows nothing of the report
    And the report's share image is no longer served
    And the report is in no list, not even the one with resolved and expired reports
    And the report is not in the map data
    And Ana's manage page says "Na provjeri"
    And Ana's manage page says "Provjeravamo ovaj oglas jer ga je više posjetitelja označilo kao sumnjiv."
    And Ana's manage page says "Oglas nije obrisan i pogledat ćemo ga što prije. Misliš da je greška? Javi nam na kontakt@bdd.example.test."
    # What is true only of an active report is not said while it is off the site.
    And Ana's manage page does not say "Ljudi ti mogu pisati preko obrasca na stranici oglasa."
    And Ana's manage page does not say "Potvrdi svoju e-mail adresu"

  Scenario: The owner is told by email when the report is being checked, and again when the moderator keeps it
    Given Ana has confirmed her email address
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then Ana receives an email "Provjeravamo tvoj oglas" containing "Mrkva"
    And Ana receives an email "Provjeravamo tvoj oglas" containing "Dok ga moderator ne pregleda, drugi ga ne vide."
    And that email does not contain "Prijevara"
    And that email does not contain "posjetitelj"
    And Ana receives an email "Provjeravamo tvoj oglas" containing "Misliš da je greška? Javi nam na kontakt@bdd.example.test."
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    Then Ana receives an email "Tvoj oglas je opet na stranici" containing "i on je opet na stranici"

  Scenario: The owner is told by email when a moderator hides the report
    Given Ana has confirmed her email address
    And Marko flags the report as "Prijevara ili traženje novca"
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he hides the reports of all the listed flags
    Then Ana receives an email "Moderator je sakrio tvoj oglas" containing "Misliš da je greška? Javi nam na kontakt@bdd.example.test."
    And Ana has received no email "Provjeravamo tvoj oglas"

  Scenario: An owner who has not confirmed her address is not emailed about the check
    # The address may be somebody else's, typed by whoever posted the report.
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then Ana has received no email "Provjeravamo tvoj oglas"

  Scenario: A report that is being checked is also off the poster, the contact form and the flag form
    Given Marko, Ivo and Petra each flag the report from a connection of their own
    Then the report's poster page no longer exists
    And the report's contact form no longer exists
    And the report's flag form no longer exists

  Scenario: An owner whose pet came home can say so while the report is being checked, and it stays off public pages
    Given Marko, Ivo and Petra each flag the report from a connection of their own
    When Ana marks "Mrkva" as resolved while it is being checked
    Then Ana is told "Hvala što si javio/la. Oglas još provjeravamo, pa se neće prikazivati dok provjera ne završi."
    And Ana's manage page says "Na provjeri"
    And Ana's manage page says "Označio/la si oglas kao riješen i to smo zabilježili."
    And Ana's manage page says "Provjeravamo ovaj oglas jer ga je više posjetitelja označilo kao sumnjiv."
    And Ana's manage page offers no way to mark the report resolved
    And the report's public page says it is being checked and shows nothing of the report
    And the report's share image is no longer served
    And the report's poster page no longer exists
    And the report is in no list, not even the one with resolved and expired reports
    And the report is not in the map data

  Scenario: A report its owner marked resolved while it was being checked is resolved once the moderator keeps it
    Given Ana has confirmed her email address
    And Marko, Ivo and Petra each flag the report from a connection of their own
    When Ana marks "Mrkva" as resolved while it is being checked
    And the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    Then he is told "Dojave su odbačene. Vraćeno oglasa na stranicu: 1."
    And a visitor sees the report is resolved
    And Ana receives an email "Tvoj oglas je opet na stranici" containing "Na stranici piše da je tvoj ljubimac kod kuće, kako si nam javio/la."

  Scenario: A report its owner closed while it was being checked says only that it is closed once the moderator keeps it
    Given Ana has confirmed her email address
    And Marko, Ivo and Petra each flag the report from a connection of their own
    When Ana closes "Mrkva" without saying it is home while it is being checked
    And the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    And Luka opens the report page
    Then Luka sees "Ovaj oglas je zatvoren."
    And Ana receives an email "Tvoj oglas je opet na stranici" containing "Na stranici piše da je oglas zatvoren, kako si nam javio/la."
    And that email does not contain "kod kuće"

  Scenario: A report kept while it was ended is checked again when its owner makes it active
    # The moderator kept a report that said "home": that check never saw it
    # active, and a kept report is not taken down by flags again.
    Given Ana has confirmed her email address
    And Marko, Ivo and Petra each flag the report from a connection of their own
    When Ana marks "Mrkva" as resolved while it is being checked
    And the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    Then a visitor sees the report is resolved
    When Ana opens the manage page of "Mrkva"
    And she presses "Ipak nije kod kuće: ponovno aktiviraj oglas"
    Then she is told "Ovaj oglas smo već provjeravali, pa ga provjeravamo ponovno prije nego što ga drugi vide."
    And the report's public page says it is being checked and shows nothing of the report
    When the moderator opens the flags waiting for a decision
    Then he sees 1 flag in the list
    And the flag gives the reason "Ponovno aktiviran nakon provjere"
    When he keeps the reports of all the listed flags
    Then a visitor sees the report is still active

  Scenario: A report held for a copied photo and closed by its poster is checked again when it is made active
    Given Ivo has posted a lost cat report named "Crnka"
    When Marko posts a found cat report with the photo of "Mrkva" in Jarun
    And Marko closes "Jarun" without saying it is home while it is being checked
    And the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    Then the report "Jarun" is public
    When Marko opens the manage page of "Jarun"
    And he presses "Ponovno aktiviraj oglas"
    Then the report "Jarun" is not public

  Scenario: A report the moderator kept stays up when it is flagged again
    Given Marko, Ivo and Petra each flag the report from a connection of their own
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    Then he is told "Dojave su odbačene. Vraćeno oglasa na stranicu: 1."
    And a visitor sees the report is still active
    And the report is in the list that includes resolved and expired reports
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then a visitor sees the report is still active
    When the moderator opens the flags waiting for a decision
    Then he sees 3 flags in the list

  Scenario: Saving "Aktivan" on the report's own page keeps a report that was being checked
    Given Ana has confirmed her email address
    And Marko, Ivo and Petra each flag the report from a connection of their own
    When the moderator signs in to the administration
    And the moderator sets the status of the report to "Aktivan" on the report's own page
    Then a visitor sees the report is still active
    # The same decision as the list's action, so the same email.
    And Ana receives an email "Tvoj oglas je opet na stranici" containing "i on je opet na stranici"
    When the moderator opens the flags waiting for a decision
    Then he sees 0 flags in the list
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then a visitor sees the report is still active
    When the moderator opens the flags waiting for a decision
    Then he sees 3 flags in the list

  Scenario: Saving "Aktivan" on the page of a report its owner marked resolved while it was being checked makes it resolved
    Given Marko, Ivo and Petra each flag the report from a connection of their own
    When Ana marks "Mrkva" as resolved while it is being checked
    And the moderator signs in to the administration
    And the moderator sets the status of the report to "Aktivan" on the report's own page
    Then he is told "Vlasnik ga je bio označio kao riješen, pa je sada riješen."
    And a visitor sees the report is resolved

  Scenario: Hiding from the list of flags asks first, and going back changes nothing
    Given Marko flags the report as "Prijevara ili traženje novca"
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he runs the hide action on all the listed flags
    Then he is asked "Sakriti ove oglase?" about the report "Mrkva"
    When he answers "Ne, vrati me natrag"
    Then a visitor sees the report is still active
    When the moderator opens the flags waiting for a decision
    Then he sees 1 flag in the list

  Scenario: The moderator hides a flagged report for good
    Given Marko flags the report as "Prijevara ili traženje novca" and adds "Slika je ukradena s drugog oglasa."
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he hides the reports of all the listed flags
    Then he is told "Sakriveno oglasa: 1."
    And the report's public page no longer exists
    And Ana's manage page says "Moderator je sakrio ovaj oglas. Drugima nije vidljiv. I dalje ga možeš obrisati. Misliš da je greška? Javi nam na kontakt@bdd.example.test."
    And Ana's manage page does not say "Ljudi ti mogu pisati preko obrasca na stranici oglasa."
    When the moderator opens the flags waiting for a decision
    Then he sees 0 flags in the list

  @small_limits
  Scenario: One connection can flag only a few reports a day, and the refusal names no report
    Given Ana has posted a lost cat report named "Crnka"
    And Ana has posted a lost cat report named "Pahulja"
    And Ana has posted a lost cat report named "Tigar"
    When Marko flags the report "Mrkva" as "Nije oglas o životinji"
    And Marko flags the report "Crnka" as "Nije oglas o životinji"
    And Marko flags the report "Pahulja" as "Nije oglas o životinji"
    And Marko flags the report "Tigar" as "Nije oglas o životinji"
    Then Marko is told "Previše dojava s ove mreže ili uređaja"
    And Marko does not see "Tigar"
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    Then he sees 3 flags in the list

  Scenario: Flags are deleted once their report has ended
    Given Ana has posted a lost cat report named "Crnka"
    And Marko flags the report "Mrkva" as "Uvredljiv ili lažan sadržaj"
    And Marko flags the report "Crnka" as "Uvredljiv ili lažan sadržaj"
    When Ana marks "Mrkva" as resolved
    And the daily clean-up runs with flags kept for 0 days after a report ends
    And the moderator signs in to the administration
    And he opens the flags in every state
    Then he sees 1 flag in the list
    And the flag is about the report "Crnka"

  Scenario: A report nobody decided on is hidden once its flags are deleted
    # Being checked does not stop the clock: the report ended when it went
    # off the public pages. Without its flags the moderators' list would
    # never show it again, so it is hidden, not put back.
    Given Marko, Ivo and Petra each flag the report from a connection of their own
    When the daily clean-up runs with flags kept for 0 days after a report ends
    And the moderator signs in to the administration
    And he opens the flags in every state
    Then he sees 0 flags in the list
    And the report's public page no longer exists
    And Ana's manage page says "Moderator je sakrio ovaj oglas. Drugima nije vidljiv. I dalje ga možeš obrisati."

  Scenario: A report its owner marked resolved while nobody decided on it is hidden too once its flags are deleted
    Given Marko, Ivo and Petra each flag the report from a connection of their own
    When Ana marks "Mrkva" as resolved while it is being checked
    And the daily clean-up runs with flags kept for 0 days after a report ends
    Then the report's public page no longer exists
    And the report is in no list, not even the one with resolved and expired reports
    And Ana's manage page says "Moderator je sakrio ovaj oglas. Drugima nije vidljiv. I dalje ga možeš obrisati."
    And Ana's manage page offers no way to mark the report resolved

  # A hidden scam report must not go on writing to the people it reached.
  Scenario Outline: Hiding a report <how> closes its conversations
    Given Ana has confirmed her email address
    And Marko has written "To je moja maca, kako je mogu preuzeti?" to the poster
    And Ivo flags the report as "Prijevara ili traženje novca"
    When Marko opens the conversation link from his email
    And the moderator signs in to the administration
    And <hiding>
    And Marko opens the conversation link from his email
    Then Marko sees "Moderator je zatvorio ovaj razgovor. Nove poruke više se ne mogu slati."
    And Marko is offered no way to reply
    When Ana opens the conversation from the manage page of her report
    Then Ana sees "Moderator je zatvorio ovaj razgovor. Nove poruke više se ne mogu slati."
    And Ana is offered no way to reply

    Examples:
      | how                         | hiding                                                                        |
      | from the list of flags      | the moderator hides the report from the list of flags                         |
      | from the list of reports    | the moderator hides the report "Mrkva"                                        |
      | on the report's own page    | the moderator sets the status of the report to "Sakriven" on the report's own page |

  Scenario: While a report is being checked, the person who wrote to it is warned
    Given Ana has confirmed her email address
    And Marko has written "Je li još nestala?" to the poster
    When Marko opens the conversation link from his email
    And Ivo, Luka and Petra each flag the report from a connection of their own
    And Ana opens the conversation from the manage page of her report
    Then Ana does not see "Ovaj oglas provjeravamo"
    When Ana replies "Još je nestala, hvala."
    Then Marko receives an email "Nova poruka o oglasu" containing "Ovaj oglas provjeravamo. Dok ga moderator ne pregleda, budi posebno na oprezu: nikome ništa ne plaćaj i nikome ne šalji kod koji ti je stigao SMS-om."
    When Marko opens the conversation link from his email
    Then Marko sees "Ovaj oglas provjeravamo. Dok ga moderator ne pregleda, budi posebno na oprezu"
    And Marko sees the message "Još je nestala, hvala." from "Osoba koja je objavila oglas"
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he keeps the reports of all the listed flags
    And Marko opens the conversation link from his email
    Then Marko does not see "Ovaj oglas provjeravamo"

  # The site's own flags (flags/screening.py): a report is held for a
  # moderator, in the same list, when its photo is already on another active
  # report, or when it is a found or spotted report whose text asks for
  # money or a code. Its poster learns only that it is being checked.

  Scenario: A report with another report's photo is held, and its poster is not told which one
    # A tester posted twenty copies of a fake "found" report with an owner's
    # own photo on 5 December 2026.
    Given Ivo has posted a lost cat report named "Crnka"
    When Marko posts a found cat report with the photo of "Mrkva" in Jarun
    Then Marko is told the report will be checked before others see it
    And Marko is not told which report has the same photo
    And the report "Jarun" is not public
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    Then he sees 1 flag in the list
    And the flag gives the reason "Ista fotografija kao u drugom oglasu" and names the report "Mrkva"
    When he keeps the reports of all the listed flags
    Then the report "Jarun" is public
    # Kept by a moderator: another copied photo is not a reason to hold it again.
    When Marko adds the photo of "Crnka" on the edit page
    Then the report "Jarun" is public

  Scenario: An owner who reposts the photo of her resolved report is not held
    # Only active reports count: an honest repost after the end is common.
    When Ana marks "Mrkva" as resolved
    And Ana posts a lost cat report with the photo of "Mrkva" in Jarun
    Then the report "Jarun" is public

  @short_expiry
  Scenario: The photo of an expired report is not a reason to hold a new one
    # This scenario runs on an instance whose reports stay active for about 26 seconds.
    When the report's active period has passed
    And Marko posts a found cat report with the photo of "Mrkva" in Jarun
    Then the report "Jarun" is public

  Scenario Outline: A <kind> report whose text asks for <what> is held for a moderator
    When Marko posts a <kind> cat report described as "<text>" in Jarun
    Then Marko is told the report will be checked before others see it
    And the report "Jarun" is not public
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    Then he sees 1 flag in the list
    And the flag gives the reason "Tekst traži novac ili kod" and the text ""

    Examples:
      | kind    | what  | text                                                                                          |
      | found   | money | Vraćam mačku uz naknadu 100 € za hranu i veterinara. Plaćanje unaprijed na Revolut ili Aircash. |
      | spotted | a code | Za preuzimanje pošaljite kod koji vam stigne SMS-om, radi provjere vlasništva.               |
      | found   | money in English | I will return him when you pay 50 euros for my expenses.                            |

  Scenario: A found report that only mentions a bank is public
    # A money word that only occurs is no request: holding it hid honest finders.
    When Marko posts a found cat report described as "Found near the bank on Ilica." in Jarun
    Then the report "Jarun" is public

  Scenario: A lost report may offer a reward
    When Ivo posts a lost cat report described as "Nagrada 100 € onome tko je pronađe." in Dubrava
    Then the report "Dubrava" is public

  Scenario: A found report edited into asking for money is held
    Given Marko has posted a found cat report in Jarun
    When Marko opens the manage page of "Jarun"
    And he follows "Uredi podatke"
    And he fills in "Opis" with "Mačka je kod mene. Za povrat uplati 50 eura na račun."
    And he presses "Spremi promjene"
    Then the report "Jarun" is not public
    When Marko opens the manage page of "Jarun"
    Then he sees "Ovaj oglas provjeravamo prije nego što ga drugi vide."

  Scenario: A confirmed owner whose report the site holds is told by email, a new poster only on the manage page
    # At posting the address is not confirmed yet, so no email then.
    When Marko posts a found cat report described as "Vraćam mačku uz naknadu 100 € za hranu i veterinara. Plaćanje unaprijed na Revolut ili Aircash." in Jarun
    Then Marko is told the report will be checked before others see it
    And Marko has received no email "Provjeravamo tvoj oglas"
    Given Marko has posted a found cat report in Dubrava
    And Marko has confirmed his email address
    When Marko opens the manage page of "Dubrava"
    And he follows "Uredi podatke"
    And he fills in "Opis" with "Mačka je kod mene. Za povrat uplati 50 eura na račun."
    And he presses "Spremi promjene"
    Then Marko receives an email "Provjeravamo tvoj oglas" containing "Dok ga moderator ne pregleda, drugi ga ne vide."
    And that email does not contain "posjetitelj"
