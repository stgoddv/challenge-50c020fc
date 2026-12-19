"""Looks for altered quotes and visible personal data, with code that the evaluation never uses."""

import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum

from trial_screening.assistant.recording import Recording
from trial_screening.domain import Criterion, Quote, Run

# Between them they see every phone and RUT that hiding covers, and every long number that the
# review blocks. They are wide on purpose: a person looks at a false alarm, and nobody at a miss.
LONG_NUMBER = re.compile(r"\d(?:(?:\s+|\W{0,4})\d){6,}")
LABELED_PHONE = re.compile(
    r"\b(?:fonos?|tel[eé]fonos?|tel|cel|celular)\W*\d(?:\W{0,4}\d){5,}", re.IGNORECASE
)
MINIMUM_PART_LENGTH = 3
SURNAME_PARTICLES = {"del", "las", "los"}

# What a person listed, by note id.
type PersonalData = Mapping[str, tuple[str, ...]]


class RecordedText(StrEnum):
    """The two texts that a recording keeps of a note."""

    SENT = "sent"
    ANSWER = "answer"


@dataclass(frozen=True)
class Finding:
    """Where a condition breaks. It never carries the text."""

    note_id: str
    place: Criterion | RecordedText | None = None


def find_altered_quotes(run: Run, texts: Mapping[str, str]) -> tuple[Finding, ...]:
    """Returns the criteria with a quote that is not in the text of its own note, as it is."""
    return tuple(
        Finding(note.note_id, each.criterion)
        for note in run.evaluations
        for each in note.evaluation.criteria
        if not all(_is_literal(quote, texts.get(note.note_id, "")) for quote in each.quotes)
    )


def find_visible_data(run: Run, recording: Recording | None = None) -> tuple[Finding, ...]:
    """Returns the quotes and recorded texts that seem to show an email, a phone or a RUT."""
    return _find_texts(run, recording, lambda _, text: _shows_data(text))


def find_listed_data(
    run: Run, recording: Recording | None, personal_data: PersonalData
) -> tuple[Finding, ...]:
    """Returns the quotes and recorded texts with something that a person listed for their note."""

    def has_listed_data(note_id: str, text: str) -> bool:
        return any(_mentions(text, data) for data in personal_data.get(note_id, ()))

    return _find_texts(run, recording, has_listed_data)


def _find_texts(
    run: Run, recording: Recording | None, is_wrong: Callable[[str, str], bool]
) -> tuple[Finding, ...]:
    """Returns, once each, the places of a run where a text is wrong for its note."""
    return tuple(
        dict.fromkeys(
            place for place, text in _list_texts(run, recording) if is_wrong(place.note_id, text)
        )
    )


def _list_texts(run: Run, recording: Recording | None) -> Iterator[tuple[Finding, str]]:
    """Returns every text that a run left, with its place: what it quoted, sent and received."""
    for note in run.evaluations:
        for each in note.evaluation.criteria:
            for quote in each.quotes:
                for part in _get_parts(quote):
                    yield Finding(note.note_id, each.criterion), part
    if recording is None:
        return
    # The recording may have more notes than the run.
    note_ids = {note.note_id for note in (*run.evaluations, *run.unprocessed)}
    for exchange in recording.exchanges:
        if exchange.note_id in note_ids:
            yield Finding(exchange.note_id, RecordedText.SENT), exchange.sent_text or ""
            yield Finding(exchange.note_id, RecordedText.ANSWER), exchange.answer or ""


def _is_literal(quote: Quote, text: str) -> bool:
    """Tells whether every part of a quote is in a text."""
    return all(part in text for part in _get_parts(quote))


def _shows_data(text: str) -> bool:
    """Tells whether a text has an at sign or what looks like a phone or a RUT."""
    return bool("@" in text or LONG_NUMBER.search(text) or LABELED_PHONE.search(text))


def _mentions(text: str, data: str) -> bool:
    """Tells whether a text has any part of some data: a surname alone also tells who it is."""
    parts = [
        part
        for part in data.split()
        if len(part) >= MINIMUM_PART_LENGTH and part.lower() not in SURNAME_PARTICLES
    ]
    return any(
        re.search(rf"(?<!\w){re.escape(part)}(?!\w)", text, re.IGNORECASE)
        for part in parts or [data]
    )


def _get_parts(quote: Quote) -> tuple[str, ...]:
    """Returns the fragment and, if it was kept, its sentence."""
    if quote.full_sentence is None:
        return (quote.fragment,)
    return (quote.fragment, quote.full_sentence)
