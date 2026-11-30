"""Parameter types used in the step texts. Imported by environment.py, which
behave loads before the step modules."""

import parse
from behave import register_type

from .people import PERSON_PATTERN


@parse.with_pattern(rf"(?:{PERSON_PATTERN}|she|he)")
def parse_person(text: str) -> str:
    return text


@parse.with_pattern(r"(?:lost|found|spotted)")
def parse_kind(text: str) -> str:
    return text


@parse.with_pattern(r"(?:cat|dog)")
def parse_species(text: str) -> str:
    return text


@parse.with_pattern(r"\d+")
def parse_number(text: str) -> int:
    return int(text)


@parse.with_pattern(r'[^"]*')
def parse_quoted(text: str) -> str:
    """The text between double quotes in a step (never runs past a quote)."""
    return text


register_type(
    Person=parse_person, Kind=parse_kind, Species=parse_species, N=parse_number, Q=parse_quoted
)
