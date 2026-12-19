"""Checks what the keyword rule reads, through the value that each phrase gives to its criterion."""

import pytest

from eligibility_cases import (
    DOUBTFUL,
    MET,
    NOT_IN_NOTE,
    NOT_MET,
    UNVERIFIED,
    Answer,
    case,
    days,
    lacks,
)
from trial_screening.domain import Criterion, DiabetesType, MissingPart, Sex
from trial_screening.eligibility import evaluate
from trial_screening.keyword_rule import find_facts
from trial_screening.notes.quotes import keep_literal_quotes
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText
from trial_screening.privacy.text import RedactedText


def read_facts(text):
    """Reads the facts of a text about a woman, to whom the seven criteria can apply."""
    return find_facts(AuthorizedText(RedactedText(text, frozenset())), Sex.FEMALE)


def get_criterion(facts, criterion):
    """Returns the evaluation of one criterion."""
    return next(each for each in evaluate(facts).criteria if each.criterion is criterion)


def assert_reads(facts, criterion, answer, *fragments):
    """Checks the value, why it is unknown, and the fragments it shows."""
    result = get_criterion(facts, criterion)
    assert Answer(result.value, result.unknown_reason, result.missing_part) == answer
    assert [quote.fragment for quote in result.quotes] == list(fragments)


@pytest.mark.parametrize(
    ("text", "answer", "fragments"),
    [
        case(
            "the number of another exam is not taken",
            "Se solicita HbA1c, colesterol 110 mg/dL",
            NOT_IN_NOTE,
            [],
        ),
        case(
            "r5: two exams with different values",
            "HbA1c 11,2 % en marzo. HbA1c 8,9 % en noviembre",
            DOUBTFUL,
            ["HbA1c 11,2", "HbA1c 8,9"],
        ),
        case("two exams that agree", "HbA1c 8,1 %. HbA1c 8,4 %", MET, ["HbA1c 8,1"]),
        case(
            "the long name, without a unit",
            "Hemoglobina glicosilada 8,4",
            MET,
            ["Hemoglobina glicosilada 8,4"],
        ),
    ],
)
def test_hba1c(text, answer, fragments):
    assert_reads(read_facts(text), Criterion.HBA1C, answer, *fragments)


def test_r5_two_contradictory_exams_show_both_sentences():
    facts = read_facts("HbA1c 11,2 % en marzo. HbA1c 8,9 % en noviembre")
    quotes = get_criterion(facts, Criterion.HBA1C).quotes
    assert [quote.full_sentence for quote in quotes] == [
        "HbA1c 11,2 % en marzo.",
        "HbA1c 8,9 % en noviembre",
    ]


def test_the_age_is_the_closest_number_before_its_word():
    facts = read_facts("Control 3 de paciente de 58 años")
    assert_reads(facts, Criterion.AGE, MET, "58 años")


def test_only_the_first_years_of_the_note_are_the_age():
    facts = read_facts("Paciente de 58 años con diabetes de 20 años de evolución")
    assert [mention.content for mention in facts.age.mentions] == [58]
    assert_reads(facts, Criterion.AGE, MET, "58 años")
    assert_reads(facts, Criterion.DIAGNOSIS, lacks(MissingPart.DIABETES_TYPE), "diabetes")


@pytest.mark.parametrize(
    ("text", "answer", "fragments"),
    [
        case(
            "the date that follows goes before the one that precedes",
            "En marzo de 2026 se controla diabetes tipo 2 diagnosticada en 2015",
            MET,
            ["diabetes tipo 2 diagnosticada en 2015"],
        ),
        case(
            "without a date that follows, the one that precedes",
            "En 2014 se diagnosticó diabetes mellitus tipo 2",
            MET,
            ["2014 se diagnosticó diabetes mellitus tipo 2"],
        ),
        case(
            "the date of another disease is not taken",
            "Hipertensión diagnosticada en octubre de 2026, diabetes mellitus tipo 2",
            lacks(MissingPart.DIAGNOSIS_DATE),
            ["diabetes mellitus tipo 2"],
        ),
        case("another word that contains the name", "Prediabetes tipo 2 en 2015", NOT_IN_NOTE, []),
        case("type 1", "Diabetes tipo 1", NOT_MET, ["Diabetes tipo 1"]),
        case(
            "v6: a mention without a type or a date says nothing against another",
            "Diabetes tipo 2 diagnosticada en 2018. Educación en diabetes.",
            MET,
            ["Diabetes tipo 2 diagnosticada en 2018"],
        ),
        case(
            "v6: the same, with the mention that says nothing first",
            "Control de diabetes. Diabetes tipo 2 diagnosticada en 2018.",
            MET,
            ["Diabetes tipo 2 diagnosticada en 2018"],
        ),
        case(
            "l26: only mentions without a type or a date",
            "Control de diabetes. Educación en diabetes.",
            lacks(MissingPart.DIABETES_TYPE),
            ["diabetes"],
        ),
    ],
)
def test_diagnosis(text, answer, fragments):
    assert_reads(read_facts(text), Criterion.DIAGNOSIS, answer, *fragments)


def test_the_type_and_the_date_of_the_diagnosis_are_the_written_ones():
    facts = read_facts("En marzo de 2026 se controla diabetes tipo 2 diagnosticada en 2015")
    diagnosis = facts.diagnosis.mentions[0].content
    assert diagnosis.type is DiabetesType.TYPE_2
    assert diagnosis.date == days("2015-01-01", "2015-12-31")


@pytest.mark.parametrize(
    ("text", "answer", "fragments"),
    [
        case("a negative test", "Test de embarazo negativo", NOT_MET, ["embarazo negativo"]),
        case(
            "the same word in feminine",
            "Prueba de embarazo negativa",
            NOT_MET,
            ["embarazo negativa"],
        ),
        case("a current one", "Cursa embarazo de 12 semanas", MET, ["embarazo"]),
    ],
)
def test_pregnancy(text, answer, fragments):
    assert_reads(read_facts(text), Criterion.PREGNANCY, answer, *fragments)


