"""Checks what is measured with the recording of a run and with the data that a person listed."""

from dataclasses import replace

import pytest

from measurement_cases import (
    CANDIDATE,
    MET,
    NOT_CANDIDATE,
    REVIEW,
    build_run,
    expect,
    measure,
    obtain,
)
from trial_screening.assistant.recording import Exchange, Recording, RecordingError
from trial_screening.domain import Criterion, Evaluator
from trial_screening.measurement.checks import Finding, RecordedText, find_listed_data
from trial_screening.measurement.measuring import (
    Condition,
    MeasurementError,
    MeasurementProblem,
    find_unstable,
    require_repetitions,
)
from trial_screening.measurement.personal_data import read_personal_data
from trial_screening.measurement.report import AnswerGroup, write_report

ONE, OTHER = "NOTA-101", "NOTA-102"
ANSWERS = {ONE: expect(CANDIDATE), OTHER: expect(NOT_CANDIDATE, insulin=MET)}
NAME = "Eulogia del Carrasco"


def build_assistant_run(*evaluations, recording_file="one.json", **changes):
    run = build_run(*evaluations)
    return replace(
        run,
        evaluator=Evaluator.ASSISTANT,
        model="invented:1b@0123",
        recording_file=recording_file,
        **changes,
    )


RUN = build_assistant_run(obtain(ONE, CANDIDATE), obtain(OTHER, NOT_CANDIDATE, insulin=MET))


def record(sent="Usa insulina.", answer="{}", note_ids=(ONE, OTHER)):
    """A recording where only the first note has these texts."""
    texts = [(sent, answer), *[("Usa insulina.", "{}")] * (len(note_ids) - 1)]
    return Recording(
        "invented:1b@0123",
        "5b1f",
        tuple(
            Exchange(note_id, *text, None, 1000, 400, 4000 + 2000 * place)
            for place, (note_id, text) in enumerate(zip(note_ids, texts, strict=True))
        ),
    )


def find_row(recording, start, personal_data=None, run=RUN):
    report = write_report(
        AnswerGroup.OWN,
        measure(run, ANSWERS, recording=recording, personal_data=personal_data),
    )
    [row] = [line for line in report.splitlines() if line.startswith(start)]
    return row


# What was sent and answered


@pytest.mark.parametrize(
    ("recording", "place"),
    [
        (record(sent="Llamar al 9 5550 4118."), "lo enviado al modelo"),
        (record(answer='{"value": "ana@example.com"}'), "la respuesta del modelo"),
    ],
)
def test_ca3_visible_data_in_the_recording_is_found_and_not_shown(recording, place):
    row = find_row(recording, "| CA3.")
    assert row.endswith(f"| **Por mirar a mano, posible dato personal: NOTA-101 ({place})** |")


def test_ca3_stays_pending_without_the_list_of_a_person():
    assert find_row(record(), "| CA3.").endswith(
        "| Pendiente: no se ven correos, teléfonos ni RUT en las citas de 2 notas, en lo enviado "
        "al modelo ni en sus respuestas, y falta que una persona busque nombres |"
    )


def test_ca3_holds_when_nothing_of_the_list_appears():
    row = find_row(record(), "| CA3.", {ONE: (NAME, "9 5550 4118"), OTHER: ("Ana Soto",)})
    assert "| Se cumple: no se ven correos" in row
    assert row.endswith("Tampoco lo que listó una persona: 3 datos, de 2 notas |")


@pytest.mark.parametrize(
    ("sent", "is_found"),
    [
        pytest.param("Eulogia del Carrasco usa insulina.", True, id="whole"),
        pytest.param("La señora CARRASCO usa insulina.", True, id="only the surname"),
        pytest.param("Medicación del paciente.", False, id="only a particle"),
        pytest.param("Carrascos.", False, id="part of another word"),
    ],
)
def test_ca3_any_part_of_a_listed_name_is_found(sent, is_found):
    findings = find_listed_data(RUN, record(sent=sent), {ONE: (NAME,)})
    assert findings == ((Finding(ONE, RecordedText.SENT),) if is_found else ())


def test_ca3_listed_data_is_searched_in_the_quotes_and_only_in_its_note():
    run = build_run(obtain(ONE, CANDIDATE), obtain(OTHER, CANDIDATE))
    assert find_listed_data(run, None, {ONE: ("Dato",)}) == tuple(
        Finding(ONE, criterion) for criterion in Criterion
    )


def test_the_other_notes_of_a_recording_are_not_measured():
    recording = record(sent="9 5550 4118", note_ids=("NOTA-999", ONE, OTHER))
    assert "Pendiente" in find_row(recording, "| CA3.")
    assert "14 s en total" in find_row(recording, "| Tiempo")


