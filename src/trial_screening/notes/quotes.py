"""Copies quotes from a note, and rejects those that are not literally in it."""

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import replace

from trial_screening.domain import (
    Criterion,
    Diagnosis,
    NoReading,
    NoteFacts,
    Quote,
    Readings,
    StudyParticipation,
    UnknownReason,
)
from trial_screening.privacy.text import Marker

# The period of "8.4" has no space after it, and the one of "Sra." does not end a sentence.
SENTENCE_END = re.compile(
    r"(?<!\bsr)(?<!\bsra)(?<!\bsrta)(?<!\bdr)(?<!\bdra)\.(?=\s|$)|[\r\n]", re.IGNORECASE
)
QUOTATION_MARKS = "\"'«»“”‘’"


def find_fragment(text: str, fragment: str) -> Iterator[tuple[int, int]]:
    """Finds each place of a fragment, whatever its spaces, quotation marks and encoding are."""
    characters = [each for each in unicodedata.normalize("NFC", fragment) if not each.isspace()]
    if not characters:
        return
    pattern = r"\s*".join(
        f"[{QUOTATION_MARKS}]" if each in QUOTATION_MARKS else re.escape(each)
        for each in characters
    )
    # A whole word at both ends, because "8,4" is not in "18,4".
    for match in re.finditer(rf"(?<!\w){pattern}(?!\w)", text):
        yield match.span()


def find_sentence(text: str, position: int) -> tuple[int, int]:
    """Returns where the sentence around a position starts and ends, with its final period."""
    ends = [match.end() for match in SENTENCE_END.finditer(text)]
    start = max((end for end in ends if end <= position), default=0)
    end = min((end for end in ends if end > position), default=len(text))
    sentence = text[start:end]
    start += len(sentence) - len(sentence.lstrip())
    return start, start + len(sentence.strip())


def quote_span(text: str, start: int, end: int) -> Quote:
    """Copies a fragment, and its sentence unless it has a marker."""
    sentence_start, sentence_end = find_sentence(text, start)
    sentence = text[sentence_start:sentence_end]
    return Quote(text[start:end], None if _has_marker(sentence) else sentence)


def keep_literal_quotes(facts: NoteFacts, original: str) -> NoteFacts:
    """Leaves unverified every criterion with a quote that is not in the original note."""
    # Dropping only the bad mention could hide that the note contradicts itself.
    unverified = {
        criterion.value: NoReading(UnknownReason.UNVERIFIED)
        for criterion in Criterion
        if not all(
            _is_literal(quote, original)
            for quote in _collect_quotes(getattr(facts, criterion.value))
        )
    }
    return replace(facts, **unverified)


def _is_literal(quote: Quote, original: str) -> bool:
    """Tells whether the fragment and its sentence are in the note as they are, with no marker."""
    texts = (quote.fragment, quote.full_sentence or quote.fragment)
    # The note itself may come with something that looks like a marker.
    return all(text in original and not _has_marker(text) for text in texts)


def _has_marker(text: str) -> bool:
    """Tells whether a text shows that something was hidden."""
    return any(marker in text for marker in Marker)


def _collect_quotes(answer: Readings | NoReading) -> Iterator[Quote]:
    """Returns every quote of a criterion, also those of a date that could not be read."""
    if isinstance(answer, NoReading):
        yield from answer.quotes
        return
    for mention in answer.mentions:
        yield from mention.quotes
        if isinstance(mention.content, Diagnosis | StudyParticipation) and isinstance(
            mention.content.date, NoReading
        ):
            yield from mention.content.date.quotes
