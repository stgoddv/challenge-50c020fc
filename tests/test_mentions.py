"""Checks what the code reads next to the name of a criterion, without any answer of the model."""

import pytest

from eligibility_cases import NOT_MENTIONED, case, days, past
from trial_screening.assistant.mentions import (
    READERS,
    _find_names,
    find_medication_list,
    find_segments,
    read_mentions,
)
from trial_screening.domain import (
    Criterion,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    ParticipationStatus,
    PregnancyStatus,
    RenalStatement,
    StudyParticipation,
)

NOT_IN_A_STUDY = StudyParticipation(ParticipationStatus.NONE)


def read(text, criterion):
    """Returns the content of each mention, with the words it was read from."""
    return [(each.content, text[each.start : each.end]) for each in read_mentions(text, criterion)]


def test_every_criterion_has_its_reader():
    assert list(READERS) == list(Criterion)


@pytest.mark.parametrize(
    ("text", "mentions"),
    [
        case("a number next to its word", "Paciente de 58 años", [(58, "Paciente de 58 años")]),
        case(
            "another number in the segment",
            "Control 3: paciente de 58 años",
            [(58, "paciente de 58 años")],
        ),
        case("two possible ages", "Paciente de 58 años con diabetes de 20 años de evolución", []),
        case("the years of something else", "Paciente estable, fuma hace 20 años", []),
        case("no age", "Paciente estable", []),
    ],
)
def test_age(text, mentions):
    assert read(text, Criterion.AGE) == mentions


@pytest.mark.parametrize(
    ("text", "content", "words"),
    [
        case(
            "v3: the date that follows",
            "Diabetes mellitus tipo 2 diagnosticada en marzo de 2020, en control",
            Diagnosis(DiabetesType.TYPE_2, days("2020-03-01", "2020-03-31")),
            "Diabetes mellitus tipo 2 diagnosticada en marzo de 2020",
        ),
        case(
            "v3: the date that precedes",
            "En 2014 se diagnosticó diabetes tipo 1",
            Diagnosis(DiabetesType.TYPE_1, days("2014-01-01", "2014-12-31")),
            "2014 se diagnosticó diabetes tipo 1",
        ),
        case(
            "v3: the date of another disease",
            "Hipertensión diagnosticada en octubre de 2026, diabetes tipo 2",
            Diagnosis(DiabetesType.TYPE_2, NOT_MENTIONED),
            "diabetes tipo 2",
        ),
        case(
            "two dates, and no way to know which one",
            "Diabetes tipo 2 diagnosticada en 2015 y controlada desde marzo de 2026",
            Diagnosis(DiabetesType.TYPE_2, NOT_MENTIONED),
            "Diabetes tipo 2",
        ),
        case(
            "l26: no type",
            "Control de diabetes",
            Diagnosis(DiabetesType.UNSPECIFIED, NOT_MENTIONED),
            "diabetes",
        ),
    ],
)
def test_diagnosis(text, content, words):
    assert read(text, Criterion.DIAGNOSIS) == [(content, words)]


def test_a_longer_word_is_not_the_name():
    assert read("Prediabetes tipo 2 en 2015", Criterion.DIAGNOSIS) == []


@pytest.mark.parametrize("word", ["Insulinorresistencia", "Preinsulinoterapia"])
def test_a_longer_word_is_not_a_use_of_insulin(word):
    assert read(f"{word} en 2015", Criterion.INSULIN) == []


@pytest.mark.parametrize(
    ("criterion", "text", "number", "words"),
    [
        case("a decimal comma", Criterion.HBA1C, "HbA1c 8,4 %, LDL 110", "8.4", "HbA1c 8,4"),
        case("a decimal point", Criterion.HBA1C, "Hba1c: 8.4%.", "8.4", "Hba1c: 8.4"),
        case(
            "l11: no unit",
            Criterion.HBA1C,
            "Hemoglobina glicosilada 8,4",
            "8.4",
            "Hemoglobina glicosilada 8,4",
        ),
        case("estimated", Criterion.RENAL, "VFG estimada 72 mL/min", "72", "VFG estimada 72"),
        case("no spaces", Criterion.RENAL, "VFG: 72mL/min/1,73 m2", "72", "VFG: 72"),
        case(
            "the long name",
            Criterion.RENAL,
            "velocidad de filtracion glomerular 25",
            "25",
            "velocidad de filtracion glomerular 25",
        ),
    ],
)
def test_the_number_of_an_exam(criterion, text, number, words):
    assert [(str(content), used) for content, used in read(text, criterion)] == [(number, words)]


@pytest.mark.parametrize(
    ("criterion", "text"),
    [
        case("a sign before the number", Criterion.RENAL, "VFG < 30 mL/min"),
        case("the opposite sign", Criterion.RENAL, "VFG > 60 mL/min"),
        case("another word in between", Criterion.HBA1C, "HbA1c previa 11,2 %"),
        case("a deadline", Criterion.HBA1C, "Se solicita HbA1c en 3 meses"),
        case("the number of another exam", Criterion.HBA1C, "Se solicita HbA1c, LDL 110 mg/dL"),
        case("another unit", Criterion.HBA1C, "Hemoglobina glicosilada 66 mmol/mol"),
        case("the unit of the other exam", Criterion.RENAL, "VFG 72 %"),
        case("no number", Criterion.RENAL, "VFG normal"),
    ],
)
def test_v2_a_number_that_is_not_read(criterion, text):
    assert read(text, criterion) == []


