"""Checks pregnancy, the only criterion that depends on others: it needs the sex and the age."""

from dataclasses import replace

import pytest

from eligibility_cases import (
    CANDIDATE,
    MET,
    NOT_IN_NOTE,
    NOT_MENTIONED,
    NOT_MET,
    assert_answer,
    between,
    case,
    evaluate_one,
    exactly,
    lacks,
    mention,
    once,
    over,
    quote,
)
from trial_screening import eligibility
from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    MissingPart,
    NoReading,
    NotApplicableReason,
    NoteFacts,
    PregnancyStatus,
    Readings,
    Sex,
    UnknownReason,
    Value,
)

PREGNANT = PregnancyStatus.PREGNANT
NOT_PREGNANT = PregnancyStatus.NOT_PREGNANT
PREVIOUS_ONLY = PregnancyStatus.PREVIOUS_ONLY

AT_45 = once("45", exactly("45"))
AT_50 = once("50", exactly("50"))
AT_51 = once("51", exactly("51"))
AT_58 = once("58", exactly("58"))


def evaluate_pregnancy(facts: NoteFacts) -> CriterionEvaluation:
    """Evaluates pregnancy when the age may be unknown or exclude as well."""
    results = eligibility.evaluate_criteria(facts)
    return next(each for each in results if each.criterion is Criterion.PREGNANCY)


@pytest.mark.parametrize(
    ("phrase", "sex", "age", "status", "answer"),
    [
        case("R1 pregnant", Sex.FEMALE, AT_45, PREGNANT, MET),
        case("R1 not pregnant", Sex.FEMALE, AT_45, NOT_PREGNANT, NOT_MET),
        case("L19 only before", Sex.FEMALE, AT_45, PREVIOUS_ONLY, lacks(MissingPart.CURRENT_VALUE)),
        case("10.1 pregnant at 50", Sex.FEMALE, AT_50, PREGNANT, MET),
        case("10.1 not pregnant at 50", Sex.FEMALE, AT_50, NOT_PREGNANT, NOT_MET),
        case("L17 pregnant, intersex", Sex.INTERSEX, AT_45, PREGNANT, MET),
        case("L17 pregnant, sex not reported", Sex.NOT_REPORTED, AT_45, PREGNANT, MET),
        case("L17 pregnant, sex unknown", Sex.UNKNOWN, AT_45, PREGNANT, MET),
    ],
)
def test_what_the_note_says_about_pregnancy(phrase, sex, age, status, answer):
    facts = replace(CANDIDATE, sex=sex, age=age, pregnancy=once(phrase, status))
    assert_answer(facts, Criterion.PREGNANCY, answer, phrase)


@pytest.mark.parametrize(
    ("_", "sex", "age"),
    [
        case("10.1 woman of 45", Sex.FEMALE, AT_45),
        case("10.1 woman of 50", Sex.FEMALE, AT_50),
        case("L17 intersex person of 45", Sex.INTERSEX, AT_45),
        case("L17 sex not reported, 45", Sex.NOT_REPORTED, AT_45),
        case("L17 sex unknown, 45", Sex.UNKNOWN, AT_45),
        case("R5 woman of 50 or 51", Sex.FEMALE, once("50 or 51", between("50", "51"))),
        case(
            "R5 woman of 58 in one mention and 50 in another",
            Sex.FEMALE,
            Readings((mention("58", exactly("58")), mention("50", exactly("50")))),
        ),
        case(
            "R5 woman whose only age may be someone else's",
            Sex.FEMALE,
            once("58", exactly("58"), can_exclude=False),
        ),
        case(
            "R5 woman with one age that may be someone else's",
            Sex.FEMALE,
            Readings((mention("58", exactly("58")), mention("60", exactly("60"), False))),
        ),
    ],
)
def test_pregnancy_that_applies_is_unknown_without_a_mention(_, sex, age):
    facts = replace(CANDIDATE, sex=sex, age=age, pregnancy=NOT_MENTIONED)
    assert_answer(facts, Criterion.PREGNANCY, NOT_IN_NOTE)


@pytest.mark.parametrize("reason", [UnknownReason.MISSING, UnknownReason.UNVERIFIED])
def test_l17_pregnancy_applies_to_a_woman_of_unknown_age(reason):
    without_age = replace(CANDIDATE, age=NoReading(reason))

    unmentioned = evaluate_pregnancy(replace(without_age, pregnancy=NOT_MENTIONED))
    pregnant = evaluate_pregnancy(replace(without_age, pregnancy=once("pregnant", PREGNANT)))

    assert (unmentioned.value, unmentioned.unknown_reason) == (
        Value.UNKNOWN,
        UnknownReason.MISSING,
    )
    assert (pregnant.value, pregnant.quotes) == (Value.MET, (quote("pregnant"),))


