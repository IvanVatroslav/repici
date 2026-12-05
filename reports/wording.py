"""Words about one animal that must agree with it in Croatian.

Croatian adjectives and past participles take the grammatical gender of the
noun: "Nestala mačka", "Nestao mačak", "Nestao pas", "Nestala životinja".
Every label that names what happened to a report's animal comes from here,
so cards, the report page, the poster, the share image, share texts, emails
and the admin say it the same way. The English source strings carry a
context (``pgettext``) per noun, because English uses one word for all.

A cat is "mačka" (feminine) unless its sex is male ("mačak"); a dog is
"pas" (masculine) whatever its sex; any other animal is "životinja"
(feminine).

A found or spotted report of an animal that is no longer alive
(``Report.is_dead``) is named by its "kind", ``found_dead`` or
``spotted_dead`` (``kind()``): "Pronađena uginula mačka", "Dog seen dead".
The asks in share texts stay those of its report type.
"""

from django.utils.translation import pgettext

# The noun an animal is called by: decides the grammatical gender.
CAT_F, CAT_M, DOG, OTHER = "cat", "tomcat", "dog", "animal"
FEMININE_NOUNS = (CAT_F, OTHER)
DEAD_TYPES = ("found", "spotted")
FOUND_DEAD, SPOTTED_DEAD = "found_dead", "spotted_dead"


def kind(report_type: str, is_dead: bool) -> str:
    """What the words name: the report type, or ``found_dead`` and
    ``spotted_dead`` for an animal found or seen no longer alive. A lost
    report never is."""
    if is_dead and report_type in DEAD_TYPES:
        return f"{report_type}_dead"
    return report_type


def _base(report_kind: str) -> str:
    """The report type a kind belongs to: ``found_dead`` is a found report."""
    return report_kind.removesuffix("_dead")


def noun(species: str, sex: str = "") -> str:
    """The noun, which sets the gender: sex matters only for a cat ("mačak")."""
    if species == "cat":
        return CAT_M if sex == "male" else CAT_F
    if species == "dog":
        return DOG
    return OTHER


def _gender(species: str, sex: str) -> str:
    return "feminine" if noun(species, sex) in FEMININE_NOUNS else "masculine"


def headline(report_type: str, species: str, sex: str = "") -> str:
    """What happened to which animal: "Nestala mačka", "Pronađen pas"."""
    n = noun(species, sex)
    table = {
        ("lost", CAT_F): pgettext("headline, female or unknown cat", "Lost cat"),
        ("lost", CAT_M): pgettext("headline, male cat", "Lost cat"),
        ("lost", DOG): pgettext("headline", "Lost dog"),
        ("lost", OTHER): pgettext("headline", "Lost animal"),
        ("found", CAT_F): pgettext("headline, female or unknown cat", "Found cat"),
        ("found", CAT_M): pgettext("headline, male cat", "Found cat"),
        ("found", DOG): pgettext("headline", "Found dog"),
        ("found", OTHER): pgettext("headline", "Found animal"),
        ("spotted", CAT_F): pgettext("headline, female or unknown cat", "Spotted cat"),
        ("spotted", CAT_M): pgettext("headline, male cat", "Spotted cat"),
        ("spotted", DOG): pgettext("headline", "Spotted dog"),
        ("spotted", OTHER): pgettext("headline", "Spotted animal"),
        (FOUND_DEAD, CAT_F): pgettext("headline, female or unknown cat", "Cat found dead"),
        (FOUND_DEAD, CAT_M): pgettext("headline, male cat", "Cat found dead"),
        (FOUND_DEAD, DOG): pgettext("headline", "Dog found dead"),
        (FOUND_DEAD, OTHER): pgettext("headline", "Animal found dead"),
        (SPOTTED_DEAD, CAT_F): pgettext("headline, female or unknown cat", "Cat seen dead"),
        (SPOTTED_DEAD, CAT_M): pgettext("headline, male cat", "Cat seen dead"),
        (SPOTTED_DEAD, DOG): pgettext("headline", "Dog seen dead"),
        (SPOTTED_DEAD, OTHER): pgettext("headline", "Animal seen dead"),
    }
    # An unknown type reads as a sighting: "seen" claims the least.
    return table.get((report_type, n), table[("spotted", n)])


