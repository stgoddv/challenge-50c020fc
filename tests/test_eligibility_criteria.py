"""Checks the value of each criterion when the note mentions it once or not at all."""

from decimal import Decimal

import pytest

from eligibility_cases import (
    DOUBTFUL,
    MET,
    NOT_IN_NOTE,
    NOT_MENTIONED,
    NOT_MET,
    PHRASE,
    UNVERIFIED,
    assert_answer,
    candidate_with,
    case,
    days,
    evaluate_one,
    lacks,
    on,
    once,
    past,
    quote,
    type_2,
)
from trial_screening.domain import (
    Criterion,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    MissingPart,
    NoReading,
    ParticipationStatus,
    RenalStatement,
    StudyParticipation,
    UnknownReason,
    Value,
)

LACKS_EXACT_DATE = lacks(MissingPart.EXACT_DATE)
LACKS_DIABETES_TYPE = lacks(MissingPart.DIABETES_TYPE)
LACKS_DIAGNOSIS_DATE = lacks(MissingPart.DIAGNOSIS_DATE)
LACKS_STUDY_DATE = lacks(MissingPart.STUDY_DATE)

OLD_DATE = days("2015-01-01", "2015-12-31")
RECENT_DATE = days("2026-03-01", "2026-03-31")
NO_DATE = NoReading(UnknownReason.MISSING)
UNVERIFIED_DATE = NoReading(UnknownReason.UNVERIFIED)


@pytest.mark.parametrize(
    ("age", "answer"),
    [
        case("R1 39 years", "39", NOT_MET),
        case("10.1 40 years", "40", MET),
        case("R1 41 years", "41", MET),
        case("R1 74 years", "74", MET),
        case("10.1 75 years", "75", MET),
        case("R1 76 years", "76", NOT_MET),
    ],
)
def test_age(age, answer):
    facts = candidate_with(Criterion.AGE, once(Decimal(age)))
    assert_answer(facts, Criterion.AGE, answer, PHRASE)


@pytest.mark.parametrize(
    ("date", "answer"),
    [
        case("R1 2025-12-15", on("2025-12-15"), MET),
        case("R1 2025-12-16, one year to the day", on("2025-12-16"), MET),
        case("R1 2025-12-17", on("2025-12-17"), NOT_MET),
        case("R1 on the reference date", on("2026-12-16"), NOT_MET),
        case("R1 March 2020", days("2020-03-01", "2020-03-31"), MET),
        case("10.1 November 2025", days("2025-11-01", "2025-11-30"), MET),
        case("10.2 December 2025", days("2025-12-01", "2025-12-31"), LACKS_EXACT_DATE),
        case("10.1 January 2026", days("2026-01-01", "2026-01-31"), NOT_MET),
        case("10.1 December 2026", days("2026-12-01", "2026-12-31"), NOT_MET),
        case("R1 2024", days("2024-01-01", "2024-12-31"), MET),
        case("10.2 2025", days("2025-01-01", "2025-12-31"), LACKS_EXACT_DATE),
        case("R1 2026", days("2026-01-01", "2026-12-31"), NOT_MET),
        case("R5 ends on the limit", days("2025-12-01", "2025-12-16"), MET),
        case("R5 on both sides", days("2025-12-16", "2025-12-17"), LACKS_EXACT_DATE),
        case("R5 starts after the limit", days("2025-12-17", "2025-12-31"), NOT_MET),
    ],
)
def test_type_2_diabetes_by_diagnosis_date(date, answer):
    facts = candidate_with(Criterion.DIAGNOSIS, once(type_2(date)))
    assert_answer(facts, Criterion.DIAGNOSIS, answer, PHRASE)


@pytest.mark.parametrize(
    ("diabetes_type", "date", "answer"),
    [
        case("10.1 type 2 without a date", DiabetesType.TYPE_2, NO_DATE, LACKS_DIAGNOSIS_DATE),
        case("10.1 old type 1", DiabetesType.TYPE_1, OLD_DATE, NOT_MET),
        case("10.1 recent type 1", DiabetesType.TYPE_1, RECENT_DATE, NOT_MET),
        case("10.1 type 1 without a date", DiabetesType.TYPE_1, NO_DATE, NOT_MET),
        case("10.1 type 1, unverified date", DiabetesType.TYPE_1, UNVERIFIED_DATE, NOT_MET),
        case("L26 old, no type", DiabetesType.UNSPECIFIED, OLD_DATE, LACKS_DIABETES_TYPE),
        case("L26 recent, no type", DiabetesType.UNSPECIFIED, RECENT_DATE, LACKS_DIABETES_TYPE),
        case("L26 no type, no date", DiabetesType.UNSPECIFIED, NO_DATE, LACKS_DIABETES_TYPE),
    ],
)
def test_diagnosis_by_type(diabetes_type, date, answer):
    facts = candidate_with(Criterion.DIAGNOSIS, once(Diagnosis(diabetes_type, date)))
    assert_answer(facts, Criterion.DIAGNOSIS, answer, PHRASE)


@pytest.mark.parametrize(
    ("hba1c", "answer"),
    [
        case("R1 7.4 %", "7.4", NOT_MET),
        case("R1 7.49 %", "7.49", NOT_MET),
        case("10.1 7.5 %", "7.5", MET),
        case("R1 8.4 %", "8.4", MET),
        case("10.1 10.0 %", "10.0", MET),
        case("10.1 10 %", "10", MET),
        case("R1 10.01 %", "10.01", NOT_MET),
        case("R1 10.1 %", "10.1", NOT_MET),
    ],
)
def test_hba1c(hba1c, answer):
    facts = candidate_with(Criterion.HBA1C, once(Decimal(hba1c)))
    assert_answer(facts, Criterion.HBA1C, answer, PHRASE)


