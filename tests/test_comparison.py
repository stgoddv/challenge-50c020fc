"""Checks the table that puts several runs side by side. Its figures were counted by hand."""

from dataclasses import replace

import pytest

from measurement_cases import (
    ANSWERS,
    CANDIDATE,
    MET,
    NOT_CANDIDATE,
    NOT_MET,
    OTHER_RUN,
    REVIEW,
    RUN,
    TEXTS,
    build_run,
    expect,
    measure,
    obtain,
)
from trial_screening.assistant.recording import Exchange, Recording
from trial_screening.domain import Evaluator, UnprocessedNote, UnprocessedReason, Verification
from trial_screening.measurement.comparison import TRADE_OFFS, write_comparison
from trial_screening.measurement.measuring import MeasurementError, require_same_conditions
from trial_screening.measurement.report import AnswerGroup

RECORDING = Recording(
    "invented:1b@0123",
    "5b1f",
    tuple(
        Exchange(note_id, text, "{}", None, 1000, 400, 4000 + 1000 * place)
        for place, (note_id, text) in enumerate(TEXTS.items())
    ),
)


def by_assistant(run, verification):
    """The same run, as if an invented model had answered."""
    return replace(
        run,
        evaluator=Evaluator.ASSISTANT,
        model="invented:1b@0123",
        recording_file="one.json",
        verification=verification,
    )


def compare(*runs, sent_out=(), version="3f9a"):
    """The table of these runs, numbered from 1."""
    measurements = [
        measure(run, ANSWERS, run_id=number, recording=RECORDING if run.model else None)
        for number, run in enumerate(runs, start=1)
    ]
    return write_comparison(AnswerGroup.OWN, measurements, sent_out, version)


def test_each_run_has_its_column_and_each_figure_its_row():
    report = compare(
        by_assistant(RUN, Verification.NONE),
        by_assistant(OTHER_RUN, Verification.CODE),
        RUN,
        sent_out={2},
    )
    assert [line for line in report.splitlines() if line.startswith("|")] == [
        "|  | Corrida 1: Asistente, invented:1b, sin verificación extra "
        "| Corrida 2: Asistente, invented:1b, con verificación extra | Corrida 3: Regla simple |",
        "| --- | --- | --- | --- |",
        "| Candidatos descartados por error | {0} | {0} | {0} |".format(
            "**1 de 3, fuera del límite**"
        ),
        "| Otros descartes equivocados | {0} | {0} | {0} |".format("**1 de 2, fuera del límite**"),
        "| **Resultados correctos** | **4 de 10** | **5 de 10** | **4 de 10** |",
        "| Candidatos falsos | 1 | 1 | 1 |",
        "| Enviadas a «revisar» | 3; lo correcto: 2 | 3; lo correcto: 2 | 3; lo correcto: 2 |",
        "| Revisión innecesaria | 2 | 2 | 2 |",
        "| No procesadas | 1 | 0 | 1 |",
        "| Criterios correctos, de 7 por nota | 57 de 70 | 64 de 70 | 57 de 70 |",
        "| Segundos por nota (mediana / máximo) | 8,0 / 13,0 | 8,0 / 13,0 | Sin modelo |",
        "| ¿El texto sale del equipo? | No | Sí | No |",
        "| Recall | 33 % (1 de 3) | 33 % (1 de 3) | 33 % (1 de 3) |",
        "| Precision | 50 % (1 de 2) | 50 % (1 de 2) | 50 % (1 de 2) |",
        "| NPV | 50 % (2 de 4) | 60 % (3 de 5) | 50 % (2 de 4) |",
        "| Accuracy | 40 % (4 de 10) | 50 % (5 de 10) | 40 % (4 de 10) |",
        "| Abstention rate | 30 % (3 de 10) | 30 % (3 de 10) | 30 % (3 de 10) |",
    ]


def compare_notes(answers, *evaluations):
    """The table of one run that has only these notes."""
    measurement = measure(build_run(*evaluations), answers)
    return write_comparison(AnswerGroup.OWN, [measurement], (), "3f9a")


def test_a_rate_without_cases_says_so_instead_of_dividing_by_zero():
    """No candidate was expected or marked, so neither recall nor precision means anything."""
    answers = {"NOTA-104": ANSWERS["NOTA-104"]}
    report = compare_notes(answers, obtain("NOTA-104", NOT_CANDIDATE, insulin=MET))
    assert "| Recall | Sin casos |" in report
    assert "| Precision | Sin casos |" in report
    assert "| NPV | 100 % (1 de 1) |" in report


def test_a_half_rounds_up():
    """7 of 8 is 87,5 %, and 1 of 8 is 12,5 %."""
    answers = {f"NOTA-20{number}": expect(NOT_CANDIDATE, age=NOT_MET) for number in range(1, 9)}
    obtained = [obtain(note_id, NOT_CANDIDATE, age=NOT_MET) for note_id in answers]
    obtained[0] = obtain("NOTA-201", REVIEW, age=NOT_MET)
    report = compare_notes(answers, *obtained)
    assert "| Accuracy | 88 % (7 de 8) |" in report
    assert "| Abstention rate | 13 % (1 de 8) |" in report


def test_a_candidate_that_was_not_processed_is_not_counted_as_kept():
    """With "0 de 3", a run that evaluated nothing would seem to have discarded nobody."""
    note_ids = [note_id for note_id, answer in ANSWERS.items() if answer.outcome is CANDIDATE]
    kept = [note for note in RUN.evaluations if note.note_id not in note_ids]
    failed = tuple(
        UnprocessedNote(place, note_id, UnprocessedReason.NO_MODEL_ANSWER)
        for place, note_id in enumerate(note_ids, start=1)
    )
    report = compare(replace(RUN, evaluations=tuple(kept), unprocessed=failed))
    assert "| Candidatos descartados por error | Sin casos; 3 no procesadas |" in report


def test_every_wrong_candidate_counts_as_a_false_one():
    """Whether it had to be discarded, as the 105, or reviewed, as the 107."""
    evaluations = tuple(
        obtain("NOTA-107", CANDIDATE) if note.note_id == "NOTA-107" else note
        for note in RUN.evaluations
    )
    assert "| Candidatos falsos | 2 |" in compare(replace(RUN, evaluations=evaluations))


def test_each_strategy_says_once_what_is_gained_and_what_is_paid():
    report = compare(*(by_assistant(RUN, each) for each in (*Verification, Verification.CODE)))
    for text in TRADE_OFFS.values():
        assert "A cambio" in text
        assert report.count(text) == 1
    assert "Regla simple" not in report


def test_the_table_says_if_the_code_is_not_the_one_of_the_runs():
    warning = "Se midió con otra versión del código"
    assert warning not in compare(RUN)
    assert warning in compare(RUN, version="other")


@pytest.mark.parametrize("change", [{"version": "other"}, {"notes_fingerprint": "other"}])
def test_d124_runs_made_in_other_conditions_are_not_compared(change):
    require_same_conditions([RUN, RUN])
    with pytest.raises(MeasurementError, match="^runs_not_comparable$"):
        require_same_conditions([RUN, RUN, replace(RUN, **change)])
