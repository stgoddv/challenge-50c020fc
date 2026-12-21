"""Writes the three views of a saved run: the alerts of a doctor, a patient and the missing data."""

from collections.abc import Iterable, Sequence
from datetime import datetime
from enum import StrEnum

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
    Value,
)
from trial_screening.eligibility import DISCARDING_VALUES, find_causes
from trial_screening.study.thresholds import (
    MAXIMUM_AGE,
    MAXIMUM_HBA1C,
    MINIMUM_AGE,
    MINIMUM_HBA1C,
)
from trial_screening.study.wording import (
    CRITERION_NAMES,
    DOCTOR_RESPONSE_NAMES,
    OUTCOME_NAMES,
    UNPROCESSED_REASON_NAMES,
    VALUE_NAMES,
    explain_no_answer,
    name_criterion,
    name_evaluator,
)

AGE_LIMITS = f"entre {MINIMUM_AGE} y {MAXIMUM_AGE} años"
HBA1C_LIMITS = f"entre {MINIMUM_HBA1C} % y {MAXIMUM_HBA1C} %".replace(".", ",")

# The official value of an exclusion reads backwards, so each answer is also put in plain words.
ANSWER_EXPLANATIONS = {
    (Criterion.AGE, Value.MET): f"Tiene {AGE_LIMITS}",
    (Criterion.AGE, Value.NOT_MET): f"No tiene {AGE_LIMITS}",
    (Criterion.DIAGNOSIS, Value.MET): "Es diabetes tipo 2, diagnosticada hace 1 año o más",
    (Criterion.DIAGNOSIS, Value.NOT_MET): (
        "No es diabetes tipo 2, o se diagnosticó hace menos de 1 año"
    ),
    (Criterion.HBA1C, Value.MET): f"Está {HBA1C_LIMITS}",
    (Criterion.HBA1C, Value.NOT_MET): f"No está {HBA1C_LIMITS}",
    (Criterion.PREGNANCY, Value.MET): "Cursa un embarazo",
    (Criterion.PREGNANCY, Value.NOT_MET): "No cursa un embarazo",
    (Criterion.RENAL, Value.MET): "Tiene insuficiencia renal grave",
    (Criterion.RENAL, Value.NOT_MET): "No tiene insuficiencia renal grave",
    (Criterion.INSULIN, Value.MET): "Usa insulina",
    (Criterion.INSULIN, Value.NOT_MET): "No usa insulina",
    (Criterion.OTHER_STUDY, Value.MET): (
        "Participa en otro estudio, o participó en los últimos 6 meses"
    ),
    (Criterion.OTHER_STUDY, Value.NOT_MET): (
        "La nota no indica otro estudio en los últimos 6 meses"
    ),
}
NEXT_STEPS = {
    UnknownReason.MISSING: "pedirlo",
    UnknownReason.INCOMPLETE: "completarlo",
    UnknownReason.DOUBTFUL: "confirmarlo",
    UnknownReason.UNVERIFIED: "confirmarlo",
}
# A possible candidate, whose name is longer, has nothing missing.
OUTCOME_WIDTH = len(OUTCOME_NAMES[Outcome.NOT_CANDIDATE])
UNPROCESSED_WARNING = (
    "La corrida tiene notas sin procesar, y no se sabe de qué paciente ni de qué médico son. "
    "Se ven con «list-missing»."
)


class QueryProblem(StrEnum):
    """What a run does not have."""

    DOCTOR_NOT_FOUND = "doctor_not_found"
    PATIENT_NOT_FOUND = "patient_not_found"


class QueryError(Exception):
    """Stops a view. It carries a fixed code, never what was asked for."""

    def __init__(self, problem: QueryProblem) -> None:
        """Uses the code as the whole message."""
        super().__init__(problem.value)


def show_alerts(run_id: int, run: Run, doctor_id: str, alerts: Sequence[Alert]) -> str:
    """Returns the alerts of a doctor, and who was discarded without one."""
    notes = [note for note in run.evaluations if note.doctor_id == doctor_id]
    if not notes:
        raise QueryError(QueryProblem.DOCTOR_NOT_FOUND)
    patient_ids = {note.patient_id for note in notes}
    own_alerts = [alert for alert in alerts if alert.patient_id in patient_ids]
    if not alerts and _needs_alerts(run):
        title = "Los avisos de la corrida no se han generado. Se crean con «generate-alerts»."
    elif not own_alerts:
        title = f"{doctor_id} no tiene avisos."
    else:
        title = f"Avisos de {doctor_id}: {len(own_alerts)}"
    return _join_blocks(
        _describe_run(run_id, run),
        title,
        *map(_write_alert, own_alerts),
        _write_discarded(notes),
        *([UNPROCESSED_WARNING] if run.unprocessed else []),
    )


def show_patient(run_id: int, run: Run, patient_id: str) -> str:
    """Returns the seven criteria of a patient, with what supports each one."""
    note = next((each for each in run.evaluations if each.patient_id == patient_id), None)
    if note is None:
        raise QueryError(QueryProblem.PATIENT_NOT_FOUND)
    icd10_code = note.evaluation.icd10_code
    return _join_blocks(
        _describe_run(run_id, run),
        _write_outcome(note),
        "\n".join(_write_criterion(each, icd10_code) for each in note.evaluation.criteria),
    )


