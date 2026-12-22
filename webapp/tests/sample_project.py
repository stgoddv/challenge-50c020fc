"""Fills a folder like the project's with invented runs, to try the pages without a model."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from evaluation_cases import answer, build_note, does_not_apply, missing, unknown
from strategies import EVALUATION_ORDER, STRATEGY_FOR_DOCTORS
from trial_screening import cli
from trial_screening.alerts import generate_alerts
from trial_screening.domain import (
    Criterion,
    Evaluator,
    MissingPart,
    NotApplicableReason,
    Outcome,
    Run,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
    Verification,
)
from trial_screening.storage import save_run

CANDIDATE, REVIEW, DISCARDED = "PAC-901", "PAC-902", "PAC-903"
DOCTOR, OTHER_DOCTOR = "MED-03", "MED-04"
OTHER_PATIENT = "PAC-904"

NOTES = (
    build_note(patient_id=CANDIDATE),
    build_note(
        missing(Criterion.INSULIN),
        unknown(
            Criterion.DIAGNOSIS,
            UnknownReason.INCOMPLETE,
            "Diabetes mellitus tipo 2",
            part=MissingPart.DIAGNOSIS_DATE,
        ),
        patient_id=REVIEW,
        outcome=Outcome.REVIEW,
    ),
    build_note(
        answer(Criterion.INSULIN, Value.MET, "Usa insulina NPH 10 UI"),
        answer(Criterion.RENAL, Value.MET, "VFG < 30 mL/min, *grave*, $5"),
        patient_id=DISCARDED,
        outcome=Outcome.NOT_CANDIDATE,
    ),
    build_note(
        does_not_apply(NotApplicableReason.OVER_AGE_LIMIT),
        unknown(Criterion.INSULIN, UnknownReason.DOUBTFUL, "Usa insulina", "No usa insulina"),
        patient_id=OTHER_PATIENT,
        doctor_id=OTHER_DOCTOR,
        outcome=Outcome.REVIEW,
    ),
)
STARTED_AT = datetime(2026, 12, 20, 15, 2, tzinfo=UTC)
UNPROCESSED = (UnprocessedNote(9, "NOTA-409", UnprocessedReason.POSSIBLE_PERSONAL_DATA),)


def build_run(
    evaluator=Evaluator.ASSISTANT,
    notes=NOTES,
    unprocessed=(),
    verification=Verification.CODE,
    started_at=STARTED_AT,
    model="invented:1b",
):
    """A run of invented patients."""
    uses_model = evaluator is Evaluator.ASSISTANT
    return Run(
        evaluator=evaluator,
        source_file=cli.OFFICIAL_NOTES.as_posix(),
        notes_fingerprint="5c1e",
        started_at=started_at,
        version="3f9a",
        evaluations=notes,
        unprocessed=unprocessed,
        model=model if uses_model else None,
        recording_file="data/recorded/invented.json" if uses_model else None,
        verification=verification if uses_model else None,
    )


def save_sample(run, with_alerts=True):
    """Saves a run in the current folder, with its alerts if it is of the assistant."""
    run_id = save_run(cli.DATABASE, run)
    if with_alerts and run.evaluator is Evaluator.ASSISTANT:
        generate_alerts(cli.DATABASE, run_id, run)
    return run_id


def save_press(first_note=None, **changes):
    """Saves the three runs of one press, and returns the number of each one by its strategy.

    With a first note, every strategy but the one for doctors says something else of that patient.
    """
    run_ids = {}
    for strategy in EVALUATION_ORDER:
        if strategy is Evaluator.KEYWORD_RULE:
            run = build_run(strategy, **changes)
        else:
            run = build_run(verification=strategy, **changes)
        if first_note and strategy is not STRATEGY_FOR_DOCTORS:
            run = replace(run, evaluations=(first_note, *run.evaluations[1:]))
        run_ids[strategy] = save_sample(run)
    return run_ids


def write_notes(folder: Path, content="nota_id\n"):
    """Writes the file of the notes, which the app looks for when it opens."""
    path = folder / cli.OFFICIAL_NOTES
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
