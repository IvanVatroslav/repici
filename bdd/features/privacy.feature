Feature: Privacy on public pages
  The poster's email and phone, the microchip number, the secret mark and the
  exact pin are never public: not on any page, not in the page source, not in
  the map data, not in a reminder email, an alert email, an email to the
  owner of a lost pet about a find nearby or an email telling an owner that
  the report is being checked or was hidden, not in the email telling the
  person who runs the site that a decision waits (which does not even
  name the report), not on the page a report
  being checked shows instead, or on the pages
  their links open, not on the pages of vets and shelters or in their map
  data, and not in what a visitor's browser asks a video's site
  for. The public place is rounded to about 150 m, the city district a
  report names is that of the public place, and photos
  are re-saved without their hidden location data. An English alert and
  the English pages its links open are checked like the Croatian ones.

  The one exception is the phone number, and only if the poster ticks "show
  my number on the report and the poster" (off by default): then, while the
  report is active and once the poster has confirmed their email by opening
  the private link, the report page offers to call it and the poster prints
  it. Nowhere else: not on cards, lists, the map data, the share image, the
  link preview, the sharing texts or any email. Ana has not ticked it unless
  a scenario says so.

  Background:
    Given Ana has posted a lost cat report with these private details:
      | detail      | value                                   |
      | email       | ana.k.privatna7781@example.test         |
      | phone       | 091 778 1234                            |
      | microchip   | 385098765432101                         |
      | secret mark | bijela mrlja u obliku srca ispod brade  |
      | exact pin   | 45.812345, 15.976543                    |
      | photo       | teal-cat-gps-dubrava.jpg                |

  Scenario Outline: No private detail appears on <public page>
    When a visitor opens <public page>
    Then none of the private details appear on the page or in its source

    Examples:
      | public page                                 |
      | the home page                               |
      | the list of reports                         |
      | the list of reports near Maksimir           |
      | the list including resolved reports         |
      | the map page                                |
      | the report page                             |
      | the contact page                            |
      | the poster page                             |
      | the image page                              |
      | the story image page                        |
      | the page the short address opens            |
      | the privacy page                            |
      | the about page                              |
      | the support page                            |
      | the alerts page                             |
      | the page after asking for alerts            |
      | the flag page                               |
      | the page after flagging                     |
      | the sitemap                                 |
      | the robots file                             |
      | the English home page                       |
      | the English list of reports                 |
      | the English list of reports near Maksimir   |
      | the English list including resolved reports |
      | the English map page                        |
      | the English report page                     |
      | the English contact page                    |
      | the English poster page                     |
      | the English image page                      |
      | the English story image page                |
      | the English page the short address opens    |
      | the English privacy page                    |
      | the English about page                      |
      | the English support page                    |
      | the English alerts page                     |
      | the English page after asking for alerts    |
      | the English flag page                       |
      | the English page after flagging             |

  Scenario: A report being checked after flags shows nothing of itself, and the owner's emails about it nothing private
    Given Ana has confirmed her email address
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then the report's public page says it is being checked and shows nothing of the report
    And none of the private details appear on the page that says the report is being checked
    And none of the private details appear in the email "Provjeravamo tvoj oglas" to Ana
    When the moderator signs in to the administration
    And he opens the flags waiting for a decision
    And he hides the reports of all the listed flags
    Then none of the private details appear in the email "Moderator je sakrio tvoj oglas" to Ana

  Scenario: The email that tells the person who runs the site a decision waits shows nothing of the report
    When Marko, Ivo and Petra each flag the report from a connection of their own
    Then none of the private details, nor the report's name, description or place, appear in the email "Čeka te odluka" to the moderator

  Scenario: No private detail appears in the map data
    When a visitor downloads the map data
    Then none of the private details appear in it

  Scenario: The public place is near the exact pin, but not at it
    When a visitor downloads the map data
    Then the report's public place is within 150 m of the exact pin
    But it is not the exact pin
    And the circle on the report page is drawn around the same public place

  Scenario: The district shown is that of the public place, not of the exact pin
    # A report names its city district (districts.feature). This pin is by
    # the Botanical Garden, north of the railway, in Donji grad; the middle
    # of its map square is south of the railway, in Trnje
    # (bdd/support/places.py). Naming Donji grad next to a circle drawn in
    # Trnje would tell which side of the railway the pin is on.
    When Ana posts a lost cat report named "Zvrk" with its pin north of the railway and no typed area
    Then the place under the report's name is "Trnje"
    And the district of the exact pin appears nowhere on that report: not on its page, card, poster or contact page, not in the map data and not in the sharing texts

  Scenario: The answer to too many photos from one connection shows nothing private
    When Marko moves to a connection of his own
    And he sends 12 posting forms with a photo that are refused
    And he tries to post another report
    Then he is told "Previše fotografija s ove mreže ili uređaja"
    And none of the private details appear on the page Marko sees

  Scenario: Stored photos carry no location data
    When a visitor downloads the report's photo and its thumbnail
    Then neither file contains EXIF data or GPS coordinates

  Scenario: A photo sent with a message is only for the two people in the conversation
    Given Ana has confirmed her email address
    When Marko writes "Je li ovo tvoja mačka?" to the poster with the photo "ginger-nadjena-gps-Maksimir.jpg"
    And Ana opens the conversation from her manage page
    And Ana downloads the photo in the conversation
    Then that file contains no EXIF data or GPS coordinates
    And a browser without the conversation's rights cannot download that photo
    # Marko typed the address but has not opened the emailed link: his browser
    # may add messages, and that is all (messaging/starters.py).
    And Marko's browser, which only started the conversation, cannot download that photo
    And no email carries an attachment or a link to a message's photo
    And the public pages of the report show no photo from a conversation

  Scenario: The poster's email about several conversations names nobody's address
    # One email can now carry the messages of several conversations.
    Given Ana has confirmed her email address
    When Marko writes "Vidio sam je kod škole." to the poster
    And Ivo writes "Ja sam je vidio na tržnici." to the poster
    Then Ana receives an email "Nova poruka o oglasu" containing "Ja sam je vidio na tržnici."
    And no email to Ana carries the address of Marko or Ivo
    And no email to Marko or Ivo carries the address of Ana or of the other

  Scenario: A photo sent with a message is not under the public media addresses
    # Message photos used to sit under the media folder, behind a guard on
    # the address that double slashes and encoded dots got round. They are
    # now kept apart, so no media address reaches them however it is written.
    Given Ana has confirmed her email address
    When Marko writes "Je li ovo tvoja mačka?" to the poster with the photo "ginger-nadjena.jpg"
    Then the stored file of that photo cannot be fetched under any media address

  Scenario: The privacy page admits what is kept about visitors who post nothing
    # Failed sign-ins to the administration and the counters behind the
    # limits are stored too; the page says what they hold and for how long.
    When a visitor opens the privacy page
    Then the privacy page says "Prijave u administraciju i ograničenja"
    And the privacy page says "Uspješne prijave se ne bilježe."
    And the privacy page says "brišu se najkasnije nakon jednog dana"
    And the privacy page says "kad je skinut s javnih stranica"

  Scenario: The privacy page says whom to write to, also to delete messages and flags
    # People who only wrote messages or flagged a report have no private link.
    # The address on the test instance is the site's own, not a poster's.
    When a visitor opens the privacy page
    Then the privacy page says "Samo si pisao/la poruke o nekom oglasu ili nam ga prijavio/la, a želiš da to obrišemo?"
    And the privacy page links "kontakt@bdd.example.test" as an email address
    And none of the private details appear on the page or in its source

  Scenario: The privacy page names the cookies and what moderators see
    When a visitor opens the privacy page
    Then the privacy page says "„owned_reports” pamti oglase objavljene iz ovog preglednika"
    And the privacy page says "„started_conversations”"
    And the privacy page says "„csrftoken”"
    And the privacy page says "Moderatori stranice vide sve to: tvoju e-mail adresu, broj telefona, točno mjesto"
    And the privacy page says "Adresa koja nije potvrđena ne dobiva obavijesti o novim porukama"
    And the privacy page says "Samo otvaranje poveznice drugdje ništa ne potvrđuje."

  Scenario: The privacy page says what the map server learns
    # The map's tiles come straight from the tile server (MAP_TILE_URL), and
    # they name this site as where they come from (security.feature).
    When a visitor opens the privacy page
    Then the privacy page says "Slike karte dolaze s drugog poslužitelja, tile.openstreetmap.org"
    And the privacy page says "saznaje tvoju mrežnu adresu, koji dio karte gledaš i adresu ove stranice, ali ne i koji oglas"

  Scenario: The share images carry no hidden data
    # The share images are pictures, so the text checks above cannot read
    # what is drawn on them: this checks only that the files have no
    # metadata. What is drawn comes only from the public report
    # (reports/share_card.py reads a PublicReport), and their addresses and
    # download names are checked in the report page's source.
    When a visitor downloads the report's share image
    Then the share image carries no EXIF data or GPS coordinates
    When a visitor downloads the report's story image
    Then the share image carries no EXIF data or GPS coordinates
    When a visitor downloads the report's preview image
    Then the share image carries no EXIF data or GPS coordinates

  Scenario: The texts handed to the share sheet and the short address carry nothing private
    Given Marko's phone has a share sheet that takes pictures
    When Marko opens the report page
    And he presses "Podijeli" once the picture is ready
    Then nothing Marko's share sheet got carries a private detail

  Scenario: Private details stay private after the owner edits the report
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Opis" with "Još uvijek je tražimo."
    And she presses "Spremi promjene"
    And a visitor opens the report page
    Then the report page shows "Još uvijek je tražimo."
    And none of the private details appear on the page or in its source

  Scenario: The video, the fundraiser link and the IBAN show nothing private, before and after pressing play
    # These are public on purpose, chosen by the poster (reports/public.py).
    # Pressing play is the only thing that makes the browser ask the video's
    # site for anything.
    When Ana adds these public details to her report:
      | detail          | value                                       |
      | video link      | https://www.instagram.com/reel/DfUx5zDs_ND/ |
      | fundraiser link | https://www.gofundme.com/f/pomozimo-mrkvi   |
      | IBAN            | HR1210010051863000160                       |
      | account holder  | Udruga Mačji kutak                          |
    And a stranger opens the report page
    Then the report page shows "Pogledaj video na Instagramu"
    And the report page shows "Otvori prikupljanje novca na gofundme.com"
    And the report page shows "HR12 1001 0051 8630 0016 0"
    And none of the private details appear on the page or in its source
    When a stranger presses the video button "Pogledaj video na Instagramu"
    Then the video player on the page loads "https://www.instagram.com/reel/DfUx5zDs_ND/embed/"
    And none of the private details appear in what the browser asked other sites for

  Scenario: A phone number the poster chose to show is on the report page and the poster, and nowhere else
    Given Ana has confirmed her email address
    When Ana chooses to show her phone number on the report
    And a visitor opens the report page
    Then the report page offers to call "091 778 1234"
    And under the title "Nazovi" stands beside "Napiši poruku", each on one line
    And nothing private but the phone number appears on the page or in its source
    When a visitor opens the poster page
    Then the poster says "Nazovite 091 778 1234"
    And nothing private but the phone number appears on the page or in its source
    And the phone number is on no other public page, not in the map data and not in the sharing texts

  Scenario: A phone number the poster chose to show waits until she confirms her email
    # Otherwise anyone could publish a stranger's number under a throwaway address.
    When Ana chooses to show her phone number on the report
    And a visitor opens the report page
    Then the report page does not offer to call "091 778 1234"
    When a visitor opens the poster page
    Then the poster does not say "091 778 1234"
    When Ana opens the manage page of her report
    Then Ana sees "Tvoj broj telefona pojavit će se na oglasu i plakatu kad potvrdiš."
    And Ana does not see "Tvoj broj telefona prikazan je na oglasu i plakatu."
    When Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    Then Ana sees "Tvoj broj telefona prikazan je na oglasu i plakatu."
    When a visitor opens the report page
    Then the report page offers to call "091 778 1234"
    When a visitor opens the poster page
    Then the poster says "Nazovite 091 778 1234"

  Scenario: A mail gateway that opens the emailed link does not make the phone number public
    # An address counts as confirmed only in the browser that posted the
    # report, or with the button on the page the link opens (confirming.feature).
    When Ana chooses to show her phone number on the report
    And a link scanner opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas" to Ana
    And a visitor opens the report page
    Then the report page does not offer to call "091 778 1234"
    When a visitor opens the poster page
    Then the poster does not say "091 778 1234"

  Scenario: The phone number is never shown to the poster's own browser as a call button
    Given Ana has confirmed her email address
    When Ana chooses to show her phone number on the report
    And Ana opens the report page
    Then Ana does not see "Nazovi 091 778 1234"
    When Ana opens the manage page of her report
    Then Ana sees "Tvoj broj telefona prikazan je na oglasu i plakatu."

  Scenario: Unticking hides the phone number again
    Given Ana has confirmed her email address
    When Ana chooses to show her phone number on the report
    And Ana chooses not to show her phone number on the report
    Then the phone number is on no public page and not on the poster

  Scenario: A shown phone number goes away when the report is resolved
    Given Ana has confirmed her email address
    When Ana chooses to show her phone number on the report
    And Ana marks her report as resolved
    Then the phone number is on no public page and not on the poster

  Scenario: A shown phone number goes away when a moderator hides the report
    Given Ana has confirmed her email address
    When Ana chooses to show her phone number on the report
    And the moderator signs in to the administration
    And the moderator hides Ana's report
    Then the phone number is on no public page and not on the poster

  Scenario: A moderator's view of a hidden report shows nothing private either
    # Staff may open the page of a report visitors cannot see; it is built
    # from the public report alone, the shown phone number included.
    Given Ana has confirmed her email address
    When Ana chooses to show her phone number on the report
    And the moderator signs in to the administration
    And the moderator hides Ana's report
    And the moderator opens the report's public page
    Then the moderator sees the banner for staff "Samo za moderatore"
    And none of the private details appear on the page the moderator sees

  Scenario: A hidden report's photos leave their old addresses, and come back under new ones
    # Anyone who had kept a photo's address could still fetch it after a
    # moderator hid the report (5 December 2026).
    Given Ivo has posted a lost cat report named "Mrkva"
    When a visitor downloads the report's share image
    And the moderator signs in to the administration
    And the moderator hides the report "Mrkva"
    Then the photo files of "Mrkva" are no longer served
    When the moderator opens the report's public page
    Then the moderator sees the report's photos load
    When the moderator puts the report "Mrkva" back on the public pages
    Then a visitor sees the photos of "Mrkva" load from new addresses
    And the report's share image is the same picture as before
    When Luka opens the poster page
    Then the poster shows the report's photo

  Scenario: A report hidden on its own page in the administration leaves its photo addresses too
    Given Ivo has posted a lost cat report named "Mrkva"
    When the moderator signs in to the administration
    And the moderator sets the status of the report to "Sakriven" on the report's own page
    Then the photo files of "Mrkva" are no longer served
    When the moderator opens the report's public page
    Then the moderator sees the report's photos load

  Scenario: A report nobody decided on leaves its photo addresses when the clean-up hides it
    Given Ivo has posted a lost cat report named "Mrkva"
    And Marko, Luka and Petra each flag the report from a connection of their own
    When the daily clean-up runs with flags kept for 0 days after a report ends
    Then the photo files of "Mrkva" are no longer served

  @short_expiry
  Scenario: A shown phone number goes away when the report expires
    Given Ana has confirmed her email address
    When Ana chooses to show her phone number on the report
    And the report's active period has passed
    Then the phone number is on no public page and not on the poster

  Scenario: A shown phone number is not in an alert
    Given Petra gets alerts for cats within 5 km of Trešnjevka
    When Ana posts another lost cat report with the same private details, showing her phone number
    Then Petra receives an alert about "Mrkva"
    And none of the private details appear in the alert
    When Ana opens the private link from the email "Još jedan korak: potvrdi e-mail za svoj oglas"
    And a visitor follows the link to the report in Petra's alert
    Then the report page offers to call "091 778 1234"

  @short_expiry
  Scenario: No private detail appears in a reminder or on the pages its links open
    # On the instance whose reminders come seconds after posting (bdd/run.py).
    Given Ana has confirmed her email address
    When Ana receives the first reminder
    Then none of the private details appear in the reminder
    When a visitor follows the "still looking" link in Ana's reminder
    Then none of the private details appear on the page or in its source
    When a visitor follows the "home" link in Ana's reminder
    Then none of the private details appear on the page or in its source

  Scenario: No private detail appears in an alert or on the pages its links open
    Given Petra gets alerts for cats within 5 km of Trešnjevka
    When Ana posts another lost cat report with the same private details
    Then Petra receives an alert about "Mrkva"
    And none of the private details appear in the alert
    When a visitor follows the link to the report in Petra's alert
    Then none of the private details appear on the page or in its source
    When a visitor follows the stop link in Petra's alert
    Then none of the private details appear on the page or in its source
    When a visitor follows the confirmation link in Petra's email
    Then none of the private details appear on the page or in its source

  Scenario: No private detail appears in an English alert or on the English pages its links open
    When Emma asks on the English site for alerts for cats within 5 km of Trešnjevka
    Then Emma receives the email to confirm her alerts, in English
    When she confirms her alerts from that email
    And Ana posts another lost cat report with the same private details
    Then none of the private details appear in Emma's English alert or on the pages its links open

  Scenario: An email about a find nearby shows nothing private of the finder, and the finder learns nothing of the owner
    Given Petra has posted a lost cat report named "Luna" in Zrinjevac, asking to hear about finds nearby
    And Petra has opened the private link to "Luna"
    When Ana posts a found cat report with the same private details
    Then Petra receives an email "Netko je u blizini prijavio mačku"
    And none of the private details appear in the email about finds nearby
    When a visitor follows the stop link in Petra's email about finds nearby
    Then none of the private details appear on the page or in its source
    And nothing Ana was shown or emailed contains Petra's address or the place of her report

  Scenario: The pages of vets and shelters show nothing internal and nothing private of a report
    # Who phoned a place is internal, and a place that is not published is
    # not public. Both places and the name are invented.
    Given the moderator has added these places:
      | name                      | hours           | published |
      | Izmišljena ambulanta Šapa | round the clock | yes       |
      | Probna ambulanta Brk      | round the clock | no        |
    When a visitor opens the emergency page for Grad Zagreb
    Then none of the private details appear on the page or in its source
    And the page and its source name "Izmišljena ambulanta Šapa" but neither who checked it nor the unpublished place
    When a visitor opens the page of vets and shelters for Grad Zagreb
    Then none of the private details appear on the page or in its source
    And the page and its source name "Izmišljena ambulanta Šapa" but neither who checked it nor the unpublished place
    When a visitor downloads the map data of vets and shelters
    Then none of the private details appear in it
    And the map data names "Izmišljena ambulanta Šapa" but neither who checked it nor the unpublished place
    And the map data has only these keys: type, generatedAt, snapshotLine, features
    And each place in the map data has only these properties: name, kind, kindLabel, address, state, stateLine, roundTheClock, phone, phoneHref, directions, hoursNote, note, website, knownLine, usesRegister

  Scenario: Asking for the location sends it nowhere
    # The nearest vets are worked out in the browser (static/js/nearest-vets.js):
    # where the visitor is never goes into an address, a request, a cookie,
    # the browser's storage or the page. The place is invented.
    Given Marko's browser knows he is in the centre of Zagreb and lets the site know
    And the moderator has added these places:
      | name                      | hours |
      | Izmišljena ambulanta Šapa | none  |
    When Marko opens the emergency page and the nearest vets are shown
    Then no request his browser made carries where he is
    And his browser has asked no other site for anything
    And his position is in no cookie, no storage and nowhere in the page

  Scenario: A published place shows nothing of where its draft was collected from
    # A draft's source addresses, what they say and its key in the drafts
    # file stay in the administration, also when the place is published from
    # its website alone and the page names the day they were read. The
    # place and its sources are invented.
    Given these draft places are loaded from a file:
      | name                   |
      | Probna nacrt ambulanta |
    And the moderator has published "Probna nacrt ambulanta" without a phone call
    When a visitor opens the emergency page for Grad Zagreb
    Then the page and its source name "Probna nacrt ambulanta" but nothing of where it was collected from
    When a visitor opens the page of vets and shelters for Grad Zagreb
    Then the page and its source name "Probna nacrt ambulanta" but nothing of where it was collected from
    When a visitor downloads the map data of vets and shelters
    Then the map data names "Probna nacrt ambulanta" but nothing of where it was collected from

  Scenario: A place from the register shows nothing of its register row
    # The note with the row's line, the row's address in the dataset and the
    # import key stay in the administration (the OIB is stored nowhere). Only the dataset's own
    # page is linked, as its licence asks. The place and its row are invented.
    Given these register places are loaded from a file:
      | name                         |
      | Probna ambulanta iz upisnika |
    And the moderator has published "Probna ambulanta iz upisnika" without a phone call
    When a visitor opens the emergency page for Grad Zagreb
    Then the page and its source name "Probna ambulanta iz upisnika" but nothing of where it was collected from
    When a visitor opens the page of vets and shelters for Grad Zagreb
    Then the page and its source name "Probna ambulanta iz upisnika" but nothing of where it was collected from
    When a visitor downloads the map data of vets and shelters
    Then the map data names "Probna ambulanta iz upisnika" but nothing of where it was collected from

  Scenario Outline: <first-aid page> shows nothing private, no editor's note, no hidden search words and no draft
    # An entry's note for the editor and its "words people type" never
    # reach a page; neither does an entry a vet has not read.
    Given the first-aid entry "cokolada" is published as compared with its sources
    And the first-aid drafts are loaded
    When a visitor opens <first-aid page>
    Then none of the private details appear on the page or in its source
    And the page's source has neither the editor's note nor the hidden search words of "cokolada", nor the draft "ljiljani"

    Examples:
      | first-aid page                              |
      | the first-aid list                          |
      | the first-aid search for chocolate          |
      | the first-aid entry about chocolate         |
      | the English first-aid list                  |
      | the English first-aid search for chocolate  |
      | the English first-aid entry about chocolate |

  Scenario: The staff's view of a first-aid draft shows neither its editor's note nor its hidden search words
    Given the first-aid drafts are loaded
    When the moderator signs in to the administration
    And the moderator opens the first-aid entry "ljiljani"
    Then the moderator's page has neither the editor's note nor the hidden search words of "ljiljani"
    When the moderator opens the first-aid list
    Then the moderator's page has neither the editor's note nor the hidden search words of "ljiljani"

  Scenario Outline: <guide page> shows nothing private, no editor's note, no hidden search words and no draft
    # The guide's note for the editor and its "words people type" never
    # reach a page; neither does an entry nobody has checked.
    Given the guide's test entries are published as compared with their sources, "probna-mrkva" left a draft
    When a visitor opens <guide page>
    Then none of the private details appear on the page or in its source
    And the page's source has neither the guide's editor's note nor the hidden search words of "probna-tuna", nor the draft "probna-mrkva"

    Examples:
      | guide page                         |
      | the guide list                     |
      | the guide search for tuna          |
      | the guide entry about tuna         |
      | the English guide list             |
      | the English guide search for tuna  |
      | the English guide entry about tuna |

  Scenario: The staff's view of a guide draft shows neither its editor's note nor its hidden search words
    Given the guide's test entries are loaded as drafts
    When the moderator signs in to the administration
    And the moderator opens the guide entry "probna-tuna"
    Then the moderator's page has neither the guide's editor's note nor the hidden search words of "probna-tuna"
    When the moderator opens the guide list
    Then the moderator's page has neither the guide's editor's note nor the hidden search words of "probna-tuna"

  Scenario: Fresh links go to each stored spelling of an address with only its own reports
    # The database compares addresses without case, and with some locales it
    # also takes a dotless "ı" for an "i". Links never go to another stored
    # address than their own, however alike. A browser sends the domain of an
    # email field in ASCII; a script sends it as typed, and so does Ana here.
    Given Ana's browser sends email addresses as typed
    And Ana has posted a lost cat report named "Crni" with the address "ana@mačke.example.test"
    And Ana has posted a lost cat report named "Bijeli" with the address "Ana@mačke.example.test"
    And Marko has posted a lost cat report named "Sivi" with the address "ana@macke.example.test"
    When Ana asks for new links for "ana@mačke.example.test"
    Then "ana@mačke.example.test" receives two emails "Tvoje poveznice", one naming only "Crni" and one naming only "Bijeli"
    And no email "Tvoje poveznice" went to "ana@macke.example.test"

  Scenario: The photo of an animal no longer alive is only in its report page's fold
    When Ana posts that a cat was found dead in Trešnjevka, with a photo
    Then the photo's address appears nowhere but inside the report page's fold
