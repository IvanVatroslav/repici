Feature: Words that agree with the animal
  Croatian adjectives take the gender of the noun. A cat is "mačka" unless it
  is known to be male ("mačak"), a dog is "pas", anything else "životinja";
  every label that says what happened follows that.

  Marko is a visitor.

  Scenario: The words agree with the animal
    Given these reports were posted:
      | poster | kind  | animal | place      | name  | sex  | area       |
      | Ana    | lost  | cat    | Trešnjevka | Mrkva |      | Trešnjevka |
      | Ivo    | lost  | cat    | Jarun      | Medo  | male |            |
      | Luka   | found | dog    | Jarun      |       |      | Jarun      |
      | Petra  | found | other  | Maksimir   |       |      | Sesvete    |
    When Marko opens the report page of "Mrkva"
    Then he sees the badges "Nestala, Mačka, Aktivan"
    And he sees "Zadnji put viđena"
    When Marko opens the report page of "Medo"
    Then he sees the badges "Nestao, Mačka, Aktivan"
    And he sees "Zadnji put viđen"
    And he does not see "Zadnji put viđena"
    When Marko opens the report page of "Sesvete"
    Then he sees the heading "Pronađena životinja · Sesvete, Maksimir"
    When Marko opens the report page of "Jarun"
    Then he sees the heading "Pronađen pas · Jarun, Trešnjevka - jug"
    And he sees the badges "Pronađen, Pas, Aktivan"
