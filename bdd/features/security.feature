Feature: Security headers and the lockout of the administration's sign-in
  Every page is sent with a Content-Security-Policy that allows only what the
  site itself needs (its own scripts and styles, map tiles, the four video
  players a visitor may start) and a Permissions-Policy that switches off
  every browser feature the site does not use. The pages must still work
  under them: maps are drawn, photo previews appear, the poster shows its
  code. In every scenario of the suite, a page that the policy had to stop
  from doing something fails its scenario; here that is said out loud.

  The administration's sign-in locks for a while after a few wrong passwords
  for one user name from one address. The test instance locks after 3 wrong
  passwords, for 8 seconds.

  Scenario Outline: <page> is sent with both policies
    When a stranger asks for the page "<address>"
    Then the page comes with this Content-Security-Policy:
      | directive       | sources                                                                                               |
      | default-src     | 'none'                                                                                                |
      | script-src      | 'self'                                                                                                |
      | style-src       | 'self'                                                                                                |
      | img-src         | 'self' https://tile.openstreetmap.org blob: data:                                                     |
      | font-src        | 'self'                                                                                                |
      | connect-src     | 'self'                                                                                                |
      | frame-src       | https://www.youtube-nocookie.com https://www.instagram.com https://www.tiktok.com https://www.facebook.com |
      | form-action     | 'self'                                                                                                |
      | frame-ancestors | 'none'                                                                                                |
      | base-uri        | 'none'                                                                                                |
    And the page comes with a Permissions-Policy that allows only:
      | feature            | allowed for                                                                                                  |
      | geolocation        | self                                                                                                         |
      | clipboard-write    | self                                                                                                         |
      | autoplay           | self https://www.youtube-nocookie.com https://www.instagram.com https://www.tiktok.com https://www.facebook.com |
      | encrypted-media    | self https://www.youtube-nocookie.com https://www.instagram.com https://www.tiktok.com https://www.facebook.com |
      | fullscreen         | self https://www.youtube-nocookie.com https://www.instagram.com https://www.tiktok.com https://www.facebook.com |
      | picture-in-picture | self https://www.youtube-nocookie.com https://www.instagram.com https://www.tiktok.com https://www.facebook.com |
    And that Permissions-Policy switches off "camera, microphone, payment, usb, bluetooth, display-capture, browsing-topics"

    Examples:
      | page                  | address             |
      | The home page         | /                   |
      | The list of reports   | /oglasi/            |
      | The map               | /oglasi/karta/      |
      | A posting form        | /prijava/nestao/    |
      | The alerts form       | /obavijesti/        |
      | The privacy page      | /privatnost/        |
      | A page that is missing | /nema-te-stranice/ |

  Scenario: A report page with a map and a video button works under the policy
    Given Ana has posted a lost cat report named "Mrkva" with the video link "https://youtu.be/dQw4w9WgXcQ"
    When a stranger opens the report page
    Then he sees the approximate place drawn as a circle on a map
    And the map on the page has asked for its tiles
    And the report page shows 1 photo
    When he presses the video button "Pogledaj video na YouTubeu"
    Then the video player on the page loads "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    And his browser has asked for "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    And his browser was never stopped by the Content-Security-Policy

  Scenario: The map of all reports works under the policy
    Given Ana has posted a lost cat report named "Mrkva"
    When a stranger opens the map
    Then the map shows 1 places
    And the map on the page has asked for its tiles
    When he taps a place on the map
    Then the popup shows the report's small photo
    And his browser was never stopped by the Content-Security-Policy

  Scenario: The posting form shows a preview of a chosen photo under the policy
    Given Ana opens the form for a lost report
    When she adds the photo "ginger-cat.jpg"
    Then the form shows a preview of 1 chosen photo
    And the map on the page has asked for its tiles
    And her browser was never stopped by the Content-Security-Policy

  Scenario: The poster and the copy button work under the policy
    Given Ana has posted a lost cat report named "Mrkva"
    When Marko opens the report page
    Then the button "Kopiraj poveznicu" is offered
    When Marko follows "Ispiši plakat"
    Then the poster shows the report's photo
    And the QR code on the poster holds the address of the report page
    And the button "Ispiši" is offered
    And his browser was never stopped by the Content-Security-Policy

  Scenario: The administration works under the same policy
    Given Ana has posted a lost cat report named "Mrkva"
    When the moderator signs in to the administration
    And he opens the report "Mrkva" in the administration
    And he saves the report in the administration as it is
    And he looks through the administration's lists and forms
    Then the administration's pages came with the same Content-Security-Policy as the home page
    And his browser was never stopped by the Content-Security-Policy

  @small_limits
  Scenario: Three wrong passwords lock the sign-in, the right password included, until the wait is over
    When the moderator tries to sign in to the administration with a wrong password 2 times
    Then he sees "unesite ispravno korisničko ime i lozinku"
    When the moderator tries to sign in to the administration with a wrong password 1 time
    Then the sign-in is locked
    When the moderator tries to sign in to the administration with the right password
    Then the sign-in is locked
    When the lockout's wait of 8 seconds is over
    And the moderator signs in to the administration
    Then he sees "Administracija stranica"

  @small_limits
  Scenario: Signing in starts the count of wrong passwords again
    When the moderator tries to sign in to the administration with a wrong password 2 times
    And the moderator signs in to the administration
    And he signs out of the administration
    And the moderator tries to sign in to the administration with a wrong password 2 times
    Then he sees "unesite ispravno korisničko ime i lozinku"
    When the moderator signs in to the administration
    Then he sees "Administracija stranica"

  @small_limits
  Scenario: Wrong passwords for another user name do not lock the moderator out
    When a stranger tries to sign in to the administration as "netko-drugi" with a wrong password 3 times
    Then the sign-in is locked
    When the moderator signs in to the administration
    Then he sees "Administracija stranica"

  # Ids are matched by the exact alphabet and length the site makes, so a
  # malformed one never reaches the database (a NUL byte used to end in an
  # error page).
  Scenario Outline: An address with a malformed id is a page that is not there: <what>
    Then a visitor asking for "<address>" is shown the page that is not there

    Examples:
      | what                              | address                                               |
      | a NUL byte as a report            | /oglas/%00/                                           |
      | a NUL byte in a report's form     | /oglas/a%00b/kontakt/                                 |
      | a NUL byte as a share image       | /oglas/%00/slika.jpg                                  |
      | a NUL byte as a conversation      | /razgovor/%00/                                        |
      | a NUL byte with a private link    | /oglas/%00/vlasnik/abc/                               |
      | a NUL byte as a flag form         | /oglas/%00/sumnjiv/                                   |
      | a NUL byte as an alert            | /obavijesti/potvrdi/%00/abc/                          |
