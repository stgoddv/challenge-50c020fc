"""Ten invented notes: what was expected and what a run says. Their figures were counted by hand.

Each one changes only what it names: the rest is what a candidate has.
"""

from dataclasses import replace
from datetime import UTC, datetime

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    Evaluation,
    Evaluator,
    NotApplicableReason,
    NoteEvaluation,
    Outcome,
    Quote,
    Run,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
)
from trial_screening.measurement.answers import ExpectedAnswer
from trial_screening.measurement.measuring import measure_run
from trial_screening.notes.reading import compute_fingerprint

CANDIDATE, NOT_CANDIDATE, REVIEW = Outcome.CANDIDATE, Outcome.NOT_CANDIDATE, Outcome.REVIEW
MET, NOT_MET, UNKNOWN = Value.MET, Value.NOT_MET, Value.UNKNOWN

CANDIDATE_VALUES = {
    Criterion.AGE: MET,
    Criterion.DIAGNOSIS: MET,
    Criterion.HBA1C: MET,
    Criterion.PREGNANCY: NOT_MET,
    Criterion.RENAL: NOT_MET,
    Criterion.INSULIN: NOT_MET,
    Criterion.OTHER_STUDY: NOT_MET,
}


def change_candidate(changes):
    """The values of a candidate with some of them replaced, each one named as its criterion."""
    return CANDIDATE_VALUES | {Criterion(name): value for name, value in changes.items()}


def expect(outcome, **changes):
    """The right answer of a note."""
    return ExpectedAnswer(outcome, change_candidate(changes))


def write_phrase(note_id, criterion):
    """A phrase that only this note has."""
    return f"Dato {criterion} de {note_id}."


def evaluate_criterion(note_id, criterion, value):
    """An evaluation with the quote or the reason that its value needs."""
    if value is UNKNOWN:
        return CriterionEvaluation(criterion, value, unknown_reason=UnknownReason.MISSING)
    if value is Value.NOT_APPLICABLE:
        reason = NotApplicableReason.MALE
        return CriterionEvaluation(criterion, value, not_applicable_reason=reason)
    phrase = write_phrase(note_id, criterion)
    return CriterionEvaluation(criterion, value, (Quote(phrase.rstrip("."), phrase),))


def obtain(note_id, outcome, **changes):
    """What a run says of a note. The outcome is the one given, even if the values say another."""
    criteria = tuple(
        evaluate_criterion(note_id, criterion, value)
        for criterion, value in change_candidate(changes).items()
    )
    number = note_id[-3:]
    evaluation = Evaluation(criteria, outcome, icd10_code=None)
    return NoteEvaluation(note_id, f"PAC-{number}", "MED-01", evaluation)


def build_run(*evaluations, unprocessed=()):
    """A run with these results."""
    return Run(
        evaluator=Evaluator.KEYWORD_RULE,
        source_file="data/notas.csv",
        notes_fingerprint="5c1e",
        started_at=datetime(2026, 12, 20, 15, 2, tzinfo=UTC),
        version="3f9a",
        evaluations=evaluations,
        unprocessed=unprocessed,
    )


def write_texts(note_ids):
    """The text of each note: the phrases of its seven criteria."""
    return {
        note_id: " ".join(write_phrase(note_id, criterion) for criterion in Criterion)
        for note_id in note_ids
    }


def measure(run, answers, texts=None, run_id=1, **evidence):
    """Measures a run that read these texts or, without them, those that its quotes come from."""
    if texts is None:
        texts = write_texts([*answers, *(note.note_id for note in run.evaluations)])
    run = replace(run, notes_fingerprint=compute_fingerprint(texts))
    return measure_run(run_id, run, answers, texts, **evidence)


ANSWERS = {
    "NOTA-101": expect(CANDIDATE),
    "NOTA-102": expect(CANDIDATE),
    "NOTA-103": expect(CANDIDATE),
    "NOTA-104": expect(NOT_CANDIDATE, insulin=MET),
    "NOTA-105": expect(NOT_CANDIDATE, renal=MET),
    "NOTA-106": expect(REVIEW, insulin=UNKNOWN),
    "NOTA-107": expect(REVIEW, hba1c=UNKNOWN),
    "NOTA-108": expect(NOT_CANDIDATE, age=NOT_MET),
    "NOTA-109": expect(NOT_CANDIDATE, insulin=MET),
    "NOTA-110": expect(NOT_CANDIDATE, age=NOT_MET),
}
TEXTS = write_texts(ANSWERS)

EVALUATIONS = (
    obtain("NOTA-101", CANDIDATE),
    obtain("NOTA-102", REVIEW, hba1c=UNKNOWN),
    obtain("NOTA-103", NOT_CANDIDATE, insulin=MET),
    obtain("NOTA-104", NOT_CANDIDATE, insulin=MET),
    obtain("NOTA-105", CANDIDATE),
    obtain("NOTA-106", NOT_CANDIDATE, insulin=MET),
    obtain("NOTA-107", REVIEW, hba1c=UNKNOWN),
    obtain("NOTA-109", REVIEW, insulin=UNKNOWN),
    obtain("NOTA-110", NOT_CANDIDATE, age=NOT_MET, diagnosis=UNKNOWN),
)
RUN = build_run(
    *EVALUATIONS,
    unprocessed=(UnprocessedNote(8, "NOTA-108", UnprocessedReason.POSSIBLE_PERSONAL_DATA),),
)
# The same note, when its row did not even have a valid id.
RUN_WITHOUT_ITS_ID = build_run(
    *EVALUATIONS, unprocessed=(UnprocessedNote(8, None, UnprocessedReason.MALFORMED_ROW),)
)
# Another run of the same notes: it gets right two that the first one misses, and loses one.
_FIXED = {
    "NOTA-101": obtain("NOTA-101", REVIEW, hba1c=UNKNOWN),
    "NOTA-102": obtain("NOTA-102", CANDIDATE),
}
OTHER_RUN = build_run(
    *(_FIXED.get(note.note_id, note) for note in EVALUATIONS),
    obtain("NOTA-108", NOT_CANDIDATE, age=NOT_MET),
)
