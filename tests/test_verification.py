"""Checks which answers of a model are accepted, through the value that each one ends up giving.

Every answer is written here, right or wrong: no model runs. The text is always about a woman, to
whom the seven criteria can apply.
"""

import ast
import unicodedata
from dataclasses import fields
from pathlib import Path

import pytest

from eligibility_cases import (
    DOUBTFUL,
    MET,
    NOT_IN_NOTE,
    NOT_MET,
    UNVERIFIED,
    Answer,
    case,
    lacks,
)
from trial_screening import assistant
from trial_screening.assistant.extraction import ExtractedFact, Extraction, FactStatus
from trial_screening.assistant.verification import verify
from trial_screening.domain import Criterion, MissingPart, Outcome, Sex
from trial_screening.eligibility import evaluate
from trial_screening.notes.quotes import keep_literal_quotes
from trial_screening.privacy.review import AuthorizedText
from trial_screening.privacy.text import RedactedText

HIDDEN_NAME = "Rosa Soto"
NOT_FOUND = ExtractedFact("", FactStatus.NOT_FOUND, "")


def found(value, fragment):
    return ExtractedFact(fragment, FactStatus.FOUND, value)


def unclear(fragment):
    return ExtractedFact(fragment, FactStatus.UNCLEAR, "")


def evaluate_answer(text, facts):
    """Evaluates a note with the facts a model gave. The ones that are left out were not found."""
    extraction = Extraction(**{each.name: NOT_FOUND for each in fields(Extraction)} | facts)
    authorized = AuthorizedText(RedactedText(text, frozenset()))
    original = text.replace("[NOMBRE]", HIDDEN_NAME)
    return evaluate(keep_literal_quotes(verify(extraction, authorized, Sex.FEMALE), original))


def get_criterion(evaluation, criterion):
    return next(each for each in evaluation.criteria if each.criterion is criterion)


def assert_verifies(criterion, text, facts, answer, fragments):
    """Checks the value, why it is unknown, and the fragments it shows."""
    result = get_criterion(evaluate_answer(text, facts), criterion)
    assert Answer(result.value, result.unknown_reason, result.missing_part) == answer
    assert [quote.fragment for quote in result.quotes] == fragments


METFORMIN_AND_INSULIN = "Medicamentos: metformina 850 mg, insulina NPH 10 UI"


