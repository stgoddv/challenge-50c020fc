"""Checks that the pages say the same as the commands. All the patients are invented."""

import pytest
from sample_project import CANDIDATE, NOTES, UNPROCESSED, build_run

from evaluation_cases import answer, build_note, missing
from run_rows import (
    describe_history,
    describe_status,
    lacks_alerts,
    list_criteria,
    list_missing,
    list_unprocessed,
)
from trial_screening.domain import (
    Alert,
    AlertResponse,
    Criterion,
    CriterionEvaluation,
    DoctorResponse,
    Evaluator,
    Outcome,
    Quote,
    Value,
)
from trial_screening.queries import show_alerts, show_missing_data, show_patient

DATE = build_run().started_at


@pytest.mark.parametrize("note", NOTES, ids=lambda note: note.patient_id)
def test_hu2_a_patient_reads_the_same_as_in_the_command(note):
    expected = show_patient(7, build_run(), note.patient_id)
    lines = []
    for row in list_criteria(note):
        lines.append(f"{row.name}: {row.value}. {row.explanation}")
        lines.extend(f"  «{phrase}»" for phrase in row.phrases)
    shown = "\n".join(lines)
    assert expected.endswith(f"\n\n{shown}\n")


@pytest.mark.parametrize("criterion", Criterion)
def test_every_answer_reads_the_same_as_in_the_command(criterion):
    for value in (Value.MET, Value.NOT_MET):
        note = build_note(answer(criterion, value, "Dato"))
        row = list_criteria(note)[list(Criterion).index(criterion)]
        expected = show_patient(7, build_run(notes=(note,)), note.patient_id)
        assert f"{row.name}: {row.value}. {row.explanation}\n" in expected


def test_r6_a_sentence_with_hidden_data_shows_only_its_fragment():
    quotes = (Quote("8,4 %", None), Quote("8,4 %", None))
    note = build_note(CriterionEvaluation(Criterion.HBA1C, Value.MET, quotes))
    assert list_criteria(note)[2].phrases == ("8,4 %",)


def test_an_exclusion_that_is_met_is_marked_as_the_one_that_discards():
    discarding = [row.name for row in list_criteria(NOTES[2]) if row.is_discarding]
    assert discarding == ["Función renal (exclusión)", "Uso de insulina (exclusión)"]


def test_hu3_the_missing_data_reads_the_same_as_in_the_command():
    discarded = build_note(
        missing(Criterion.HBA1C), patient_id="PAC-910", outcome=Outcome.NOT_CANDIDATE
    )
    run = build_run(notes=(discarded, *NOTES), unprocessed=UNPROCESSED)
    lines = [" ".join(line.split()) for line in show_missing_data(7, run).splitlines()]
    shown = [
        f"{row['Paciente']} {row['Médico']} {row['Resultado']} "
        f"{row['Criterio']}. {row['Motivo']}: {row['Qué hacer']}"
        for row in list_missing(run)
    ]
    assert [line for line in lines if line.startswith("PAC-")] == shown
    assert [f"{row['Nota']}: {row['Motivo']}" for row in list_unprocessed(run)] == lines[-1:]


@pytest.mark.parametrize(
    "responses",
    [(), (DoctorResponse.SEEN,), (DoctorResponse.DISMISSED, DoctorResponse.SEEN)],
    ids=["none", "seen", "seen after deciding"],
)
def test_r7_the_status_is_the_same_as_in_the_command(responses):
    saved = tuple(AlertResponse(each, DATE) for each in responses)
    alert = Alert(CANDIDATE, "Texto.", DATE, saved)
    # Only the page says "sin ver", because "generado" tells a doctor nothing.
    status = describe_status(alert).replace(" · ", ", ").replace("sin ver", "generado")
    assert f"Estado: {status}\n" in show_alerts(7, build_run(), "MED-03", [alert])


def test_the_history_keeps_every_response_in_order():
    saved = tuple(
        AlertResponse(each, DATE) for each in (DoctorResponse.SEEN, DoctorResponse.ACCEPTED)
    )
    history = describe_history(Alert(CANDIDATE, "Texto.", DATE, saved))
    assert history == "visto, 2026-12-20 15:02 UTC; aceptó evaluar, 2026-12-20 15:02 UTC"


def test_only_a_run_of_the_assistant_can_lack_alerts():
    everyone = {note.patient_id for note in NOTES}
    assert lacks_alerts(build_run(), set())
    assert not lacks_alerts(build_run(), everyone)
    assert not lacks_alerts(build_run(notes=NOTES[2:3]), set())
    assert not lacks_alerts(build_run(Evaluator.KEYWORD_RULE), set())