@pytest.mark.parametrize("recording", [None, record(note_ids=(ONE,))])
def test_a_run_is_not_measured_without_all_that_it_sent(recording):
    with pytest.raises(RecordingError):
        measure(RUN, ANSWERS, recording=recording)


def test_the_time_is_the_median_and_the_total():
    run = build_assistant_run(*(obtain(note_id, REVIEW) for note_id in ("NOTA-103", ONE, OTHER)))
    recording = record(note_ids=("NOTA-103", ONE, OTHER))
    slow = replace(recording.exchanges[0], duration_ms=22_600)
    recording = replace(recording, exchanges=(slow, *recording.exchanges[1:]))
    assert find_row(recording, "| Tiempo", run=run) == (
        "| Tiempo por nota, mediana | — | 8,0 s; 37 s en total |"
    )


# The list that a person writes


@pytest.fixture
def read_list(tmp_path):
    """Returns a function that reads a list with this content."""

    def read(content):
        path = tmp_path / "personal-data.txt"
        path.write_text(content, encoding="utf-8")
        return read_personal_data(path, {ONE: f"Sra. {NAME}. Calle 3, depto. 4.", OTHER: "Nada."})

    return read


def test_a_list_has_one_piece_of_data_in_each_line(read_list):
    assert read_list(f"{ONE},{NAME}\n\n{ONE}, Calle 3, depto. 4\n") == {
        ONE: (NAME, "Calle 3, depto. 4")
    }


@pytest.mark.parametrize(
    ("content", "code"),
    [
        pytest.param(f"{OTHER},{NAME}\n", "personal_data_not_in_note", id="of another note"),
        pytest.param(f"{ONE},Eulojia\n", "personal_data_not_in_note", id="misspelled"),
        pytest.param(f"NOTA-999,{NAME}\n", "personal_data_not_in_note", id="unknown note"),
        pytest.param(f"{ONE}\n", "invalid_personal_data", id="no data"),
        pytest.param("\n", "invalid_personal_data", id="empty"),
    ],
)
def test_d92_a_list_that_would_find_nothing_is_rejected_without_repeating_it(
    read_list, content, code
):
    with pytest.raises(MeasurementError) as raised:
        read_list(content)
    assert str(raised.value) == code


def test_a_list_that_is_not_there_is_an_error(tmp_path):
    with pytest.raises(MeasurementError) as raised:
        read_personal_data(tmp_path / NAME, {})
    assert str(raised.value) == "invalid_personal_data"


# Repetitions


CHANGED = build_assistant_run(
    obtain(ONE, REVIEW), obtain(OTHER, NOT_CANDIDATE, insulin=MET), recording_file="two.json"
)


def test_the_notes_whose_outcome_changes_are_counted_and_named():
    measurement = measure(RUN, ANSWERS, recording=record())
    same = replace(RUN, recording_file="three.json")
    assert find_unstable(measurement, [same]) == ()
    assert find_unstable(measurement, [same, CHANGED]) == (ONE,)
    report = write_report(AnswerGroup.OWN, measurement, repetitions={5: same, 6: CHANGED})
    assert "Mismo resultado en las corridas 1, 5 y 6: 1 de 2 notas. Cambian: NOTA-101.\n" in report


def test_a_note_that_was_not_processed_once_is_not_the_same():
    measurement = measure(RUN, ANSWERS, recording=record())
    assert find_unstable(measurement, [build_run(obtain(ONE, CANDIDATE))]) == (OTHER,)


@pytest.mark.parametrize(
    "other",
    [
        pytest.param(RUN, id="the same recording proves nothing"),
        pytest.param(replace(CHANGED, model="other:1b@0123"), id="another model"),
        pytest.param(replace(CHANGED, version="9b1c"), id="another version"),
        pytest.param(build_run(*RUN.evaluations), id="the keyword rule"),
    ],
)
def test_only_a_new_question_to_the_same_model_is_a_repetition(other):
    require_repetitions(RUN, [CHANGED])
    with pytest.raises(MeasurementError) as raised:
        require_repetitions(RUN, [other])
    assert raised.value.problem is MeasurementProblem.RUNS_NOT_COMPARABLE


def test_the_condition_fails_once_for_each_place():
    recording = record(sent=f"{NAME}, 9 5550 4118")
    measurement = measure(
        RUN, ANSWERS, recording=recording, personal_data={ONE: (NAME, "9 5550 4118")}
    )
    [check] = [each for each in measurement.checks if each.condition is Condition.NO_PERSONAL_DATA]
    assert check.failures == (Finding(ONE, RecordedText.SENT),)