@pytest.mark.parametrize(
    ("criterion", "text", "facts", "answer", "fragments"),
    [
        case(
            "1: the number next to its name",
            Criterion.HBA1C,
            "Exámenes recientes: HbA1c 8,4 %, colesterol LDL 110 mg/dL",
            {"hba1c": found("8,4 %", "HbA1c 8,4 %")},
            MET,
            ["HbA1c 8,4 %"],
        ),
        case(
            "2: the number of another exam (false discard)",
            Criterion.RENAL,
            "Función renal: creatinina 0,9 mg/dL, VFG estimada 72 mL/min",
            {"renal": found("0,9 mg/dL", "creatinina 0,9 mg/dL")},
            UNVERIFIED,
            [],
        ),
        case(
            "3: a glucose taken as the hba1c (false discard)",
            Criterion.HBA1C,
            "Glicemia en ayunas 121 mg/dL",
            {"hba1c": found("121 mg/dL", "Glicemia en ayunas 121 mg/dL")},
            UNVERIFIED,
            [],
        ),
        case(
            "4: the date next to the diabetes",
            Criterion.DIAGNOSIS,
            "Diabetes mellitus tipo 2 diagnosticada en marzo de 2026, hipertensión arterial",
            {
                "diabetes_type": found("type_2", "Diabetes mellitus tipo 2"),
                "diagnosis_date": found("marzo de 2026", "diagnosticada en marzo de 2026"),
            },
            NOT_MET,
            ["Diabetes mellitus tipo 2", "diagnosticada en marzo de 2026"],
        ),
        case(
            "5: the date of another disease (false discard)",
            Criterion.DIAGNOSIS,
            "Hipertensión diagnosticada en octubre de 2026, diabetes mellitus tipo 2",
            {
                "diabetes_type": found("type_2", "diabetes mellitus tipo 2"),
                "diagnosis_date": found("octubre de 2026", "diagnosticada en octubre de 2026"),
            },
            UNVERIFIED,
            [],
        ),
        case(
            "6: a fragment without its denial",
            Criterion.INSULIN,
            "No usa insulina",
            {"insulin": found("does_not_use", "usa insulina")},
            NOT_MET,
            ["No usa insulina"],
        ),
        case(
            "7: a denial after the name",
            Criterion.PREGNANCY,
            "Test de embarazo negativo",
            {"pregnancy": found("not_pregnant", "Test de embarazo negativo")},
            NOT_MET,
            ["Test de embarazo negativo"],
        ),
        case(
            "8: insulin in a list",
            Criterion.INSULIN,
            "Medicamentos: metformina 850 mg, insulina NPH 10 UI en la mañana",
            {"insulin": found("uses", "insulina NPH 10 UI en la mañana")},
            MET,
            ["insulina NPH 10 UI en la mañana"],
        ),
        case(
            "9: a list without insulin",
            Criterion.INSULIN,
            "Medicamentos: metformina 850 mg, losartán 50 mg",
            {"insulin": found("does_not_use", "Medicamentos: metformina 850 mg")},
            NOT_MET,
            ["Medicamentos: metformina 850 mg, losartán 50 mg"],
        ),
        case(
            "10: a denial and a list that has it (false candidate)",
            Criterion.INSULIN,
            f"No usa insulina. {METFORMIN_AND_INSULIN}",
            {"insulin": found("does_not_use", "No usa insulina")},
            DOUBTFUL,
            ["No usa insulina", "insulina"],
        ),
        case(
            "11: two exams that disagree (false candidate)",
            Criterion.HBA1C,
            "HbA1c 11,2 % en marzo. HbA1c 8,9 % en noviembre",
            {"hba1c": found("8,9 %", "HbA1c 8,9 %")},
            DOUBTFUL,
            ["HbA1c 8,9 %", "HbA1c 11,2"],
        ),
        case(
            "12: a use with a relative next to it",
            Criterion.INSULIN,
            "Usa insulina NPH, su hija la administra",
            {"insulin": found("uses", "Usa insulina NPH")},
            MET,
            ["Usa insulina NPH"],
        ),
        case(
            "13: the words of the renal criterion",
            Criterion.RENAL,
            "Insuficiencia renal grave",
            {"renal": found("severe_failure", "Insuficiencia renal grave")},
            MET,
            ["Insuficiencia renal grave"],
        ),
        case(
            "14: a suspended insulin (false candidate)",
            Criterion.INSULIN,
            "Suspendió insulina en marzo",
            {"insulin": found("does_not_use", "Suspendió insulina en marzo")},
            UNVERIFIED,
            [],
        ),
        case(
            "15: a plan (false candidate)",
            Criterion.INSULIN,
            "Se evaluará iniciar insulina",
            {"insulin": found("does_not_use", "Se evaluará iniciar insulina")},
            UNVERIFIED,
            [],
        ),
        case(
            "16a: a relative, and the model doubts",
            Criterion.INSULIN,
            "Su madre usa insulina",
            {"insulin": unclear("Su madre usa insulina")},
            DOUBTFUL,
            ["Su madre usa insulina"],
        ),
        case(
            "16b: a relative taken as a denial (false candidate)",
            Criterion.INSULIN,
            "Su madre usa insulina",
            {"insulin": found("does_not_use", "Su madre usa insulina")},
            UNVERIFIED,
            [],
        ),
        case(
            "17: s7: not the words of the criterion (discard without support)",
            Criterion.RENAL,
            "En diálisis",
            {"renal": found("severe_failure", "En diálisis")},
            UNVERIFIED,
            [],
        ),
        case(
            "18: an abbreviation, which is a known limit",
            Criterion.DIAGNOSIS,
            "DM2 diagnosticada en 2018",
            {
                "diabetes_type": found("type_2", "DM2"),
                "diagnosis_date": found("2018", "DM2 diagnosticada en 2018"),
            },
            UNVERIFIED,
            [],
        ),
    ],
)
def test_the_examples_that_set_the_behavior(criterion, text, facts, answer, fragments):
    assert_verifies(criterion, text, facts, answer, fragments)


