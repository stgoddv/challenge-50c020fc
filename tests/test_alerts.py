"""Checks the text of the alert to the doctor. All the patients are invented."""

from itertools import product

import pytest

from evaluation_cases import answer, build_note, does_not_apply, missing, unknown
from trial_screening.alerts import write_alert
from trial_screening.domain import (
    Criterion,
    MissingPart,
    NotApplicableReason,
    UnknownReason,
    Value,
)
from trial_screening.study.wording import CRITERION_NAMES, EXCLUSIONS, MISSING_PART_NAMES

MAXIMUM_WORDS = 60
DOUBTFUL, UNVERIFIED = UnknownReason.DOUBTFUL, UnknownReason.UNVERIFIED
INCOMPLETE = UnknownReason.INCOMPLETE

# The parts that the rules of the study can ask for.
MISSING_PARTS = {
    Criterion.DIAGNOSIS: (
        MissingPart.EXACT_DATE,
        MissingPart.DIABETES_TYPE,
        MissingPart.DIAGNOSIS_DATE,
    ),
    Criterion.OTHER_STUDY: (MissingPart.EXACT_DATE, MissingPart.STUDY_DATE),
}
USUAL_QUOTES = {
    Criterion.AGE: "Paciente mujer de 46 años",
    Criterion.DIAGNOSIS: "Diabetes mellitus tipo 2 diagnosticada en mayo de 2023",
    Criterion.HBA1C: "HbA1c 7,8 %",
    Criterion.PREGNANCY: "Test de embarazo negativo",
    Criterion.RENAL: "VFG estimada 88 mL/min",
    Criterion.INSULIN: "Medicamentos: metformina 850 mg cada 12 horas, losartán 50 mg al día",
    Criterion.OTHER_STUDY: "No participa actualmente en otros estudios clínicos",
}
TOO_LONG = dict.fromkeys(Criterion, "a " * (MAXIMUM_WORDS - 1) + "a")


def list_states(criterion, fragment):
    """Returns every way in which a criterion can reach an alert."""
    accepted = Value.NOT_MET if criterion in EXCLUSIONS else Value.MET
    states = [
        answer(criterion, accepted, fragment),
        missing(criterion),
        unknown(criterion, DOUBTFUL, fragment),
        unknown(criterion, UNVERIFIED),
    ]
    for part in MISSING_PARTS.get(criterion, ()):
        states.append(unknown(criterion, INCOMPLETE, fragment, part=part))
    if criterion is Criterion.PREGNANCY:
        states.extend(map(does_not_apply, NotApplicableReason))
    return states


def write_alerts(states_by_criterion):
    """Returns each combination of states, with its alert."""
    for criteria in product(*states_by_criterion):
        yield criteria, write_alert(build_note(*criteria))


def name_to_look_for(evaluation):
    """Returns the words that tell the doctor which criterion, or which part of it."""
    if evaluation.missing_part:
        return MISSING_PART_NAMES[evaluation.missing_part]
    return CRITERION_NAMES[evaluation.criterion].lower()


def test_ca6_every_combination_fits_because_the_quotes_can_go():
    states = [list_states(criterion, TOO_LONG[criterion]) for criterion in Criterion]
    for criteria, alert in write_alerts(states):
        assert len(alert.split()) <= MAXIMUM_WORDS, alert
        assert alert.startswith("PAC-901 podría calificar para el estudio EST-01. ")
        assert alert.endswith(" La decisión es suya.")
        lower = alert.lower()
        # Without quotes, every criterion can only be there by its name.
        assert all(name_to_look_for(each) in lower for each in criteria), alert


def test_ca6_the_usual_quotes_fit_and_are_shown_whole():
    states = [
        [
            each
            for each in list_states(criterion, USUAL_QUOTES[criterion])
            if each.unknown_reason is not UNVERIFIED
        ]
        for criterion in Criterion
    ]
    for criteria, alert in write_alerts(states):
        assert len(alert.split()) <= MAXIMUM_WORDS, alert
        shown = {piece.split("»")[0] for piece in alert.split("«")[1:]}
        assert shown <= {quote.fragment for each in criteria for quote in each.quotes}


