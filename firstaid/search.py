"""The search of first aid and the food guide: which entries a typed phrase finds, best first.

Pure functions over the entries of both lists (tens of entries, loaded for
the list anyway), standard library only. Each word of the phrase is
compared with the words of an entry's name, its "words people type" and its
summary line, in the page's language:

- case, Croatian letters and "đ"/"dj" are folded ("cokolada" is "čokolada");
- a word that shares all but its last two letters with another counts
  (Croatian endings: "čokoladu", "ljiljane"; English plurals: "grapes"),
  if those letters are under a third of the shorter word, so "povrće" is
  not "povraća";
- a word of five letters or more with a small typo counts a little less
  (``difflib``'s ratio, at least ``TYPO_RATIO``), if it keeps its first
  letter, so "smije" is not "zmije" and "eating" is not "breathing";
- filler words and verbs people put round the thing are dropped
  ("pas pojeo čokoladu", "my cat is having tremors");
- a named animal ("mačka", "dog") is not searched for, but an entry about
  only the other animal counts half;
- a phrase that says the pet already ate it ("pojeo", "swallowed") favours
  first aid, a phrase that asks whether it may ("smije li", "is it safe")
  favours the guide, and so does "can ... eat" ("može li pas jesti"); with
  neither, or both, first aid wins a tie, because the person may be in a
  hurry;
- a food the guide allows, wholly or with care, never stands above first
  aid for a symptom or an injury: "my dog is vomiting grass" leads with
  the vet, not with grass.

Why not Postgres (``unaccent``, ``pg_trgm``): docs/DECISIONS.md, "First aid".
"""

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

# How much a matching word counts, by where in the entry it was found.
NAME_WEIGHT = 3.0
WORDS_WEIGHT = 2.5
SUMMARY_WEIGHT = 1.0
# How much a word counts, by how closely it matched.
EXACT = 1.0
SAME_STEM = 0.9
TYPO = 0.75
# Endings: a word may differ from another in at most this many final letters,
# and the shared start must be at least this long.
ENDING_LETTERS = 2
MIN_STEM = 4
# The differing ending is also under one part in this many of the shorter word.
ENDING_PARTS = 3
# A typo is forgiven only in words this long, at this similarity.
MIN_TYPO_LENGTH = 5
TYPO_RATIO = 0.8
# Less than one exact summary word is no match at all.
MIN_SCORE = 1.0
# An entry scoring under this share of the best one is left out.
TAIL_FRACTION = 0.3
# An entry about only the other animal than the one named counts this much.
OTHER_ANIMAL_FACTOR = 0.5
# An entry of the part the phrase asks for (first aid or the guide) counts this much more.
INTENT_FACTOR = 1.5
# The two parts the search covers.
AID, GUIDE = "aid", "guide"
MAX_QUERY_LENGTH = 200
MAX_QUERY_WORDS = 12


def _words(text: str) -> list[str]:
    return text.split()


# Already folded (``fold``): no Croatian letters, "dj" as "d".
FILLER_WORDS = frozenset(
    _words(
        """
        ako ali bi bila bilo bio da do drugi gdje ili iz ja je jedan jedna jos ju kad
        kako koji koja koje li me meni mi mo moj moja moje moju mu na nam nas nego neki
        nesto nije njegov njen od on ona ono oni pa po pod sa se si sta sto su sve ta
        taj te ti to toga uz vec za sam smo ste mora moze treba trebam sada sad danas
        jucer malo puno vise jako odmah upravo dobio dobila ima imao imala dogodilo
        napravio napravila radi pomoc pomozite hitno molim ucinim uciniti uraditi radim
        napraviti an and are as at be been by can could did do does for from has have
        having he her his how if in into is it its just might my of on or our she should
        so some something that the their them then there this too was we what when which
        who will with would you your eat eating
        got gets get getting happened help think thinks maybe now please urgent urgently
        veterinar veterinara veterinaru vet vets ljubimac ljubimca pet pets zivotinja
        zivotinju zivotinje animal animals
        """
    )
)

# Already folded. Words that say the pet already ate or licked it: first
# aid. Not searched for, like the filler words.
EATEN_WORDS = frozenset(
    _words(
        """
        pojeo pojela pojelo pojeli jeo jela progutao progutala progutalo polizao polizala
        lizao lizala ate eaten swallowed swallow licked lick
        """
    )
)
# Words that ask whether it may have it: the guide. Not searched for: they
# are in many guide summaries ("Brokula smije, ali..."), so they found
# entries the phrase was not about.
QUESTION_WORDS = frozenset(
    _words(
        """
        smije smiju smijem smijes smijemo dati dam dajem dajes davati hraniti hranim
        hranis safe allowed give giving feed feeding
        """
    )
)
# "Can ... eat" asks it too, unless it is said with "not" ("my dog can't
# eat", "pas ne može jesti" is a symptom). Not searched for.
CAN_WORDS = frozenset(_words("can could may might should moze mogu mozes"))
EAT_WORDS = frozenset(_words("eat have jesti jede jedu pojesti"))
NOT_WORDS = frozenset(_words("not cannot ne t"))

ANIMAL_WORDS = {
    "cat": frozenset(
        _words(
            """
            macka macke macki macku mackom macak maca mace maci macu macic macici
            macji macja cat cats kitten kittens kitty
            """
        )
    ),
    "dog": frozenset(
        _words(
            """
            pas psa psu psom psi pse psima kuja kuje kujica stene stenca stenci
            stenad cuko dog dogs puppy puppies pup
            """
        )
    ),
}