@pytest.mark.parametrize(
    ("criterion", "text", "facts", "answer", "fragments"),
    [
        case(
            "v1: another letter",
            Criterion.HBA1C,
            "HbA1c 8,4 %",
            {"hba1c": found("8,4 %", "HbA1C 8,4 %")},
            UNVERIFIED,
            [],
        ),
        case(
            "v1: no fragment",
            Criterion.HBA1C,
            "HbA1c 8,4 %",
            {"hba1c": found("8,4 %", "")},
            UNVERIFIED,
            [],
        ),
        case(
            "v1: no value",
            Criterion.HBA1C,
            "HbA1c 8,4 %",
            {"hba1c": found("", "HbA1c 8,4 %")},
            UNVERIFIED,
            [],
        ),
        case(
            "d113: other spaces, and the text of the note is kept",
            Criterion.HBA1C,
            "HbA1c 8,4 %",
            {"hba1c": found("8,4 %", "HbA1c  8,4%")},
            MET,
            ["HbA1c 8,4 %"],
        ),
        case(
            "d113: an accent stored apart",
            Criterion.OTHER_STUDY,
            "Participó en un estudio que terminó en enero de 2025",
            {
                "other_study": found(
                    "past", unicodedata.normalize("NFD", "Participó en un estudio")
                ),
                "study_date": found("enero de 2025", "terminó en enero de 2025"),
            },
            NOT_MET,
            ["Participó en un estudio", "terminó en enero de 2025"],
        ),
        case(
            "v1: the end of another number",
            Criterion.HBA1C,
            "HbA1c 18,4 %",
            {"hba1c": found("8,4 %", "8,4 %")},
            UNVERIFIED,
            [],
        ),
        case(
            "v2: the name is in the segment and not in the fragment",
            Criterion.HBA1C,
            "HbA1c 8,4 %, colesterol 110 mg/dL",
            {"hba1c": found("8,4 %", "8,4 %")},
            MET,
            ["8,4 %"],
        ),
        case(
            "v2: the right value, with words that do not support it",
            Criterion.HBA1C,
            "Glicemia en ayunas 121 mg/dL. HbA1c 8,4 %",
            {"hba1c": found("8,4 %", "Glicemia en ayunas 121 mg/dL")},
            UNVERIFIED,
            [],
        ),
        case(
            "v2: a sign before the number",
            Criterion.RENAL,
            "VFG < 30 mL/min",
            {"renal": found("30", "VFG < 30 mL/min")},
            UNVERIFIED,
            [],
        ),
        case(
            "v2: the opposite sign",
            Criterion.RENAL,
            "VFG > 60 mL/min",
            {"renal": found("60", "VFG > 60 mL/min")},
            UNVERIFIED,
            [],
        ),
        case(
            "v2: a previous exam",
            Criterion.HBA1C,
            "HbA1c previa 11,2 %",
            {"hba1c": found("11,2 %", "HbA1c previa 11,2 %")},
            UNVERIFIED,
            [],
        ),
        case(
            "v2: a deadline",
            Criterion.HBA1C,
            "Se solicita HbA1c en 3 meses",
            {"hba1c": found("3", "Se solicita HbA1c en 3 meses")},
            UNVERIFIED,
            [],
        ),
        case(
            "v2: another unit",
            Criterion.HBA1C,
            "Hemoglobina glicosilada 66 mmol/mol",
            {"hba1c": found("66 mmol/mol", "Hemoglobina glicosilada 66 mmol/mol")},
            UNVERIFIED,
            [],
        ),
        case(
            "r2: words next to the number that do not show it",
            Criterion.HBA1C,
            "HbA1c 8,4 % en ayunas",
            {"hba1c": found("8,4 %", "en ayunas")},
            UNVERIFIED,
            [],
        ),
        case(
            "r2: the name without its number",
            Criterion.HBA1C,
            "HbA1c 8,4 % en ayunas",
            {"hba1c": found("8,4 %", "HbA1c")},
            UNVERIFIED,
            [],
        ),
        case(
            "r2: words next to the date that do not show it",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada en 2015",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": found("2015", "diagnosticada"),
            },
            UNVERIFIED,
            [],
        ),
        case(
            "r2: the name without its type",
            Criterion.DIAGNOSIS,
            "Diabetes mellitus tipo 2 diagnosticada en 2015",
            {
                "diabetes_type": found("type_2", "Diabetes mellitus"),
                "diagnosis_date": found("2015", "2015"),
            },
            UNVERIFIED,
            [],
        ),
        case(
            "r2: a use without the insulin",
            Criterion.INSULIN,
            "Usa insulina NPH en la noche",
            {"insulin": found("uses", "en la noche")},
            UNVERIFIED,
            [],
        ),
        case(
            "l11: no unit",
            Criterion.HBA1C,
            "Hemoglobina glicosilada 8,4",
            {"hba1c": found("8,4", "Hemoglobina glicosilada 8,4")},
            MET,
            ["Hemoglobina glicosilada 8,4"],
        ),
        case(
            "v2: no spaces, and a longer unit",
            Criterion.RENAL,
            "VFG: 72mL/min/1,73 m2",
            {"renal": found("72", "VFG: 72mL/min/1,73 m2")},
            NOT_MET,
            ["VFG: 72mL/min/1,73 m2"],
        ),
        case(
            "v2: two possible ages",
            Criterion.AGE,
            "Paciente de 58 años con diabetes de 20 años de evolución",
            {"age": found("58 años", "58 años")},
            UNVERIFIED,
            [],
        ),
        case(
            "v2: a longer word that contains the name",
            Criterion.DIAGNOSIS,
            "Prediabetes tipo 2 en 2015",
            {
                "diabetes_type": found("type_2", "Prediabetes tipo 2"),
                "diagnosis_date": found("2015", "en 2015"),
            },
            UNVERIFIED,
            [],
        ),
        case(
            "v3: two dates with the diabetes",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada en 2015 y controlada desde marzo de 2026",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": found("marzo de 2026", "desde marzo de 2026"),
            },
            UNVERIFIED,
            [],
        ),
        case(
            "v4: negative in feminine",
            Criterion.PREGNANCY,
            "Prueba de embarazo negativa",
            {"pregnancy": found("not_pregnant", "Prueba de embarazo negativa")},
            NOT_MET,
            ["Prueba de embarazo negativa"],
        ),
        case(
            "v4: the denial of something else",
            Criterion.INSULIN,
            "No fuma, usa insulina NPH",
            {"insulin": found("uses", "No fuma, usa insulina NPH")},
            MET,
            ["No fuma, usa insulina NPH"],
        ),
        case(
            "v4: a way to deny that is not read",
            Criterion.INSULIN,
            "Niega uso de insulina",
            {"insulin": found("does_not_use", "Niega uso de insulina")},
            UNVERIFIED,
            [],
        ),
        case(
            "v4: a denial that is not about the insulin",
            Criterion.INSULIN,
            "Sin hipoglicemias con insulina NPH",
            {"insulin": found("uses", "Sin hipoglicemias con insulina NPH")},
            UNVERIFIED,
            [],
        ),
        case(
            "v5: a list of something else",
            Criterion.INSULIN,
            "Alergia a medicamentos: penicilina.",
            {"insulin": found("does_not_use", "Alergia a medicamentos: penicilina.")},
            UNVERIFIED,
            [],
        ),
        case(
            "v5: a list that continues in another line",
            Criterion.INSULIN,
            "Medicamentos:\nLantus 10 UI",
            {"insulin": found("does_not_use", "Medicamentos:")},
            UNVERIFIED,
            [],
        ),
        case(
            "v5: a list that has insulin",
            Criterion.INSULIN,
            METFORMIN_AND_INSULIN,
            {"insulin": found("does_not_use", METFORMIN_AND_INSULIN)},
            UNVERIFIED,
            [],
        ),
        case(
            "v5, d55: a list with something hidden",
            Criterion.INSULIN,
            "Medicamentos: metformina 850 mg, [NOMBRE] 500 mg.",
            {"insulin": found("does_not_use", "Medicamentos: metformina 850 mg")},
            UNVERIFIED,
            [],
        ),
        case(
            "v6, ca5: a list without insulin says nothing against a stated use",
            Criterion.INSULIN,
            "Usa insulina NPH. Medicamentos: metformina 850 mg.",
            {"insulin": found("uses", "Usa insulina NPH")},
            MET,
            ["Usa insulina NPH"],
        ),
        case(
            "v6: a stated use does, when the model relies on the list",
            Criterion.INSULIN,
            "Usa insulina NPH. Medicamentos: metformina 850 mg.",
            {"insulin": found("does_not_use", "Medicamentos: metformina 850 mg.")},
            DOUBTFUL,
            ["Medicamentos: metformina 850 mg.", "insulina"],
        ),
        case(
            "ca5: a use of insulin therapy",
            Criterion.INSULIN,
            "En insulinoterapia basal desde 2022",
            {"insulin": found("uses", "insulinoterapia basal")},
            MET,
            ["insulinoterapia basal"],
        ),
        case(
            "v4, v1: insulin therapy, with a fragment without its denial",
            Criterion.INSULIN,
            "No recibe insulinoterapia",
            {"insulin": found("does_not_use", "recibe insulinoterapia")},
            NOT_MET,
            ["No recibe insulinoterapia"],
        ),
        case(
            "v5: a list that has insulin therapy (false candidate)",
            Criterion.INSULIN,
            "Medicamentos: metformina 850 mg, insulinoterapia basal",
            {"insulin": found("does_not_use", "Medicamentos: metformina 850 mg")},
            UNVERIFIED,
            [],
        ),
        case(
            "v6: insulin therapy, when the model relies on a list without it (false candidate)",
            Criterion.INSULIN,
            "En insulinoterapia desde 2022. Medicamentos: metformina 850 mg.",
            {"insulin": found("does_not_use", "Medicamentos: metformina 850 mg.")},
            DOUBTFUL,
            ["Medicamentos: metformina 850 mg.", "insulinoterapia"],
        ),
        case(
            "r5: a planned insulin therapy, and the model doubts",
            Criterion.INSULIN,
            "Se conversa iniciar insulinoterapia",
            {"insulin": unclear("iniciar insulinoterapia")},
            DOUBTFUL,
            ["Se conversa iniciar insulinoterapia"],
        ),
        case(
            "r5: a planned insulin therapy taken as a denial (false candidate)",
            Criterion.INSULIN,
            "Se conversa iniciar insulinoterapia",
            {"insulin": found("does_not_use", "Se conversa iniciar insulinoterapia")},
            UNVERIFIED,
            [],
        ),
        case(
            "r5: the insulin therapy of a relative, and the model doubts",
            Criterion.INSULIN,
            "Su madre está con insulinoterapia",
            {"insulin": unclear("con insulinoterapia")},
            DOUBTFUL,
            ["Su madre está con insulinoterapia"],
        ),
        case(
            "r5: the insulin therapy of a relative taken as a denial (false candidate)",
            Criterion.INSULIN,
            "Su madre está con insulinoterapia",
            {"insulin": found("does_not_use", "Su madre está con insulinoterapia")},
            UNVERIFIED,
            [],
        ),
        case(
            "v6: mentions with less detail",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada en 2015. Control de diabetes tipo 2. "
            "Educación en diabetes.",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": found("2015", "diagnosticada en 2015"),
            },
            MET,
            ["Diabetes tipo 2", "diagnosticada en 2015"],
        ),
        case(
            "v6: another type",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada en 2015. Diabetes tipo 1.",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": found("2015", "diagnosticada en 2015"),
            },
            DOUBTFUL,
            ["Diabetes tipo 2", "diagnosticada en 2015", "Diabetes tipo 1"],
        ),
        case(
            "v6: the type from a mention, and the date from another that disagrees",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada en 2015. Control de diabetes en marzo de 2026.",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": found("marzo de 2026", "marzo de 2026"),
            },
            DOUBTFUL,
            ["Diabetes tipo 2", "marzo de 2026", "Diabetes tipo 2 diagnosticada en 2015"],
        ),
        case(
            "v3: the date of another type of diabetes (false discard)",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2. Se descarta diabetes tipo 1 en marzo de 2026.",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": found("marzo de 2026", "marzo de 2026"),
            },
            DOUBTFUL,
            ["Diabetes tipo 2", "diabetes tipo 1 en marzo de 2026"],
        ),
        case(
            "v6: a date without support is told before any contradiction",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada en 2015. Diabetes tipo 2 diagnosticada en 2026.",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": found("2018", "diagnosticada en 2015"),
            },
            UNVERIFIED,
            [],
        ),
        case(
            "v6, l5: a rate and words that disagree",
            Criterion.RENAL,
            "VFG 72 mL/min. Insuficiencia renal grave.",
            {"renal": found("72 mL/min", "VFG 72 mL/min")},
            DOUBTFUL,
            ["VFG 72 mL/min", "Insuficiencia renal grave"],
        ),
        case(
            "v6, l20: a past study and no current one",
            Criterion.OTHER_STUDY,
            "Participó en un estudio que terminó en enero de 2025. No participa en otros estudios.",
            {
                "other_study": found("past", "Participó en un estudio"),
                "study_date": found("enero de 2025", "terminó en enero de 2025"),
            },
            NOT_MET,
            ["Participó en un estudio", "terminó en enero de 2025"],
        ),
        case(
            "v6: the study from a mention, and the date from another that disagrees",
            Criterion.OTHER_STUDY,
            "Participó en un estudio en enero de 2025. "
            "Participó en otro estudio en agosto de 2026.",
            {
                "other_study": found("past", "Participó en otro estudio"),
                "study_date": found("enero de 2025", "enero de 2025"),
            },
            DOUBTFUL,
            [
                "Participó en otro estudio",
                "enero de 2025",
                "Participó en otro estudio en agosto de 2026",
            ],
        ),
        case(
            "v3: words that are not a date, next to a study that has none",
            Criterion.OTHER_STUDY,
            "Participó en un estudio. Hoy no participa en otros estudios.",
            {
                "other_study": found("past", "Participó en un estudio"),
                "study_date": found("hoy", "Hoy no participa en otros estudios"),
            },
            DOUBTFUL,
            ["Participó en un estudio", "no participa en otros estudios"],
        ),
        case(
            "l22: a past study without a date",
            Criterion.OTHER_STUDY,
            "Participó en un estudio",
            {"other_study": found("past", "Participó en un estudio")},
            lacks(MissingPart.STUDY_DATE),
            ["Participó en un estudio"],
        ),
        case(
            "l26: diabetes without a type",
            Criterion.DIAGNOSIS,
            "Control de diabetes",
            {"diabetes_type": found("unspecified", "Control de diabetes")},
            lacks(MissingPart.DIABETES_TYPE),
            ["Control de diabetes"],
        ),
        case(
            "type 2 without a date",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2",
            {"diabetes_type": found("type_2", "Diabetes tipo 2")},
            lacks(MissingPart.DIAGNOSIS_DATE),
            ["Diabetes tipo 2"],
        ),
        case(
            "d37: type 1 decides without its date",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 1 desde 1995",
            {"diabetes_type": found("type_1", "Diabetes tipo 1")},
            NOT_MET,
            ["Diabetes tipo 1"],
        ),
        case(
            "d35: a date the model doubts about",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada hace años",
            {
                "diabetes_type": found("type_2", "Diabetes tipo 2"),
                "diagnosis_date": unclear("diagnosticada hace años"),
            },
            DOUBTFUL,
            ["diagnosticada hace años"],
        ),
        case(
            "v1: a doubt shows the word that denies",
            Criterion.INSULIN,
            "Control. No usa insulina desde marzo, pero la retomará.",
            {"insulin": unclear("usa insulina")},
            DOUBTFUL,
            ["No usa insulina desde marzo"],
        ),
        case(
            "v1: a doubt shows a denial that the code does not read",
            Criterion.INSULIN,
            "Control. Niega usar insulina.",
            {"insulin": unclear("usar insulina")},
            DOUBTFUL,
            ["Niega usar insulina"],
        ),
        case(
            "v1: a doubt shows who the fact is about",
            Criterion.INSULIN,
            "Vive sola. Su madre usa insulina.",
            {"insulin": unclear("usa insulina")},
            DOUBTFUL,
            ["Su madre usa insulina"],
        ),
        case(
            "v1: a doubt shows the sign of a number",
            Criterion.RENAL,
            "Control. VFG < 30 mL/min.",
            {"renal": unclear("30 mL/min")},
            DOUBTFUL,
            ["VFG < 30 mL/min"],
        ),
        case(
            "v1: a doubt shows the whole number",
            Criterion.HBA1C,
            "Control. HbA1c 11,2 % al diagnóstico.",
            {"hba1c": unclear("HbA1c 11")},
            DOUBTFUL,
            ["HbA1c 11,2 % al diagnóstico"],
        ),
        case(
            "v1: a doubt does not show the rest of the note",
            Criterion.INSULIN,
            "Vive sola. Su madre usa insulina. En control.",
            {"insulin": unclear("Vive sola. Su madre usa insulina. En control.")},
            DOUBTFUL,
            ["Su madre usa insulina"],
        ),
        case(
            "d35: a doubt that does not name the criterion",
            Criterion.INSULIN,
            "Dudas sobre su tratamiento",
            {"insulin": unclear("Dudas sobre su tratamiento")},
            UNVERIFIED,
            [],
        ),
        case(
            "d34: what comes with a fact that was not found is ignored",
            Criterion.HBA1C,
            "HbA1c 8,4 %",
            {"hba1c": ExtractedFact("No se menciona", FactStatus.NOT_FOUND, "8,4 %")},
            NOT_IN_NOTE,
            [],
        ),
        case(
            "d55: a fragment with something hidden",
            Criterion.INSULIN,
            "La paciente [NOMBRE] usa insulina NPH.",
            {"insulin": found("uses", "La paciente [NOMBRE] usa insulina NPH.")},
            UNVERIFIED,
            [],
        ),
        case(
            "d55: the sentence with the denial has something hidden",
            Criterion.INSULIN,
            "La paciente [NOMBRE] no usa insulina.",
            {"insulin": found("does_not_use", "usa insulina")},
            UNVERIFIED,
            [],
        ),
    ],
)
def test_each_rule_of_the_verification(criterion, text, facts, answer, fragments):
    assert_verifies(criterion, text, facts, answer, fragments)


