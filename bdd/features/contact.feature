Feature: Contact through the site
  A finder writes to the person who posted a report through the report page.
  Neither side ever sees the other's email address; the poster's phone number
  and secret mark stay private too. Each side gets a private link to the
  conversation by email, and emails about new messages go only to addresses
  that have been confirmed.

  Ana posted the report. Marko and Ivo write to her.

  Background:
    Given Ana has posted a lost cat report named "Mrkva" with the secret mark "crni madež na lijevom uhu"

  Scenario: The poster is emailed about messages only after confirming her address
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    Then Marko is told "Hvala! Poslali smo ti e-poštom privatnu poveznicu na tvoj razgovor s osobom koja je objavila oglas."
    And Marko receives an email "Tvoj razgovor o oglasu"
    And Ana's manage page lists a conversation with "Mislim da sam vidio Mrkvu kod tržnice."
    And Ana's manage page asks her to confirm her email address
    When Ana opens the private link from the email "Tvoj oglas je objavljen"
    And Marko opens the conversation link from his email
    And Marko replies "Bio je kod tržnice oko šest."
    Then Ana receives an email "Nova poruka o oglasu" containing "Bio je kod tržnice oko šest."
    And Ana has received exactly 1 email "Nova poruka o oglasu"

  Scenario: The poster cannot miss that she must open the link to hear about messages
    # The rule itself is above: emails about messages go only to a confirmed
    # address. These are the three places that tell the poster so.
    Then Ana is told "Oglas je objavljen. Još jedan važan korak: otvori e-mail koji smo ti upravo poslali i pritisni poveznicu u njemu. Tek tada ti možemo javiti kad ti netko napiše poruku. Ne vidiš ga? Pogledaj u neželjenu poštu."
    And Ana receives an email "Tvoj oglas je objavljen: pritisni poveznicu u e-mailu da ti javimo poruke"
    And the email "Tvoj oglas je objavljen" to Ana begins with "Jednom pritisni privatnu poveznicu ispod. Tek tada ti možemo javiti e-poštom kad ti netko napiše poruku o oglasu."
    When Ana opens the manage page of her report
    Then Ana sees "Važno: otvori e-mail koji smo ti poslali kad si objavio/la oglas i pritisni poveznicu u njemu."
    When Ana opens the private link from the email "Tvoj oglas je objavljen"
    Then Ana does not see "Važno: otvori e-mail"

  Scenario: The finder gets exactly one email until he opens his link
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka." to the poster
    And Ana opens the conversation from her manage page
    And Ana replies "Hvala! Gdje točno?"
    And Ana replies "Možeš li poslati fotografiju?"
    Then Marko has received exactly 1 email
    And that email is the link to his conversation
    When Marko opens the conversation link from his email
    And Ana replies "Jesi li još tamo?"
    Then Marko receives an email "Nova poruka o oglasu" containing "Jesi li još tamo?"
    And Marko has received exactly 2 emails

  Scenario: A conversation in both directions
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka u dvorištu." to the poster
    Then Ana receives an email "Nova poruka o oglasu" containing "Vidio sam riđeg mačka u dvorištu."
    When Ana opens the conversation link from that email
    And she replies "Hvala! Koje dvorište?"
    And Marko opens the conversation link from his email
    Then Marko sees the message "Hvala! Koje dvorište?" from "Osoba koja je objavila oglas"
    When Marko replies "Iza zgrade na Ozaljskoj."
    Then Ana sees the message "Iza zgrade na Ozaljskoj." from "Marko"
    And Ana sees the message "Hvala! Koje dvorište?" from "Ti"

  Scenario: Neither side sees the other's address, and the finder never sees the poster's phone or secret mark
    Given Ana's phone number is "098 765 4321"
    And Ana has posted a lost cat report named "Crnka" with the secret mark "bijeli vrh repa"
    And Ana has confirmed her email address
    When Marko writes "Javljam se zbog Crnke." to the poster
    And Ana opens the conversation link from the email "Nova poruka o oglasu"
    And Ana replies "Hvala, gdje si je vidio?"
    And Marko opens the conversation link from his email
    And Marko replies "Kod škole."
    And Ana replies "Super, idem tamo."
    Then Marko receives an email "Nova poruka o oglasu" containing "Super, idem tamo."
    And Ana receives an email "Nova poruka o oglasu" containing "Kod škole."
    When Ana opens the conversation from her manage page
    Then nothing Ana was shown or emailed contains Marko's email address
    And nothing Marko was shown or emailed contains Ana's email address
    And nothing Marko was shown or emailed contains Ana's phone number
    And nothing Marko was shown or emailed contains the secret mark "bijeli vrh repa"

  Scenario: A phone number typed into a message gets through
    When Marko writes "Nazovi me na 091 234 5678, mačka je kod mene." to the poster
    And Ana opens the conversation from her manage page
    Then Ana sees the message "Nazovi me na 091 234 5678, mačka je kod mene." from "Marko"

  Scenario Outline: A message with no space after a full stop gets through: <case>
    When Marko writes "<message>" to the poster
    And Ana opens the conversation from her manage page
    Then Ana sees the message "<message>" from "Marko"

    Examples:
      | case              | message                                      |
      | To                | Imam ga.To je crni mačak, kod mene je doma   |
      | Si                | Javi se sutra.Si doma oko podneva?           |
      | an abbreviation   | Ima ih više, npr.to što si vidjela kod škole |

  Scenario: Only the poster is reminded to ask about the secret mark
    Given Ana has confirmed her email address
    When Marko writes "Mislim da je Mrkva kod mene." to the poster
    And Ana opens the conversation from her manage page
    Then Ana sees "Provjeri ima li ta osoba stvarno tvog ljubimca"
    And Ana sees "crni madež na lijevom uhu"
    And Ana receives an email "Nova poruka o oglasu" containing "zamoli da opiše tvoj tajni znak"
    And that email does not contain "crni madež na lijevom uhu"
    When Marko opens the conversation link from his email
    Then Marko does not see "Provjeri ima li ta osoba stvarno tvog ljubimca"
    And nothing Marko was shown or emailed contains the secret mark "crni madež na lijevom uhu"

  Scenario Outline: A message with <what> is refused with an explanation
    When Marko tries to write "<message>" to the poster
    Then his message is refused with "Makni poveznicu ili broj bankovnog računa iz poruke."
    And the explanation says "Ako želiš dogovoriti susret, slobodno napiši broj telefona."
    And Ana's manage page lists no conversations

    Examples:
      | what            | message                                       |
      | a link          | Slike su na https://slike.example.com/mrkva    |
      | a web address   | Pogledaj www.mace-zagreb.hr za više slika      |
      | a bare domain   | Javi se na mrkva-nadjena.com                   |
      | an IBAN         | Moj račun je HR1210010051863000160             |
      | a spaced IBAN   | Račun: HR12 1001 0051 8630 0016 0              |
      | a dotted IBAN   | Račun: HR12.1001.0051.8630.0016.0              |
      | a Croatian name | Slike su na šapa.hr                            |
      | a short link    | Pogledaj example.to                            |

  Scenario: A reply with a link is refused too
    When Marko writes "Mislim da sam ga vidio." to the poster
    And Ana opens the conversation from her manage page
    And Ana tries to reply "Pogledaj https://example.com/forma"
    Then her reply is refused with "Makni poveznicu ili broj bankovnog računa iz poruke."
    And Marko's conversation does not show "https://example.com/forma"

  Scenario Outline: A risky message is delivered with a warning for the recipient
    Given Ana has confirmed her email address
    When Marko writes "<message>" to the poster
    And Ana opens the conversation from her manage page
    Then Ana sees the message "<message>" from "Marko"
    And Ana sees the warning "Oprezno s ovom porukom." with "<warning>"
    And Ana's manage page marks the conversation "Oprezno"
    And Ana receives an email "Nova poruka o oglasu" containing "Oprezno: poruka spominje novac, plaćanje, poklon-kartice ili kod."
    When Marko opens the conversation link from his email
    Then Marko does not see "Oprezno s ovom porukom."

    Examples:
      | message                                                   | warning              |
      | Imam tvoju mačku, pošalji 50 eura za prijevoz.            | Spominje novac       |
      | Poslat ću ti SMS kod, samo mi ga proslijedi.              | Spominje kod         |

  Scenario: One conversation's link does not open another conversation
    When Marko writes "Ja sam Marko, vidio sam mačku." to the poster
    And Ivo writes "Ja sam Ivo, i ja sam je vidio." to the poster
    And Marko opens the conversation link from his email
    Then Marko cannot open Ivo's conversation in his browser
    And Marko's private link does not open Ivo's conversation in any browser

  Scenario: A stranger without a link cannot open a conversation
    When Marko writes "Vidio sam mačku." to the poster
    And a stranger opens Marko's conversation without a link
    Then he is told "Ne možemo otvoriti ovaj razgovor"
    And he does not see "Vidio sam mačku."

  Scenario: Reporting a conversation to the moderators
    When Marko writes "Vidio sam mačku." to the poster
    And Marko opens the conversation link from his email
    And Marko reports the conversation because "Traži mi broj mobitela i čudno piše."
    Then Marko is told "Hvala. Moderator će pregledati ovaj razgovor."
    And Marko sees "Prijavio/la si ovaj razgovor. Moderator će ga pregledati."

  Scenario: Closing a conversation
    When Marko writes "Vidio sam mačku." to the poster
    And Ana opens the conversation from her manage page
    And Ana presses "Zatvori ovaj razgovor"
    Then Ana is told "Razgovor je zatvoren. Nove poruke više se ne mogu slati."
    When Marko opens the conversation link from his email
    Then Marko sees "Ovaj je razgovor zatvoren. Nove poruke više se ne mogu slati."
    And Marko is offered no way to reply
    When Marko tries to write "Jesi li dobila moju poruku?" to the poster
    Then Marko is told "Tvoju poruku nije moguće poslati."

  Scenario: Marking the report resolved from the conversation
    When Marko writes "Mrkva je kod mene, dođi po nju." to the poster
    And Ana opens the conversation from her manage page
    And Ana presses "Moj je ljubimac doma: označi oglas kao riješen"
    Then Ana is told "Označeno kao riješeno."
    And a visitor sees the report is resolved
    And a visitor of the report page is told "Ovaj oglas više nije aktivan"
    And the report page offers no contact form

  Scenario: A spotted report whose poster did not agree to be contacted has no contact form
    Given Ana has posted a spotted cat report without agreeing to be contacted
    Then a visitor of the report page is told "Osoba koja je objavila oglas ne želi da joj se piše preko stranice."
    And the report page offers no contact form

  Scenario: Writing again from the browser that opened the conversation continues it
    When Marko writes "Prva poruka." to the poster
    And Marko opens the conversation link from his email
    And Marko writes "Druga poruka, s obrasca." to the poster
    Then Marko sees "Druga poruka, s obrasca."
    And Ana's manage page lists 1 conversation
    And Marko has received exactly 1 email "Tvoj razgovor o oglasu"
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Druga poruka, s obrasca." from "Marko"
    And Ana sees "Poslano obrascem na stranici oglasa s istom adresom e-pošte"

  Scenario: Knowing a finder's address is not enough to write in his name
    When Marko writes "Vidio sam Mrkvu kod tržnice." to the poster
    And someone else writes "Ja sam Marko, javi mi se na drugi broj." to the poster with Marko's address
    Then Marko receives an email "Nova poveznica na tvoj razgovor"
    And that email does not contain "javi mi se na drugi broj"
    And Ana's manage page lists 1 conversation
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Vidio sam Mrkvu kod tržnice." from "Marko"
    And Ana does not see "javi mi se na drugi broj"

  Scenario: A finder who lost his email and his browser gets a new link
    When Marko writes "Vidio sam Mrkvu kod tržnice." to the poster
    And Marko uses a different browser
    And Marko writes "Ne mogu naći prvu poruku." to the poster
    And Marko opens the conversation link from the email "Nova poveznica na tvoj razgovor"
    Then Marko sees "Vidio sam Mrkvu kod tržnice."
    And Marko does not see "Ne mogu naći prvu poruku."
    When Marko replies "Evo me opet."
    Then Ana's manage page lists a conversation with "Evo me opet."
    And Ana's manage page lists 1 conversation
    And nothing Marko was shown or emailed contains Ana's email address

  Scenario: A conversation link the mail server turned away is sent again
    Given the mail server turns away the next email to Marko
    When Marko writes "Vidio sam Mrkvu kod tržnice." to the poster
    Then Marko receives an email "Tvoj razgovor o oglasu" once the mail server takes it
    When Marko opens the conversation link from his email
    Then Marko sees "Vidio sam Mrkvu kod tržnice."

  Scenario: The poster cannot write to her own report
    When Ana opens the report page
    Then Ana sees "Ovo je tvoj oglas. Poruke koje ti ljudi pošalju vidjet ćeš na stranici za upravljanje oglasom."
    And the page offers Ana no contact form

  Scenario: New-message emails are grouped
    Given Ana has confirmed her email address
    When Marko writes "Prva: vidio sam mačku." to the poster
    Then Ana receives an email "Nova poruka o oglasu" containing "Prva: vidio sam mačku."
    When Marko opens the conversation link from his email
    And Marko replies "Druga: sjedi na zidu."
    And Marko replies "Treća: sad je otišla prema parku."
    Then Ana has received exactly 1 email "Nova poruka o oglasu"
    And Ana then receives one email "Nova poruka o oglasu" with both "Druga: sjedi na zidu." and "Treća: sad je otišla prema parku."
    And that email does not contain "Prva: vidio sam mačku."
    And it arrived no sooner than the notification interval after the first one
