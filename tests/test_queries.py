"""Checks the text of the three views. All the patients are invented."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from evaluation_cases import answer, build_note, does_not_apply, missing, unknown
from trial_screening.domain import (
    Alert,
    AlertResponse,
    Criterion,
    CriterionEvaluation,
    DoctorResponse,
    Evaluator,
    MissingPart,
    NotApplicableReason,
    Outcome,
    Quote,
    Run,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
    Verification,
)
from trial_screening.queries import (
    QueryError,
    show_alerts,
    show_missing_data,
    show_patient,
)
from trial_screening.study.wording import EXCLUSIONS

HEADER = "Corrida 7, regla simple, 2026-12-20 15:02 UTC\n\n"
PERSONAL_DATA = "Rosa Soto"


def build_run(*notes, unprocessed=()):
    """A run with these results."""
    return Run(
        evaluator=Evaluator.KEYWORD_RULE,
        source_file="data/notas.csv",
        notes_fingerprint="5c1e",
        started_at=datetime(2026, 12, 20, 15, 2, tzinfo=UTC),
        version="3f9a",
        evaluations=notes,
        unprocessed=unprocessed,
    )


def discard(patient_id, doctor_id="MED-03"):
    """A patient who uses insulin."""
    uses_insulin = answer(Criterion.INSULIN, Value.MET, "Usa insulina")
    return build_note(
        uses_insulin,
        patient_id=patient_id,
        doctor_id=doctor_id,
        outcome=Outcome.NOT_CANDIDATE,
    )


def alert(patient_id, *responses):
    """An alert whose text is easy to recognize. Each response comes an hour after the last."""
    dates = [datetime(2026, 12, 20, hour, 30, tzinfo=UTC) for hour in range(16, 20)]
    saved = tuple(map(AlertResponse, responses, dates[1:]))
    return Alert(patient_id, f"Texto para {patient_id}.", dates[0], saved)


# My alerts


def test_hu1_a_doctor_sees_all_their_alerts_and_none_of_another():
    run = build_run(
        build_note(patient_id="PAC-901"),
        discard("PAC-902"),
        build_note(patient_id="PAC-903", doctor_id="MED-04"),
        build_note(patient_id="PAC-904"),
        discard("PAC-905"),
        discard("PAC-906", doctor_id="MED-04"),
    )
    alerts = [
        alert("PAC-901"),
        alert("PAC-903", DoctorResponse.SEEN),
        alert("PAC-904", DoctorResponse.SEEN, DoctorResponse.ACCEPTED, DoctorResponse.SEEN),
    ]
    assert show_alerts(7, run, "MED-03", alerts) == (
        HEADER + "Avisos de MED-03: 2\n"
        "\n"
        "PAC-901. Estado: generado, 2026-12-20 16:30 UTC\n"
        "Texto para PAC-901.\n"
        "\n"
        "PAC-904. Estado: aceptó evaluar, 2026-12-20 18:30 UTC\n"
        "Texto para PAC-904.\n"
        "\n"
        "Sin aviso, porque quedaron como «no candidato»: 2 (PAC-902, PAC-905)\n"
    )


def test_a_doctor_without_alerts_is_told_so():
    run = build_run(build_note(doctor_id="MED-04"), discard("PAC-902"))
    assert show_alerts(7, run, "MED-03", [alert("PAC-901")]) == (
        HEADER + "MED-03 no tiene avisos.\n"
        "\n"
        "Sin aviso, porque quedaron como «no candidato»: 1 (PAC-902)\n"
    )


SUGGESTION = "Los avisos de la corrida no se han generado. Se crean con «generate-alerts»."


def build_assistant_run(*notes):
    """The same run, made with the assistant."""
    return replace(
        build_run(*notes),
        evaluator=Evaluator.ASSISTANT,
        model="m:1b@01",
        recording_file="a.json",
        verification=Verification.CODE,
    )


def test_a_run_whose_alerts_were_not_generated_is_told_apart():
    text = show_alerts(7, build_assistant_run(build_note()), "MED-03", [])
    assert f"\n{SUGGESTION}\n" in text
    assert "MED-03 no tiene avisos" not in text


@pytest.mark.parametrize(
    "run",
    [build_run(build_note()), build_assistant_run(discard("PAC-902"))],
    ids=["keyword rule", "everyone discarded"],
)
def test_generating_is_not_suggested_where_it_would_do_nothing(run):
    text = show_alerts(7, run, "MED-03", [])
    assert "generate-alerts" not in text
    assert "MED-03 no tiene avisos.\n" in text


def test_hu1_a_doctor_is_told_that_some_note_was_not_processed():
    unprocessed = (UnprocessedNote(8, None, UnprocessedReason.MALFORMED_ROW),)
    run = build_run(build_note(), unprocessed=unprocessed)
    assert show_alerts(7, run, "MED-03", [alert("PAC-901")]).endswith(
        "\n\nLa corrida tiene notas sin procesar, y no se sabe de qué paciente ni de qué médico "
        "son. Se ven con «list-missing».\n"
    )


def test_d86_without_discarded_patients_the_count_is_zero():
    text = show_alerts(7, build_run(build_note()), "MED-03", [alert("PAC-901")])
    assert text.endswith("«no candidato»: 0\n")


@pytest.mark.parametrize(
    ("response", "shown"),
    [
        (DoctorResponse.SEEN, "visto"),
        (DoctorResponse.ACCEPTED, "aceptó evaluar"),
        (DoctorResponse.DISMISSED, "descartó"),
    ],
)
def test_r7_the_status_is_what_the_doctor_did(response, shown):
    text = show_alerts(7, build_run(build_note()), "MED-03", [alert("PAC-901", response)])
    assert f"PAC-901. Estado: {shown}, 2026-12-20 17:30 UTC\n" in text


# Detail of a patient


def test_hu2_the_detail_shows_the_seven_criteria_with_their_whole_phrase():
    note = build_note(
        missing(Criterion.HBA1C),
        answer(Criterion.INSULIN, Value.MET, "Usa insulina NPH"),
        outcome=Outcome.NOT_CANDIDATE,
    )
    assert show_patient(7, build_run(build_note(patient_id="PAC-902"), note), "PAC-901") == (
        HEADER + "PAC-901: no candidato\n"
        "Causa: Uso de insulina\n"
        "\n"
        "Edad: cumple. Tiene entre 40 y 75 años.\n"
        "  «Paciente hombre de 57 años, según el control de hoy.»\n"
        "Diagnóstico (CIE-10: E11): cumple. Es diabetes tipo 2, diagnosticada hace 1 año o más.\n"
        "  «Diabetes mellitus tipo 2 diagnosticada en noviembre de 2021, "
        "según el control de hoy.»\n"
        "HbA1c: sin información. No está en la nota.\n"
        "Embarazo (exclusión): no aplica. Es hombre.\n"
        "Función renal (exclusión): no cumple. No tiene insuficiencia renal grave.\n"
        "  «VFG estimada 73 mL/min, según el control de hoy.»\n"
        "Uso de insulina (exclusión): cumple. Usa insulina, así que queda fuera del estudio.\n"
        "  «Usa insulina NPH, según el control de hoy.»\n"
        "Participación en otro estudio (exclusión): no cumple. "
        "La nota no indica otro estudio en los últimos 6 meses.\n"
        "  «No participa en otros estudios clínicos, según el control de hoy.»\n"
    )


def show_detail_of(*changes, outcome=Outcome.REVIEW, **codes):
    """Returns the lines of the detail of a patient with these criteria."""
    run = build_run(build_note(*changes, outcome=outcome, **codes))
    return show_patient(7, run, "PAC-901").splitlines()


@pytest.mark.parametrize(
    ("evaluation", "lines"),
    [
        pytest.param(
            unknown(Criterion.HBA1C, UnknownReason.DOUBTFUL, "HbA1c 11,2 %", "HbA1c 8,9 %"),
            [
                "HbA1c: sin información. Dudoso.",
                "  «HbA1c 11,2 %, según el control de hoy.»",
                "  «HbA1c 8,9 %, según el control de hoy.»",
            ],
            id="a contradiction shows both phrases",
        ),
        pytest.param(
            unknown(
                Criterion.OTHER_STUDY,
                UnknownReason.INCOMPLETE,
                "Participó en un estudio",
                part=MissingPart.STUDY_DATE,
            ),
            [
                "Participación en otro estudio (exclusión): sin información. "
                "Incompleto, falta la fecha del otro estudio.",
                "  «Participó en un estudio, según el control de hoy.»",
            ],
            id="an incomplete fact shows its phrase",
        ),
        pytest.param(
            unknown(Criterion.RENAL, UnknownReason.UNVERIFIED),
            ["Función renal (exclusión): sin información. No se pudo verificar."],
            id="an unverified fact has no phrase",
        ),
        pytest.param(
            does_not_apply(NotApplicableReason.OVER_AGE_LIMIT),
            ["Embarazo (exclusión): no aplica. Tiene más de 50 años."],
            id="s1 pregnancy does not apply because of the age",
        ),
        pytest.param(
            CriterionEvaluation(Criterion.AGE, Value.NOT_MET, (Quote("39 años", None),)),
            [
                "Edad: no cumple. No tiene entre 40 y 75 años, así que queda fuera del estudio.",
                "  «39 años»",
            ],
            id="r6 the fragment, if its sentence had personal data",
        ),
        pytest.param(
            CriterionEvaluation(
                Criterion.DIAGNOSIS,
                Value.MET,
                (Quote("DM tipo 2", "DM tipo 2 en 2019."), Quote("2019", "DM tipo 2 en 2019.")),
            ),
            [
                "Diagnóstico (CIE-10: E11): cumple. "
                "Es diabetes tipo 2, diagnosticada hace 1 año o más.",
                "  «DM tipo 2 en 2019.»",
            ],
            id="two quotes of the same sentence show it once",
        ),
    ],
)
def test_hu2_each_kind_of_answer_says_what_supports_it(evaluation, lines):
    detail = show_detail_of(evaluation)
    start = detail.index(lines[0])
    assert detail[start : start + len(lines)] == lines
    # What follows is another criterion, and not one more phrase.
    assert not "".join(detail[start + len(lines) :][:1]).startswith("  ")


@pytest.mark.parametrize("criterion", Criterion)
@pytest.mark.parametrize("value", [Value.MET, Value.NOT_MET])
def test_d88_every_answer_is_explained_and_says_if_it_excludes(criterion, value):
    excludes = value is (Value.MET if criterion in EXCLUSIONS else Value.NOT_MET)
    outcome = Outcome.NOT_CANDIDATE if excludes else Outcome.CANDIDATE
    detail = show_detail_of(answer(criterion, value, "Frase propia"), outcome=outcome)
    line = detail[detail.index("  «Frase propia, según el control de hoy.»") - 1]
    assert line.endswith(", así que queda fuera del estudio.") == excludes
    assert any(each.startswith("Causa: ") for each in detail) == excludes


def test_the_detail_of_a_patient_without_the_disease_code_does_not_show_one():
    type_1 = answer(Criterion.DIAGNOSIS, Value.NOT_MET, "Diabetes tipo 1")
    detail = show_detail_of(type_1, outcome=Outcome.NOT_CANDIDATE, icd10_code=None)
    assert any(line.startswith("Diagnóstico: no cumple.") for line in detail)


# Missing data


def test_hu3_the_patients_to_review_go_first_and_nobody_is_left_out():
    run = build_run(
        build_note(
            missing(Criterion.HBA1C),
            answer(Criterion.INSULIN, Value.MET, "Usa insulina"),
            patient_id="PAC-901",
            outcome=Outcome.NOT_CANDIDATE,
        ),
        build_note(patient_id="PAC-902"),
        build_note(
            unknown(
                Criterion.DIAGNOSIS,
                UnknownReason.INCOMPLETE,
                "Diabetes tipo 2",
                part=MissingPart.DIAGNOSIS_DATE,
            ),
            unknown(Criterion.RENAL, UnknownReason.UNVERIFIED),
            unknown(Criterion.INSULIN, UnknownReason.DOUBTFUL, "Insulina suspendida"),
            patient_id="PAC-903",
            doctor_id="MED-04",
            outcome=Outcome.REVIEW,
        ),
        unprocessed=(
            UnprocessedNote(5, "NOTA-405", UnprocessedReason.POSSIBLE_PERSONAL_DATA),
            UnprocessedNote(8, None, UnprocessedReason.MALFORMED_ROW),
        ),
    )
    assert show_missing_data(7, run) == (
        HEADER + "Datos que faltan: 4\n"
        "  PAC-903  MED-04  revisar       Diagnóstico. "
        "Incompleto, falta la fecha del diagnóstico: completarlo\n"
        "  PAC-903  MED-04  revisar       Función renal. No se pudo verificar: confirmarlo\n"
        "  PAC-903  MED-04  revisar       Uso de insulina. Dudoso: confirmarlo\n"
        "  PAC-901  MED-03  no candidato  HbA1c. No está en la nota: pedirlo\n"
        "\n"
        "Notas que no se pudieron procesar: 2\n"
        "  NOTA-405: posible dato personal\n"
        "  fila 8: fila mal formada\n"
    )


def test_if_nothing_is_missing_it_says_so():
    assert show_missing_data(7, build_run(build_note())) == (
        HEADER + "A los pacientes evaluados no les falta ningún dato.\n"
    )


# What is not there


def test_d69_a_code_that_is_not_there_gives_an_error_that_does_not_repeat_it():
    run = build_run(build_note())
    with pytest.raises(QueryError) as doctor:
        show_alerts(7, run, PERSONAL_DATA, [])
    with pytest.raises(QueryError) as patient:
        show_patient(7, run, PERSONAL_DATA)
    assert str(doctor.value) == "doctor_not_found"
    assert str(patient.value) == "patient_not_found"
