"""Checks that the measurement finds what is wrong in the alerts of a run. All is invented."""

from dataclasses import replace

import pytest

from evaluation_cases import answer, build_note, missing, unknown
from test_alert_flow import DISCARDED, RUN
from trial_screening.alerts import write_alert
from trial_screening.assistant.recording import Exchange, Recording
from trial_screening.domain import (
    Alert,
    Criterion,
    Evaluator,
    MissingPart,
    Outcome,
    UnknownReason,
    Value,
)
from trial_screening.measurement.answers import ExpectedAnswer
from trial_screening.measurement.checks import Finding, TextPlace
from trial_screening.measurement.measuring import Condition, measure_run
from trial_screening.measurement.report import AnswerGroup, write_report
from trial_screening.notes.reading import compute_fingerprint

CANDIDATE = build_note(patient_id="PAC-901")
TO_REVIEW = build_note(
    missing(Criterion.HBA1C),
    unknown(
        Criterion.DIAGNOSIS,
        UnknownReason.INCOMPLETE,
        "Diabetes tipo 2 diagnosticada en 2025",
        part=MissingPart.EXACT_DATE,
    ),
    unknown(Criterion.INSULIN, UnknownReason.DOUBTFUL, "Insulina suspendida"),
    patient_id="PAC-902",
    outcome=Outcome.REVIEW,
)
CONTRADICTORY = build_note(
    unknown(Criterion.HBA1C, UnknownReason.UNVERIFIED),
    unknown(Criterion.INSULIN, UnknownReason.DOUBTFUL, "insulina NPH 10 UI", "No usa insulina"),
    patient_id="PAC-904",
    outcome=Outcome.REVIEW,
)
NOTES = (CANDIDATE, DISCARDED, TO_REVIEW, CONTRADICTORY)
BODIES = {note.patient_id: write_alert(note) for note in NOTES if note is not DISCARDED}
IN_ITS_ALERT = Finding(CANDIDATE.note_id, TextPlace.ALERT)


def measure(bodies, notes=NOTES, evaluator=Evaluator.ASSISTANT, personal_data=None):
    """Measures a run with these alerts, whose model received the notes as they are."""
    texts = {
        note.note_id: " ".join(
            quote.full_sentence for each in note.evaluation.criteria for quote in each.quotes
        )
        for note in notes
    }
    run = replace(RUN, evaluations=notes, notes_fingerprint=compute_fingerprint(texts))
    if evaluator is Evaluator.KEYWORD_RULE:
        no_model = {"model": None, "recording_file": None, "verification": None}
        run = replace(run, evaluator=evaluator, **no_model)
    answers = {
        note.note_id: ExpectedAnswer(
            note.evaluation.outcome,
            {each.criterion: each.value for each in note.evaluation.criteria},
        )
        for note in notes
    }
    alerts = [Alert(patient_id, body, RUN.started_at) for patient_id, body in bodies.items()]
    exchanges = tuple(
        Exchange(note_id, text, "{}", None, 1000, 400, 4000) for note_id, text in texts.items()
    )
    recording = Recording("invented:1b@0123", "5b1f", exchanges) if run.model else None
    return measure_run(1, run, answers, texts, recording, personal_data, alerts)


def check(condition, bodies, **options):
    """Measures a run with these alerts, and returns one of its conditions."""
    checks = measure(bodies, **options).checks
    return next(each for each in checks if each.condition is condition)


def test_ca6_the_alerts_of_a_run_are_right():
    result = check(Condition.ALERTS, BODIES)
    assert (result.cases, result.failures) == (4, ())


def test_ca6_the_keyword_rule_has_no_alerts_to_check():
    result = check(Condition.ALERTS, {}, evaluator=Evaluator.KEYWORD_RULE)
    assert (result.cases, result.failures) == (0, ())


@pytest.mark.parametrize("note", [CANDIDATE, TO_REVIEW], ids=["candidate", "to review"])
def test_s3_a_patient_without_their_alert_is_found(note):
    bodies = {key: body for key, body in BODIES.items() if key != note.patient_id}
    assert check(Condition.ALERTS, bodies).failures == (Finding(note.note_id),)


def test_d71_an_alert_about_a_discarded_patient_is_found():
    bodies = BODIES | {"PAC-903": BODIES["PAC-901"].replace("PAC-901", "PAC-903")}
    assert check(Condition.ALERTS, bodies).failures == (Finding(DISCARDED.note_id),)


def find_fault(patient_id, old, new):
    """Changes the alert of a patient, and returns what the condition says."""
    assert old in BODIES[patient_id]
    changed = BODIES | {patient_id: BODIES[patient_id].replace(old, new)}
    return check(Condition.ALERTS, changed).failures


