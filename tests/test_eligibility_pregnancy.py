"""Checks pregnancy, the only criterion that depends on others: it needs the sex and the age."""

from dataclasses import replace
from decimal import Decimal

import pytest

from eligibility_cases import (
    CANDIDATE,
    MET,
    NOT_IN_NOTE,
    NOT_MENTIONED,
    NOT_MET,
    PHRASE,
    assert_answer,
    case,
    evaluate_one,
    mention,
    once,
    quote,
)
from trial_screening import eligibility
from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    NoReading,
    NotApplicableReason,
    NoteFacts,
    PregnancyStatus,
    Readings,
    Sex,
    UnknownReason,
    Value,
)


def aged(*ages: int) -> Readings[Decimal]:
    """The ages that the note mentions, one phrase for each."""
    return Readings(tuple(mention(f"Paciente de {age} años", Decimal(age)) for age in ages))


def evaluate_pregnancy(facts: NoteFacts) -> CriterionEvaluation:
    """Evaluates pregnancy when the age may be unknown or discard as well."""
    results = eligibility.evaluate_criteria(facts)
    return next(each for each in results if each.criterion is Criterion.PREGNANCY)


PREGNANT = once(PregnancyStatus.PREGNANT)
NOT_PREGNANT = once(PregnancyStatus.NOT_PREGNANT)
DOUBTFUL_MENTION = NoReading(UnknownReason.DOUBTFUL, quotes=(quote("Test de embarazo pendiente"),))

MALE = NotApplicableReason.MALE
OVER_50_YEARS = NotApplicableReason.OVER_AGE_LIMIT


@pytest.mark.parametrize(
    ("sex", "age", "pregnancy", "answer"),
    [
        case("R1 pregnant", Sex.FEMALE, 45, PREGNANT, MET),
        case("R1 not pregnant", Sex.FEMALE, 45, NOT_PREGNANT, NOT_MET),
        case("10.1 pregnant at 50", Sex.FEMALE, 50, PREGNANT, MET),
        case("10.1 not pregnant at 50", Sex.FEMALE, 50, NOT_PREGNANT, NOT_MET),
        case("L17 pregnant, intersex", Sex.INTERSEX, 45, PREGNANT, MET),
        case("L17 pregnant, sex not reported", Sex.NOT_REPORTED, 45, PREGNANT, MET),
        case("L17 pregnant, sex unknown", Sex.UNKNOWN, 45, PREGNANT, MET),
    ],
)
def test_what_the_note_says_about_pregnancy(sex, age, pregnancy, answer):
    facts = replace(CANDIDATE, sex=sex, age=aged(age), pregnancy=pregnancy)
    assert_answer(facts, Criterion.PREGNANCY, answer, PHRASE)


@pytest.mark.parametrize(
    ("sex", "ages"),
    [
        case("10.1 woman of 45", Sex.FEMALE, aged(45)),
        case("10.1 woman of 50", Sex.FEMALE, aged(50)),
        case("L17 intersex person of 45", Sex.INTERSEX, aged(45)),
        case("L17 sex not reported, 45", Sex.NOT_REPORTED, aged(45)),
        case("L17 sex unknown, 45", Sex.UNKNOWN, aged(45)),
        case("R5 woman of 58 and 50", Sex.FEMALE, aged(58, 50)),
        case("R5 woman of 50 and 51", Sex.FEMALE, aged(50, 51)),
        case("R5 woman of 58, 60 and 45", Sex.FEMALE, aged(58, 60, 45)),
    ],
)
def test_pregnancy_that_applies_is_unknown_without_a_mention(sex, ages):
    facts = replace(CANDIDATE, sex=sex, age=ages, pregnancy=NOT_MENTIONED)
    assert_answer(facts, Criterion.PREGNANCY, NOT_IN_NOTE)


@pytest.mark.parametrize("reported", [0, 1])
def test_r5_pregnancy_applies_with_ages_on_both_sides_of_50(reported):
    ages = replace(aged(58, 50), reported=reported)
    facts = replace(CANDIDATE, age=ages, pregnancy=PREGNANT)
    assert_answer(facts, Criterion.PREGNANCY, MET, PHRASE)


