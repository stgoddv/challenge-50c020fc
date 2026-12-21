"""Checks the table that puts several runs side by side. Its figures were counted by hand."""

from dataclasses import replace

import pytest

from measurement_cases import ANSWERS, OTHER_RUN, RUN, TEXTS, measure
from trial_screening.assistant.recording import Exchange, Recording, SecondExchange, SecondRound
from trial_screening.domain import Criterion, Evaluator, Verification
from trial_screening.measurement.comparison import TRADE_OFFS, write_comparison
from trial_screening.measurement.measuring import MeasurementError, require_same_conditions
from trial_screening.measurement.report import AnswerGroup

SECOND = SecondExchange("NOTA-101", TEXTS["NOTA-101"], "{}", None, 900, 60, 1500, Criterion.AGE)
RECORDING = Recording(
    "invented:1b@0123",
    "5b1f",
    tuple(
        Exchange(note_id, text, "{}", None, 1000, 400, 4000 + 1000 * place)
        for place, (note_id, text) in enumerate(TEXTS.items())
    ),
    SecondRound("9c2e", (SECOND, replace(SECOND, criterion=Criterion.INSULIN))),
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
        by_assistant(RUN, Verification.CODE),
        by_assistant(OTHER_RUN, Verification.SECOND_ROUND),
        RUN,
        sent_out={2},
    )
    assert [line for line in report.splitlines() if line.startswith("|")] == [
        "|  | Corrida 1: Asistente, invented:1b, confirma el código "
        "| Corrida 2: Asistente, invented:1b, segunda ronda | Corrida 3: Regla simple |",
        "| --- | --- | --- | --- |",
        "| Candidatos descartados por error | 1 de 3 | 1 de 3 | 1 de 3 |",
        "| Otros descartes equivocados | 1 | 1 | 1 |",
        "| **Resultados correctos** | **4 de 10** | **5 de 10** | **4 de 10** |",
        "| Candidatos falsos | 1 | 1 | 1 |",
        "| Enviadas a «revisar» | 3; lo correcto: 2 | 3; lo correcto: 2 | 3; lo correcto: 2 |",
        "| No procesadas | 1 | 0 | 1 |",
        "| Criterios correctos, de 7 por nota | 57 de 70 | 64 de 70 | 57 de 70 |",
        "| Preguntas al modelo por nota | 1,00 | 1,20 | Sin modelo |",
        "| Segundos por nota (mediana / máximo) | 8,0 / 13,0 | 8,0 / 13,0 | Sin modelo |",
        "| ¿El texto sale del equipo? | No | Sí | No |",
    ]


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