@pytest.mark.parametrize(
    ("patient_id", "old", "new"),
    [
        pytest.param("PAC-901", "PAC-901", "PAC-902", id="the code of another patient"),
        pytest.param("PAC-901", "PAC-901", "La paciente", id="no code"),
        pytest.param("PAC-901", "La decisión", "y " * 20 + "La decisión", id="too long"),
        pytest.param("PAC-901", "«HbA1c 9,0 %»", "", id="it does not say what is met"),
        pytest.param("PAC-901", "embarazo (no aplica: hombre), ", "", id="nor what is absent"),
        pytest.param("PAC-902", "HbA1c", "", id="it does not name what is missing"),
        pytest.param("PAC-902", "de diagnóstico", "", id="a date without its criterion"),
        pytest.param("PAC-902", "la fecha precisa de", "", id="a criterion without its part"),
        pytest.param("PAC-902", "uso de insulina", "", id="a quote does not name a doubt"),
        pytest.param(
            "PAC-902", "Falta en la nota: ", "Se cumple: ", id="what is missing shown as met"
        ),
        pytest.param(
            "PAC-902", "Confirmar, es dudoso", "Falta en la nota", id="a doubt shown as missing"
        ),
        pytest.param(
            "PAC-904",
            "Confirmar, no se pudo verificar",
            "Falta en la nota",
            id="an unverified fact shown as missing",
        ),
        pytest.param("PAC-904", ", «No usa insulina»)", ")", id="half of a contradiction"),
        pytest.param("PAC-904", "«No usa insulina»", "«HbA1c 9»", id="the quote of another"),
        pytest.param("PAC-901", "que no se dan", "que se dan", id="exclusions said to occur"),
        pytest.param(
            "PAC-901", " Exclusiones que no se dan:", "", id="exclusions shown as inclusions"
        ),
        pytest.param("PAC-902", "nota: ", "nota: edad, ", id="what is met also shown as missing"),
        pytest.param(
            "PAC-902",
            "Se cumple: ",
            "Se cumple: uso de insulina, ",
            id="what is doubtful also shown as met",
        ),
        pytest.param(
            "PAC-901", "podría calificar para", "es candidato confirmado a", id="a decision"
        ),
        pytest.param(
            "PAC-901", "La decisión es suya.", "Derivar.", id="it does not say who decides"
        ),
    ],
)
def test_ca6_and_r7_a_wrong_alert_is_found(patient_id, old, new):
    note = {each.patient_id: each for each in NOTES}[patient_id]
    assert find_fault(patient_id, old, new) == (Finding(note.note_id),)


def test_ca6_the_limit_is_60_words():
    body = BODIES["PAC-901"]
    spare = 60 - len(body.split())
    assert find_fault("PAC-901", "La decisión", "y " * spare + "La decisión") == ()
    assert find_fault("PAC-901", "La decisión", "y " * (spare + 1) + "La decisión")


def test_ca6_two_criteria_may_share_a_quote_that_fits_only_once():
    shared = "Refiere que no usa insulina ni participa en otros estudios clínicos"
    note = build_note(
        answer(Criterion.AGE, Value.MET, "57 años"),
        answer(Criterion.DIAGNOSIS, Value.MET, "Diabetes tipo 2 desde marzo de 2019"),
        answer(Criterion.RENAL, Value.NOT_MET, "velocidad de filtración glomerular 72 mL/min"),
        answer(Criterion.INSULIN, Value.NOT_MET, shared),
        answer(Criterion.OTHER_STUDY, Value.NOT_MET, shared),
    )
    body = write_alert(note)
    assert body.count(shared) == 1
    assert check(Condition.ALERTS, {note.patient_id: body}, notes=(note,)).failures == ()


def test_r7_a_name_is_enough_if_the_quote_did_not_fit():
    assert find_fault("PAC-901", "«HbA1c 9,0 %»", "HbA1c") == ()


def test_ca2_a_quote_altered_only_in_the_alert_is_found():
    right = check(Condition.LITERAL_QUOTES, BODIES)
    assert right.failures == ()
    assert right.cases == sum(
        len(each.quotes) for note in NOTES for each in note.evaluation.criteria
    ) + sum(body.count("«") for body in BODIES.values())
    altered = BODIES | {"PAC-901": BODIES["PAC-901"].replace("9,0", "9,1")}
    assert check(Condition.LITERAL_QUOTES, altered).failures == (IN_ITS_ALERT,)


@pytest.mark.parametrize("data", ["ana@example.com", "9 8765 4321", "14.222.333-1"])
def test_ca3_personal_data_only_in_the_alert_is_found(data):
    assert check(Condition.NO_PERSONAL_DATA, BODIES).doubts == ()
    exposed = BODIES | {"PAC-901": f"{BODIES['PAC-901']} {data}"}
    assert check(Condition.NO_PERSONAL_DATA, exposed).doubts == (IN_ITS_ALERT,)


def test_ca3_what_a_person_listed_is_searched_in_the_alert():
    personal_data = {CANDIDATE.note_id: ("Rosa Soto",)}
    for added, failures, doubts in (
        ("", (), ()),
        (" Rosa Soto", (IN_ITS_ALERT,), ()),
        (" Soto", (), (IN_ITS_ALERT,)),
    ):
        bodies = BODIES | {"PAC-901": BODIES["PAC-901"] + added}
        result = check(Condition.NO_PERSONAL_DATA, bodies, personal_data=personal_data)
        assert (result.failures, result.doubts) == (failures, doubts)


def test_ca3_the_report_says_that_the_alerts_were_searched_only_if_there_are_any():
    seen = "en las citas de 4 notas{}, en lo enviado al modelo ni en sus respuestas"
    assert seen.format(", en sus avisos") in write_report(AnswerGroup.OWN, measure(BODIES))
    assert seen.format("") in write_report(AnswerGroup.OWN, measure({}))


def test_ca3_the_report_says_that_the_data_is_in_the_alert():
    exposed = BODIES | {"PAC-901": f"{BODIES['PAC-901']} 9 8765 4321"}
    report = write_report(AnswerGroup.OWN, measure(exposed))
    assert f"posible dato personal: {CANDIDATE.note_id} (el aviso)**" in report


def test_ca3_the_numbers_of_two_quotes_are_not_read_as_one():
    note = build_note(
        answer(Criterion.DIAGNOSIS, Value.MET, "Diabetes tipo 2", "2019"),
        answer(Criterion.HBA1C, Value.MET, "8,42 de HbA1c"),
    )
    bodies = {note.patient_id: write_alert(note)}
    assert "2», «2019»), «8,42" in bodies[note.patient_id]
    assert check(Condition.NO_PERSONAL_DATA, bodies, notes=(note,)).doubts == ()