@pytest.mark.parametrize(
    "age",
    [
        case("not in the note", NoReading(UnknownReason.MISSING)),
        case("not verified", NoReading(UnknownReason.UNVERIFIED)),
        case("doubtful", NoReading(UnknownReason.DOUBTFUL, quotes=(quote("Unos 58 años"),))),
    ],
)
def test_l17_pregnancy_applies_to_a_woman_of_unknown_age(age):
    without_age = replace(CANDIDATE, age=age)

    unmentioned = evaluate_pregnancy(replace(without_age, pregnancy=NOT_MENTIONED))
    pregnant = evaluate_pregnancy(replace(without_age, pregnancy=PREGNANT))

    assert (unmentioned.value, unmentioned.unknown_reason) == (
        Value.UNKNOWN,
        UnknownReason.MISSING,
    )
    assert (pregnant.value, pregnant.quotes) == (Value.MET, (quote(PHRASE),))


@pytest.mark.parametrize(
    ("sex", "ages", "pregnancy", "reason"),
    [
        case("R1 man of 45", Sex.MALE, aged(45), NOT_MENTIONED, MALE),
        case("R1 man over 50, shown as a man", Sex.MALE, aged(58), NOT_MENTIONED, MALE),
        case("R1 man, not pregnant", Sex.MALE, aged(45), NOT_PREGNANT, MALE),
        case("L18 man, pregnant in the note", Sex.MALE, aged(45), PREGNANT, MALE),
        case("10.1 man, doubtful mention", Sex.MALE, aged(45), DOUBTFUL_MENTION, MALE),
        case("10.1 woman of 51", Sex.FEMALE, aged(51), NOT_MENTIONED, OVER_50_YEARS),
        case("R1 woman of 58", Sex.FEMALE, aged(58), NOT_MENTIONED, OVER_50_YEARS),
        case("R1 woman of 58, not pregnant", Sex.FEMALE, aged(58), NOT_PREGNANT, OVER_50_YEARS),
        case("10.1 woman of 58, doubtful", Sex.FEMALE, aged(58), DOUBTFUL_MENTION, OVER_50_YEARS),
        case("10.1 pregnant woman of 51", Sex.FEMALE, aged(51), PREGNANT, OVER_50_YEARS),
        case("10.1 pregnant woman of 58", Sex.FEMALE, aged(58), PREGNANT, OVER_50_YEARS),
        case("L17 intersex person of 58", Sex.INTERSEX, aged(58), NOT_MENTIONED, OVER_50_YEARS),
        case("L17 sex not reported, 58", Sex.NOT_REPORTED, aged(58), NOT_MENTIONED, OVER_50_YEARS),
        case("L17 sex unknown, 58", Sex.UNKNOWN, aged(58), NOT_MENTIONED, OVER_50_YEARS),
        case("R1 woman of 58 and 60", Sex.FEMALE, aged(58, 60), NOT_MENTIONED, OVER_50_YEARS),
    ],
)
def test_pregnancy_does_not_apply_and_says_why(sex, ages, pregnancy, reason):
    facts = replace(CANDIDATE, sex=sex, age=ages, pregnancy=pregnancy)
    result = evaluate_one(facts, Criterion.PREGNANCY)
    assert (result.value, result.not_applicable_reason) == (Value.NOT_APPLICABLE, reason)


@pytest.mark.parametrize(
    ("sex", "age", "reason"),
    [
        case("R1 man of unknown age", Sex.MALE, NoReading(UnknownReason.MISSING), MALE),
        case("R1 man of 39", Sex.MALE, aged(39), MALE),
        case("R1 woman of 80", Sex.FEMALE, aged(80), OVER_50_YEARS),
        case("R1 woman of 58 and 80", Sex.FEMALE, aged(58, 80), OVER_50_YEARS),
    ],
)
def test_pregnancy_does_not_apply_even_if_the_age_is_not_met(sex, age, reason):
    result = evaluate_pregnancy(replace(CANDIDATE, sex=sex, age=age, pregnancy=NOT_MENTIONED))
    assert (result.value, result.not_applicable_reason) == (Value.NOT_APPLICABLE, reason)
