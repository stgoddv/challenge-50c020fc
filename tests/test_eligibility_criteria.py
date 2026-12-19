"""Checks the value of each criterion when the note mentions it once or not at all."""

import pytest

from eligibility_cases import (
    DOUBTFUL,
    MET,
    NOT_IN_NOTE,
    NOT_MENTIONED,
    NOT_MET,
    UNVERIFIED,
    assert_answer,
    at_least,
    at_most,
    between,
    candidate_with,
    case,
    days,
    ended,
    evaluate_one,
    exactly,
    lacks,
    on,
    once,
    over,
    quote,
    since,
    type_2,
    under,
    up_to,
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

LACKS_EXACT_VALUE = lacks(MissingPart.EXACT_VALUE)
LACKS_EXACT_DATE = lacks(MissingPart.EXACT_DATE)
LACKS_CURRENT_VALUE = lacks(MissingPart.CURRENT_VALUE)
LACKS_DIABETES_TYPE = lacks(MissingPart.DIABETES_TYPE)
LACKS_DIAGNOSIS_DATE = lacks(MissingPart.DIAGNOSIS_DATE)
LACKS_STUDY_END_DATE = lacks(MissingPart.STUDY_END_DATE)

OLD_DATE = days("2015-01-01", "2015-12-31")
RECENT_DATE = days("2026-03-01", "2026-03-31")
NO_DATE = NoReading(UnknownReason.MISSING)


@pytest.mark.parametrize(
    ("phrase", "age", "answer"),
    [
        case("R1 39 years", exactly("39"), NOT_MET),
        case("10.1 40 years", exactly("40"), MET),
        case("R1 41 years", exactly("41"), MET),
        case("R1 74 years", exactly("74"), MET),
        case("10.1 75 years", exactly("75"), MET),
        case("R1 76 years", exactly("76"), NOT_MET),
        case("R5 from 40 to 75", between("40", "75"), MET),
        case("R5 39 or 40", between("39", "40"), LACKS_EXACT_VALUE),
        case("R5 75 or 76", between("75", "76"), LACKS_EXACT_VALUE),
        case("R5 under 40", under("40"), NOT_MET),
        case("R5 40 at most", at_most("40"), LACKS_EXACT_VALUE),
        case("R5 over 40", over("40"), LACKS_EXACT_VALUE),
        case("R5 75 at least", at_least("75"), LACKS_EXACT_VALUE),
        case("R5 over 75", over("75"), NOT_MET),
    ],
)
def test_age(phrase, age, answer):
    assert_answer(candidate_with(Criterion.AGE, once(phrase, age)), Criterion.AGE, answer, phrase)


@pytest.mark.parametrize(
    ("phrase", "date", "answer"),
    [
        case("R1 2025-12-15", on("2025-12-15"), MET),
        case("R1 2025-12-16, one year to the day", on("2025-12-16"), MET),
        case("R1 2025-12-17", on("2025-12-17"), NOT_MET),
        case("R1 on the reference date", on("2026-12-16"), NOT_MET),
        case("10.1 November 2025", days("2025-11-01", "2025-11-30"), MET),
        case("10.2 December 2025", days("2025-12-01", "2025-12-31"), LACKS_EXACT_DATE),
        case("10.1 January 2026", days("2026-01-01", "2026-01-31"), NOT_MET),
        case("10.1 December 2026", days("2026-12-01", "2026-12-31"), NOT_MET),
        case("R5 2025-12-01 to 2025-12-16", days("2025-12-01", "2025-12-16"), MET),
        case("R5 2025-12-16 or 2025-12-17", days("2025-12-16", "2025-12-17"), LACKS_EXACT_DATE),
        case("R5 2025-12-17 to 2025-12-31", days("2025-12-17", "2025-12-31"), NOT_MET),
        case("R5 2024", days("2024-01-01", "2024-12-31"), MET),
        case("R5 2025", days("2025-01-01", "2025-12-31"), LACKS_EXACT_DATE),
        case("R5 some day before 2020", up_to("2019-12-31"), MET),
        case("R5 some day after 2019", since("2020-01-01"), LACKS_EXACT_DATE),
        # "N years ago" means that N years or more went by.
        case("L14 hace 2 años", up_to("2024-12-16"), MET),
        case("L14 hace 1 año", up_to("2025-12-16"), MET),
        case("L14 hace 12 meses", up_to("2025-12-16"), MET),
        case("L14 hace 11 meses", up_to("2026-01-16"), LACKS_EXACT_DATE),
        case("L14 hace 6 meses", up_to("2026-06-16"), LACKS_EXACT_DATE),
        case("L16 the day after the reference date", on("2026-12-17"), DOUBTFUL),
        case("L16 March 2027", days("2027-03-01", "2027-03-31"), DOUBTFUL),
    ],
)
def test_type_2_diabetes_by_diagnosis_date(phrase, date, answer):
    facts = candidate_with(Criterion.DIAGNOSIS, once(phrase, type_2(date)))
    assert_answer(facts, Criterion.DIAGNOSIS, answer, phrase)


@pytest.mark.parametrize(
    ("phrase", "diabetes_type", "date", "answer"),
    [
        case("10.1 type 2 without a date", DiabetesType.TYPE_2, NO_DATE, LACKS_DIAGNOSIS_DATE),
        case("10.1 old type 1", DiabetesType.TYPE_1, OLD_DATE, NOT_MET),
        case("10.1 recent type 1", DiabetesType.TYPE_1, RECENT_DATE, NOT_MET),
        case("10.1 type 1 without a date", DiabetesType.TYPE_1, NO_DATE, NOT_MET),
        case("10.1 type 1 in the future", DiabetesType.TYPE_1, on("2027-01-01"), NOT_MET),
        case("L26 old, no type", DiabetesType.UNSPECIFIED, OLD_DATE, LACKS_DIABETES_TYPE),
        case("L26 recent, no type", DiabetesType.UNSPECIFIED, RECENT_DATE, LACKS_DIABETES_TYPE),
        case("L26 no type, no date", DiabetesType.UNSPECIFIED, NO_DATE, LACKS_DIABETES_TYPE),
        case("L26 old prediabetes", DiabetesType.PREDIABETES, OLD_DATE, DOUBTFUL),
        case("L26 recent prediabetes", DiabetesType.PREDIABETES, RECENT_DATE, DOUBTFUL),
        case("L26 prediabetes without a date", DiabetesType.PREDIABETES, NO_DATE, DOUBTFUL),
        case("L26 old gestational", DiabetesType.GESTATIONAL, OLD_DATE, DOUBTFUL),
        case("L26 recent gestational", DiabetesType.GESTATIONAL, RECENT_DATE, DOUBTFUL),
        case("L26 gestational without a date", DiabetesType.GESTATIONAL, NO_DATE, DOUBTFUL),
    ],
)
def test_diagnosis_by_type(phrase, diabetes_type, date, answer):
    facts = candidate_with(Criterion.DIAGNOSIS, once(phrase, Diagnosis(diabetes_type, date)))
    assert_answer(facts, Criterion.DIAGNOSIS, answer, phrase)


def test_unverified_diagnosis_date_shows_no_phrase():
    diagnosis = type_2(NoReading(UnknownReason.UNVERIFIED))
    facts = candidate_with(Criterion.DIAGNOSIS, once("type 2", diagnosis))
    assert_answer(facts, Criterion.DIAGNOSIS, UNVERIFIED)


def test_unverified_diagnosis_date_does_not_matter_in_type_1():
    diagnosis = Diagnosis(DiabetesType.TYPE_1, NoReading(UnknownReason.UNVERIFIED))
    facts = candidate_with(Criterion.DIAGNOSIS, once("type 1", diagnosis))
    assert_answer(facts, Criterion.DIAGNOSIS, NOT_MET, "type 1")


def test_doubtful_diagnosis_date_shows_the_phrase_of_the_date():
    doubtful_date = NoReading(UnknownReason.DOUBTFUL, quotes=(quote("2015 or 2026?"),))
    facts = candidate_with(Criterion.DIAGNOSIS, once("type 2", type_2(doubtful_date)))
    result = evaluate_one(facts, Criterion.DIAGNOSIS)
    assert (result.value, result.unknown_reason) == (Value.UNKNOWN, UnknownReason.DOUBTFUL)
    assert quote("2015 or 2026?") in result.quotes


@pytest.mark.parametrize(
    ("phrase", "hba1c", "answer"),
    [
        case("R1 7.4 %", exactly("7.4"), NOT_MET),
        case("R1 7.49 %", exactly("7.49"), NOT_MET),
        case("10.1 7.5 %", exactly("7.5"), MET),
        case("L10 8.4 %, the only one", exactly("8.4"), MET),
        case("10.1 10.0 %", exactly("10.0"), MET),
        case("10.1 10 %", exactly("10"), MET),
        case("R1 10.01 %", exactly("10.01"), NOT_MET),
        case("R1 10.1 %", exactly("10.1"), NOT_MET),
        case("L13 under 9 %", under("9"), LACKS_EXACT_VALUE),
        case("L13 under 7.5 %", under("7.5"), NOT_MET),
        case("L13 7.5 % at most", at_most("7.5"), LACKS_EXACT_VALUE),
        case("L13 over 7.5 %", over("7.5"), LACKS_EXACT_VALUE),
        case("L13 10 % at least", at_least("10"), LACKS_EXACT_VALUE),
        case("L13 over 10 %", over("10"), NOT_MET),
        case("L13 from 7.5 to 10 %", between("7.5", "10"), MET),
        case("L13 from 7.4 to 7.5 %", between("7.4", "7.5"), LACKS_EXACT_VALUE),
        case("L13 from 10 to 10.1 %", between("10", "10.1"), LACKS_EXACT_VALUE),
        case("L13 from 7 to 11 %", between("7", "11"), LACKS_EXACT_VALUE),
    ],
)
def test_hba1c(phrase, hba1c, answer):
    facts = candidate_with(Criterion.HBA1C, once(phrase, hba1c))
    assert_answer(facts, Criterion.HBA1C, answer, phrase)


@pytest.mark.parametrize(
    ("phrase", "renal", "answer"),
    [
        case("R1 rate 29", exactly("29"), MET),
        case("R1 rate 29.9", exactly("29.9"), MET),
        case("10.1 rate 30", exactly("30"), NOT_MET),
        case("R1 rate 31", exactly("31"), NOT_MET),
        case("L10 rate 72, the only one", exactly("72"), NOT_MET),
        case("L13 rate under 30", under("30"), MET),
        case("L13 rate 30 at most", at_most("30"), LACKS_EXACT_VALUE),
        case("L13 rate over 20", over("20"), LACKS_EXACT_VALUE),
        case("L13 rate over 29", over("29"), LACKS_EXACT_VALUE),
        case("L13 rate 30 at least", at_least("30"), NOT_MET),
        case("L13 rate over 60", over("60"), NOT_MET),
        case("L13 rate from 15 to 29", between("15", "29"), MET),
        case("L13 rate from 29 to 30", between("29", "30"), LACKS_EXACT_VALUE),
        case("L13 rate from 30 to 45", between("30", "45"), NOT_MET),
        case("L5 severe renal failure", RenalStatement.SEVERE_FAILURE, MET),
        case("L5 no severe renal failure", RenalStatement.NO_SEVERE_FAILURE, NOT_MET),
        case("L7 on dialysis", RenalStatement.DIALYSIS, LACKS_CURRENT_VALUE),
        case("L27 normal function", RenalStatement.NORMAL_FUNCTION, LACKS_CURRENT_VALUE),
    ],
)
def test_renal(phrase, renal, answer):
    facts = candidate_with(Criterion.RENAL, once(phrase, renal))
    assert_answer(facts, Criterion.RENAL, answer, phrase)


@pytest.mark.parametrize(
    ("phrase", "insulin", "answer"),
    [
        case("CA5 uses it", InsulinUse.USES, MET),
        case("R1 does not use it", InsulinUse.DOES_NOT_USE, NOT_MET),
        case("L1 stopped it", InsulinUse.STOPPED, NOT_MET),
        case("L2 may start it", InsulinUse.PLANNED, NOT_MET),
        case("10.1 not in the medication list", InsulinUse.NOT_IN_MEDICATION_LIST, NOT_MET),
    ],
)
def test_insulin(phrase, insulin, answer):
    facts = candidate_with(Criterion.INSULIN, once(phrase, insulin))
    assert_answer(facts, Criterion.INSULIN, answer, phrase)


@pytest.mark.parametrize(
    ("phrase", "participation", "answer"),
    [
        case("10.1 now", StudyParticipation(ParticipationStatus.CURRENT), MET),
        case("L20 does not", StudyParticipation(ParticipationStatus.NONE), NOT_MET),
        case("L21 invited", StudyParticipation(ParticipationStatus.INVITED), NOT_MET),
    ],
)
def test_other_study(phrase, participation, answer):
    facts = candidate_with(Criterion.OTHER_STUDY, once(phrase, participation))
    assert_answer(facts, Criterion.OTHER_STUDY, answer, phrase)


@pytest.mark.parametrize(
    ("phrase", "end_date", "answer"),
    [
        case("R1 2026-06-15", on("2026-06-15"), NOT_MET),
        case("R1 2026-06-16, six months to the day", on("2026-06-16"), MET),
        case("R1 2026-06-17", on("2026-06-17"), MET),
        case("R1 on the reference date", on("2026-12-16"), MET),
        case("10.1 May 2026", days("2026-05-01", "2026-05-31"), NOT_MET),
        case("10.2 June 2026", days("2026-06-01", "2026-06-30"), LACKS_EXACT_DATE),
        case("10.1 July 2026", days("2026-07-01", "2026-07-31"), MET),
        case("10.1 December 2026", days("2026-12-01", "2026-12-31"), MET),
        case("R5 2026-06-01 to 2026-06-15", days("2026-06-01", "2026-06-15"), NOT_MET),
        case("R5 2026-06-15 or 2026-06-16", days("2026-06-15", "2026-06-16"), LACKS_EXACT_DATE),
        case("R5 2026-06-16 to 2026-06-30", days("2026-06-16", "2026-06-30"), MET),
        case("R5 2025", days("2025-01-01", "2025-12-31"), NOT_MET),
        case("R5 2026", days("2026-01-01", "2026-12-31"), LACKS_EXACT_DATE),
        # "N months ago" means that N months or more went by.
        case("L15 hace 7 meses", up_to("2026-05-16"), NOT_MET),
        case("L15 hace 6 meses", up_to("2026-06-16"), LACKS_EXACT_DATE),
        case("L15 hace 3 meses", up_to("2026-09-16"), LACKS_EXACT_DATE),
        case("L16 the day after the reference date", on("2026-12-17"), DOUBTFUL),
        case("L16 March 2027", days("2027-03-01", "2027-03-31"), DOUBTFUL),
        case("L22 unknown date", NoReading(UnknownReason.MISSING), LACKS_STUDY_END_DATE),
    ],
)
def test_other_study_that_ended(phrase, end_date, answer):
    facts = candidate_with(Criterion.OTHER_STUDY, once(phrase, ended(end_date)))
    assert_answer(facts, Criterion.OTHER_STUDY, answer, phrase)


def test_unverified_end_date_is_not_reported_as_missing():
    participation = ended(NoReading(UnknownReason.UNVERIFIED))
    facts = candidate_with(Criterion.OTHER_STUDY, once("ended", participation))
    assert_answer(facts, Criterion.OTHER_STUDY, UNVERIFIED)


EVERY_CRITERION = pytest.mark.parametrize("criterion", Criterion)


@EVERY_CRITERION
def test_what_the_note_does_not_mention_is_unknown_without_a_phrase(criterion):
    """S1, S10: missing information never means that the condition does not occur."""
    assert_answer(candidate_with(criterion, NOT_MENTIONED), criterion, NOT_IN_NOTE)


@EVERY_CRITERION
def test_what_could_not_be_verified_is_unknown_without_a_phrase(criterion):
    facts = candidate_with(criterion, NoReading(UnknownReason.UNVERIFIED))
    assert_answer(facts, criterion, UNVERIFIED)


@EVERY_CRITERION
def test_doubtful_information_is_unknown_and_shows_its_phrases(criterion):
    """S1. Covers what arrives already doubtful, as in L3, L4, L12 and L24."""
    phrases = ("one phrase", "another phrase")
    doubtful = NoReading(UnknownReason.DOUBTFUL, quotes=tuple(map(quote, phrases)))
    assert_answer(candidate_with(criterion, doubtful), criterion, DOUBTFUL, *phrases)


@pytest.mark.parametrize("criterion", [Criterion.HBA1C, Criterion.RENAL])
def test_l9_only_previous_values_lack_the_current_one(criterion):
    previous = NoReading(
        UnknownReason.INCOMPLETE, MissingPart.CURRENT_VALUE, (quote("previous value"),)
    )
    facts = candidate_with(criterion, previous)
    assert_answer(facts, criterion, LACKS_CURRENT_VALUE, "previous value")
