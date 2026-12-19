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
    write_texts,
)
from trial_screening.assistant.recording import Exchange, Recording, RecordingError
from trial_screening.domain import Criterion, Evaluator, UnprocessedNote, UnprocessedReason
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
LOOK_AT_IT = "Por mirar a mano"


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
    ("listed", "sent", "state"),
    [
        pytest.param(NAME, f"{NAME} usa insulina.", "No se cumple", id="whole"),
        pytest.param("Li", "La señora Li usa insulina.", "No se cumple", id="two letters"),
        pytest.param("9 5550 4118", "Llamar al 9 5550 4118.", "No se cumple", id="phone"),
        pytest.param(NAME, "La señora CARRASCO.", LOOK_AT_IT, id="only the surname"),
        pytest.param("Soto", "Pino soto.", LOOK_AT_IT, id="in other letters"),
        pytest.param("Ñancul-Huenu, Ana", "[NOMBRE]-Huenu.", LOOK_AT_IT, id="half, with a hyphen"),
        pytest.param("Peña, Ana-María", "[NOMBRE], Ana-[NOMBRE].", LOOK_AT_IT, id="with a comma"),
        pytest.param(NAME, "Medicación del paciente.", "Se cumple", id="only a particle"),
        pytest.param(NAME, "Carrascos.", "Se cumple", id="part of another word"),
    ],
)
def test_ca3_listed_data_fails_if_it_is_whole_and_is_looked_at_if_it_is_a_part(listed, sent, state):
    """A part may be a common word, so a person decides."""
    row = find_row(record(sent=sent), "| CA3.", {ONE: (listed,), OTHER: ("Ana Soto",)})
    assert row.split(" | ")[1].lstrip("*").startswith(state)
    assert ("NOTA-101 (lo enviado al modelo)" in row) == (state != "Se cumple")


def test_ca3_listed_data_is_searched_in_the_quotes_and_only_in_its_note():
    run = build_run(obtain(ONE, CANDIDATE), obtain(OTHER, CANDIDATE))
    assert find_listed_data(run, None, {ONE: ("Dato",)}) == tuple(
        Finding(ONE, criterion) for criterion in Criterion
    )


def test_ca3_what_was_sent_about_a_note_that_failed_is_searched_too():
    failed = UnprocessedNote(2, OTHER, UnprocessedReason.NO_MODEL_ANSWER)
    run = replace(build_assistant_run(obtain(ONE, CANDIDATE)), unprocessed=(failed,))
    sent = Exchange(OTHER, "9 5550 4118", None, UnprocessedReason.NO_MODEL_ANSWER, 0, 0, 9000)
    recording = record()
    recording = replace(recording, exchanges=(recording.exchanges[0], sent))
    assert "NOTA-102 (lo enviado al modelo)" in find_row(recording, "| CA3.", run=run)


@pytest.mark.parametrize("personal_data", [None, {ONE: (NAME,), OTHER: ("Ana Soto",)}])
def test_d26_a_note_withdrawn_from_the_recording_never_lets_ca3_hold(personal_data):
    """Only a person withdraws a note, and only because it had personal data."""
    reason = UnprocessedReason.POSSIBLE_PERSONAL_DATA
    recording = record()
    withdrawn = Exchange(OTHER, None, None, reason, 1000, 400, 6000)
    recording = replace(recording, exchanges=(recording.exchanges[0], withdrawn))
    assert find_row(recording, "| CA3.", personal_data).endswith(
        "| **No se cumple: NOTA-102 (retirada de la grabación por un dato personal)** |"
    )


def test_ca3_is_incomplete_if_the_list_lacks_a_note_where_something_was_hidden():
    row = find_row(record(), "| CA3.", {ONE: (NAME,)})
    assert row.endswith("| Incompleta: se ocultó algo en NOTA-102, y no está en la lista |")


def test_ca3_a_note_where_nothing_was_hidden_does_not_have_to_be_listed():
    recording = record(note_ids=(ONE, OTHER))
    intact = replace(recording.exchanges[1], sent_text=write_texts([OTHER])[OTHER])
    recording = replace(recording, exchanges=(recording.exchanges[0], intact))
    assert "| Se cumple" in find_row(recording, "| CA3.", {ONE: (NAME,)})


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
        pytest.param(f"{ONE},{NAME[:-1]}\n", "personal_data_not_in_note", id="last letter lost"),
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


def test_the_notes_whose_outcome_changes_are_counted_with_each_outcome():
    measurement = measure(RUN, ANSWERS, recording=record())
    assert find_unstable(measurement, [RUN]) == {}
    report = write_report(AnswerGroup.OWN, measurement, repetitions={5: RUN, 6: CHANGED})
    assert (
        "Mismo resultado en las corridas 1, 5 y 6: 1 de 2 notas. Cambian o no se procesaron: "
        "NOTA-101 (posible candidato, posible candidato, revisar).\n"
    ) in report


def test_a_note_that_was_not_processed_does_not_have_the_same_outcome():
    failing = build_run(obtain(ONE, CANDIDATE))
    once = measure(RUN, ANSWERS, recording=record())
    assert find_unstable(once, [failing]) == {OTHER: (NOT_CANDIDATE, None)}
    always = measure(failing, ANSWERS)
    assert find_unstable(always, [failing]) == {OTHER: (None, None)}


ASKED_AGAIN = replace(
    record(),
    exchanges=tuple(replace(each, duration_ms=each.duration_ms + 1) for each in record().exchanges),
)


@pytest.mark.parametrize(
    ("other", "recording"),
    [
        pytest.param(CHANGED, record(), id="a copy of the recording proves nothing"),
        pytest.param(replace(CHANGED, model="other:1b@0123"), ASKED_AGAIN, id="another model"),
        pytest.param(replace(CHANGED, version="9b1c"), ASKED_AGAIN, id="another version"),
        pytest.param(build_run(*RUN.evaluations), None, id="the keyword rule"),
    ],
)
def test_only_a_new_question_to_the_same_model_is_a_repetition(other, recording):
    require_repetitions((RUN, record()), [(CHANGED, ASKED_AGAIN)])
    with pytest.raises(MeasurementError) as raised:
        require_repetitions((RUN, record()), [(other, recording)])
    assert raised.value.problem is MeasurementProblem.RUNS_NOT_COMPARABLE


def test_the_condition_fails_once_for_each_place():
    recording = record(sent=f"{NAME}, 9 5550 4118, Carrasco")
    measurement = measure(
        RUN, ANSWERS, recording=recording, personal_data={ONE: (NAME, "9 5550 4118")}
    )
    [check] = [each for each in measurement.checks if each.condition is Condition.NO_PERSONAL_DATA]
    assert (check.failures, check.doubts) == ((Finding(ONE, RecordedText.SENT),), ())
