"""Turns a saved run into the words that the pages show. It decides nothing about a patient."""

from collections.abc import Container
from dataclasses import dataclass
from datetime import datetime

from trial_screening.domain import (
    Alert,
    Criterion,
    CriterionEvaluation,
    NoteEvaluation,
    Outcome,
    Run,
    UnprocessedNote,
    Value,
)
from trial_screening.eligibility import DISCARDING_VALUES, find_causes
from trial_screening.queries import ANSWER_EXPLANATIONS, NEXT_STEPS
from trial_screening.storage import SavedRun
from trial_screening.study.wording import (
    CRITERION_NAMES,
    DOCTOR_RESPONSE_NAMES,
    EVALUATOR_NAMES,
    OUTCOME_NAMES,
    UNPROCESSED_REASON_NAMES,
    VALUE_NAMES,
    VERIFICATION_NAMES,
    explain_no_answer,
    name_criterion,
)


@dataclass(frozen=True)
class CriterionRow:
    """A criterion as it is read: its value, what it means and the phrases behind it."""

    criterion: Criterion
    name: str
    value: str
    explanation: str
    phrases: tuple[str, ...]
    is_unknown: bool
    is_discarding: bool


def write_date(date: datetime) -> str:
    """Returns a date that is already in UTC."""
    return f"{date:%Y-%m-%d %H:%M} UTC"


def describe_run(saved: SavedRun) -> str:
    """Returns what tells one run from another."""
    notes = "1 nota" if saved.note_count == 1 else f"{saved.note_count} notas"
    evaluator = EVALUATOR_NAMES[saved.evaluator]
    if saved.verification:
        evaluator = f"{evaluator}, {VERIFICATION_NAMES[saved.verification]}"
    return f"N.º {saved.run_id} · {evaluator} · {notes} · {write_date(saved.started_at)}"


def describe_status(alert: Alert) -> str:
    """Returns the current status of an alert, and since when."""
    current = alert.current_response
    if current:
        return f"{DOCTOR_RESPONSE_NAMES[current.response]} · {write_date(current.created_at)}"
    # The commands say "generado", which tells a doctor nothing.
    return f"sin ver · {write_date(alert.created_at)}"


def describe_history(alert: Alert) -> str:
    """Returns every response to an alert, the oldest first."""
    return "; ".join(
        f"{DOCTOR_RESPONSE_NAMES[each.response]}, {write_date(each.created_at)}"
        for each in alert.responses
    )


def lacks_alerts(run: Run, alerts: Container[str]) -> bool:
    """Tells whether some patient of the assistant should have an alert and has none."""
    return run.is_for_doctors and any(
        note.evaluation.outcome is not Outcome.NOT_CANDIDATE and note.patient_id not in alerts
        for note in run.evaluations
    )


def describe_causes(note: NoteEvaluation) -> str:
    """Returns the criteria that caused the outcome. A candidate has none."""
    causes = find_causes({each.criterion: each.value for each in note.evaluation.criteria})
    return ", ".join(CRITERION_NAMES[each] for each in causes)


def list_criteria(note: NoteEvaluation) -> list[CriterionRow]:
    """Returns the seven criteria of a patient, in the order of the study."""
    return [_build_row(each, note.evaluation.icd10_code) for each in note.evaluation.criteria]


def list_missing(run: Run) -> list[dict[str, str]]:
    """Returns every criterion without an answer, with the patients to review first."""
    notes = sorted(run.evaluations, key=lambda note: note.evaluation.outcome is not Outcome.REVIEW)
    return [
        {
            "Paciente": note.patient_id,
            "Médico": note.doctor_id,
            "Resultado": OUTCOME_NAMES[note.evaluation.outcome],
            "Criterio": CRITERION_NAMES[each.criterion],
            "Motivo": explain_no_answer(each),
            "Qué hacer": NEXT_STEPS[each.unknown_reason],
        }
        for note in notes
        for each in note.evaluation.criteria
        if each.value is Value.UNKNOWN
    ]


def list_unprocessed(run: Run) -> list[dict[str, str]]:
    """Returns the notes that were not evaluated, and why."""
    return [
        {"Nota": _name_note(note), "Motivo": UNPROCESSED_REASON_NAMES[note.reason]}
        for note in run.unprocessed
    ]


def _name_note(note: UnprocessedNote) -> str:
    """Returns the code of a note, or its row if it has none."""
    return note.note_id or f"fila {note.row_number}"


def _build_row(evaluation: CriterionEvaluation, icd10_code: str | None) -> CriterionRow:
    """Puts together what is shown of a criterion."""
    name = name_criterion(evaluation.criterion)
    if evaluation.criterion is Criterion.DIAGNOSIS and icd10_code:
        name = f"{name} (CIE-10: {icd10_code})"
    is_discarding = evaluation.value is DISCARDING_VALUES[evaluation.criterion]
    explanation = (
        explain_no_answer(evaluation) or ANSWER_EXPLANATIONS[evaluation.criterion, evaluation.value]
    )
    if is_discarding:
        explanation += ", así que queda fuera del estudio"
    # Two quotes may come from the same sentence.
    phrases = dict.fromkeys(quote.full_sentence or quote.fragment for quote in evaluation.quotes)
    return CriterionRow(
        criterion=evaluation.criterion,
        name=name,
        value=VALUE_NAMES[evaluation.value],
        explanation=f"{explanation}.",
        phrases=tuple(phrases),
        is_unknown=evaluation.value is Value.UNKNOWN,
        is_discarding=is_discarding,
    )