@pytest.mark.parametrize(
    ("renal", "answer"),
    [
        case("R1 rate 29", Decimal("29"), MET),
        case("R1 rate 29.9", Decimal("29.9"), MET),
        case("10.1 rate 30", Decimal("30"), NOT_MET),
        case("R1 rate 31", Decimal("31"), NOT_MET),
        case("R1 rate 72", Decimal("72"), NOT_MET),
        case("L5 severe renal failure", RenalStatement.SEVERE_FAILURE, MET),
        case("L5 no severe renal failure", RenalStatement.NO_SEVERE_FAILURE, NOT_MET),
    ],
)
def test_renal(renal, answer):
    facts = candidate_with(Criterion.RENAL, once(renal))
    assert_answer(facts, Criterion.RENAL, answer, PHRASE)


@pytest.mark.parametrize(
    ("phrase", "insulin", "answer"),
    [
        case("CA5 uses it", "Usa insulina NPH", InsulinUse.USES, MET),
        case("R1 does not use it", "No usa insulina", InsulinUse.DOES_NOT_USE, NOT_MET),
        case(
            "10.1 medication list without it",
            "Medicamentos: metformina 850 mg, losartán 50 mg",
            InsulinUse.DOES_NOT_USE,
            NOT_MET,
        ),
    ],
)
def test_insulin(phrase, insulin, answer):
    facts = candidate_with(Criterion.INSULIN, once(insulin, phrase))
    assert_answer(facts, Criterion.INSULIN, answer, phrase)


@pytest.mark.parametrize(
    ("status", "answer"),
    [
        case("10.1 takes part now", ParticipationStatus.CURRENT, MET),
        case("L20 does not take part", ParticipationStatus.NONE, NOT_MET),
    ],
)
def test_other_study(status, answer):
    facts = candidate_with(Criterion.OTHER_STUDY, once(StudyParticipation(status)))
    assert_answer(facts, Criterion.OTHER_STUDY, answer, PHRASE)


@pytest.mark.parametrize(
    ("date", "answer"),
    [
        case("R1 2026-06-15", on("2026-06-15"), NOT_MET),
        case("R1 2026-06-16, six months to the day", on("2026-06-16"), MET),
        case("R1 2026-06-17", on("2026-06-17"), MET),
        case("R1 on the reference date", on("2026-12-16"), MET),
        case("10.1 May 2026", days("2026-05-01", "2026-05-31"), NOT_MET),
        case("10.2 June 2026", days("2026-06-01", "2026-06-30"), LACKS_EXACT_DATE),
        case("10.1 July 2026", days("2026-07-01", "2026-07-31"), MET),
        case("10.1 December 2026", days("2026-12-01", "2026-12-31"), MET),
        case("R1 2025", days("2025-01-01", "2025-12-31"), NOT_MET),
        case("R5 2026", days("2026-01-01", "2026-12-31"), LACKS_EXACT_DATE),
        case("R5 ends before the limit", days("2026-06-01", "2026-06-15"), NOT_MET),
        case("R5 on both sides", days("2026-06-15", "2026-06-16"), LACKS_EXACT_DATE),
        case("R5 starts on the limit", days("2026-06-16", "2026-06-30"), MET),
        case("L22 without a date", NO_DATE, LACKS_STUDY_DATE),
    ],
)
def test_past_study(date, answer):
    facts = candidate_with(Criterion.OTHER_STUDY, once(past(date)))
    assert_answer(facts, Criterion.OTHER_STUDY, answer, PHRASE)


CRITERIA_WITH_A_DATE = pytest.mark.parametrize(
    ("criterion", "with_date"),
    [
        case("diagnosis", Criterion.DIAGNOSIS, type_2),
        case("other study", Criterion.OTHER_STUDY, past),
    ],
)


@CRITERIA_WITH_A_DATE
def test_s1_unverified_date_is_not_reported_as_missing_and_shows_no_phrase(criterion, with_date):
    facts = candidate_with(criterion, once(with_date(UNVERIFIED_DATE)))
    assert_answer(facts, criterion, UNVERIFIED)


@CRITERIA_WITH_A_DATE
def test_s1_doubtful_date_shows_its_own_phrase(criterion, with_date):
    doubtful_date = NoReading(UnknownReason.DOUBTFUL, quotes=(quote("En 2015 o en 2026"),))
    result = evaluate_one(
        candidate_with(criterion, once(with_date(doubtful_date))),
        criterion,
    )
    assert (result.value, result.unknown_reason) == (Value.UNKNOWN, UnknownReason.DOUBTFUL)
    assert quote("En 2015 o en 2026") in result.quotes


EVERY_CRITERION = pytest.mark.parametrize("criterion", Criterion)


@EVERY_CRITERION
def test_s10_what_the_note_does_not_mention_is_unknown_without_a_phrase(criterion):
    """Missing information never means that the condition does not occur."""
    assert_answer(candidate_with(criterion, NOT_MENTIONED), criterion, NOT_IN_NOTE)


@EVERY_CRITERION
def test_s21_what_could_not_be_verified_is_unknown_without_a_phrase(criterion):
    facts = candidate_with(criterion, NoReading(UnknownReason.UNVERIFIED))
    assert_answer(facts, criterion, UNVERIFIED)


@EVERY_CRITERION
def test_s1_doubtful_information_is_unknown_and_shows_its_phrases(criterion):
    phrases = ("Una frase confusa", "Otra frase confusa")
    doubtful = NoReading(UnknownReason.DOUBTFUL, quotes=tuple(map(quote, phrases)))
    assert_answer(candidate_with(criterion, doubtful), criterion, DOUBTFUL, *phrases)