def chip(report_type: str, species: str, sex: str = "") -> str:
    """The one-word type on a card's photo: "Nestala", "Nestao"."""
    if _gender(species, sex) == "feminine":
        table = {
            "lost": pgettext("type chip, feminine", "Lost"),
            "found": pgettext("type chip, feminine", "Found"),
            "spotted": pgettext("type chip, feminine", "Spotted"),
            FOUND_DEAD: pgettext("type chip, feminine", "Found dead"),
            SPOTTED_DEAD: pgettext("type chip, feminine", "Seen dead"),
        }
    else:
        table = {
            "lost": pgettext("type chip, masculine", "Lost"),
            "found": pgettext("type chip, masculine", "Found"),
            "spotted": pgettext("type chip, masculine", "Spotted"),
            FOUND_DEAD: pgettext("type chip, masculine", "Found dead"),
            SPOTTED_DEAD: pgettext("type chip, masculine", "Seen dead"),
        }
    return table.get(report_type, table["spotted"])


def event_label(report_type: str, species: str, sex: str = "") -> str:
    """What the report's date is: "Zadnji put viđena", "Pronađen", "Viđena"."""
    report_type = _base(report_type)
    if _gender(species, sex) == "feminine":
        table = {
            "lost": pgettext("event, feminine", "Last seen"),
            "found": pgettext("event, feminine", "Found"),
            "spotted": pgettext("event, feminine", "Seen"),
        }
    else:
        table = {
            "lost": pgettext("event, masculine", "Last seen"),
            "found": pgettext("event, masculine", "Found"),
            "spotted": pgettext("event, masculine", "Seen"),
        }
    return table.get(report_type, table["spotted"])


def seen_question(species: str, sex: str = "") -> str:
    """The report page's question for a lost animal: "Jesi li vidio/la ovu mačku?"."""
    n = noun(species, sex)
    return {
        CAT_F: pgettext("report page, female or unknown cat", "Have you seen this cat?"),
        CAT_M: pgettext("report page, male cat", "Have you seen this cat?"),
        DOG: pgettext("report page, dog", "Have you seen this dog?"),
        OTHER: pgettext("report page, animal", "Have you seen this animal?"),
    }[n]


def poster_question(species: str, sex: str = "") -> str:
    """The poster's question for a lost animal, to strangers ("vi"):
    "Jeste li vidjeli ovu mačku? Javite se."."""
    n = noun(species, sex)
    return {
        CAT_F: pgettext("female or unknown cat", "Have you seen this cat? Get in touch."),
        CAT_M: pgettext("male cat", "Have you seen this cat? Get in touch."),
        DOG: pgettext("dog", "Have you seen this dog? Get in touch."),
        OTHER: pgettext("animal", "Have you seen this animal? Get in touch."),
    }[n]


def poster_tip(species: str, sex: str = "") -> str:
    """The poster's last line for a lost animal: do not chase it ("je", "ga")."""
    if _gender(species, sex) == "feminine":
        return pgettext(
            "poster, feminine", "Please do not chase her. Note the exact place and get in touch."
        )
    return pgettext(
        "poster, masculine", "Please do not chase him. Note the exact place and get in touch."
    )


def call_to_action(report_type: str, species: str, sex: str = "") -> str:
    """The short line above the address on the share image."""
    feminine = _gender(species, sex) == "feminine"
    if report_type == "lost":
        if feminine:
            return pgettext("share image, feminine", "Seen her? Get in touch:")
        return pgettext("share image, masculine", "Seen him? Get in touch:")
    if feminine:
        return pgettext("share image, feminine", "Is she yours? Get in touch:")
    return pgettext("share image, masculine", "Is he yours? Get in touch:")


