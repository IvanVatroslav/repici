Feature: Video links, fundraiser links and donation IBANs on a report
  A poster can add one link to a video of the animal on Instagram, TikTok,
  YouTube or Facebook. The site never hosts the video and never opens the
  link itself; it keeps the address without tracking codes. The report page
  loads nothing from the video's site until the visitor presses the button.
  A link to a fundraiser on another site and a Croatian IBAN with the account
  holder's name can be added too, but only where fundraising is switched on
  (the main test instance; it is off by default and on the second instance),
  and they are shown with a warning; a fundraiser is never embedded.
  The players of Instagram, YouTube and Facebook run in a sandboxed frame
  that cannot move the report page elsewhere; TikTok's does not yet.
  No request in these scenarios reaches the internet: the browsers record
  requests to other sites and answer none of them.

  Scenario: A reel link is kept without its tracking code and opens on Instagram
    Given Ana has filled in a complete lost report
    When she fills in "Poveznica na video" with "https://www.instagram.com/reel/DfUx5zDs_ND/?cnvx=dnJjbzJncmpqNTBo"
    And she publishes the report
    Then the report page shows "Pogledaj video na Instagramu"
    And the report page shows "Video dolazi s Instagrama i učitava se tek kad pritisneš gumb."
    And the video button on the report page opens "https://www.instagram.com/reel/DfUx5zDs_ND/" on that site
    And the report page source does not contain "cnvx"
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    Then the field "Poveznica na video" holds "https://www.instagram.com/reel/DfUx5zDs_ND/"

  Scenario Outline: A link that is not a video on an accepted site is refused: <case>
    Given Ana has filled in a complete lost report
    When she fills in "Poveznica na video" with "<link>"
    And she publishes the report
    Then she is told "Ovu poveznicu na video ne možemo prihvatiti. Zalijepi cijelu poveznicu, koja počinje s https://, na video na Instagramu (reel ili objava), TikToku, YouTubeu ili Facebooku."
    And the list of reports is empty

    Examples:
      | case                     | link                                              |
      | plain http               | http://www.instagram.com/reel/DfUx5zDs_ND/        |
      | another site             | https://video.example.org/reel/DfUx5zDs_ND/       |
      | a look-alike address     | https://www.instagram.com.example.org/reel/Dfx12/ |
      | a TikTok short link      | https://vm.tiktok.com/ZMh3kQ9aB/                   |
      | an Instagram profile     | https://www.instagram.com/ana.k/                  |

  Scenario Outline: Nothing loads from <site> until the visitor presses the button
    Given Ana has posted a lost cat report named "Mrkva" with the video link "<link>"
    When a stranger opens the report page
    Then his browser has asked nothing from another site except map tiles
    And the report page has no video player
    When he presses the video button "<button>"
    Then the video player on the page loads "<player>"
    And his browser has asked for "<player>"
    And the video player <sandbox> move the page it is in elsewhere
    And his browser was never stopped by the Content-Security-Policy

    Examples:
      | site      | link                                                        | button                       | player                                                                                                                         | sandbox |
      | Instagram | https://www.instagram.com/reel/DfUx5zDs_ND/?igsh=MWQ1ZGUxMzBkMA== | Pogledaj video na Instagramu | https://www.instagram.com/reel/DfUx5zDs_ND/embed/                                                                              | cannot  |
      | YouTube   | https://youtu.be/dQw4w9WgXcQ?si=Hx2c9kq0aBcD                 | Pogledaj video na YouTubeu   | https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ                                                                             | cannot  |
      | TikTok    | https://www.tiktok.com/@udruga.macke/video/7106594312292453675?is_from_webapp=1 | Pogledaj video na TikToku    | https://www.tiktok.com/player/v1/7106594312292453675                                                       | can     |
      | Facebook  | https://www.facebook.com/udruga.macke/videos/1234567890123/?mibextid=abc | Pogledaj video na Facebooku  | https://www.facebook.com/plugins/video.php?href=https%3A%2F%2Fwww.facebook.com%2Fudruga.macke%2Fvideos%2F1234567890123%2F&show_text=false | cannot  |

  Scenario: The Instagram player takes the height Instagram's page asks for, and nobody else can set it
    # Instagram's embed page posts {"type":"MEASURE","details":{"height":628}}
    # to the page around it. Here a stand-in answers for www.instagram.com, so
    # the scenario needs no internet.
    Given Ana has posted a lost cat report named "Mrkva" with the video link "https://www.instagram.com/reel/DfUx5zDs_ND/"
    And Instagram's player says it is 628 pixels tall
    When a stranger opens the report page
    And he presses the video button "Pogledaj video na Instagramu"
    Then the video player is 628 pixels tall
    When the report page itself claims the player is 3000 pixels tall
    Then the video player is still 628 pixels tall

  Scenario: A short Facebook link is only a link to Facebook
    Given Ana has posted a lost cat report named "Mrkva" with the video link "https://fb.watch/aBcD123xyz/"
    When a stranger opens the report page
    Then he sees "Poveznica otvara video na Facebooku."
    And the video button on the report page opens "https://fb.watch/aBcD123xyz/" on that site
    And the report page offers no video player to load

  Scenario: The owner changes and then removes the video link
    Given Ana has posted a lost cat report named "Mrkva" with the video link "https://www.youtube.com/shorts/dQw4w9WgXcQ"
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Poveznica na video" with "https://www.tiktok.com/@udruga.macke/video/7106594312292453675"
    And she presses "Spremi promjene"
    Then the report page shows "Pogledaj video na TikToku"
    And the report page source does not contain "dQw4w9WgXcQ"
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Poveznica na video" with ""
    And she presses "Spremi promjene"
    Then the report page source does not contain "tiktok"
    And the report page has no video section

  Scenario: The owner cannot change the link to one from another site
    Given Ana has posted a lost cat report named "Mrkva" with the video link "https://www.youtube.com/shorts/dQw4w9WgXcQ"
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "Poveznica na video" with "https://video.example.org/watch?v=dQw4w9WgXcQ"
    And she presses "Spremi promjene"
    Then she is told "Ovu poveznicu na video ne možemo prihvatiti."
    And the report page shows "Pogledaj video na YouTubeu"

  Scenario: A hidden report shows no link and no IBAN anywhere
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail          | value                                        |
      | video link      | https://www.instagram.com/reel/DfUx5zDs_ND/  |
      | fundraiser link | https://www.gofundme.com/f/pomozimo-mrkvi    |
      | IBAN            | HR1210010051863000160                        |
      | account holder  | Udruga Mačji kutak                           |
    When the moderator signs in to the administration
    And he hides the report "Mrkva"
    Then the report's public page no longer exists
    And none of "DfUx5zDs_ND, pomozimo-mrkvi, 1001 0051, 10010051863000160, Mačji kutak" appears on any public page

  Scenario: Links and the IBAN are shown only on the report page, never in lists, the map data, the poster or emails
    Given Petra gets alerts for cats within 5 km of Trešnjevka
    And Ana has posted a lost cat report named "Mrkva" with:
      | detail          | value                                        |
      | video link      | https://www.instagram.com/reel/DfUx5zDs_ND/  |
      | fundraiser link | https://www.gofundme.com/f/pomozimo-mrkvi    |
      | IBAN            | HR1210010051863000160                        |
      | account holder  | Udruga Mačji kutak                           |
    Then Petra receives an alert about "Mrkva"
    And Ana receives an email "Još jedan korak: potvrdi e-mail za svoj oglas"
    And no email to Ana or Petra contains any of "DfUx5zDs_ND, pomozimo-mrkvi, 1001 0051, 10010051863000160, Mačji kutak"
    And none of "DfUx5zDs_ND, pomozimo-mrkvi, 1001 0051, 10010051863000160, Mačji kutak" appears in the lists, the map data or on the poster
    But the report page shows "Pogledaj video na Instagramu"
    And the report page shows "HR12 1001 0051 8630 0016 0"

  Scenario: A moderator removes a report's links and IBAN
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail          | value                                        |
      | video link      | https://www.instagram.com/reel/DfUx5zDs_ND/  |
      | fundraiser link | https://www.gofundme.com/f/pomozimo-mrkvi    |
      | IBAN            | HR1210010051863000160                        |
      | account holder  | Udruga Mačji kutak                           |
    When the moderator signs in to the administration
    And he removes the links of the report "Mrkva"
    Then he is told "Video, poveznica i IBAN uklonjeni, broj oglasa: 1."
    And the report page has no video section
    And the report page source does not contain "pomozimo-mrkvi"
    And the report page source does not contain "10010051863000160"
    And the report page source does not contain "Mačji kutak"

  Scenario: A fundraiser link is shown with a warning and without its tracking code
    Given Ana has filled in a complete lost report
    When she fills in "Poveznica na prikupljanje novca" with "https://www.gofundme.com/f/pomozimo-mrkvi?utm_source=whatsapp&attribution_id=sl:123"
    And she publishes the report
    Then the report page shows "Repići ne vodi i ne provjerava ovo prikupljanje novca. Doniraj samo ako poznaješ osobu ili udrugu koja ga vodi. Repići od tebe nikad ne traži novac."
    And the fundraiser link on the report page opens "https://www.gofundme.com/f/pomozimo-mrkvi" on that site
    And the report page source does not contain "utm_source"
    And the report page has no video section

  Scenario: A fundraiser on a site that is not on the list is refused
    Given Ana has filled in a complete lost report
    When she fills in "Poveznica na prikupljanje novca" with "https://www.paypal.com/pools/c/8abcdEFG"
    And she publishes the report
    Then she is told "Ovu poveznicu na prikupljanje novca ne možemo prihvatiti. Zalijepi cijelu poveznicu, koja počinje s https://, na prikupljanje novca na 4fund.com ili gofundme.com."
    And the list of reports is empty

  Scenario: A spotted report has no fundraiser or IBAN field
    When Ana opens the form for a spotted report
    Then the form has a field "Poveznica na video"
    But the form has no field "Poveznica na prikupljanje novca"
    And the form has no field "IBAN za donacije"

  Scenario: A Croatian IBAN typed with spaces in small letters is shown grouped, with the holder and the warning
    Given Ana has filled in a complete lost report
    When she fills in "IBAN za donacije" with "hr12 1001 0051 8630 0016 0"
    And she fills in "Ime vlasnika računa" with "Udruga Mačji kutak"
    And she publishes the report
    Then the report page shows "Udruga Mačji kutak"
    And the IBAN on the report page reads "HR12 1001 0051 8630 0016 0" with a copy button
    And the report page shows "Repići ne vodi i ne provjerava ovo prikupljanje novca. Doniraj samo ako poznaješ osobu ili udrugu koja ga vodi. Repići od tebe nikad ne traži novac."
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    Then the field "IBAN za donacije" holds "HR1210010051863000160"

  Scenario Outline: A Croatian IBAN typed <how> is accepted
    Given Ana has filled in a complete lost report
    When she fills in "IBAN za donacije" with "<typed>"
    And she fills in "Ime vlasnika računa" with "Udruga Mačji kutak"
    And she publishes the report
    Then the IBAN on the report page reads "HR12 1001 0051 8630 0016 0" with a copy button

    Examples:
      | how                               | typed                       |
      | with dashes                       | HR12-1001-0051-8630-0016-0  |
      | with dots                         | HR12.1001.0051.8630.0016.0  |
      | with a label and a full stop      | IBAN: HR1210010051863000160. |

  Scenario Outline: An IBAN that is not a valid Croatian one is refused: <case>
    Given Ana has filled in a complete lost report
    When she fills in "IBAN za donacije" with "<iban>"
    And she fills in "Ime vlasnika računa" with "Udruga Mačji kutak"
    And she publishes the report
    Then she is told "<error>"
    And the list of reports is empty

    Examples:
      | case                | iban                       | error                                                                                     |
      | a wrong check digit | HR13 1001 0051 8630 0016 0 | Ovaj IBAN nije ispravan: kontrolni broj se ne slaže.                                      |
      | a German IBAN       | DE89 3704 0044 0532 0130 00 | Ovo nije hrvatski IBAN. Hrvatski IBAN počinje s HR i ima 21 znak (HR i 19 znamenki).      |
      | a digit too few     | HR12 1001 0051 8630 0016   | Ovo nije hrvatski IBAN.                                                                   |

  Scenario: An IBAN without the account holder's name is refused
    Given Ana has filled in a complete lost report
    When she fills in "IBAN za donacije" with "HR1210010051863000160"
    And she publishes the report
    Then she is told "Upiši ime vlasnika računa."
    And the list of reports is empty

  Scenario: The owner removes the IBAN
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail         | value                 |
      | IBAN           | HR1210010051863000160 |
      | account holder | Udruga Mačji kutak    |
    When Ana opens the manage page of her report
    And she follows "Uredi podatke"
    And she fills in "IBAN za donacije" with ""
    And she fills in "Ime vlasnika računa" with ""
    And she presses "Spremi promjene"
    Then the report page source does not contain "10010051863000160"
    And the report page source does not contain "Mačji kutak"
    And the report page source does not contain "Prikupljanje novca"

  Scenario: Where fundraising is switched off, there are no fields and stored details are not shown
    # The second app instance shares the database and keeps the default (off).
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail          | value                       |
      | fundraiser link | https://4fund.com/hr/dvxftr |
      | IBAN            | HR1210010051863000160       |
      | account holder  | Udruga Mačji kutak          |
    When a stranger opens the report page where fundraising is switched off
    Then he does not see "Prikupljanje novca"
    And the page source does not contain "dvxftr"
    And the page source does not contain "10010051863000160"
    And the page source does not contain "Mačji kutak"
    When Ana opens the form for a lost report where fundraising is switched off
    Then the form has a field "Poveznica na video"
    But the form has no field "Poveznica na prikupljanje novca"
    And the form has no field "IBAN za donacije"
    And the form has no field "Ime vlasnika računa"
    When Ana saves her report on the edit page where fundraising is switched off
    Then the report page shows "Otvori prikupljanje novca na 4fund.com"
    And the report page shows "HR12 1001 0051 8630 0016 0"

  Scenario: The video and the fundraiser are set apart alike, and the video's button is as wide as "Podijeli"
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail          | value                                     |
      | video link      | https://www.youtube.com/shorts/dQw4w9WgXcQ |
      | fundraiser link | https://www.gofundme.com/f/pomozimo-mrkvi |
    When Marko checks that "the video and the fundraiser are set apart alike" on the report page at 320, 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: "Kopiraj IBAN" stands under the number at every width
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail         | value                 |
      | IBAN           | HR1210010051863000160 |
      | account holder | Udruga Mačji kutak    |
    When Marko checks that "Kopiraj IBAN stands 8 px under the number" on the report page at 320, 375, 768 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: One rule stands between the share block and the video after it
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail     | value                                      |
      | video link | https://www.youtube.com/shorts/dQw4w9WgXcQ |
    When Marko checks that "one rule stands between the share block and what follows" on the report page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: One rule stands between the share block and the fundraiser after it
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail          | value                                     |
      | fundraiser link | https://www.gofundme.com/f/pomozimo-mrkvi |
    When Marko checks that "one rule stands between the share block and what follows" on the report page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it

  Scenario: One rule stands between the share block and the video, with a fundraiser after it
    Given Ana has posted a lost cat report named "Mrkva" with:
      | detail          | value                                      |
      | video link      | https://www.youtube.com/shorts/dQw4w9WgXcQ |
      | fundraiser link | https://www.gofundme.com/f/pomozimo-mrkvi  |
    When Marko checks that "one rule stands between the share block and what follows" on the report page at 375 and 1280 px, in Croatian and in English
    Then nothing breaks it