ALERT = "PAC-901 podría calificar para el estudio EST-01. {} La decisión es suya."
AGE, DIAGNOSIS = (
    "«Paciente hombre de 57 años»",
    "«Diabetes mellitus tipo 2 diagnosticada en noviembre de 2021»",
)
HBA1C, RENAL = "«HbA1c 9,0 %»", "«VFG estimada 73 mL/min»"
INSULIN, OTHER_STUDY = "«No usa insulina»", "«No participa en otros estudios clínicos»"
PREGNANCY = "embarazo (no aplica: hombre)"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param(
            (),
            f"Se cumple: {AGE}, {DIAGNOSIS}, {HBA1C}. "
            f"Exclusiones que no se dan: {PREGNANCY}, {RENAL}, {INSULIN}, {OTHER_STUDY}.",
            id="possible candidate",
        ),
        pytest.param(
            (missing(Criterion.HBA1C), does_not_apply(NotApplicableReason.OVER_AGE_LIMIT)),
            f"Falta en la nota: HbA1c. Se cumple: {AGE}, {DIAGNOSIS}. "
            "Exclusiones que no se dan: embarazo (no aplica: edad), "
            f"{RENAL}, {INSULIN}, {OTHER_STUDY}.",
            id="one fact is not in the note",
        ),
        pytest.param(
            (unknown(Criterion.INSULIN, DOUBTFUL, "Insulina suspendida, evaluar reinicio"),),
            "Confirmar, es dudoso: uso de insulina («Insulina suspendida, evaluar reinicio»). "
            f"Se cumple: {AGE}, {DIAGNOSIS}, {HBA1C}. "
            f"Exclusiones que no se dan: {PREGNANCY}, {RENAL}, {OTHER_STUDY}.",
            id="a doubtful fact",
        ),
        pytest.param(
            (
                unknown(
                    Criterion.DIAGNOSIS,
                    INCOMPLETE,
                    "Diabetes mellitus tipo 2 en control regular",
                    part=MissingPart.DIAGNOSIS_DATE,
                ),
            ),
            "Falta en la nota: la fecha del diagnóstico "
            f"(«Diabetes mellitus tipo 2 en control regular»). Se cumple: {AGE}, {HBA1C}. "
            f"Exclusiones que no se dan: {PREGNANCY}, {RENAL}, {INSULIN}, {OTHER_STUDY}.",
            id="an incomplete fact",
        ),
        pytest.param(
            (unknown(Criterion.HBA1C, UNVERIFIED), missing(Criterion.OTHER_STUDY)),
            "Confirmar, no se pudo verificar: HbA1c. "
            "Falta en la nota: participación en otro estudio. "
            f"Se cumple: {AGE}, {DIAGNOSIS}. "
            f"Exclusiones que no se dan: {PREGNANCY}, {RENAL}, {INSULIN}.",
            id="one unverified and another missing",
        ),
        pytest.param(
            tuple(map(missing, sorted(EXCLUSIONS, key=list(Criterion).index))),
            "Falta en la nota: embarazo, función renal, uso de insulina, "
            f"participación en otro estudio. Se cumple: {AGE}, {DIAGNOSIS}, {HBA1C}.",
            id="no exclusion is in the note",
        ),
        pytest.param(
            tuple(map(missing, Criterion)),
            "Falta en la nota: edad, diagnóstico, HbA1c, embarazo, función renal, "
            "uso de insulina, participación en otro estudio.",
            id="nothing is in the note",
        ),
        pytest.param(
            (
                unknown(
                    Criterion.OTHER_STUDY,
                    INCOMPLETE,
                    "Participó en otro estudio hasta junio de 2026",
                    part=MissingPart.EXACT_DATE,
                ),
            ),
            "Falta en la nota: la fecha precisa de participación en otro estudio "
            "(«Participó en otro estudio hasta junio de 2026»). "
            f"Se cumple: {AGE}, diagnóstico, {HBA1C}. "
            f"Exclusiones que no se dan: {PREGNANCY}, {RENAL}, {INSULIN}. Ver detalle.",
            id="d72 the longest quote leaves its name",
        ),
        pytest.param(
            (
                answer(
                    Criterion.DIAGNOSIS,
                    Value.MET,
                    "diabetes mellitus tipo 2",
                    "desde junio de 2019",
                ),
                answer(Criterion.INSULIN, Value.NOT_MET, "Medicamentos: metformina y losartán"),
            ),
            f"Se cumple: {AGE}, "
            f"diagnóstico («diabetes mellitus tipo 2», «desde junio de 2019»), {HBA1C}. "
            f"Exclusiones que no se dan: {PREGNANCY}, {RENAL}, "
            f"uso de insulina («Medicamentos: metformina y losartán»), {OTHER_STUDY}.",
            id="quotes that do not say by themselves what they answer",
        ),
    ],
)
def test_r7_the_alert_says_what_is_met_and_what_is_missing(changes, expected):
    assert write_alert(build_note(*changes)) == ALERT.format(expected)