@pytest.mark.parametrize(
    ("criterion", "text", "content", "words"),
    [
        case(
            "v4: no before",
            Criterion.INSULIN,
            "No usa insulina",
            InsulinUse.DOES_NOT_USE,
            "No usa insulina",
        ),
        case(
            "v4: without",
            Criterion.INSULIN,
            "Se controla sin insulina",
            InsulinUse.DOES_NOT_USE,
            "sin insulina",
        ),
        case(
            "v4: the closest of two denials",
            Criterion.INSULIN,
            "No fuma y vive sin insulina",
            InsulinUse.DOES_NOT_USE,
            "sin insulina",
        ),
        case("no denial", Criterion.INSULIN, "Usa insulina NPH", InsulinUse.USES, "insulina"),
        case(
            "v4: the denial of something else",
            Criterion.INSULIN,
            "No fuma, usa insulina NPH",
            InsulinUse.USES,
            "insulina",
        ),
        case(
            "d57: a line break also separates",
            Criterion.INSULIN,
            "No fuma\nUsa insulina NPH",
            InsulinUse.USES,
            "insulina",
        ),
        case(
            "v4: insulin therapy, denied",
            Criterion.INSULIN,
            "Sin insulinoterapia",
            InsulinUse.DOES_NOT_USE,
            "Sin insulinoterapia",
        ),
        case(
            "insulin therapy in capital letters",
            Criterion.INSULIN,
            "INSULINOTERAPIA BASAL",
            InsulinUse.USES,
            "INSULINOTERAPIA",
        ),
        case(
            "v4: negative after",
            Criterion.PREGNANCY,
            "Test de embarazo negativo",
            PregnancyStatus.NOT_PREGNANT,
            "embarazo negativo",
        ),
        case(
            "v4: the same in feminine",
            Criterion.PREGNANCY,
            "Prueba de embarazo negativa",
            PregnancyStatus.NOT_PREGNANT,
            "embarazo negativa",
        ),
        case(
            "a current pregnancy",
            Criterion.PREGNANCY,
            "Cursa embarazo de 12 semanas",
            PregnancyStatus.PREGNANT,
            "embarazo",
        ),
        case(
            "s7: the words of the criterion",
            Criterion.RENAL,
            "Insuficiencia renal grave",
            RenalStatement.SEVERE_FAILURE,
            "Insuficiencia renal grave",
        ),
        case(
            "l5: the same words, denied",
            Criterion.RENAL,
            "Sin insuficiencia renal grave",
            RenalStatement.NO_SEVERE_FAILURE,
            "Sin insuficiencia renal grave",
        ),
    ],
)
def test_a_statement_or_its_denial(criterion, text, content, words):
    assert read(text, criterion) == [(content, words)]


@pytest.mark.parametrize(
    ("text", "content", "words"),
    [
        case(
            "l20: denied",
            "No participa en otros estudios clínicos",
            NOT_IN_A_STUDY,
            "No participa en otros estudios",
        ),
        case(
            "a denied past one",
            "No participó en estudios",
            NOT_IN_A_STUDY,
            "No participó en estudios",
        ),
        case(
            "a current one",
            "Participa actualmente en el estudio ABC-123",
            StudyParticipation(ParticipationStatus.CURRENT),
            "Participa actualmente en el estudio",
        ),
        case(
            "v3: a past one with its date",
            "Participó en un estudio que terminó en enero de 2025",
            past(days("2025-01-01", "2025-01-31")),
            "Participó en un estudio que terminó en enero de 2025",
        ),
        case(
            "a past one with two dates",
            "Participó en un estudio de 2023 a 2025",
            past(NOT_MENTIONED),
            "Participó en un estudio",
        ),
    ],
)
def test_other_study(text, content, words):
    assert read(text, Criterion.OTHER_STUDY) == [(content, words)]


def test_taking_part_in_something_else_is_not_read():
    assert read("Participa en talleres", Criterion.OTHER_STUDY) == []


def test_r6_a_name_does_not_show_the_note_when_it_is_printed():
    name = next(_find_names("Usa insulina NPH", Criterion.INSULIN))
    assert "insulina" not in repr(name)


def test_every_mention_is_read_in_the_order_of_the_note():
    mentions = read("HbA1c 11,2 % en marzo. HbA1c 8,9 % en noviembre", Criterion.HBA1C)
    assert [words for _, words in mentions] == ["HbA1c 11,2", "HbA1c 8,9"]


def test_a_segment_is_found_even_if_its_fact_is_not_read():
    text = "Glicemia 121 mg/dL, HbA1c previa 11,2 %; en control"
    segments = [text[start:end] for start, end in find_segments(text, Criterion.HBA1C)]
    assert segments == [" HbA1c previa 11,2 %"]


@pytest.mark.parametrize(
    ("text", "word", "medications"),
    [
        case(
            "v5: the whole sentence",
            "Camina. Medicamentos: metformina 850 mg, losartán 50 mg. Vuelve en marzo.",
            "losartán",
            "Medicamentos: metformina 850 mg, losartán 50 mg.",
        ),
        case("a list of something else", "Alergia a medicamentos: penicilina.", "penicilina", None),
        case("nothing after the title", "Medicamentos:\nLantus 10 UI", "Medicamentos", None),
        case("no title", "Toma metformina 850 mg.", "metformina", None),
    ],
)
def test_the_medication_list_around_a_word(text, word, medications):
    limits = find_medication_list(text, text.index(word))
    assert (limits and text[slice(*limits)]) == medications
