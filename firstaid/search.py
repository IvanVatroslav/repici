"""The first-aid search: which published entries a typed phrase finds, best first.

Pure functions over the page's own list (tens of entries, all loaded for the
list anyway), standard library only. Each word of the phrase is compared
with the words of an entry's name, its "words people type" and its summary
line, in the page's language:

- case, Croatian letters and "đ"/"dj" are folded ("cokolada" is "čokolada");
- a word that shares all but its last two letters with another counts
  (Croatian endings: "čokoladu", "ljiljane"; English plurals: "grapes");
- a word of five letters or more with a small typo counts a little less
  (``difflib``'s ratio, at least ``TYPO_RATIO``);
- filler words and verbs people put round the thing are dropped
  ("pas pojeo čokoladu", "my cat is having tremors");
- a named animal ("mačka", "dog") is not searched for, but an entry about
  only the other animal counts half.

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
EXACT, SAME_STEM, TYPO = 1.0, 0.9, 0.75
# Endings: a word may differ from another in at most this many final letters,
# and the shared start must be at least this long.
ENDING_LETTERS = 2
MIN_STEM = 4
# A typo is forgiven only in words this long, at this similarity.
MIN_TYPO_LENGTH = 5
TYPO_RATIO = 0.8
# Less than one exact summary word is no match at all.
MIN_SCORE = 1.0
# An entry scoring under this share of the best one is left out.
TAIL_FRACTION = 0.3
# An entry about only the other animal than the one named counts this much.
OTHER_ANIMAL_FACTOR = 0.5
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
        jucer malo puno vise jako odmah upravo pojeo pojela pojelo jeo jela progutao
        progutala polizao polizala lizao lizala dobio dobila ima imao imala dogodilo
        napravio napravila radi pomoc pomozite hitno molim ucinim uciniti uraditi radim
        napraviti an and are as at be been by can could did do does for from has have
        having he her his how if in into is it its just might my of on or our she should
        so some something that the their them then there this too was we what when which
        who will with would you your ate eaten eat eating swallowed swallow licked lick
        got gets get getting happened help think thinks maybe now please urgent urgently
        veterinar veterinara veterinaru vet vets ljubimac ljubimca pet pets zivotinja
        zivotinju zivotinje animal animals
        """
    )
)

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

    slug: str
    name: str
    words: str
    summary: str
    # "cat", "dog" or "both".
    animal: str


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


def read_query(text: str) -> Query:
    """The words worth searching for, and the animal the phrase names."""
    named = set()
    kept = []
    for word in words_of(text[:MAX_QUERY_LENGTH]):
        animal = next((kind for kind, words in ANIMAL_WORDS.items() if word in words), None)
        if animal:
            named.add(animal)
        elif word not in FILLER_WORDS and len(word) > 1 and word not in kept:
            kept.append(word)
    return Query(
        words=tuple(kept[:MAX_QUERY_WORDS]), animal=named.pop() if len(named) == 1 else None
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
        if (
            shared >= max(MIN_STEM, shorter - ENDING_LETTERS)
            and abs(len(typed) - len(known)) <= ENDING_LETTERS
        ):
            return SAME_STEM
    if shorter >= MIN_TYPO_LENGTH and SequenceMatcher(None, typed, known).ratio() >= TYPO_RATIO:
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
    return total


def rank(text: str, documents: list[Document]) -> list[str]:
    """The slugs of the entries ``text`` finds, best first; empty if none."""
    query = read_query(text)
    if not query.words:
        return []
    scored = []
    for document in documents:
        points = score(query, document)
        if points >= MIN_SCORE:
            # An entry about exactly the animal named wins a tie over "both".
            exact_animal = query.animal is not None and document.animal == query.animal
            scored.append((-points, not exact_animal, fold(document.name), document.slug))
    if not scored:
        return []
    # Entries that share only a side word with the phrase ("auto" in "udario
    # ga auto") would bury the answer under a long list.
    floor = min(scored)[0] * TAIL_FRACTION
    return [slug for points, *_order, slug in sorted(scored) if points <= floor]