@dataclass(frozen=True)
class Document:
    """What the search reads of one entry, in one language."""

    # AID or GUIDE.
    section: str
    slug: str
    name: str
    # How the name sorts in the page's language (firstaid.public.name_order).
    name_order: tuple
    words: str
    summary: str
    # "cat", "dog" or "both".
    animal: str
    # First aid for a symptom or an injury (the kind "emergency").
    is_symptom: bool
    # A guide entry whose verdict is "fine" or "careful".
    is_allowed_food: bool


def fold(text: str) -> str:
    """Lower case without Croatian letters: "Čokoladu, Đurđica" -> "cokoladu, durdica"."""
    folded = text.casefold().replace("đ", "d")
    without_marks = "".join(
        char for char in unicodedata.normalize("NFKD", folded) if not unicodedata.combining(char)
    )
    return without_marks.replace("dj", "d")


def words_of(text: str) -> list[str]:
    """The folded words of ``text``: letters and digits only."""
    return re.findall(r"[a-z0-9]+", fold(text))


@dataclass(frozen=True)
class Query:
    words: tuple[str, ...]
    # "cat", "dog" or None when the phrase names neither or both.
    animal: str | None
    # AID, GUIDE or None when the phrase says neither or both.
    favours: str | None


def _asks(words: list[str]) -> bool:
    if any(word in QUESTION_WORDS for word in words):
        return True
    typed = set(words)
    return bool(typed & CAN_WORDS and typed & EAT_WORDS and not typed & NOT_WORDS)


def _favoured(words: list[str]) -> str | None:
    eaten = any(word in EATEN_WORDS for word in words)
    asks = _asks(words)
    if eaten == asks:
        return None
    return AID if eaten else GUIDE


def read_query(text: str) -> Query:
    """The words worth searching for, the animal the phrase names and the part it asks for."""
    named = set()
    kept = []
    every = words_of(text[:MAX_QUERY_LENGTH])
    for word in every:
        animal = next((kind for kind, words in ANIMAL_WORDS.items() if word in words), None)
        if animal:
            named.add(animal)
        elif (
            word not in FILLER_WORDS
            and word not in EATEN_WORDS
            and word not in QUESTION_WORDS
            and word not in EAT_WORDS
            and len(word) > 1
            and word not in kept
        ):
            kept.append(word)
    return Query(
        words=tuple(kept[:MAX_QUERY_WORDS]),
        animal=named.pop() if len(named) == 1 else None,
        favours=_favoured(every),
    )


def word_match(typed: str, known: str) -> float:
    """How well a typed word matches a word of an entry: 0 for not at all."""
    if typed == known:
        return EXACT
    shorter = min(len(typed), len(known))
    if shorter >= MIN_STEM:
        shared = 0
        for left, right in zip(typed, known, strict=False):
            if left != right:
                break
            shared += 1
        ending = shorter - shared
        if (
            shared >= MIN_STEM
            and ending <= ENDING_LETTERS
            and ending * ENDING_PARTS < shorter
            and abs(len(typed) - len(known)) <= ENDING_LETTERS
        ):
            return SAME_STEM
    if (
        shorter >= MIN_TYPO_LENGTH
        # A typo rarely changes the first letter; a different word often does.
        and typed[0] == known[0]
        and SequenceMatcher(None, typed, known).ratio() >= TYPO_RATIO
    ):
        return TYPO
    return 0.0


def _best(typed: str, known_words: list[str]) -> float:
    return max((word_match(typed, known) for known in known_words), default=0.0)


def score(query: Query, document: Document) -> float:
    """The entry's score for the phrase: the sum, over the phrase's words, of
    each word's best match, weighted by where it was found."""
    fields = (
        (NAME_WEIGHT, words_of(document.name)),
        (WORDS_WEIGHT, words_of(document.words)),
        (SUMMARY_WEIGHT, words_of(document.summary)),
    )
    total = sum(
        max(weight * _best(typed, known) for weight, known in fields) for typed in query.words
    )
    if query.animal and document.animal not in (query.animal, "both"):
        total *= OTHER_ANIMAL_FACTOR
    if query.favours == document.section:
        total *= INTENT_FACTOR
    return total


def rank(text: str, documents: list[Document]) -> list[tuple[str, str]]:
    """(section, slug) of the entries ``text`` finds, best first; empty if none."""
    query = read_query(text)
    if not query.words:
        return []
    scored = [(score(query, document), document) for document in documents]
    scored = [(points, document) for points, document in scored if points >= MIN_SCORE]
    if not scored:
        return []
    # Entries that share only a side word with the phrase ("auto" in "udario
    # ga auto") would bury the answer under a long list.
    floor = max(points for points, _document in scored) * TAIL_FRACTION
    kept = [(points, document) for points, document in scored if points >= floor]
    # A food the guide allows never stands above first aid for a symptom: it
    # ranks as if it scored no more than the lowest such entry, and after it.
    symptom_low = min((points for points, d in kept if d.is_symptom), default=None)

    def order(item):
        points, document = item
        is_held_down = document.is_allowed_food and symptom_low is not None
        if is_held_down:
            points = min(points, symptom_low)
        # An entry about exactly the animal named wins a tie over "both".
        exact_animal = query.animal is not None and document.animal == query.animal
        # Then first aid before the guide: the person may be in a hurry.
        return (
            -points,
            is_held_down,
            not exact_animal,
            document.section != AID,
            document.name_order,
        )

    return [(document.section, document.slug) for _points, document in sorted(kept, key=order)]