TWO_EXAMS = "Glicemia en ayunas 121 mg/dL. HbA1c 8,4 %. En control."


@pytest.mark.parametrize(
    ("criterion", "text", "facts", "quotes"),
    [
        case(
            "two sentences, and the first is about something else",
            Criterion.OTHER_STUDY,
            "Sin insulina. No participa en otros estudios clínicos.",
            {"other_study": found("none", "Sin insulina. No participa en otros estudios clínicos")},
            ["No participa en otros estudios clínicos."],
        ),
        case(
            "the end of another sentence",
            Criterion.HBA1C,
            TWO_EXAMS,
            {"hba1c": found("8,4 %", "mg/dL. HbA1c 8,4 %")},
            ["HbA1c 8,4 %."],
        ),
        case(
            "the whole note",
            Criterion.HBA1C,
            TWO_EXAMS,
            {"hba1c": found("8,4 %", TWO_EXAMS)},
            ["HbA1c 8,4 %."],
        ),
        case(
            "half a number",
            Criterion.HBA1C,
            TWO_EXAMS,
            {"hba1c": found("8,4 %", "4 %")},
            ["HbA1c 8,4 %."],
        ),
        case(
            "half a type, and a month without its year",
            Criterion.DIAGNOSIS,
            "Diabetes tipo 2 diagnosticada en marzo de 2020. En control.",
            {
                "diabetes_type": found("type_2", "Diabetes tipo"),
                "diagnosis_date": found("marzo de 2020", "marzo"),
            },
            ["Diabetes tipo 2 diagnosticada en marzo de 2020."],
        ),
        case(
            "a denial, with the fact cut",
            Criterion.RENAL,
            "Sin insuficiencia renal grave. En control.",
            {"renal": found("no_severe_failure", "Sin insuficiencia renal")},
            ["Sin insuficiencia renal grave."],
        ),
    ],
)
def test_r2_a_quote_is_the_sentence_if_the_fragment_cuts_the_fact_or_goes_beyond(
    criterion, text, facts, quotes
):
    result = get_criterion(evaluate_answer(text, facts), criterion)
    shown = [(quote.fragment, quote.full_sentence) for quote in result.quotes]
    assert shown == [(quote, quote) for quote in quotes]


