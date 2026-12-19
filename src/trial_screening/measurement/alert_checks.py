"""Looks for what is wrong in the alerts of a run, without the code that writes them."""

import re
from collections.abc import Iterable, Iterator, Mapping

from trial_screening.domain import (
    Alert,
    CriterionEvaluation,
    MissingPart,
    NoteEvaluation,
    Outcome,
    Run,
)
from trial_screening.measurement.checks import Finding, shows_data
from trial_screening.study.wording import CRITERION_NAMES, MISSING_PART_NAMES

MAXIMUM_WORDS = 60
PATIENT_ID = re.compile(r"PAC-\d+")
QUOTE = re.compile(r"«([^»]*)»")
# Where what is pending ends.
FIRST_ANSWER = re.compile(r"Se cumple:|Exclusiones que no se dan:")


def count_quotes(alerts: Iterable[Alert]) -> int:
    """Returns how many quotes the alerts show."""
    return sum(len(QUOTE.findall(alert.body)) for alert in alerts)


def find_wrong_alerts(run: Run, alerts: Iterable[Alert]) -> tuple[Finding, ...]:
    """Returns the notes without the alert they need, with one too many, or with a wrong one."""
    bodies = {note.patient_id: [] for note in run.evaluations}
    for alert in alerts:
        bodies[alert.patient_id].append(alert.body)
    return tuple(
        Finding(note.note_id)
        for note in run.evaluations
        if not _has_right_alerts(note, bodies[note.patient_id])
    )


def find_altered_alerts(
    run: Run, texts: Mapping[str, str], alerts: Iterable[Alert]
) -> tuple[Finding, ...]:
    """Returns the notes whose alert has a quote that is not in their text, as it is."""
    return tuple(
        Finding(note_id)
        for note_id, alert in _pair_with_notes(run, alerts)
        if not all(quote in texts.get(note_id, "") for quote in QUOTE.findall(alert.body))
    )


def find_exposed_alerts(run: Run, alerts: Iterable[Alert]) -> tuple[Finding, ...]:
    """Returns the notes whose alert seems to show an email, a phone or a RUT."""
    return tuple(
        Finding(note_id)
        for note_id, alert in _pair_with_notes(run, alerts)
        # Read apart, because the numbers of two quotes together could look like a phone.
        if any(shows_data(piece) for piece in re.split("[«»]", alert.body))
    )


def _pair_with_notes(run: Run, alerts: Iterable[Alert]) -> Iterator[tuple[str, Alert]]:
    """Returns each alert with the id of the note it comes from."""
    note_ids = {note.patient_id: note.note_id for note in run.evaluations}
    for alert in alerts:
        yield note_ids[alert.patient_id], alert


def _has_right_alerts(note: NoteEvaluation, bodies: list[str]) -> bool:
    """Tells whether a note has no alert if it was discarded, and a single right one if not."""
    if note.evaluation.outcome is Outcome.NOT_CANDIDATE:
        return not bodies
    return len(bodies) == 1 and _is_right(note, bodies[0])


def _is_right(note: NoteEvaluation, body: str) -> bool:
    """Tells whether an alert is short, names only its patient and covers the seven criteria."""
    if len(body.split()) > MAXIMUM_WORDS or set(PATIENT_ID.findall(body)) != {note.patient_id}:
        return False
    first_answer = FIRST_ANSWER.search(body)
    end = first_answer.start() if first_answer else len(body)
    pending, answered = body[:end], body[end:]
    return all(
        _names_pending(each, pending) if each.unknown_reason else _tells_answer(each, answered)
        for each in note.evaluation.criteria
    )


def _names_pending(evaluation: CriterionEvaluation, text: str) -> bool:
    """Tells whether a text names a criterion without an answer and, if it needs one, its part."""
    words = QUOTE.sub("", text).lower()
    names = []
    if evaluation.missing_part:
        names.append(MISSING_PART_NAMES[evaluation.missing_part])
    if evaluation.missing_part in (None, MissingPart.EXACT_DATE):
        names.append(CRITERION_NAMES[evaluation.criterion])
    return all(name.lower() in words for name in names)


def _tells_answer(evaluation: CriterionEvaluation, text: str) -> bool:
    """Tells whether a text names a criterion with an answer, or shows its quotes."""
    if CRITERION_NAMES[evaluation.criterion].lower() in QUOTE.sub("", text).lower():
        return True
    shown = QUOTE.findall(text)
    return bool(evaluation.quotes) and all(each.fragment in shown for each in evaluation.quotes)