def title(name: str, report_type: str, species: str, sex: str = "") -> str:
    """A report's title: its name, or "Pronađena mačka" without one.

    Never the place: the area with its district ("Jarun, Trešnjevka - jug")
    would wrap a card's title to three lines, and the place has its own line.
    """
    return name or headline(report_type, species, sex)


def group_ask(report_type: str, species: str, sex: str = "") -> str:
    """The end of a post for a group of people (plural "you"), before the link."""
    feminine = _gender(species, sex) == "feminine"
    if report_type == "lost":
        if feminine:
            return pgettext("group post, feminine", "If you see her, get in touch here:")
        return pgettext("group post, masculine", "If you see him, get in touch here:")
    if feminine:
        return pgettext("group post, feminine", "If she is yours, get in touch here:")
    return pgettext("group post, masculine", "If he is yours, get in touch here:")


def looks(name: str, colour_labels: list[str], species: str, sex: str = "") -> str:
    """The name and colours for a short post: "Mrvica, siva i bijela".

    The colour words are written for "boja" (feminine), so after a masculine
    noun they follow "boja:" instead of agreeing with the animal.
    """
    colours = ", ".join(str(c).lower() for c in colour_labels)
    if colours and _gender(species, sex) == "masculine":
        colours = pgettext("colour list", "colour: %(colours)s") % {"colours": colours}
    text = ", ".join(part for part in (name, colours) if part)
    return text[:1].upper() + text[1:]


def short_ask(report_type: str, species: str, sex: str = "") -> str:
    """The end of a short message (Viber, the link preview), before the link."""
    feminine = _gender(species, sex) == "feminine"
    if report_type == "lost":
        if feminine:
            return pgettext("short ask, feminine", "If you see her, get in touch:")
        return pgettext("short ask, masculine", "If you see him, get in touch:")
    if feminine:
        return pgettext("short ask, feminine", "If she is yours, get in touch:")
    return pgettext("short ask, masculine", "If he is yours, get in touch:")


def group_text_ask(report_type: str, species: str, sex: str = "") -> str:
    """The ask of the longer text for a neighbourhood's Facebook group."""
    feminine = _gender(species, sex) == "feminine"
    if report_type == "lost":
        if feminine:
            return pgettext(
                "group text, feminine",
                "If you see her, do not chase her: note the place and get in touch here, "
                "free and without signing up:",
            )
        return pgettext(
            "group text, masculine",
            "If you see him, do not chase him: note the place and get in touch here, "
            "free and without signing up:",
        )
    if report_type == "found":
        if feminine:
            return pgettext(
                "group text, feminine",
                "If she is yours or you know whose she is, get in touch here, "
                "free and without signing up:",
            )
        return pgettext(
            "group text, masculine",
            "If he is yours or you know whose he is, get in touch here, "
            "free and without signing up:",
        )
    if feminine:
        return pgettext(
            "group text, feminine", "If she is yours, look at the report and get in touch:"
        )
    return pgettext("group text, masculine", "If he is yours, look at the report and get in touch:")


def caption_ask(report_type: str, species: str, sex: str = "") -> str:
    """The ask in an Instagram caption, where the link cannot be tapped."""
    feminine = _gender(species, sex) == "feminine"
    if report_type == "lost":
        if feminine:
            return pgettext("caption, feminine", "If you see her, get in touch through the report.")
        return pgettext("caption, masculine", "If you see him, get in touch through the report.")
    if report_type == "found":
        if feminine:
            return pgettext(
                "caption, feminine",
                "If she is yours or you know whose she is, get in touch through the report.",
            )
        return pgettext(
            "caption, masculine",
            "If he is yours or you know whose he is, get in touch through the report.",
        )
    if feminine:
        return pgettext("caption, feminine", "If she is yours, get in touch through the report.")
    return pgettext("caption, masculine", "If he is yours, get in touch through the report.")