def test_d55_ca5_a_use_is_kept_without_the_sentence_that_names_the_patient():
    text = "La paciente [NOMBRE] usa insulina NPH."
    evaluation = evaluate_answer(text, {"insulin": found("uses", "usa insulina NPH")})
    insulin = get_criterion(evaluation, Criterion.INSULIN)
    assert Answer(insulin.value) == MET
    assert [(each.fragment, each.full_sentence) for each in insulin.quotes] == [
        ("usa insulina NPH", None)
    ]


def test_a_quote_inside_another_is_not_repeated():
    sentence = "Diabetes tipo 2 diagnosticada en 2015"
    facts = {"diabetes_type": found("type_2", sentence), "diagnosis_date": found("2015", "2015")}
    assert_verifies(Criterion.DIAGNOSIS, sentence, facts, MET, [sentence])


def test_a_known_limit_both_readers_take_the_insulin_of_a_relative():
    """This is a false discard, not a right answer: only the model can tell who uses it."""
    text = "Su madre usa insulina"
    assert_verifies(Criterion.INSULIN, text, {"insulin": found("uses", text)}, MET, [text])


def test_a_known_limit_both_readers_take_a_planned_insulin_therapy_as_a_use():
    """This is a false discard, not a right answer: only the model can tell a plan from a use."""
    text = "Se conversa iniciar insulinoterapia"
    assert_verifies(Criterion.INSULIN, text, {"insulin": found("uses", text)}, MET, [text])


