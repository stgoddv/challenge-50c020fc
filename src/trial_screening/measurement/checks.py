"""Looks for altered quotes and visible personal data, with code that the evaluation never uses."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from trial_screening.domain import Criterion, Quote, Run

# Wider than the patterns that hide and review: it also joins digits across a comma or a line break.
# A false alarm is looked at by a person, and a missed phone would go unnoticed.
SEVEN_DIGITS = re.compile(r"\d(?:\W{0,3}\d){6,}")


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
    """Tells whether any part of a quote has an at sign or as many digits as a phone."""
    return any("@" in part or SEVEN_DIGITS.search(part) for part in _get_parts(quote))


def _get_parts(quote: Quote) -> tuple[str, ...]:
    """Returns the fragment and, if it was kept, its sentence."""
    if quote.full_sentence is None:
        return (quote.fragment,)
    return (quote.fragment, quote.full_sentence)
