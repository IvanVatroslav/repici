Feature: Contact through the site
  A finder writes to the person who posted a report through the report page.
  Neither side ever sees the other's email address; the poster's phone number
  and secret mark stay private too. Each side gets a private link to the
  conversation by email, and emails about new messages go only to addresses
  that have been confirmed. The one exception: a poster who has not confirmed
  her address is told once, without any of the message, that someone wrote.

  Ana posted the report. Marko, Ivo and Luka write to her.

  Background:
    Given Ana has posted a lost cat report named "Mrkva" with the secret mark "crni madež na lijevom uhu"

  Scenario: The poster is emailed about messages only after confirming her address
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    Then Marko is told "Hvala! Poslali smo ti e-mailom privatnu poveznicu na tvoj razgovor s osobom koja je objavila oglas."
    And Marko receives an email "Otvori da dobiješ odgovor o oglasu"
    And Ana's manage page lists a conversation with "Mislim da sam vidio Mrkvu kod tržnice."
    And Ana's manage page asks her to confirm her email address
    When Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    And Marko opens the conversation link from his email
    And Marko replies "Bio je kod tržnice oko šest."
    Then Ana receives an email "Nova poruka o oglasu" containing "Bio je kod tržnice oko šest."
    And Ana has received exactly 1 email "Nova poruka o oglasu"

  Scenario: A poster who has not confirmed her address is told once that someone wrote
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    Then Ana receives an email "Netko ti je pisao o oglasu"
    And that email does not contain "Mislim da sam vidio Mrkvu kod tržnice."
    And that email names neither Marko nor his address
    # Two more people write. Luka's link is queued after anything Ivo's
    # message could have caused, so once it is here a second notice would be too.
    When Ivo writes "I ja sam je vidio, kod škole." to the poster
    And Luka moves to a connection of his own
    And Luka writes "Mislim da je kod mene u dvorištu." to the poster
    Then Luka receives an email "Otvori da dobiješ odgovor o oglasu"
    And Ana has received exactly 1 email "Netko ti je pisao o oglasu"
    And Ana has received no email "Nova poruka o oglasu"

  Scenario: The link in that one notice opens the conversation, where the poster confirms her address
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    And Ana uses a different browser
    And Ana opens the conversation link from the email "Netko ti je pisao o oglasu"
    Then Ana sees the message "Mislim da sam vidio Mrkvu kod tržnice." from "Marko"
    When Ana presses "Da, ovo je moj oglas"
    When Marko opens the conversation link from his email
    And Marko replies "Bio je kod tržnice oko šest."
    Then Ana receives an email "Nova poruka o oglasu" containing "Bio je kod tržnice oko šest."
    And Ana has received exactly 1 email "Netko ti je pisao o oglasu"

  Scenario: The poster cannot miss that she must open the link to hear about every message
    # The rule itself is above: but for one short notice, emails about messages
    # go only to a confirmed address. These are the three places that say so.
    Then right after posting the page is headed "Oglas je objavljen" and says first, in bold, "Otvori e-mail koji smo ti upravo poslali i dodirni prvu poveznicu u njemu."
    And Ana is told "Otad ti javljamo e-mailom svaki put kad ti netko napiše poruku. Dok to ne učiniš, dobit ćeš samo jedan kratki e-mail, kad stigne prva poruka."
    And Ana is told "Ne vidiš e-mail? Pogledaj u neželjenu poštu."
    And Ana receives an email "Još jedan korak: potvrdi e-mail za svoj oglas"
    And the email "Još jedan korak: potvrdi e-mail za svoj oglas" to Ana begins with "Dodirni ovu poveznicu. Nakon toga ti javljamo e-mailom svaku novu poruku."
    # Whoever taps the first link must land where she confirms, not on the public page.
    And the first link in the email "Još jedan korak: potvrdi e-mail za svoj oglas" to Ana is her private link
    And the last link in the email "Još jedan korak: potvrdi e-mail za svoj oglas" to Ana is the report's public page
    When Ana opens the manage page of her report
    Then Ana sees "U e-mailu „Još jedan korak: potvrdi e-mail za svoj oglas” dodirni prvu poveznicu. Dok to ne učiniš, javit ćemo ti e-mailom samo jednom, kad stigne prva poruka"
    And the manage page says so once, in its one lavender tile titled "Potvrdi svoju e-mail adresu"
    When Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then Ana does not see "Potvrdi svoju e-mail adresu"

  Scenario: The finder's one email puts the link that lets him hear the reply first
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    Then Marko receives an email "Otvori da dobiješ odgovor o oglasu „Nestala mačka (Mrkva)”"
    And the email "Otvori da dobiješ odgovor o oglasu" to Marko begins with "Otvori ovu poveznicu da ti možemo javiti e-mailom kad stigne odgovor:"
    And the first link in the email "Otvori da dobiješ odgovor o oglasu" to Marko is his conversation link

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

  Scenario: A conversation opens at its newest message, with the safety advice under the messages
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam riđeg mačka u dvorištu." to the poster
    And Ana opens the conversation from her manage page
    Then the safety advice under the messages is open
    When Ana replies "Hvala! Koje dvorište?"
    And Ana replies "Možeš li poslati fotografiju?"
    And Ana replies "Jesi li ga vidio i jutros?"
    And Marko opens the conversation link from his email
    Then the newest message "Jesi li ga vidio i jutros?" is on the first screen
    And the safety advice under the messages is folded
    When Ana opens the conversation from her manage page
    Then the newest message "Jesi li ga vidio i jutros?" is on the first screen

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
    And Ana receives an email "Nova poruka o oglasu" containing "zamoli da opiše tvoj tajni detalj"
    And that email does not contain "crni madež na lijevom uhu"
    When Marko opens the conversation link from his email
    Then Marko does not see "Provjeri ima li ta osoba stvarno tvog ljubimca"
    And nothing Marko was shown or emailed contains the secret mark "crni madež na lijevom uhu"

  Scenario: An empty contact form lists every error at the top, as a link to its field
    When Marko sends the contact form without filling it in
    Then the list of errors at the top has the focus
    And the list of errors at the top reads:
      | error                                                          |
      | Napiši poruku.                                                 |
      | Upiši svoju e-mail adresu.                                     |
      | Označi da se slažeš, da bismo mogli proslijediti tvoju poruku. |
    When he follows the error "Upiši svoju e-mail adresu."
    Then the field "Tvoja e-mail adresa" has the focus

  Scenario: While a message is sent its button cannot be pressed twice
    When Marko keeps an eye on the button that sends the form
    And Marko writes "Mislim da sam je vidio kod tržnice." to the poster
    Then while the form was sent its button said "Šaljem..." and could not be pressed again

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
      | Samo mi pokrij trošak prijevoza, 30, i dovezem je večeras. | Spominje novac       |
      | Stići će ti poruka sa šest brojeva. Pročitaj mi te brojeve. | Spominje kod        |
      | I have your cat. The courier can bring her, it is 40 euros. | Spominje novac      |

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
    And Ana presses "Označi oglas kao riješen"
    And Ana presses "Kod kuće je"
    Then Ana is told "Drago nam je da je kod kuće!"
    And a visitor sees the report is resolved
    And a visitor of the report page is told "Ovaj oglas više nije aktivan"
    And the report page offers no contact form

  Scenario: A spotted report whose poster did not agree to be contacted has no contact form
    Given Ana has posted a spotted cat report without agreeing to be contacted
    # Said without reproach: the box was optional for a sighting.
    Then a visitor of the report page is told "Ovoj osobi nije moguće pisati preko stranice."
    And the report page offers no contact form

  Scenario: Writing again from the browser that opened the conversation continues it
    When Marko writes "Prva poruka." to the poster
    And Marko opens the conversation link from his email
    And Marko writes "Druga poruka, s obrasca." to the poster
    Then Marko sees "Druga poruka, s obrasca."
    And Ana's manage page lists 1 conversation
    And Marko has received exactly 1 email "Otvori da dobiješ odgovor o oglasu"
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Druga poruka, s obrasca." from "Marko"
    And Ana sees "Poslano obrascem na stranici oglasa s istom e-mail adresom"

  Scenario: A second message from the same browser, before the link is opened, is passed on too
    Given Ana has confirmed her email address
    When Marko writes "Prva poruka." to the poster
    And Marko writes "Druga poruka, prije nego što sam otvorio e-mail." to the poster
    Then Marko is told "Druga poruka iz ovog preglednika ide u isti razgovor"
    And Ana's manage page lists 1 conversation
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Druga poruka, prije nego što sam otvorio e-mail." from "Marko"
    # No "new link" email came: the reply's email is queued after it would have been.
    When Marko opens the conversation link from his email
    And Ana replies "Hvala, obje su stigle."
    Then Marko receives an email "Nova poruka o oglasu" containing "Hvala, obje su stigle."
    And Marko has received no email "Poruka s tvojom e-mail adresom nije poslana"

  Scenario: The browser that started a conversation cannot read it without the emailed link
    # Typing an address proves nothing about whose it is, so that browser may
    # add messages through the form and nothing more.
    When Marko writes "Vidio sam mačku." to the poster
    And Ana opens the conversation from her manage page
    And Ana replies "Gdje točno? Dolazim odmah."
    And Marko opens Marko's conversation without a link
    Then he is told "Ne možemo otvoriti ovaj razgovor"
    And he does not see "Gdje točno? Dolazim odmah."
    And he does not see "Vidio sam mačku."

  Scenario: A message to the poster that leads off the site carries a warning, on the page and in the email
    # The message a reviewer sent on 4 December 2026, which arrived with no warning.
    Given Ana has confirmed her email address
    When Marko writes "Imam tvog mačka! Javi mi se odmah na WhatsApp 095 000 0000. U Splitu sam, treba pokriti benzin pedeset pa ga dovezem." to the poster
    And Ana opens the conversation from her manage page
    Then Ana sees the message "Imam tvog mačka! Javi mi se odmah na WhatsApp 095 000 0000." from "Marko"
    And that message is not labelled
    And Ana sees the warning "Oprezno s ovom porukom." with "U poruci je broj telefona."
    And Ana sees the warning "Oprezno s ovom porukom." with "Poziva te u drugu aplikaciju (WhatsApp, Viber, Telegram, Signal ili Messenger)."
    And Ana sees the warning "Oprezno s ovom porukom." with "Većina ljudi koji to napišu misli dobro"
    And Ana does not see "potvrdila svoju e-mail adresu"
    And Ana's manage page marks the conversation "Oprezno"
    And Ana receives an email "Nova poruka o oglasu" containing "Poziva te u drugu aplikaciju (WhatsApp, Viber, Telegram, Signal ili Messenger)."

  Scenario: Confirming his address does not take a sender's warnings away
    # A tester confirmed his address with one click on 5 December 2026 and his
    # warnings went, also from messages already shown as risky.
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam mačku kod škole." to the poster
    And Marko opens the conversation link from his email
    And Marko replies "Nazovi me na 091 234 5678 ili piši na Viber."
    And Ana opens the conversation from her manage page
    Then Ana sees the message "Nazovi me na 091 234 5678 ili piši na Viber." from "Marko"
    And Ana sees the warning "Oprezno s ovom porukom." with "U poruci je broj telefona."
    And Ana does not see "Ta je osoba potvrdila svoju e-mail adresu."
    And Ana's manage page marks the conversation "Oprezno"
    And Ana receives an email "Nova poruka o oglasu" containing "U poruci je broj telefona."

  Scenario: The poster's own number earns no warning, a special tariff warns whoever writes it
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam mačku kod škole." to the poster
    And Marko opens the conversation link from his email
    And Ana opens the conversation from her manage page
    And Ana replies "Hvala! Nazovi me na 091 234 5678."
    And Marko opens the conversation link from his email
    Then Marko sees "Hvala! Nazovi me na 091 234 5678."
    And Marko does not see "Oprezno s ovom porukom."
    When Ana replies "Ili na 064 500 600."
    And Marko opens the conversation link from his email
    Then Marko sees the warning "Oprezno s ovom porukom." with "Broj u poruci ima posebnu tarifu"
    And Marko receives an email "Nova poruka o oglasu" containing "Broj u poruci ima posebnu tarifu"

  Scenario Outline: The name "<name>" is refused, because it poses as an office
    When Marko tries to write "Imam tvog mačka, javi se." to the poster under the name "<name>"
    Then his message is refused with "Upiši osobno ime. Nazive ustanova ne prihvaćamo"
    And Ana's manage page lists no conversations

    Examples:
      | name                   |
      | Veterinarska stanica   |
      | Policija               |
      | Sklonište Dumovec      |
      | moderator              |
      | Repići                 |
      | Dr. vet. med. Horvat   |
      | Policajac Marić        |
      | MUP PU zagrebačka      |
      | Podrška Repića         |
      | Rеpići podrška         |
      | Admin                  |
      | Služba za korisnike    |
      | Komunalni redar        |
      | Animal Shelter Zagreb  |

  Scenario: A name that mixes alphabets is refused
    # "Mаrko" with a Cyrillic "а" passes for a name and dodges every word list.
    When Marko tries to write "Imam tvog mačka, javi se." to the poster under the name "Mаrko"
    Then his message is refused with "Ime upiši jednim pismom, samo latinicom ili samo ćirilicom."
    And Ana's manage page lists no conversations

  Scenario Outline: The name "<name>" is accepted
    When Marko tries to write "Vidio sam je kod škole." to the poster under the name "<name>"
    Then Ana's manage page lists 1 conversation

    Examples:
      | name     |
      | Iveta    |
      | Svetlana |
      | Veton    |
      | Admir    |
      | Polona   |
      | Repić    |
      | Марко    |

  Scenario: The poster gets one email for several new conversations that arrive together
    # A tester started 26 conversations about one report in ten seconds on
    # 5 December 2026, and its owner got 26 emails. The test instance groups
    # them over 8 seconds.
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam je kod škole." to the poster
    And Ivo writes "Ja sam je vidio na tržnici." to the poster
    And Petra moves to a connection of her own
    And Petra writes "Mislim da je kod mene u dvorištu." to the poster
    Then Ana receives an email "Nova poruka o oglasu" containing "Mislim da je kod mene u dvorištu."
    And Ana has received at most 2 emails "Nova poruka o oglasu"

  Scenario: A photo sent with a message is seen by both sides, and is not sent by email
    Given Ana has confirmed her email address
    When Marko writes "Je li ovo Mrkva?" to the poster with the photo "ginger-u-dvoristu.jpg"
    Then Ana receives an email "Nova poruka o oglasu" containing "(Uz ovu je poruku poslana fotografija. Vidiš je na privatnoj stranici.)"
    When Marko opens the conversation link from his email
    Then Marko sees a ginger photo with the message "Je li ovo Mrkva?"
    When Ana opens the conversation from her manage page
    Then Ana sees a ginger photo with the message "Je li ovo Mrkva?"
    # An iPhone photo (HEIC) in a reply, from the other side.
    When Ana replies "Je! Evo je od jutros." with the photo "black-od-jutros.heic"
    Then Ana sees a black photo with the message "Je! Evo je od jutros."
    And Marko receives an email "Nova poruka o oglasu" containing "(Uz ovu je poruku poslana fotografija. Vidiš je na privatnoj stranici.)"
    And no email carries an attachment or a link to a message's photo

  Scenario: A file that is not a photo is refused in a message
    When Marko tries to write "Evo slike." to the poster with the photo "not-a-photo.jpg"
    Then his message is refused with "not-a-photo.jpg nije fotografija koju možemo pročitati. Koristi JPEG, PNG, WebP ili HEIC."
    And Ana's manage page lists no conversations

  Scenario: Knowing a finder's address is not enough to write in his name
    When Marko writes "Vidio sam Mrkvu kod tržnice." to the poster
    And someone else writes "Ja sam Marko, javi mi se na drugi broj." to the poster with Marko's address
    Then Marko receives an email "Poruka s tvojom e-mail adresom nije poslana"
    And that email does not contain "javi mi se na drugi broj"
    And Ana's manage page lists 1 conversation
    When Ana opens the conversation from her manage page
    Then Ana sees the message "Vidio sam Mrkvu kod tržnice." from "Marko"
    And Ana does not see "javi mi se na drugi broj"

  Scenario: A finder who lost his email and his browser gets a new link
    When Marko writes "Vidio sam Mrkvu kod tržnice." to the poster
    And Marko uses a different browser
    And Marko writes "Ne mogu naći prvu poruku." to the poster
    And Marko opens the conversation link from the email "Poruka s tvojom e-mail adresom nije poslana"
    Then Marko sees "Vidio sam Mrkvu kod tržnice."
    And Marko does not see "Ne mogu naći prvu poruku."
    When Marko replies "Evo me opet."
    Then Ana's manage page lists a conversation with "Evo me opet."
    And Ana's manage page lists 1 conversation
    And nothing Marko was shown or emailed contains Ana's email address

  Scenario: A conversation link the mail server turned away is sent again
    Given the mail server turns away the next email to Marko
    When Marko writes "Vidio sam Mrkvu kod tržnice." to the poster
    Then Marko receives an email "Otvori da dobiješ odgovor o oglasu" once the mail server takes it
    When Marko opens the conversation link from his email
    Then Marko sees "Vidio sam Mrkvu kod tržnice."

  Scenario: The poster cannot write to her own report
    When Ana opens the report page
    Then Ana sees "Ovo je tvoj oglas. Poruke koje ti ljudi pošalju vidjet ćeš na stranici za upravljanje oglasom."
    And the page offers Ana no contact form

  Scenario: A message written while the email about the previous one is being sent is emailed too
    Given Ana has confirmed her email address
    And the mail server keeps the next email to Ana waiting
    When Marko writes "Prva: vidio sam mačku." to the poster
    And the email to Ana is waiting at the mail server
    And Marko writes "Druga: sad sjedi na zidu." to the poster
    And the mail server lets the email to Ana through
    Then Ana receives an email "Nova poruka o oglasu" containing "Prva: vidio sam mačku."
    And Ana receives an email "Nova poruka o oglasu" containing "Druga: sad sjedi na zidu."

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

  Scenario: The safety advice is chosen by the reader's side of a lost report
    # The owner of a lost pet is the one scammers ask for money. A finder is
    # never asked to pay, so telling them "never pay" only reads as suspicion.
    Given Ana has confirmed her email address
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    Then Marko receives an email "Otvori da dobiješ odgovor o oglasu" containing "Ne traži i ne primaj novac za vraćanje životinje."
    And that email does not contain "Nikad nikome ne plaćaj da ti vrati ljubimca"
    And Ana receives an email "Nova poruka o oglasu" containing "Nikad nikome ne plaćaj da ti vrati ljubimca"
    And that email does not contain "Ne traži i ne primaj novac"
    When Marko opens the conversation link from his email
    Then Marko sees "Ne traži i ne primaj novac za vraćanje životinje."
    And Marko does not see "Nikad nikome ne plaćaj da ti vrati ljubimca"
    When Ana opens the conversation from her manage page
    Then Ana sees "Nikad nikome ne plaćaj da ti vrati ljubimca"

  Scenario: The person who found an animal is told how to check whoever claims it
    Given Ivo has posted a found cat report
    And Ivo has confirmed his email address
    When Marko writes "To je moja mačka, nestala je prošli tjedan." to the poster
    Then Ivo receives an email "Nova poruka o oglasu" containing "Prije predaje zatraži starije fotografije ili knjižicu i pitaj za nešto što se na tvojim slikama ne vidi."
    And that email does not contain "Nikad nikome ne plaćaj da ti vrati ljubimca"
    When Ivo opens the conversation link from the email "Nova poruka o oglasu"
    Then Ivo sees "Prije predaje zatraži starije fotografije ili knjižicu i pitaj za nešto što se na tvojim slikama ne vidi."
    And Ivo does not see "Nikad nikome ne plaćaj da ti vrati ljubimca"
    # The one who writes about a found animal is most likely its owner.
    And Marko receives an email "Otvori da dobiješ odgovor o oglasu" containing "Nikad nikome ne plaćaj da ti vrati ljubimca"

  Scenario: Every email that says not to reply names the address to write to
    Given Ana has confirmed her email address
    When Marko writes "Mislim da sam vidio Mrkvu kod tržnice." to the poster
    Then Marko receives an email "Otvori da dobiješ odgovor o oglasu" containing "Za ljude koji vode stranicu: kontakt@bdd.example.test"
    And Ana receives an email "Nova poruka o oglasu" containing "Za ljude koji vode stranicu: kontakt@bdd.example.test"

  Scenario: Someone who wrote gets back to the conversation with "Pošalji mi moje poveznice"
    When Marko writes "Vidio sam mačku kod tržnice." to the poster
    And Marko opens the conversation link from his email
    And Marko uses a different browser
    And Marko asks for new links for his own address
    Then Marko is told "Provjeri e-mail"
    And Marko receives an email "Tvoje poveznice" containing "O oglasu"
    And Marko receives an email "Tvoje poveznice" containing "Mrkva"
    And Marko receives an email "Tvoje poveznice" containing "Poveznice iz naših ranijih e-mailova više ne vrijede"
    When Marko opens the conversation link from that email
    Then Marko sees the message "Vidio sam mačku kod tržnice." from "Ti"
    And a stranger who opens Marko's first conversation link is told it no longer works

  Scenario: "Pošalji mi moje poveznice" sends no link to a conversation the address has not confirmed
    # The address may have been typed into the contact form by somebody else.
    When Marko writes "Vidio sam mačku kod tržnice." to the poster
    And Marko asks for new links for his own address
    Then Marko is told "Provjeri e-mail"
    And Marko has received no email "Tvoje poveznice"

  Scenario: "Pošalji mi moje poveznice" brings a confirmed poster her conversations too
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam mačku kod tržnice." to the poster
    And Ana asks for new links for her own address
    Then Ana receives an email "Tvoje poveznice" containing "O tvom oglasu"
    And Ana receives an email "Tvoje poveznice" containing "/razgovor/"
