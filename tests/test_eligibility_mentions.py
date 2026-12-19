"""Checks a criterion that the note mentions several times: it decides only if all agree."""

from decimal import Decimal

import pytest

from eligibility_cases import (
    DOUBTFUL,
    Answer,
    assert_answer,
    candidate_with,
    case,
    days,
    evaluate_one,
    lacks,
    mention,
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
    PregnancyStatus,
    Readings,
    RenalStatement,
    StudyParticipation,
    UnknownReason,
    Value,
)

FIRST = "Primera mención"
SECOND = "Segunda mención"

NO_DATE = NoReading(UnknownReason.MISSING)
TYPE_1 = Diagnosis(DiabetesType.TYPE_1, NO_DATE)
TYPE_2_IN_2015 = type_2(days("2015-01-01", "2015-12-31"))
TYPE_2_IN_2018 = type_2(days("2018-01-01", "2018-12-31"))
TYPE_2_IN_2025 = type_2(days("2025-01-01", "2025-12-31"))
TYPE_2_IN_DECEMBER_2025 = type_2(days("2025-12-01", "2025-12-31"))
TYPE_2_IN_MARCH_2026 = type_2(days("2026-03-01", "2026-03-31"))
TYPE_2_IN_MAY_2026 = type_2(days("2026-05-01", "2026-05-31"))

USES = InsulinUse.USES
DOES_NOT_USE = InsulinUse.DOES_NOT_USE

PREGNANT = PregnancyStatus.PREGNANT
NOT_PREGNANT = PregnancyStatus.NOT_PREGNANT

IN_A_STUDY = StudyParticipation(ParticipationStatus.CURRENT)
NOT_IN_A_STUDY = StudyParticipation(ParticipationStatus.NONE)
STUDY_IN_2020 = past(days("2020-01-01", "2020-12-31"))
STUDY_IN_SEPTEMBER_2026 = past(days("2026-09-01", "2026-09-30"))

SEVERE = RenalStatement.SEVERE_FAILURE
NOT_SEVERE = RenalStatement.NO_SEVERE_FAILURE

EITHER_REPORTED = pytest.mark.parametrize("reported", [0, 1])


def two_mentions(first, second, reported: int = 0) -> Readings:
    """Two mentions, each with its own phrase."""
    return Readings((mention(FIRST, first), mention(SECOND, second)), reported)


@pytest.mark.parametrize(
    ("criterion", "first", "second", "value"),
    [
        case("R1 58 and 60 years", Criterion.AGE, Decimal("58"), Decimal("60"), Value.MET),
        case("R1 38 and 80 years", Criterion.AGE, Decimal("38"), Decimal("80"), Value.NOT_MET),
        case("R1 2015 and 2018", Criterion.DIAGNOSIS, TYPE_2_IN_2015, TYPE_2_IN_2018, Value.MET),
        case(
            "R1 March and May 2026",
            Criterion.DIAGNOSIS,
            TYPE_2_IN_MARCH_2026,
            TYPE_2_IN_MAY_2026,
            Value.NOT_MET,
        ),
        case(
            "R1 type 1, and type 2 in March 2026",
            Criterion.DIAGNOSIS,
            TYPE_1,
            TYPE_2_IN_MARCH_2026,
            Value.NOT_MET,
        ),
        case("R1 8.4 and 8.9 %", Criterion.HBA1C, Decimal("8.4"), Decimal("8.9"), Value.MET),
        case("R1 11.2 and 12 %", Criterion.HBA1C, Decimal("11.2"), Decimal("12"), Value.NOT_MET),
        case("R1 6.8 and 11.2 %", Criterion.HBA1C, Decimal("6.8"), Decimal("11.2"), Value.NOT_MET),
        case("R1 pregnant, twice", Criterion.PREGNANCY, PREGNANT, PREGNANT, Value.MET),
        case(
            "R1 not pregnant, twice", Criterion.PREGNANCY, NOT_PREGNANT, NOT_PREGNANT, Value.NOT_MET
        ),
        case("R1 rates 72 and 80", Criterion.RENAL, Decimal("72"), Decimal("80"), Value.NOT_MET),
        case("R1 rates 28 and 25", Criterion.RENAL, Decimal("28"), Decimal("25"), Value.MET),
        case("L5 severe and rate 28", Criterion.RENAL, SEVERE, Decimal("28"), Value.MET),
        case(
            "L5 not severe and rate 72", Criterion.RENAL, NOT_SEVERE, Decimal("72"), Value.NOT_MET
        ),
        case(
            "L5 not severe and rate 30", Criterion.RENAL, NOT_SEVERE, Decimal("30"), Value.NOT_MET
        ),
        case("CA5 uses insulin, twice", Criterion.INSULIN, USES, USES, Value.MET),
        case("R1 no insulin, twice", Criterion.INSULIN, DOES_NOT_USE, DOES_NOT_USE, Value.NOT_MET),
        case(
            "R1 not in a study, and one in 2020",
            Criterion.OTHER_STUDY,
            NOT_IN_A_STUDY,
            STUDY_IN_2020,
            Value.NOT_MET,
        ),
        case(
            "R1 in a study, and one in September",
            Criterion.OTHER_STUDY,
            IN_A_STUDY,
            STUDY_IN_SEPTEMBER_2026,
            Value.MET,
        ),
    ],
)
@EITHER_REPORTED
def test_mentions_with_the_same_value_decide(criterion, first, second, value, reported):
    facts = candidate_with(criterion, two_mentions(first, second, reported))
    result = evaluate_one(facts, criterion)
    assert result.value is value
    assert result.quotes == (quote((FIRST, SECOND)[reported]),)


