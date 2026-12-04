Feature: Privacy on public pages
  The poster's email and phone, the microchip number, the secret mark and the
  exact pin are never public: not on any page, not in the page source, not in
  the map data, not in a reminder email or an alert email or on the pages
  their links open, and not in what a visitor's browser asks a video's site
  for. The public place is rounded to about 150 m, and photos
  are re-saved without their hidden location data.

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
      | public page                         |
      | the home page                       |
      | the list of reports                 |
      | the list of reports near Maksimir   |
      | the list including resolved reports |
      | the map page                        |
      | the report page                     |
      | the contact page                    |
      | the poster page                     |
      | the privacy page                    |
      | the alerts page                     |
      | the page after asking for alerts    |

  Scenario: No private detail appears in the map data
    When a visitor downloads the map data
    Then none of the private details appear in it

  Scenario: The public place is near the exact pin, but not at it
    When a visitor downloads the map data
    Then the report's public place is within 150 m of the exact pin
    But it is not the exact pin
    And the circle on the report page is drawn around the same public place

  Scenario: Stored photos carry no location data
    When a visitor downloads the report's photo and its thumbnail
    Then neither file contains EXIF data or GPS coordinates

  Scenario: The share image carries no hidden data
    # The share image is a picture, so the text checks above cannot read what
    # is drawn on it: this checks only that the file has no metadata. What is
    # drawn comes only from the public report (reports/share_card.py reads a
    # PublicReport), and its address is checked in the report page's source.
    When a visitor downloads the report's share image
    Then the share image carries no EXIF data or GPS coordinates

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
