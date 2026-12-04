"""What kind of characters a text is made of: checks that several apps share.

Python's own ``str.isdigit()`` and a reader's eye disagree about what a digit
or an empty space is; the rules a bank, a chip reader or a scam filter needs
are written once here.
"""

import unicodedata


def is_ascii_digits(text: str) -> bool:
    """True for one or more of 0 to 9 and nothing else.

    ``str.isdigit()`` alone is also true for Arabic-Indic, fullwidth and
    superscript digits, which banks and chip registries do not accept."""
    return text.isascii() and text.isdigit()


def without_format_characters(text: str) -> str:
    """The text without invisible formatting characters (Unicode category Cf:
    zero-width spaces and joiners, right-to-left overrides, soft hyphens),
    which change how a text reads or matches without being seen."""
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
