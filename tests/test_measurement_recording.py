"""Checks what is measured with the recording of a run and with the data that a person listed."""

from dataclasses import replace

import pytest

from measurement_cases import (
    CANDIDATE,
    MET,
    NOT_CANDIDATE,
    REVIEW,
    UNKNOWN,
    build_run,
    expect,
    measure,
    obtain,
    write_texts,
)
from trial_screening.assistant.recording import (
    Exchange,
    Recording,
    RecordingError,
    SecondExchange,
    SecondRound,
)
from trial_screening.domain import (
    Criterion,
    Evaluator,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Verification,
)
from trial_screening.measurement.checks import Finding, TextPlace, find_listed_data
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
        **({"verification": Verification.CODE} | changes),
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


def find_row(recording, start, personal_data=None, run=RUN, group=AnswerGroup.OWN):
    report = write_report(
        group,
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
    assert row.endswith(
        f"| **Por mirar a mano, posible dato personal: NOTA-101 ({place})**; "
        "falta buscar nombres con una lista hecha aparte |"
    )


def test_ca3_a_doubt_does_not_hide_that_the_list_lacks_a_note():
    """Whoever sees that it is a false alarm would take the condition as met."""
    recording = record(sent="Estudios de control.")
    row = find_row(recording, "| CA3.", {ONE: ("Ana Estudios",)})
    assert row.endswith(
        "| **Por mirar a mano, posible dato personal: NOTA-101 (lo enviado al modelo)**; "
        "se ocultó algo en NOTA-102, y no está en la lista |"
    )
    row = find_row(recording, "| CA3.", {ONE: ("Ana Estudios",), OTHER: ("Ana Soto",)})
    assert row.endswith("NOTA-101 (lo enviado al modelo)** |")


def test_ca3_stays_pending_without_the_list_of_a_person():
    assert find_row(record(), "| CA3.").endswith(
        "| Pendiente: no se ven correos, teléfonos ni RUT en las citas de 2 notas, en lo enviado "
        "al modelo ni en sus respuestas, y falta buscar nombres con una lista hecha aparte |"
    )


def test_ca3_holds_when_nothing_of_the_list_appears():
    row = find_row(record(), "| CA3.", {ONE: (NAME, "9 5550 4118"), OTHER: ("Ana Soto",)})
    assert "| Se cumple: no se ven correos" in row
    assert row.endswith("Tampoco lo de una lista hecha aparte: 3 datos, de 2 notas |")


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


@pytest.mark.parametrize(
    ("personal_data", "missing"),
    [
        (None, "; falta buscar nombres con una lista hecha aparte"),
        ({ONE: (NAME,), OTHER: ("Ana Soto",)}, ""),
    ],
)
def test_d26_a_note_withdrawn_from_the_recording_never_lets_ca3_hold(personal_data, missing):
    """Only a person withdraws a note, and only because it had personal data."""
    reason = UnprocessedReason.POSSIBLE_PERSONAL_DATA
    recording = record()
    withdrawn = Exchange(OTHER, None, None, reason, 1000, 400, 6000)
    recording = replace(recording, exchanges=(recording.exchanges[0], withdrawn))
    assert find_row(recording, "| CA3.", personal_data).endswith(
        f"| **No se cumple: NOTA-102 (retirada de la grabación por un dato personal)**{missing} |"
    )


def test_ca3_is_incomplete_if_the_list_lacks_a_note_where_something_was_hidden():
    row = find_row(record(), "| CA3.", {ONE: (NAME,)})
    assert row.endswith("| Incompleta: se ocultó algo en NOTA-102, y no está en la lista |")


def test_ca3_the_list_that_lacks_a_note_lacks_it_for_both_runs():
    listed = {ONE: (NAME,)}
    assistant = measure(RUN, ANSWERS, recording=record(), personal_data=listed)
    rule = measure(build_run(*RUN.evaluations), ANSWERS, run_id=2, personal_data=listed)
    report = write_report(AnswerGroup.OWN, assistant, rule)
    [row] = [line for line in report.splitlines() if line.startswith("| CA3.")]
    assert row.count("Incompleta: se ocultó algo en NOTA-102") == 2


def test_ca3_a_note_where_nothing_was_hidden_does_not_have_to_be_listed():
    recording = record(note_ids=(ONE, OTHER))
    intact = replace(recording.exchanges[1], sent_text=write_texts([OTHER])[OTHER])
    recording = replace(recording, exchanges=(recording.exchanges[0], intact))
    assert "| Se cumple" in find_row(recording, "| CA3.", {ONE: (NAME,)})


def test_the_other_notes_of_a_recording_are_not_measured():
    recording = record(sent="9 5550 4118", note_ids=("NOTA-999", ONE, OTHER))
    assert "Pendiente" in find_row(recording, "| CA3.")
    assert "Tiempo total: 14 s." in find_row(recording, "- Tokens")


@pytest.mark.parametrize("recording", [None, record(note_ids=(ONE,))])
def test_a_run_is_not_measured_without_all_that_it_sent(recording):
    with pytest.raises(RecordingError):
        measure(RUN, ANSWERS, recording=recording)


def test_the_time_is_next_to_the_results_and_the_tokens_in_the_detail():
    note_ids = ("NOTA-103", ONE, OTHER)
    run = build_assistant_run(*(obtain(note_id, REVIEW) for note_id in note_ids))
    recording = record(note_ids=note_ids)
    slow = replace(recording.exchanges[0], duration_ms=22_600, input_tokens=2150, output_tokens=9)
    recording = replace(recording, exchanges=(slow, *recording.exchanges[1:]))
    assert find_row(recording, "| Tiempo", run=run) == (
        "| Tiempo por nota, en segundos (mediana / máximo) | — | 8,0 / 22,6 |"
    )
    assert find_row(recording, "- Tokens", run=run) == (
        "- Tokens por nota (mediana): 1.000 de entrada y 400 de salida. Tiempo total: 37 s."
    )


@pytest.mark.parametrize(
    ("note_count", "shown"),
    [
        (59, "(mediana / máximo) | — | 30,0 / 59,0 |"),
        (60, "(mediana / 95 % de las notas, hasta / máximo) | — | 30,0 / 57,0 / 60,0 |"),
    ],
)
def test_the_p95_needs_60_notes(note_count, shown):
    """With fewer, it is almost the maximum. Only two of the notes have an answer."""
    note_ids = [ONE, OTHER, *(f"NOTA-{number}" for number in range(201, 199 + note_count))]
    run = build_assistant_run(*(obtain(note_id, REVIEW) for note_id in note_ids))
    recording = record(note_ids=note_ids)
    exchanges = tuple(
        replace(each, duration_ms=1000 * place)
        for place, each in enumerate(recording.exchanges, start=1)
    )
    recording = replace(recording, exchanges=exchanges)
    assert find_row(recording, "| Tiempo", run=run).endswith(shown)
    assert find_row(recording, "## El modelo", run=run) == "## El modelo"

    official = {"run": run, "group": AnswerGroup.OFFICIAL}
    assert find_row(recording, "| Tiempo", **official) == (
        f"| Tiempo por nota, en segundos, de las {note_count} enviadas al modelo {shown}"
    )
    title = f"## El modelo, en las {note_count} notas enviadas"
    assert find_row(recording, "## El modelo", **official) == title
    assert "| **0 de 2, " in find_row(recording, "| **Resultados correctos**", **official)


def test_what_the_verification_rejected_is_counted_without_judging_it():
    evaluations = [obtain(each, REVIEW, insulin=UNKNOWN, hba1c=UNKNOWN) for each in (ONE, OTHER)]
    evaluations = [leave_unverified(each, Criterion.INSULIN) for each in evaluations]
    evaluations[0] = leave_unverified(evaluations[0], Criterion.HBA1C)
    row = find_row(record(), "- La verificación", run=build_assistant_run(*evaluations))
    assert row == (
        "- La verificación no aceptó el dato del modelo en 3 criterios de 2 notas (HbA1c 1, "
        "Uso de insulina 2), y quedaron sin información. Esta cifra no dice si hizo bien: el "
        "modelo pudo haberlo leído mal o bien."
    )
    row = find_row(record(), "- La verificación")
    assert row == "- La verificación no rechazó ningún dato que dejara un criterio sin información."


def leave_unverified(note, criterion):
    """The same evaluation, where the verification did not accept what the model said."""
    criteria = tuple(
        replace(each, unknown_reason=UnknownReason.UNVERIFIED)
        if each.criterion is criterion
        else each
        for each in note.evaluation.criteria
    )
    return replace(note, evaluation=replace(note.evaluation, criteria=criteria))


def test_the_keyword_rule_next_to_the_assistant_says_that_it_has_no_model():
    assistant = measure(RUN, ANSWERS, recording=record())
    rule = measure(build_run(*RUN.evaluations), ANSWERS, run_id=2)
    report = write_report(AnswerGroup.OWN, assistant, rule)
    assert "(mediana / máximo) | — | 4,0 / 6,0 | Sin modelo |" in report
    assert "Es la base contra la que se compara." in report
    assert "Es la base" not in write_report(AnswerGroup.OWN, rule)
    assert "La regla simple busca" not in write_report(AnswerGroup.OWN, assistant)
    assert "## El modelo" not in write_report(AnswerGroup.OWN, rule)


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
        "Mismo resultado en las corridas 1, 5 y 6: 1 de 2 casos propios. Cambian o no se "
        "procesaron: NOTA-101 (posible candidato, posible candidato, revisar).\n"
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
    assert (check.failures, check.doubts) == ((Finding(ONE, TextPlace.SENT),), ())


# The second round


def ask_again(answer="{}"):
    """The recording of before, where the first note was asked again about its insulin."""
    recording = record()
    exchange = SecondExchange(ONE, "Usa insulina.", answer, None, 900, 60, 1500, Criterion.INSULIN)
    return replace(recording, second_round=SecondRound("9c2e", (exchange,)))


BY_SECOND_ROUND = replace(RUN, verification=Verification.SECOND_ROUND)


def test_the_cost_of_a_note_adds_both_rounds_only_if_the_run_used_the_second():
    one, _ = measure(BY_SECOND_ROUND, ANSWERS, recording=ask_again()).exchanges
    assert (one.input_tokens, one.output_tokens, one.duration_ms) == (1900, 460, 5500)
    assert measure(BY_SECOND_ROUND, ANSWERS, recording=ask_again()).question_count == 3
    by_code = measure(RUN, ANSWERS, recording=ask_again())
    assert (by_code.exchanges, by_code.question_count) == (record().exchanges, 2)


@pytest.mark.parametrize("run", [RUN, BY_SECOND_ROUND])
def test_ca3_what_was_answered_the_second_time_is_also_searched(run):
    recording = ask_again('{"value": "ana@example.com"}')
    row = find_row(recording, "| CA3.", run=run)
    assert "posible dato personal: NOTA-101 (la respuesta del modelo)" in row


def test_a_run_of_two_rounds_is_not_measured_without_the_second():
    with pytest.raises(RecordingError, match="^no_second_round$"):
        measure(BY_SECOND_ROUND, ANSWERS, recording=record())


def test_a_repetition_verifies_in_the_same_way():
    other = replace(record(), exchanges=record(answer="{ }").exchanges)
    require_repetitions((RUN, record()), [(RUN, other)])
    with pytest.raises(MeasurementError, match="^runs_not_comparable$"):
        require_repetitions((RUN, record()), [(BY_SECOND_ROUND, other)])


def test_the_report_names_the_strategy():
    report = write_report(AnswerGroup.OWN, measure(BY_SECOND_ROUND, ANSWERS, recording=ask_again()))
    assert "| 1 | Asistente, invented:1b, segunda ronda | 2026" in report


def test_a_run_that_was_not_verified_has_no_alerts_to_check():
    run = replace(RUN, verification=Verification.NONE)
    assert find_row(record(), "| CA6.", run=run).endswith("| Sin casos |")