def test_r7_a_quote_without_a_word_of_its_criterion_goes_after_its_name():
    note = build_note(
        answer(Criterion.AGE, Value.MET, "58"),
        answer(Criterion.HBA1C, Value.MET, "8,4 %"),
        answer(Criterion.PREGNANCY, Value.NOT_MET, "Test negativo"),
        answer(Criterion.RENAL, Value.NOT_MET, "72 mL/min"),
        answer(Criterion.OTHER_STUDY, Value.NOT_MET, "No participa"),
    )
    assert write_alert(note) == ALERT.format(
        f"Se cumple: edad («58»), {DIAGNOSIS}, HbA1c («8,4 %»). "
        "Exclusiones que no se dan: embarazo («Test negativo»), función renal («72 mL/min»), "
        f"{INSULIN}, participación en otro estudio («No participa»)."
    )


@pytest.mark.parametrize(
    ("criterion", "value", "fragment"),
    [
        (Criterion.AGE, Value.MET, "58 AÑOS"),
        (Criterion.HBA1C, Value.MET, "hemoglobina glicosilada 8.7 %"),
        (Criterion.PREGNANCY, Value.NOT_MET, "No cursa embarazo"),
        (Criterion.RENAL, Value.NOT_MET, "velocidad de filtracion glomerular 76 mL/min"),
        (Criterion.RENAL, Value.NOT_MET, "Sin insuficiencia renal grave"),
        (Criterion.OTHER_STUDY, Value.NOT_MET, "Hoy no participa en estudios clínicos"),
    ],
)
def test_a_quote_that_names_its_criterion_goes_alone(criterion, value, fragment):
    alert = write_alert(build_note(answer(criterion, value, fragment)))
    assert f"«{fragment}»" in alert
    assert f"(«{fragment}»)" not in alert


def test_d72_a_contradiction_never_shows_only_one_of_its_phrases():
    long_phrase = "HbA1c 11,2 % en el control de marzo, antes de ajustar el tratamiento habitual"
    note = build_note(unknown(Criterion.HBA1C, DOUBTFUL, long_phrase, "HbA1c 8,9 %"))
    alert = write_alert(note)
    assert "Confirmar, es dudoso: HbA1c." in alert
    assert "8,9" not in alert
    assert "Ver detalle." in alert


@pytest.mark.parametrize("criterion", Criterion)
def test_d74_a_criterion_that_excludes_is_never_shown_as_good(criterion):
    excluding = Value.MET if criterion in EXCLUSIONS else Value.NOT_MET
    with pytest.raises(ValueError, match="excludes"):
        write_alert(build_note(answer(criterion, excluding, "Frase de la nota")))
