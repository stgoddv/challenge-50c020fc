"""Turns a saved run into the words that the pages show. It decides nothing about a patient."""

import re
from collections.abc import Container
from dataclasses import dataclass
from datetime import datetime

from strategies import SavedEvaluation
from trial_screening.domain import (
    Alert,
    Criterion,
    CriterionEvaluation,
    Evaluator,
    NoteEvaluation,
    Outcome,
    Run,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
)
from trial_screening.eligibility import DISCARDING_VALUES, find_causes
from trial_screening.queries import ANSWER_EXPLANATIONS
from trial_screening.study.wording import (
    CRITERION_NAMES,
    DOCTOR_RESPONSE_NAMES,
    MISSING_PART_NAMES,
    UNPROCESSED_REASON_NAMES,
    VALUE_NAMES,
    explain_no_answer,
    name_criterion,
)

# Why a datum has to be asked for. When only a part is missing, that part is named instead.
MISSING_REASONS = {
    UnknownReason.MISSING: "la nota no lo dice",
    UnknownReason.DOUBTFUL: "es confuso",
    UnknownReason.UNVERIFIED: "no se pudo comprobar",
}
# The name that the recording keeps: "claude-haiku-5-5".
CLAUDE_MODEL = re.compile(r"claude-(\w+)-(\d+)-(\d+)")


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


def name_model(model: str) -> str:
    """Returns a short name of a model: no digest of its files, and words for Claude."""
    name = model.split("@")[0]
    claude = CLAUDE_MODEL.fullmatch(name)
    return f"Claude {claude[1].capitalize()} {claude[2]}.{claude[3]}" if claude else name


def describe_evaluation(evaluation: SavedEvaluation) -> str:
    """Returns what tells one evaluation from another."""
    first = evaluation.runs[0]
    notes = "1 nota" if first.note_count == 1 else f"{first.note_count} notas"
    return f"N.º {evaluation.number} · {notes} · {write_date(first.started_at)}"


def describe_history(alert: Alert) -> str:
    """Returns every response to an alert, the oldest first."""
    return "; ".join(
        f"{DOCTOR_RESPONSE_NAMES[each.response]}, {write_date(each.created_at)}"
        for each in alert.responses
    )


def lacks_alerts(run: Run, alerts: Container[str]) -> bool:
    """Tells whether some patient of the assistant should have an alert and has none."""
    return run.evaluator is Evaluator.ASSISTANT and any(
        note.evaluation.outcome is not Outcome.NOT_CANDIDATE and note.patient_id not in alerts
        for note in run.evaluations
    )


def describe_discard(note: NoteEvaluation) -> str:
    """Returns the criteria that leave a patient out, or nothing if none does."""
    if note.evaluation.outcome is not Outcome.NOT_CANDIDATE:
        return ""
    causes = find_causes({each.criterion: each.value for each in note.evaluation.criteria})
    return ", ".join(map(_name_inside_sentence, causes))


def name_missing(note: NoteEvaluation) -> str:
    """Returns the criteria of a patient without an answer."""
    return ", ".join(_name_inside_sentence(each.criterion) for each in _find_missing(note))


def describe_missing(note: NoteEvaluation) -> str:
    """Returns the criteria of a patient without an answer, each one with the reason."""
    return ", ".join(
        f"{_name_inside_sentence(each.criterion)} ({_explain_missing(each)})"
        for each in _find_missing(note)
    )


def describe_unprocessed(run: Run) -> str:
    """Returns why some notes were not evaluated, and which ones."""
    notes: dict[UnprocessedReason, list[str]] = {}
    for note in run.unprocessed:
        notes.setdefault(note.reason, []).append(_name_note(note))
    return "; ".join(
        f"{UNPROCESSED_REASON_NAMES[reason]} ({', '.join(names)})"
        for reason, names in notes.items()
    )


def list_criteria(note: NoteEvaluation) -> list[CriterionRow]:
    """Returns the seven criteria of a patient, in the order of the study."""
    return [_build_row(each, note.evaluation.icd10_code) for each in note.evaluation.criteria]


def _find_missing(note: NoteEvaluation) -> list[CriterionEvaluation]:
    """Returns the criteria of a patient without an answer."""
    return [each for each in note.evaluation.criteria if each.value is Value.UNKNOWN]


def _explain_missing(evaluation: CriterionEvaluation) -> str:
    """Returns why a criterion has no answer."""
    if evaluation.missing_part:
        return f"falta {MISSING_PART_NAMES[evaluation.missing_part]}"
    return MISSING_REASONS[evaluation.unknown_reason]


def _name_inside_sentence(criterion: Criterion) -> str:
    """Returns the name of a criterion, without the capital letter unless it is an acronym."""
    name = CRITERION_NAMES[criterion]
    return name if criterion is Criterion.HBA1C else name.lower()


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