OTHERWISE_CANDIDATE_TEXT = (
    "Paciente mujer de 45 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
    "HbA1c 8,4 %. Test de embarazo negativo. VFG estimada 72 mL/min. "
    "No participa en otros estudios clínicos. "
)
OTHERWISE_CANDIDATE_FACTS = {
    "age": found("45 años", "45 años"),
    "diabetes_type": found("type_2", "Diabetes mellitus tipo 2"),
    "diagnosis_date": found("marzo de 2020", "diagnosticada en marzo de 2020"),
    "hba1c": found("8,4 %", "HbA1c 8,4 %"),
    "pregnancy": found("not_pregnant", "Test de embarazo negativo"),
    "renal": found("72 mL/min", "VFG estimada 72 mL/min"),
    "other_study": found("none", "No participa en otros estudios clínicos"),
}


@pytest.mark.parametrize(
    ("sentences", "insulin", "outcome"),
    [
        case(
            "r4: denied, so nothing else discards",
            "Sin insulinoterapia.",
            found("does_not_use", "Sin insulinoterapia"),
            Outcome.CANDIDATE,
        ),
        case(
            "ca5: a use",
            "En insulinoterapia desde 2022.",
            found("uses", "En insulinoterapia desde 2022"),
            Outcome.NOT_CANDIDATE,
        ),
        case(
            "r5: a use, and the model relies on a list without it (false candidate)",
            "En insulinoterapia desde 2022. Medicamentos: metformina 850 mg.",
            found("does_not_use", "Medicamentos: metformina 850 mg."),
            Outcome.REVIEW,
        ),
        case(
            "r5: a plan, and the model doubts (false discard)",
            "Se conversa iniciar insulinoterapia.",
            unclear("Se conversa iniciar insulinoterapia"),
            Outcome.REVIEW,
        ),
    ],
)
def test_insulin_therapy_decides_a_patient_who_is_otherwise_a_candidate(
    sentences, insulin, outcome
):
    facts = OTHERWISE_CANDIDATE_FACTS | {"insulin": insulin}
    assert evaluate_answer(OTHERWISE_CANDIDATE_TEXT + sentences, facts).outcome is outcome


