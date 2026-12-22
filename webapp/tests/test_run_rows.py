"""Checks that the pages say the same as the commands. All the patients are invented."""

from datetime import timedelta

import pytest
from sample_project import CANDIDATE, DISCARDED, NOTES, REVIEW, UNPROCESSED, build_run

from evaluation_cases import answer, build_note, missing, unknown
from run_rows import (
    describe_discard,
    describe_evaluation,
    describe_history,
    describe_missing,
    describe_unprocessed,
    lacks_alerts,
    list_criteria,
    name_missing,
    name_model,
)
from strategies import SavedEvaluation
from trial_screening.domain import (
    Alert,
    AlertResponse,
    Criterion,
    CriterionEvaluation,
    DoctorResponse,
    Evaluator,
    MissingPart,
    Outcome,
    Quote,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
)
from trial_screening.queries import show_missing_data, show_patient
from trial_screening.storage import SavedRun
from trial_screening.study.wording import CRITERION_NAMES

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


def test_hu3_every_missing_datum_of_the_command_is_shown_with_its_reason():
    """Also those of a patient who is out: the list no longer has them, but the detail does."""
    discarded = build_note(
        missing(Criterion.HBA1C), patient_id="PAC-910", outcome=Outcome.NOT_CANDIDATE
    )
    notes = (discarded, *NOTES)
    lines = show_missing_data(7, build_run(notes=notes)).splitlines()
    for note in notes:
        of_patient = [line for line in lines if line.strip().startswith(note.patient_id)]
        shown = describe_missing(note)
        assert shown.count("(") == len(of_patient)
        for each in note.evaluation.criteria:
            name = CRITERION_NAMES[each.criterion]
            is_missing = any(f"  {name}. " in line for line in of_patient)
            assert (f"{name.lower()} (" in shown.lower()) == is_missing


def test_hu3_each_reason_is_said_in_plain_words():
    note = build_note(
        missing(Criterion.PREGNANCY),
        unknown(Criterion.INSULIN, UnknownReason.DOUBTFUL, "Usa insulina", "No usa insulina"),
        unknown(Criterion.HBA1C, UnknownReason.UNVERIFIED),
        unknown(
            Criterion.DIAGNOSIS,
            UnknownReason.INCOMPLETE,
            "Diabetes mellitus tipo 2",
            part=MissingPart.DIAGNOSIS_DATE,
        ),
    )
    assert describe_missing(note) == (
        "diagnóstico (falta la fecha del diagnóstico), HbA1c (no se pudo comprobar), "
        "embarazo (la nota no lo dice), uso de insulina (es confuso)"
    )
    assert name_missing(note) == "diagnóstico, HbA1c, embarazo, uso de insulina"


def test_only_a_patient_who_is_out_has_a_reason_for_it():
    reasons = {note.patient_id: describe_discard(note) for note in NOTES}
    assert reasons[DISCARDED] == "función renal, uso de insulina"
    assert reasons[CANDIDATE] == reasons[REVIEW] == ""


def test_the_notes_not_processed_are_grouped_by_reason():
    malformed = UnprocessedNote(12, None, UnprocessedReason.MALFORMED_ROW)
    other = UnprocessedNote(10, "NOTA-410", UnprocessedReason.POSSIBLE_PERSONAL_DATA)
    run = build_run(unprocessed=(*UNPROCESSED, malformed, other))
    assert describe_unprocessed(run) == (
        "posible dato personal (NOTA-409, NOTA-410); fila mal formada (fila 12)"
    )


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


def test_a_patient_to_review_without_an_alert_is_missing_one_and_a_discarded_one_is_not():
    everyone = {note.patient_id for note in NOTES}
    assert lacks_alerts(build_run(), everyone - {REVIEW})
    assert lacks_alerts(build_run(), everyone - {CANDIDATE})
    assert not lacks_alerts(build_run(), everyone - {DISCARDED})


def test_an_evaluation_is_dated_when_its_first_run_began():
    runs = tuple(
        SavedRun(
            run_id=place,
            evaluator=Evaluator.ASSISTANT,
            source_file="notes.csv",
            started_at=DATE + timedelta(minutes=place),
            note_count=60,
        )
        for place in (1, 2, 3)
    )
    assert (
        describe_evaluation(SavedEvaluation(4, runs)) == "N.º 4 · 60 notas · 2026-12-20 15:03 UTC"
    )


@pytest.mark.parametrize(
    ("model", "name"),
    [
        ("claude-haiku-5-5", "Claude Haiku 5.5"),
        ("gemma4:e4b@c6eb396dbd59", "gemma4:e4b"),
        ("invented:1b", "invented:1b"),
    ],
)
def test_a_model_is_named_in_a_short_way(model, name):
    assert name_model(model) == name
