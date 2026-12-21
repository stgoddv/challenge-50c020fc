"""Alerts the doctors of a saved run, with a fixed template, and registers what they answer."""

from collections.abc import Set
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from trial_screening.domain import (
    AlertResponse,
    Criterion,
    CriterionEvaluation,
    DoctorResponse,
    Evaluator,
    MissingPart,
    NotApplicableReason,
    NoteEvaluation,
    Outcome,
    Run,
    UnknownReason,
    Value,
)
from trial_screening.privacy.text import fold
from trial_screening.storage import load_alerts, save_alerts, save_response
from trial_screening.study.names import MENTION_NAMES
from trial_screening.study.wording import CRITERION_NAMES, EXCLUSIONS, MISSING_PART_NAMES

MAXIMUM_WORDS = 60

MET_INCLUSIONS = "Se cumple"
ABSENT_EXCLUSIONS = "Exclusiones que no se dan"
PENDING_HEADINGS = {
    UnknownReason.DOUBTFUL: "Confirmar, es dudoso",
    UnknownReason.UNVERIFIED: "Confirmar, no se pudo verificar",
    UnknownReason.INCOMPLETE: "Falta en la nota",
    UnknownReason.MISSING: "Falta en la nota",
}
# In the order they are read: what the doctor has to do goes first.
HEADINGS = tuple(dict.fromkeys((*PENDING_HEADINGS.values(), MET_INCLUSIONS, ABSENT_EXCLUSIONS)))

SHORT_NOT_APPLICABLE_REASONS = {
    NotApplicableReason.MALE: "hombre",
    NotApplicableReason.OVER_AGE_LIMIT: "edad",
}
# The words that tell which criterion a quote answers. For two of them, its name does not.
TELLING_WORDS = {
    **MENTION_NAMES,
    Criterion.AGE: ("años",),
    Criterion.OTHER_STUDY: ("estudio",),
}


class AlertProblem(StrEnum):
    """Why an alert cannot be generated or answered."""

    NOT_AN_ASSISTANT_RUN = "not_an_assistant_run"
    NOT_A_VERIFIED_RUN = "not_a_verified_run"
    ALERT_NOT_FOUND = "alert_not_found"
    NOT_A_PATIENT_OF_DOCTOR = "not_a_patient_of_doctor"


class AlertError(Exception):
    """Stops the flow. It carries a fixed code, never what was asked for."""

    def __init__(self, problem: AlertProblem) -> None:
        """Uses the code as the whole message."""
        super().__init__(problem.value)


def generate_alerts(database: Path, run_id: int, run: Run) -> tuple[int, int]:
    """Saves the alerts that a run lacks. Returns how many, and how many it already had."""
    require_run_for_doctors(run)
    alerted = {alert.patient_id for alert in load_alerts(database, run_id)}
    bodies = {
        note.patient_id: write_alert(note)
        for note in run.evaluations
        if note.evaluation.outcome is not Outcome.NOT_CANDIDATE and note.patient_id not in alerted
    }
    save_alerts(database, run_id, bodies, datetime.now(UTC))
    return len(bodies), len(alerted)


def require_run_for_doctors(run: Run) -> None:
    """Raises AlertError if a run is only to compare. It goes before showing it to a doctor."""
    if run.evaluator is not Evaluator.ASSISTANT:
        raise AlertError(AlertProblem.NOT_AN_ASSISTANT_RUN)
    if not run.is_for_doctors:
        raise AlertError(AlertProblem.NOT_A_VERIFIED_RUN)


def record_response(database: Path, run_id: int, patient_id: str, response: DoctorResponse) -> None:
    """Registers what the doctor did with the alert of a patient, with the current date."""
    if patient_id not in {alert.patient_id for alert in load_alerts(database, run_id)}:
        raise AlertError(AlertProblem.ALERT_NOT_FOUND)
    save_response(database, run_id, patient_id, AlertResponse(response, datetime.now(UTC)))


def require_own_patient(run: Run, *, doctor_id: str, patient_id: str) -> None:
    """Raises AlertError if the patient is not of the doctor. It goes before showing anything."""
    if (doctor_id, patient_id) not in {
        (note.doctor_id, note.patient_id) for note in run.evaluations
    }:
        raise AlertError(AlertProblem.NOT_A_PATIENT_OF_DOCTOR)