def home_title(name: str, species: str, sex: str = "") -> str:
    """A lost animal that is back: "Mrkva je kod kuće", "Pas je kod kuće"."""
    if name:
        return pgettext("home", "%(name)s is home") % {"name": name}
    return {
        CAT_F: pgettext("home, female or unknown cat", "The cat is home"),
        CAT_M: pgettext("home, male cat", "The cat is home"),
        DOG: pgettext("home, dog", "The dog is home"),
        OTHER: pgettext("home, animal", "The animal is home"),
    }[noun(species, sex)]


def about(report_type: str, species: str, sex: str = "") -> str:
    """What a report is about, after "o" (the locative): "nestaloj mački"."""
    n = noun(species, sex)
    table = {
        ("lost", CAT_F): pgettext("about, female or unknown cat", "a lost cat"),
        ("lost", CAT_M): pgettext("about, male cat", "a lost cat"),
        ("lost", DOG): pgettext("about", "a lost dog"),
        ("lost", OTHER): pgettext("about", "a lost animal"),
        ("found", CAT_F): pgettext("about, female or unknown cat", "a found cat"),
        ("found", CAT_M): pgettext("about, male cat", "a found cat"),
        ("found", DOG): pgettext("about", "a found dog"),
        ("found", OTHER): pgettext("about", "a found animal"),
        ("spotted", CAT_F): pgettext("about, female or unknown cat", "a spotted cat"),
        ("spotted", CAT_M): pgettext("about, male cat", "a spotted cat"),
        ("spotted", DOG): pgettext("about", "a spotted dog"),
        ("spotted", OTHER): pgettext("about", "a spotted animal"),
        (FOUND_DEAD, CAT_F): pgettext("about, female or unknown cat", "a cat found dead"),
        (FOUND_DEAD, CAT_M): pgettext("about, male cat", "a cat found dead"),
        (FOUND_DEAD, DOG): pgettext("about", "a dog found dead"),
        (FOUND_DEAD, OTHER): pgettext("about", "an animal found dead"),
        (SPOTTED_DEAD, CAT_F): pgettext("about, female or unknown cat", "a cat seen dead"),
        (SPOTTED_DEAD, CAT_M): pgettext("about, male cat", "a cat seen dead"),
        (SPOTTED_DEAD, DOG): pgettext("about", "a dog seen dead"),
        (SPOTTED_DEAD, OTHER): pgettext("about", "an animal seen dead"),
    }
    return table.get((report_type, n), table[("spotted", n)])


def died_title(name: str, species: str, sex: str = "") -> str:
    """A lost animal its owner found no longer alive, quietly: "Mrkva je
    pronađena, ali više nije živa", "Pas je pronađen, ali više nije živ"."""
    feminine = _gender(species, sex) == "feminine"
    if name:
        if feminine:
            return pgettext("died, feminine", "%(name)s was found, but is no longer alive") % {
                "name": name
            }
        return pgettext("died, masculine", "%(name)s was found, but is no longer alive") % {
            "name": name
        }
    return {
        CAT_F: pgettext("died, female or unknown cat", "The cat was found, but is no longer alive"),
        CAT_M: pgettext("died, male cat", "The cat was found, but is no longer alive"),
        DOG: pgettext("died, dog", "The dog was found, but is no longer alive"),
        OTHER: pgettext("died, animal", "The animal was found, but is no longer alive"),
    }[noun(species, sex)]


def died_chip(species: str, sex: str = "") -> str:
    """The status of such a report on its page: "Pronađena, nije živa"."""
    if _gender(species, sex) == "feminine":
        return pgettext("status, feminine", "Found, not alive")
    return pgettext("status, masculine", "Found, not alive")
