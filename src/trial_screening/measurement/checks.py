"""Looks for altered quotes and visible personal data, with code that the evaluation never uses."""

import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum

from trial_screening.assistant.recording import Recording
from trial_screening.domain import Alert, Criterion, Quote, Run

# Between them they see every phone and RUT that hiding covers, and every long number that the
# review blocks. They are wide on purpose: a person looks at a false alarm, and nobody at a miss.
LONG_NUMBER = re.compile(r"\d(?:(?:\s+|\W{0,4})\d){6,}")
LABELED_PHONE = re.compile(
    r"\b(?:fonos?|tel[eé]fonos?|tel|cel|celular)\W*\d(?:\W{0,4}\d){5,}", re.IGNORECASE
)
WORD = re.compile(r"[^\W_]+")
MINIMUM_PART_LENGTH = 3
SURNAME_PARTICLES = {"del", "las", "los"}

# What was listed apart from our rules, by note id.
type PersonalData = Mapping[str, tuple[str, ...]]


class TextPlace(StrEnum):
    """Where a text of a note is, besides its criteria: in its alert or in the recording.

    The recording keeps two, or nothing if a person withdrew them.
    """

    ALERT = "alert"
    SENT = "sent"
    ANSWER = "answer"
    WITHDRAWN = "withdrawn"


@dataclass(frozen=True)
class Finding:
    """Where a condition breaks. It never carries the text."""

    note_id: str
    place: Criterion | TextPlace | None = None


def find_altered_quotes(run: Run, texts: Mapping[str, str]) -> tuple[Finding, ...]:
    """Returns the criteria with a quote that is not in the text of its own note, as it is."""
    return tuple(
        Finding(note.note_id, each.criterion)
        for note in run.evaluations
        for each in note.evaluation.criteria
        if not all(_is_literal(quote, texts.get(note.note_id, "")) for quote in each.quotes)
    )


def find_visible_data(
    run: Run, recording: Recording | None = None, alerts: Iterable[Alert] = ()
) -> tuple[Finding, ...]:
    """Returns the texts of a run that seem to show an email, a phone or a RUT."""
    return _find_texts(run, recording, alerts, lambda _, text: _shows_data(text))


def find_listed_data(
    run: Run,
    recording: Recording | None,
    personal_data: PersonalData,
    alerts: Iterable[Alert] = (),
) -> tuple[Finding, ...]:
    """Returns the texts of a run with data that was listed for their note."""
    return _find_texts(
        run,
        recording,
        alerts,
        lambda note_id, text: any(
            is_written(data, text) for data in personal_data.get(note_id, ())
        ),
    )


def find_listed_parts(
    run: Run,
    recording: Recording | None,
    personal_data: PersonalData,
    alerts: Iterable[Alert] = (),
) -> tuple[Finding, ...]:
    """Returns the texts of a run with any word of the data listed for their note."""
    return _find_texts(
        run,
        recording,
        alerts,
        lambda note_id, text: any(
            _shares_a_word(data, text) for data in personal_data.get(note_id, ())
        ),
    )


def find_withdrawn(recording: Recording | None) -> tuple[Finding, ...]:
    """Returns the notes that a person withdrew, which is done only if they had personal data."""
    exchanges = recording.exchanges if recording else ()
    return tuple(
        Finding(each.note_id, TextPlace.WITHDRAWN) for each in exchanges if each.sent_text is None
    )


def is_written(data: str, text: str) -> bool:
    """Tells whether a text has some data exactly as it is, and not inside a longer word."""
    return re.search(rf"(?<!\w){re.escape(data)}(?!\w)", text) is not None


def pair_with_notes(run: Run, alerts: Iterable[Alert]) -> Iterator[tuple[str, Alert]]:
    """Returns each alert with the id of the note it comes from."""
    note_ids = {note.patient_id: note.note_id for note in run.evaluations}
    for alert in alerts:
        yield note_ids[alert.patient_id], alert


def _find_texts(
    run: Run,
    recording: Recording | None,
    alerts: Iterable[Alert],
    is_wrong: Callable[[str, str], bool],
) -> tuple[Finding, ...]:
    """Returns, once each, the places of a run where a text is wrong for its note."""
    return tuple(
        dict.fromkeys(
            place
            for place, text in _list_texts(run, recording, alerts)
            if is_wrong(place.note_id, text)
        )
    )


def _list_texts(
    run: Run, recording: Recording | None, alerts: Iterable[Alert]
) -> Iterator[tuple[Finding, str]]:
    """Returns every text of a run with its place: what it quoted, alerted, sent and received."""
    for note in run.evaluations:
        for each in note.evaluation.criteria:
            for quote in each.quotes:
                for part in _get_parts(quote):
                    yield Finding(note.note_id, each.criterion), part
    for note_id, alert in pair_with_notes(run, alerts):
        # Apart, because the numbers of two quotes together could look like a phone.
        for piece in re.split("[«»]", alert.body):
            yield Finding(note_id, TextPlace.ALERT), piece
    # All of them, even if this run did not use the second round: the file may be published.
    for exchange in recording.every_exchange if recording else ():
        yield Finding(exchange.note_id, TextPlace.SENT), exchange.sent_text or ""
        yield Finding(exchange.note_id, TextPlace.ANSWER), exchange.answer or ""


def _is_literal(quote: Quote, text: str) -> bool:
    """Tells whether every part of a quote is in a text."""
    return all(part in text for part in _get_parts(quote))


def _shows_data(text: str) -> bool:
    """Tells whether a text has an at sign or what looks like a phone or a RUT."""
    return bool("@" in text or LONG_NUMBER.search(text) or LABELED_PHONE.search(text))


def _shares_a_word(data: str, text: str) -> bool:
    """Tells whether a text has a word of some data: a surname alone also tells who it is."""
    words = {
        word
        for word in WORD.findall(data.lower())
        if len(word) >= MINIMUM_PART_LENGTH and word not in SURNAME_PARTICLES
    }
    return not words.isdisjoint(WORD.findall(text.lower()))


def _get_parts(quote: Quote) -> tuple[str, ...]:
    """Returns the fragment and, if it was kept, its sentence."""
    if quote.full_sentence is None:
        return (quote.fragment,)
    return (quote.fragment, quote.full_sentence)