def show_missing_data(run_id: int, run: Run) -> str:
    """Returns every criterion without an answer, with the patients to review first."""
    notes = sorted(run.evaluations, key=lambda note: note.evaluation.outcome is not Outcome.REVIEW)
    rows = [
        _write_missing(note, evaluation)
        for note in notes
        for evaluation in note.evaluation.criteria
        if evaluation.value is Value.UNKNOWN
    ]
    blocks = [
        _write_list("Datos que faltan", rows)
        if rows
        else "A los pacientes evaluados no les falta ningún dato."
    ]
    if run.unprocessed:
        unprocessed = [_write_unprocessed(note) for note in run.unprocessed]
        blocks.append(_write_list("Notas que no se pudieron procesar", unprocessed))
    return _join_blocks(_describe_run(run_id, run), *blocks)


# Common to the views


def _describe_run(run_id: int, run: Run) -> str:
    """Returns which run is shown, who answered and when."""
    evaluator = name_evaluator(run.evaluator, run.verification)
    return f"Corrida {run_id}, {evaluator}, {_write_date(run.started_at)}"


def _write_date(date: datetime) -> str:
    """Returns a date that is already in UTC."""
    return f"{date:%Y-%m-%d %H:%M} UTC"


def _join_blocks(*blocks: str) -> str:
    """Separates the parts of a view with an empty line."""
    return "\n\n".join(blocks) + "\n"


def _write_list(title: str, rows: list[str]) -> str:
    """Returns a title with how many rows it has, and the rows."""
    return "\n".join((f"{title}: {len(rows)}", *(f"  {row}" for row in rows)))


# The alerts of a doctor


def _needs_alerts(run: Run) -> bool:
    """Tells whether generating the alerts of a run would give any."""
    return run.evaluator is Evaluator.ASSISTANT and any(
        note.evaluation.outcome is not Outcome.NOT_CANDIDATE for note in run.evaluations
    )


def _write_alert(alert: Alert) -> str:
    """Returns an alert with its status, and its text as it was saved."""
    current = alert.current_response
    if current:
        status, date = DOCTOR_RESPONSE_NAMES[current.response], current.created_at
    else:
        status, date = "generado", alert.created_at
    return f"{alert.patient_id}. Estado: {status}, {_write_date(date)}\n{alert.body}"


def _write_discarded(notes: Iterable[NoteEvaluation]) -> str:
    """Returns how many patients have no alert because they were discarded, and their codes."""
    discarded = [
        note.patient_id for note in notes if note.evaluation.outcome is Outcome.NOT_CANDIDATE
    ]
    codes = f" ({', '.join(discarded)})" if discarded else ""
    return f"Sin aviso, porque quedaron como «no candidato»: {len(discarded)}{codes}"


# The detail of a patient


def _write_outcome(note: NoteEvaluation) -> str:
    """Returns the outcome and, unless it is a candidate, the criteria that caused it."""
    outcome = f"{note.patient_id}: {OUTCOME_NAMES[note.evaluation.outcome]}"
    causes = find_causes({each.criterion: each.value for each in note.evaluation.criteria})
    if not causes:
        return outcome
    return f"{outcome}\nCausa: {', '.join(CRITERION_NAMES[each] for each in causes)}"


def _write_criterion(evaluation: CriterionEvaluation, icd10_code: str | None) -> str:
    """Returns the official value of a criterion, what it means and the phrases behind it."""
    name = name_criterion(evaluation.criterion)
    if evaluation.criterion is Criterion.DIAGNOSIS and icd10_code:
        name = f"{name} (CIE-10: {icd10_code})"
    explanation = explain_no_answer(evaluation) or _explain_answer(evaluation)
    # Two quotes may come from the same sentence.
    phrases = dict.fromkeys(quote.full_sentence or quote.fragment for quote in evaluation.quotes)
    return "\n".join(
        (
            f"{name}: {VALUE_NAMES[evaluation.value]}. {explanation}.",
            *(f"  «{phrase}»" for phrase in phrases),
        )
    )


def _explain_answer(evaluation: CriterionEvaluation) -> str:
    """Returns an answer in plain words, and whether it leaves the patient out."""
    explanation = ANSWER_EXPLANATIONS[evaluation.criterion, evaluation.value]
    if evaluation.value is DISCARDING_VALUES[evaluation.criterion]:
        return f"{explanation}, así que queda fuera del estudio"
    return explanation


# The missing data


def _write_missing(note: NoteEvaluation, evaluation: CriterionEvaluation) -> str:
    """Returns whose fact is missing, whom to ask, why and what to do."""
    outcome = OUTCOME_NAMES[note.evaluation.outcome].ljust(OUTCOME_WIDTH)
    return (
        f"{note.patient_id}  {note.doctor_id}  {outcome}  "
        f"{CRITERION_NAMES[evaluation.criterion]}. {explain_no_answer(evaluation)}: "
        f"{NEXT_STEPS[evaluation.unknown_reason]}"
    )


def _write_unprocessed(note: UnprocessedNote) -> str:
    """Returns the code of a note, or its row if it has none, and why it was not processed."""
    place = note.note_id or f"fila {note.row_number}"
    return f"{place}: {UNPROCESSED_REASON_NAMES[note.reason]}"