def mark_as_seen(database: Path, run_id: int, run: Run, *, doctor_id: str, patient_id: str) -> None:
    """Registers that a doctor saw one of their patients, if the alert has no response yet.

    It goes after showing the detail, because the database may make it wait or fail. Without an
    alert it does nothing. With a patient of another doctor it raises AlertError.
    """
    require_own_patient(run, doctor_id=doctor_id, patient_id=patient_id)
    unanswered = {
        alert.patient_id for alert in load_alerts(database, run_id) if not alert.responses
    }
    if patient_id in unanswered:
        record_response(database, run_id, patient_id, DoctorResponse.SEEN)


def write_alert(note: NoteEvaluation) -> str:
    """Returns the alert. If it is too long, the longest quotes are left for the detail."""
    quoted = [each for each in note.evaluation.criteria if each.quotes]
    quoted.sort(key=_count_quoted_words)
    alert = _fill_template(note, hidden=set())
    hidden = set()
    while len(alert.split()) > MAXIMUM_WORDS and quoted:
        hidden.add(quoted.pop().criterion)
        alert = _fill_template(note, hidden)
    return alert


def _count_quoted_words(evaluation: CriterionEvaluation) -> int:
    """Adds the words of every quote of a criterion, because they are shown or hidden together."""
    return sum(len(quote.fragment.split()) for quote in evaluation.quotes)


def _fill_template(note: NoteEvaluation, hidden: Set[Criterion]) -> str:
    """Returns the whole text, with the name of a criterion where its quotes are hidden."""
    items = {heading: [] for heading in HEADINGS}
    for evaluation in note.evaluation.criteria:
        quotes = "" if evaluation.criterion in hidden else _join_quotes(evaluation)
        items[_choose_heading(evaluation)].append(_write_item(evaluation, quotes))
    sentences = [
        f"{note.patient_id} podría calificar para el estudio EST-01.",
        *(f"{heading}: {', '.join(group)}." for heading, group in items.items() if group),
        *(["Ver detalle."] if hidden else []),
        "La decisión es suya.",
    ]
    return " ".join(sentences)


def _join_quotes(evaluation: CriterionEvaluation) -> str:
    """Returns the short quotes of a criterion, each one exactly as it is in the note."""
    return ", ".join(f"«{quote.fragment}»" for quote in evaluation.quotes)


def _choose_heading(evaluation: CriterionEvaluation) -> str:
    """Returns the part of the alert where a criterion goes. One that excludes has none."""
    if evaluation.unknown_reason:
        return PENDING_HEADINGS[evaluation.unknown_reason]
    is_exclusion = evaluation.criterion in EXCLUSIONS
    if is_exclusion and evaluation.value is not Value.MET:
        return ABSENT_EXCLUSIONS
    if not is_exclusion and evaluation.value is Value.MET:
        return MET_INCLUSIONS
    raise ValueError(f"{evaluation.criterion}: it excludes the patient, who needs no alert")


def _write_item(evaluation: CriterionEvaluation, quotes: str) -> str:
    """Returns what the alert says of a criterion: its quotes, its name or both."""
    name = _name_inside_sentence(evaluation)
    if evaluation.not_applicable_reason:
        reason = SHORT_NOT_APPLICABLE_REASONS[evaluation.not_applicable_reason]
        return f"{name} (no aplica: {reason})"
    if not quotes:
        return name
    if evaluation.unknown_reason or not _explains_itself(evaluation):
        return f"{name} ({quotes})"
    return quotes


def _explains_itself(evaluation: CriterionEvaluation) -> bool:
    """Tells whether the quote says by itself which criterion it answers."""
    if len(evaluation.quotes) > 1:
        # The second one is usually a date, which alone could belong to anything.
        return False
    quote = fold(evaluation.quotes[0].fragment)
    return any(fold(word) in quote for word in TELLING_WORDS[evaluation.criterion])


def _name_inside_sentence(evaluation: CriterionEvaluation) -> str:
    """Returns the name of a criterion or, if it is incomplete, of the part it needs."""
    criterion = evaluation.criterion
    name = CRITERION_NAMES[criterion]
    if criterion is not Criterion.HBA1C:
        name = name.lower()
    if evaluation.missing_part is None:
        return name
    missing_part = MISSING_PART_NAMES[evaluation.missing_part]
    if evaluation.missing_part is MissingPart.EXACT_DATE:
        # The other parts already say what they belong to.
        return f"{missing_part} de {name}"
    return missing_part