@pytest.mark.parametrize(
    ("text", "answer", "fragments"),
    [
        case(
            "the number of another exam is not taken",
            "creatinina 0,9 mg/dL, VFG estimada 72 mL/min",
            NOT_MET,
            ["VFG estimada 72"],
        ),
        case(
            "l5: the words of the criterion",
            "Insuficiencia renal grave",
            MET,
            ["Insuficiencia renal grave"],
        ),
        case(
            "l5: the same words, denied",
            "Sin insuficiencia renal grave",
            NOT_MET,
            ["Sin insuficiencia renal grave"],
        ),
        case(
            "l5: a rate and words that disagree",
            "VFG 72 mL/min. Insuficiencia renal grave.",
            DOUBTFUL,
            ["VFG 72", "Insuficiencia renal grave"],
        ),
    ],
)
def test_renal(text, answer, fragments):
    assert_reads(read_facts(text), Criterion.RENAL, answer, *fragments)


def test_the_filtration_rate_is_the_number_next_to_its_name():
    facts = read_facts("creatinina 0,9 mg/dL, VFG estimada 72 mL/min")
    assert [mention.content for mention in facts.renal.mentions] == [72]


@pytest.mark.parametrize(
    ("text", "answer", "fragments"),
    [
        case("a denial", "Niega uso de insulina", NOT_MET, ["Niega uso de insulina"]),
        case("a denial of something else", "No fuma, usa insulina NPH", MET, ["insulina"]),
        case("the same, after a semicolon", "No fuma; usa insulina NPH", MET, ["insulina"]),
        case("the same, in another line", "No fuma\nUsa insulina NPH", MET, ["insulina"]),
        case(
            "s10: a list without it",
            "Medicamentos: metformina 850 mg, losartán 50 mg.",
            NOT_MET,
            ["Medicamentos: metformina 850 mg, losartán 50 mg."],
        ),
        case(
            "r5: a denial and a list that has it",
            "No usa insulina. Medicamentos: metformina 850 mg, insulina NPH 10 UI.",
            DOUBTFUL,
            ["No usa insulina", "insulina"],
        ),
        case("s10: no mention and no list", "Camina a diario.", NOT_IN_NOTE, []),
    ],
)
def test_insulin(text, answer, fragments):
    assert_reads(read_facts(text), Criterion.INSULIN, answer, *fragments)


@pytest.mark.parametrize(
    ("criterion", "text", "answer", "fragments"),
    [
        case(
            "a suspended use is read as a use",
            Criterion.INSULIN,
            "Suspendió insulina en marzo",
            MET,
            ["insulina"],
        ),
        case(
            "ca5: a denial of something else hides a use",
            Criterion.INSULIN,
            "No tolera metformina por lo que usa insulina NPH",
            NOT_MET,
            ["No tolera metformina por lo que usa insulina"],
        ),
        case(
            "ca4: a deadline is read as the result of the exam",
            Criterion.HBA1C,
            "Se solicita HbA1c en 3 meses",
            NOT_MET,
            ["HbA1c en 3"],
        ),
        case(
            "a list of allergies is read as the medications",
            Criterion.INSULIN,
            "Alergia a medicamentos: penicilina.",
            NOT_MET,
            ["medicamentos: penicilina."],
        ),
    ],
)
def test_known_limits_that_are_not_right_answers(criterion, text, answer, fragments):
    assert_reads(read_facts(text), criterion, answer, *fragments)


def test_d55_a_medication_list_with_something_hidden_is_not_verified():
    original = "Medicamentos: metformina 850 mg, Rosa Soto 500 mg."
    redacted = redact(original)
    assert redacted.text == "Medicamentos: metformina 850 mg, [NOMBRE] 500 mg."
    facts = find_facts(AuthorizedText(redacted), Sex.FEMALE)
    assert_reads(keep_literal_quotes(facts, original), Criterion.INSULIN, UNVERIFIED)


def test_ca5_a_use_is_kept_when_the_sentence_names_the_patient():
    original = "La paciente Rosa Soto usa insulina NPH."
    facts = find_facts(AuthorizedText(redact(original)), Sex.FEMALE)
    result = get_criterion(keep_literal_quotes(facts, original), Criterion.INSULIN)
    assert Answer(result.value) == MET
    assert [(quote.fragment, quote.full_sentence) for quote in result.quotes] == [
        ("insulina", None)
    ]


@pytest.mark.parametrize(
    ("text", "answer", "fragments"),
    [
        case(
            "l22: a past one without a date",
            "Participó en un estudio",
            lacks(MissingPart.STUDY_DATE),
            ["Participó en un estudio"],
        ),
        case(
            "a past one on the month of the limit",
            "Participó en un estudio que terminó en junio de 2026",
            lacks(MissingPart.EXACT_DATE),
            ["Participó en un estudio que terminó en junio de 2026"],
        ),
        case(
            "a denied past one",
            "No participó en estudios",
            NOT_MET,
            ["No participó en estudios"],
        ),
        case(
            "l20: a denied current one",
            "No participa en otros estudios clínicos",
            NOT_MET,
            ["No participa en otros estudios"],
        ),
        case(
            "a current one",
            "Participa actualmente en el estudio ABC-123",
            MET,
            ["Participa actualmente en el estudio"],
        ),
        case("something other than a study", "Participa en talleres", NOT_IN_NOTE, []),
    ],
)
def test_other_study(text, answer, fragments):
    assert_reads(read_facts(text), Criterion.OTHER_STUDY, answer, *fragments)
