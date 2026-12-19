"""Looks for what is wrong in the alerts of a run, without the code that writes them."""

import re
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping

from trial_screening.domain import (
    Alert,
    CriterionEvaluation,
    MissingPart,
    NoteEvaluation,
    Outcome,
    Run,
    UnknownReason,
)
from trial_screening.measurement.checks import Finding, shows_data
from trial_screening.study.wording import CRITERION_NAMES, EXCLUSIONS, MISSING_PART_NAMES

MAXIMUM_WORDS = 60
PATIENT_ID = re.compile(r"PAC-\d+")
QUOTE = re.compile(r"«([^»]*)»")
COMMENT = re.compile(r"\([^)]*\)")
PENDING_HEADINGS = {
    UnknownReason.DOUBTFUL: "Confirmar, es dudoso",
    UnknownReason.UNVERIFIED: "Confirmar, no se pudo verificar",
    UnknownReason.INCOMPLETE: "Falta en la nota",
    UnknownReason.MISSING: "Falta en la nota",
}
MET, ABSENT = "Se cumple", "Exclusiones que no se dan"
HEADINGS = {*PENDING_HEADINGS.values(), MET, ABSENT}
HEADING = re.compile(rf"\b({'|'.join(HEADINGS)}): ")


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
    """Tells whether an alert is short, names only its patient and puts each criterion right."""
    start, *pieces = HEADING.split(body)
    groups = dict(zip(pieces[::2], pieces[1::2], strict=True))
    return (
        len(body.split()) <= MAXIMUM_WORDS
        and set(PATIENT_ID.findall(body)) == {note.patient_id}
        and "podría calificar" in start
        and body.endswith("La decisión es suya.")
        and all(_is_right_group(note, each, groups.get(each, "")) for each in HEADINGS)
    )


def _is_right_group(note: NoteEvaluation, heading: str, text: str) -> bool:
    """Tells whether a part of an alert has the criteria that go in it, whole, and no other."""
    shown = Counter(QUOTE.findall(text))
    words = COMMENT.sub("", QUOTE.sub("", text)).lower()
    expected = Counter()
    for evaluation in note.evaluation.criteria:
        quotes = Counter(quote.fragment for quote in evaluation.quotes)
        if _choose_heading(evaluation) != heading:
            is_right = CRITERION_NAMES[evaluation.criterion].lower() not in words
        elif quotes and quotes <= shown:
            expected += quotes
            is_right = not evaluation.unknown_reason or _names(words, evaluation)
        else:
            is_right = _names(words, evaluation)
        if not is_right:
            return False
    # A quote that is left over is of another criterion, or only a part of a contradiction.
    return shown == expected


def _choose_heading(evaluation: CriterionEvaluation) -> str:
    """Returns the heading that a criterion has to be under."""
    if evaluation.unknown_reason:
        return PENDING_HEADINGS[evaluation.unknown_reason]
    return ABSENT if evaluation.criterion in EXCLUSIONS else MET


def _names(words: str, evaluation: CriterionEvaluation) -> bool:
    """Tells whether a text names a criterion, or the part it needs. An exact date needs both."""
    names = []
    if evaluation.missing_part:
        names.append(MISSING_PART_NAMES[evaluation.missing_part])
    if evaluation.missing_part in (None, MissingPart.EXACT_DATE):
        names.append(CRITERION_NAMES[evaluation.criterion])
    return all(name.lower() in words for name in names)
