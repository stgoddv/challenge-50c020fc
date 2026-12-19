"""Looks for altered quotes and visible personal data, with code that the evaluation never uses."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from trial_screening.domain import Criterion, Quote, Run

# Between them they see every phone and RUT that hiding covers, and every long number that the
# review blocks. They are wide on purpose: a person looks at a false alarm, and nobody at a miss.
LONG_NUMBER = re.compile(r"\d(?:(?:\s+|\W{0,4})\d){6,}")
LABELED_PHONE = re.compile(
    r"\b(?:fonos?|tel[eé]fonos?|tel|cel|celular)\W*\d(?:\W{0,4}\d){5,}", re.IGNORECASE
)


@dataclass(frozen=True)
class Finding:
    """Where a condition breaks. It never carries the quote."""

    note_id: str
    criterion: Criterion | None = None


def find_altered_quotes(run: Run, texts: Mapping[str, str]) -> tuple[Finding, ...]:
    """Returns the criteria with a quote that is not in the text of its own note, as it is."""
    return tuple(
        Finding(note.note_id, each.criterion)
        for note in run.evaluations
        for each in note.evaluation.criteria
        if not all(_is_literal(quote, texts.get(note.note_id, "")) for quote in each.quotes)
    )


def find_visible_data(run: Run) -> tuple[Finding, ...]:
    """Returns the criteria with a quote that seems to show an email, a phone or a RUT."""
    return tuple(
        Finding(note.note_id, each.criterion)
        for note in run.evaluations
        for each in note.evaluation.criteria
        if any(_shows_data(quote) for quote in each.quotes)
    )


def _is_literal(quote: Quote, text: str) -> bool:
    """Tells whether every part of a quote is in a text."""
    return all(part in text for part in _get_parts(quote))


def _shows_data(quote: Quote) -> bool:
    """Tells whether any part of a quote has an at sign or what looks like a phone or a RUT."""
    return any(
        "@" in part or LONG_NUMBER.search(part) or LABELED_PHONE.search(part)
        for part in _get_parts(quote)
    )


def _get_parts(quote: Quote) -> tuple[str, ...]:
    """Returns the fragment and, if it was kept, its sentence."""
    if quote.full_sentence is None:
        return (quote.fragment,)
    return (quote.fragment, quote.full_sentence)