@pytest.mark.parametrize(
    ("criterion", "first", "second"),
    [
        case("R5 58 and 38 years", Criterion.AGE, Decimal("58"), Decimal("38")),
        case("R5 58 and 80 years", Criterion.AGE, Decimal("58"), Decimal("80")),
        case("R5 types 1 and 2", Criterion.DIAGNOSIS, TYPE_1, TYPE_2_IN_2015),
        case("R5 2015 and March 2026", Criterion.DIAGNOSIS, TYPE_2_IN_2015, TYPE_2_IN_MARCH_2026),
        case("S21 8.9 and 11.2 %", Criterion.HBA1C, Decimal("8.9"), Decimal("11.2")),
        case("R5 7.5 and 7.4 %", Criterion.HBA1C, Decimal("7.5"), Decimal("7.4")),
        case("R5 pregnant and not", Criterion.PREGNANCY, PREGNANT, NOT_PREGNANT),
        case("R5 rates 72 and 28", Criterion.RENAL, Decimal("72"), Decimal("28")),
        case("R5 rates 30 and 29", Criterion.RENAL, Decimal("30"), Decimal("29")),
        case("L5 severe and rate 72", Criterion.RENAL, SEVERE, Decimal("72")),
        case("L5 severe and rate 30", Criterion.RENAL, SEVERE, Decimal("30")),
        case("L5 severe and not severe", Criterion.RENAL, SEVERE, NOT_SEVERE),
        case("L5 not severe and rate 28", Criterion.RENAL, NOT_SEVERE, Decimal("28")),
        case("S21 uses insulin and does not", Criterion.INSULIN, USES, DOES_NOT_USE),
        case("R5 in a study and not", Criterion.OTHER_STUDY, IN_A_STUDY, NOT_IN_A_STUDY),
        case(
            "R5 not in a study, and one in September",
            Criterion.OTHER_STUDY,
            NOT_IN_A_STUDY,
            STUDY_IN_SEPTEMBER_2026,
        ),
        case(
            "R5 one study in 2020 and another in September",
            Criterion.OTHER_STUDY,
            STUDY_IN_2020,
            STUDY_IN_SEPTEMBER_2026,
        ),
    ],
)
@EITHER_REPORTED
def test_contradiction_is_doubtful_and_shows_both_phrases(criterion, first, second, reported):
    facts = candidate_with(criterion, two_mentions(first, second, reported))
    assert_answer(facts, criterion, DOUBTFUL, FIRST, SECOND)


@pytest.mark.parametrize(
    ("criterion", "agreeing", "different"),
    [
        case("R5 ages", Criterion.AGE, (Decimal("58"), Decimal("60")), Decimal("38")),
        case("R5 exams", Criterion.HBA1C, (Decimal("8.4"), Decimal("8.9")), Decimal("11.2")),
        case(
            "L5 severe and rate 28, then 72",
            Criterion.RENAL,
            (SEVERE, Decimal("28")),
            Decimal("72"),
        ),
        case(
            "L5 not severe and rate 72, then 28",
            Criterion.RENAL,
            (NOT_SEVERE, Decimal("72")),
            Decimal("28"),
        ),
        case("R5 insulin", Criterion.INSULIN, (USES, USES), DOES_NOT_USE),
    ],
)
@pytest.mark.parametrize("position", [0, 1, 2])
@pytest.mark.parametrize("reported", [0, 1, 2])
def test_one_different_mention_among_three_is_enough_to_doubt(
    criterion, agreeing, different, position, reported
):
    mentions = [mention(FIRST, agreeing[0]), mention(SECOND, agreeing[1])]
    mentions.insert(position, mention("Mención distinta", different))
    facts = candidate_with(criterion, Readings(tuple(mentions), reported))

    result = evaluate_one(facts, criterion)

    assert (result.value, result.unknown_reason) == (Value.UNKNOWN, UnknownReason.DOUBTFUL)
    assert quote("Mención distinta") in result.quotes
    assert {quote(FIRST), quote(SECOND)} & set(result.quotes)


@pytest.mark.parametrize(
    ("criterion", "first", "second"),
    [
        case(
            "10.2 2015 and December 2025",
            Criterion.DIAGNOSIS,
            TYPE_2_IN_2015,
            TYPE_2_IN_DECEMBER_2025,
        ),
        case(
            "10.2 March 2026 and December 2025",
            Criterion.DIAGNOSIS,
            TYPE_2_IN_MARCH_2026,
            TYPE_2_IN_DECEMBER_2025,
        ),
        case(
            "L22 not in a study, and one without a date",
            Criterion.OTHER_STUDY,
            NOT_IN_A_STUDY,
            past(NO_DATE),
        ),
        case(
            "L22 in a study, and one without a date",
            Criterion.OTHER_STUDY,
            IN_A_STUDY,
            past(NO_DATE),
        ),
    ],
)
@EITHER_REPORTED
def test_r5_mention_without_an_answer_prevents_deciding(criterion, first, second, reported):
    facts = candidate_with(criterion, two_mentions(first, second, reported))
    assert evaluate_one(facts, criterion).value is Value.UNKNOWN


@EITHER_REPORTED
def test_two_dates_that_do_not_settle_the_period_lack_the_exact_one(reported):
    """10.2: both mentions give the same value, so there is no contradiction to confirm."""
    mentions = two_mentions(TYPE_2_IN_2025, TYPE_2_IN_DECEMBER_2025, reported)
    result = evaluate_one(candidate_with(Criterion.DIAGNOSIS, mentions), Criterion.DIAGNOSIS)
    answer = Answer(result.value, result.unknown_reason, result.missing_part)
    assert answer == lacks(MissingPart.EXACT_DATE)