@pytest.mark.parametrize(
    ("text", "date", "code"),
    [
        case(
            "the period is not met", "Diabetes tipo 2 desde marzo de 2026", "marzo de 2026", "E11"
        ),
        case("the date has no support", "Diabetes tipo 2, control en 2026", "2026", "E11"),
        case("two dates", "Diabetes tipo 2 desde 2015 y control en 2026", "2026", "E11"),
        case("less detail", "Diabetes tipo 2 en 2015. Control de diabetes.", "2015", "E11"),
        case("another type", "Diabetes tipo 2 en 2015. Diabetes tipo 1.", "2015", None),
    ],
)
def test_d60_the_disease_is_coded_when_its_type_is_verified(text, date, code):
    facts = {
        "diabetes_type": found("type_2", "Diabetes tipo 2"),
        "diagnosis_date": found(date, date),
    }
    assert evaluate_answer(text, facts).icd10_code == code


def test_d60_an_abbreviation_is_not_coded():
    facts = {"diabetes_type": found("type_2", "DM2")}
    assert evaluate_answer("DM2 diagnosticada en 2018", facts).icd10_code is None


def find_imports(path):
    """Returns the full name of everything that a module imports."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports would hide the module from this check"
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_r8_the_assistant_imports_no_limit_of_the_study_nor_what_it_is_compared_with():
    forbidden = tuple(
        f"trial_screening.{module}"
        for module in ("study.thresholds", "eligibility", "keyword_rule", "measurement")
    )
    modules = list(Path(assistant.__file__).parent.glob("*.py"))
    assert len(modules) > 1
    for path in modules:
        assert not [name for name in find_imports(path) if name.startswith(forbidden)], path.name