DOUBTFUL_MENTION = NoReading(UnknownReason.DOUBTFUL, quotes=(quote("pending test"),))
OVER_50_YEARS = NotApplicableReason.OVER_AGE_LIMIT
MALE = NotApplicableReason.MALE


@pytest.mark.parametrize(
    ("_", "sex", "age", "pregnancy", "reason"),
    [
        case("R1 man of 45", Sex.MALE, AT_45, NOT_MENTIONED, MALE),
        case("R1 man over 50, shown as a man", Sex.MALE, AT_58, NOT_MENTIONED, MALE),
        case("R1 man, not pregnant", Sex.MALE, AT_45, once("no", NOT_PREGNANT), MALE),
        case("10.1 man, pregnant in the note", Sex.MALE, AT_45, once("yes", PREGNANT), MALE),
        case("R1 man, doubtful mention", Sex.MALE, AT_45, DOUBTFUL_MENTION, MALE),
        case("10.1 woman of 51", Sex.FEMALE, AT_51, NOT_MENTIONED, OVER_50_YEARS),
        case("R1 woman of 58", Sex.FEMALE, AT_58, NOT_MENTIONED, OVER_50_YEARS),
        case(
            "R1 woman of 58, not pregnant",
            Sex.FEMALE,
            AT_58,
            once("no", NOT_PREGNANT),
            OVER_50_YEARS,
        ),
        case(
            "R1 woman of 58, doubtful mention", Sex.FEMALE, AT_58, DOUBTFUL_MENTION, OVER_50_YEARS
        ),
        case("10.1 pregnant woman of 51", Sex.FEMALE, AT_51, once("yes", PREGNANT), OVER_50_YEARS),
        case("10.1 pregnant woman of 58", Sex.FEMALE, AT_58, once("yes", PREGNANT), OVER_50_YEARS),
        case("L17 intersex person of 58", Sex.INTERSEX, AT_58, NOT_MENTIONED, OVER_50_YEARS),
        case("L17 sex not reported, 58", Sex.NOT_REPORTED, AT_58, NOT_MENTIONED, OVER_50_YEARS),
        case("L17 sex unknown, 58", Sex.UNKNOWN, AT_58, NOT_MENTIONED, OVER_50_YEARS),
        case(
            "R5 woman of 51 to 55",
            Sex.FEMALE,
            once("51 to 55", between("51", "55")),
            NOT_MENTIONED,
            OVER_50_YEARS,
        ),
        case(
            "R5 woman of 58 in one mention and 60 in another",
            Sex.FEMALE,
            Readings((mention("58", exactly("58")), mention("60", exactly("60")))),
            NOT_MENTIONED,
            OVER_50_YEARS,
        ),
    ],
)
def test_pregnancy_does_not_apply_and_says_why(_, sex, age, pregnancy, reason):
    facts = replace(CANDIDATE, sex=sex, age=age, pregnancy=pregnancy)
    result = evaluate_one(facts, Criterion.PREGNANCY)
    assert (result.value, result.not_applicable_reason) == (Value.NOT_APPLICABLE, reason)


@pytest.mark.parametrize(
    ("_", "sex", "age", "reason"),
    [
        case("R1 man of unknown age", Sex.MALE, NoReading(UnknownReason.MISSING), MALE),
        case("R1 woman over 50", Sex.FEMALE, once("over 50", over("50")), OVER_50_YEARS),
        case("R1 woman of 80", Sex.FEMALE, once("80", exactly("80")), OVER_50_YEARS),
        case(
            "R5 woman of 58 in one mention and 80 in another",
            Sex.FEMALE,
            Readings((mention("58", exactly("58")), mention("80", exactly("80")))),
            OVER_50_YEARS,
        ),
    ],
)
def test_pregnancy_does_not_apply_even_if_the_age_is_not_met(_, sex, age, reason):
    result = evaluate_pregnancy(replace(CANDIDATE, sex=sex, age=age, pregnancy=NOT_MENTIONED))
    assert (result.value, result.not_applicable_reason) == (Value.NOT_APPLICABLE, reason)
