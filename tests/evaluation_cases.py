"""Builds the saved result of an invented patient, for the alert and for the views.

The base patient is a candidate: each case names only the criteria that it changes.
"""

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    Evaluation,
    NotApplicableReason,
    NoteEvaluation,
    Outcome,
    Quote,
    UnknownReason,
    Value,
)


def quote(fragment):
    """The quote of a fragment, in a sentence that says something more."""
    return Quote(fragment, f"{fragment}, según el control de hoy.")


def answer(criterion, value, *fragments):
    """A criterion with an answer, and what supports it."""
    return CriterionEvaluation(criterion, value, tuple(map(quote, fragments)))


def unknown(criterion, reason, *fragments, part=None):
    """A criterion without an answer, and why."""
    return CriterionEvaluation(criterion, Value.UNKNOWN, tuple(map(quote, fragments)), reason, part)


def missing(criterion):
    """A criterion that the note does not mention."""
    return unknown(criterion, UnknownReason.MISSING)


def does_not_apply(reason):
    """A pregnancy that is not evaluated."""
    return CriterionEvaluation(
        Criterion.PREGNANCY, Value.NOT_APPLICABLE, not_applicable_reason=reason
    )


CANDIDATE = (
    answer(Criterion.AGE, Value.MET, "Paciente hombre de 57 años"),
    answer(
        Criterion.DIAGNOSIS,
        Value.MET,
        "Diabetes mellitus tipo 2 diagnosticada en noviembre de 2021",
    ),
    answer(Criterion.HBA1C, Value.MET, "HbA1c 9,0 %"),
    does_not_apply(NotApplicableReason.MALE),
    answer(Criterion.RENAL, Value.NOT_MET, "VFG estimada 73 mL/min"),
    answer(Criterion.INSULIN, Value.NOT_MET, "No usa insulina"),
    answer(Criterion.OTHER_STUDY, Value.NOT_MET, "No participa en otros estudios clínicos"),
)


def build_note(
    *changes, patient_id="PAC-901", doctor_id="MED-03", outcome=Outcome.CANDIDATE, icd10_code="E11"
):
    """The candidate with these criteria replaced. The number of the note is never the patient's."""
    changed = {each.criterion: each for each in changes}
    criteria = tuple(changed.get(each.criterion, each) for each in CANDIDATE)
    note_id = f"NOTA-{int(patient_id[-3:]) - 500:03}"
    return NoteEvaluation(note_id, patient_id, doctor_id, Evaluation(criteria, outcome, icd10_code))
