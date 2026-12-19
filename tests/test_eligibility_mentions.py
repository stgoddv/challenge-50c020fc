"""Checks a criterion that the note mentions several times, or that may be about someone else."""

from dataclasses import replace

import pytest

from eligibility_cases import (
    CANDIDATE,
    DOUBTFUL,
    Answer,
    assert_answer,
    candidate_with,
    case,
    days,
    ended,
    evaluate_one,
    exactly,
    mention,
    on,
    once,
    over,
    quote,
    type_2,
    under,
)
from trial_screening.domain import (
    Criterion,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    NoReading,
    ParticipationStatus,
    PregnancyStatus,
    Readings,
    RenalStatement,
    StudyParticipation,
    UnknownReason,
    Value,
)

TYPE_1 = Diagnosis(DiabetesType.TYPE_1, NoReading(UnknownReason.MISSING))
TYPE_2_IN_2015 = type_2(days("2015-01-01", "2015-12-31"))
TYPE_2_IN_2018 = type_2(days("2018-01-01", "2018-12-31"))
TYPE_2_IN_MARCH_2026 = type_2(days("2026-03-01", "2026-03-31"))
TYPE_2_IN_MAY_2026 = type_2(days("2026-05-01", "2026-05-31"))

IN_A_STUDY = StudyParticipation(ParticipationStatus.CURRENT)
NOT_IN_A_STUDY = StudyParticipation(ParticipationStatus.NONE)
ENDED_IN_2020 = ended(days("2020-01-01", "2020-12-31"))
ENDED_IN_SEPTEMBER_2026 = ended(days("2026-09-01", "2026-09-30"))

SEVERE = RenalStatement.SEVERE_FAILURE
NOT_SEVERE = RenalStatement.NO_SEVERE_FAILURE
NORMAL = RenalStatement.NORMAL_FUNCTION
DIALYSIS = RenalStatement.DIALYSIS


def two_mentions(first, second, reported: int = 0) -> Readings:
    """Two mentions with the quotes "first" and "second"."""
    return Readings((mention("first", first), mention("second", second)), reported)


@pytest.mark.parametrize(
    ("_", "criterion", "first", "second", "value"),
    [
        case("R5 58 and 60 years", Criterion.AGE, exactly("58"), exactly("60"), Value.MET),
        case("R5 38 and 80 years", Criterion.AGE, exactly("38"), exactly("80"), Value.NOT_MET),
        case("R5 2015 and 2018", Criterion.DIAGNOSIS, TYPE_2_IN_2015, TYPE_2_IN_2018, Value.MET),
        case(
            "R5 March and May 2026",
            Criterion.DIAGNOSIS,
            TYPE_2_IN_MARCH_2026,
            TYPE_2_IN_MAY_2026,
            Value.NOT_MET,
        ),
        case("L8 8.4 and 8.9 %", Criterion.HBA1C, exactly("8.4"), exactly("8.9"), Value.MET),
        case("L8 11.2 and 12 %", Criterion.HBA1C, exactly("11.2"), exactly("12"), Value.NOT_MET),
        case("L8 6.8 and 11.2 %", Criterion.HBA1C, exactly("6.8"), exactly("11.2"), Value.NOT_MET),
        case("L8 rates 72 and 80", Criterion.RENAL, exactly("72"), exactly("80"), Value.NOT_MET),
        case("L8 rates 28 and 25", Criterion.RENAL, exactly("28"), exactly("25"), Value.MET),
        case(
            "R5 stopped and does not use insulin",
            Criterion.INSULIN,
            InsulinUse.STOPPED,
            InsulinUse.DOES_NOT_USE,
            Value.NOT_MET,
        ),
        case(
            "CA5 uses insulin, twice",
            Criterion.INSULIN,
            InsulinUse.USES,
            InsulinUse.USES,
            Value.MET,
        ),
        case(
            "R5 not in a study, and one ended in 2020",
            Criterion.OTHER_STUDY,
            NOT_IN_A_STUDY,
            ENDED_IN_2020,
            Value.NOT_MET,
        ),
    ],
)
@pytest.mark.parametrize("reported", [0, 1])
def test_mentions_with_the_same_value_decide(_, criterion, first, second, value, reported):
    facts = candidate_with(criterion, two_mentions(first, second, reported))
    result = evaluate_one(facts, criterion)
    assert result.value is value
    assert set(result.quotes) <= {quote("first"), quote("second")}


@pytest.mark.parametrize(
    ("_", "criterion", "first", "second"),
    [
        case("R5 58 and 38 years", Criterion.AGE, exactly("58"), exactly("38")),
        case("R5 58 and 80 years", Criterion.AGE, exactly("58"), exactly("80")),
        case("R5 types 1 and 2", Criterion.DIAGNOSIS, TYPE_1, TYPE_2_IN_2015),
        case("R5 2015 and March 2026", Criterion.DIAGNOSIS, TYPE_2_IN_2015, TYPE_2_IN_MARCH_2026),
        case("L8 8.4 and 11.2 %", Criterion.HBA1C, exactly("8.4"), exactly("11.2")),
        case("L8 7.5 and 7.4 %", Criterion.HBA1C, exactly("7.5"), exactly("7.4")),
        case("L8 rates 72 and 28", Criterion.RENAL, exactly("72"), exactly("28")),
        case("L8 rates 30 and 29", Criterion.RENAL, exactly("30"), exactly("29")),
        case(
            "R5 pregnant and not",
            Criterion.PREGNANCY,
            PregnancyStatus.PREGNANT,
            PregnancyStatus.NOT_PREGNANT,
        ),
        case("L5 severe and rate 72", Criterion.RENAL, SEVERE, exactly("72")),
        case("L5 severe and rate 30", Criterion.RENAL, SEVERE, exactly("30")),
        case("L5 severe and not severe", Criterion.RENAL, SEVERE, NOT_SEVERE),
        case("R5 not severe and rate 28", Criterion.RENAL, NOT_SEVERE, exactly("28")),
        case("R5 normal function and rate 28", Criterion.RENAL, NORMAL, exactly("28")),
        case("R5 dialysis and rate 72", Criterion.RENAL, DIALYSIS, exactly("72")),
        case("R5 dialysis and rate 30", Criterion.RENAL, DIALYSIS, exactly("30")),
        case(
            "R5 uses insulin and does not",
            Criterion.INSULIN,
            InsulinUse.USES,
            InsulinUse.DOES_NOT_USE,
        ),
        case("R5 in a study and not", Criterion.OTHER_STUDY, IN_A_STUDY, NOT_IN_A_STUDY),
        case(
            "R5 not in a study, and one ended in September",
            Criterion.OTHER_STUDY,
            NOT_IN_A_STUDY,
            ENDED_IN_SEPTEMBER_2026,
        ),
    ],
)
@pytest.mark.parametrize("reported", [0, 1])
def test_contradiction_is_doubtful_and_shows_both_phrases(_, criterion, first, second, reported):
    facts = candidate_with(criterion, two_mentions(first, second, reported))
    answer = Answer(Value.UNKNOWN, UnknownReason.DOUBTFUL)
    assert_answer(facts, criterion, answer, "first", "second")


@pytest.mark.parametrize("reported", [0, 1])
@pytest.mark.parametrize(
    ("_", "criterion", "certain", "unsure"),
    [
        case("L8 11.2 %, perhaps 8.4 %", Criterion.HBA1C, exactly("11.2"), exactly("8.4")),
        case(
            "R5 uses insulin, perhaps stopped",
            Criterion.INSULIN,
            InsulinUse.USES,
            InsulinUse.STOPPED,
        ),
    ],
)
def test_mention_that_cannot_exclude_still_contradicts(_, criterion, certain, unsure, reported):
    mentions = (mention("certain", certain), mention("unsure", unsure, can_exclude=False))
    facts = candidate_with(criterion, Readings(mentions, reported))
    assert_answer(facts, criterion, DOUBTFUL, "certain", "unsure")


@pytest.mark.parametrize("reported", [0, 1, 2])
def test_l8_one_different_exam_among_three_is_enough_to_doubt(reported):
    exams = tuple(mention(number, exactly(number)) for number in ("8.4", "8.9", "11.2"))
    facts = candidate_with(Criterion.HBA1C, Readings(exams, reported))
    result = evaluate_one(facts, Criterion.HBA1C)
    assert (result.value, result.unknown_reason) == (Value.UNKNOWN, UnknownReason.DOUBTFUL)


@pytest.mark.parametrize(
    ("_", "criterion", "first", "second"),
    [
        case("L13 8.4 % and under 9 %", Criterion.HBA1C, exactly("8.4"), under("9")),
        case("L13 11.2 % and over 9 %", Criterion.HBA1C, exactly("11.2"), over("9")),
        case(
            "10.2 2015 and December 2025",
            Criterion.DIAGNOSIS,
            TYPE_2_IN_2015,
            type_2(days("2025-12-01", "2025-12-31")),
        ),
        case(
            "L22 not in a study, and one ended some day",
            Criterion.OTHER_STUDY,
            NOT_IN_A_STUDY,
            ended(NoReading(UnknownReason.MISSING)),
        ),
        case(
            "R5 one study ended in 2020 and another in September",
            Criterion.OTHER_STUDY,
            ENDED_IN_2020,
            ENDED_IN_SEPTEMBER_2026,
        ),
        case("L27 severe and normal function", Criterion.RENAL, SEVERE, NORMAL),
    ],
)
def test_mentions_that_do_not_agree_leave_the_criterion_unknown(_, criterion, first, second):
    facts = candidate_with(criterion, two_mentions(first, second))
    assert evaluate_one(facts, criterion).value is Value.UNKNOWN


@pytest.mark.parametrize(
    ("_", "statement", "rate", "value"),
    [
        case("L5 severe and rate 28", SEVERE, "28", Value.MET),
        case("L5 not severe and rate 72", NOT_SEVERE, "72", Value.NOT_MET),
        case("L5 not severe and rate 30", NOT_SEVERE, "30", Value.NOT_MET),
        case("L27 normal function and rate 72", NORMAL, "72", Value.NOT_MET),
        case("L27 normal function and rate 30", NORMAL, "30", Value.NOT_MET),
        case("L7 dialysis and rate 28", DIALYSIS, "28", Value.MET),
    ],
)
def test_renal_statement_that_fits_the_rate_does_not_change_it(_, statement, rate, value):
    renal = Readings((mention("rate", exactly(rate)), mention("statement", statement)))
    result = evaluate_one(candidate_with(Criterion.RENAL, renal), Criterion.RENAL)
    assert result.value is value
    assert quote("rate") in result.quotes


@pytest.mark.parametrize("rates", [("28", "72"), ("72", "28")])
@pytest.mark.parametrize("statement", RenalStatement)
def test_two_rates_that_differ_are_doubtful_whatever_else_the_note_says(statement, rates):
    renal = Readings(
        (mention("statement", statement), *(mention(rate, exactly(rate)) for rate in rates))
    )
    result = evaluate_one(candidate_with(Criterion.RENAL, renal), Criterion.RENAL)
    assert (result.value, result.unknown_reason) == (Value.UNKNOWN, UnknownReason.DOUBTFUL)


@pytest.mark.parametrize(
    ("phrase", "criterion", "content"),
    [
        case("38 years", Criterion.AGE, exactly("38")),
        case("82 years", Criterion.AGE, exactly("82")),
        case("type 1 diabetes", Criterion.DIAGNOSIS, TYPE_1),
        case("L25 type 2 in March 2026", Criterion.DIAGNOSIS, TYPE_2_IN_MARCH_2026),
        case("7.4 %", Criterion.HBA1C, exactly("7.4")),
        case("11.2 %", Criterion.HBA1C, exactly("11.2")),
        case("pregnant", Criterion.PREGNANCY, PregnancyStatus.PREGNANT),
        case("rate 28", Criterion.RENAL, exactly("28")),
        case("severe renal failure", Criterion.RENAL, SEVERE),
        case("uses insulin", Criterion.INSULIN, InsulinUse.USES),
        case("in another study", Criterion.OTHER_STUDY, IN_A_STUDY),
        case("study ended in September", Criterion.OTHER_STUDY, ENDED_IN_SEPTEMBER_2026),
        case("study ended on 2026-06-17", Criterion.OTHER_STUDY, ended(on("2026-06-17"))),
    ],
)
def test_mention_that_cannot_exclude_is_unknown_and_shows_its_phrase(phrase, criterion, content):
    facts = candidate_with(criterion, once(phrase, content, can_exclude=False))
    result = evaluate_one(facts, criterion)
    assert result.value is Value.UNKNOWN
    assert result.quotes == (quote(phrase),)


@pytest.mark.parametrize("criterion", Criterion)
def test_mention_that_cannot_exclude_still_supports_the_patient(criterion):
    """Every phrase of the base candidate keeps its value, as L25 says of an old date."""
    original = getattr(CANDIDATE, criterion.value)
    weakened = Readings(tuple(replace(each, can_exclude=False) for each in original.mentions))
    result = evaluate_one(candidate_with(criterion, weakened), criterion)
    assert result == evaluate_one(CANDIDATE, criterion)


@pytest.mark.parametrize("reported", [0, 1])
@pytest.mark.parametrize(
    ("_", "answer", "hint", "value"),
    [
        case("L5 severe failure, on dialysis", SEVERE, DIALYSIS, Value.MET),
        case("L5 not severe, normal function", NOT_SEVERE, NORMAL, Value.NOT_MET),
    ],
)
def test_renal_hint_does_not_weaken_the_words_of_the_criterion(_, answer, hint, value, reported):
    renal = Readings((mention("answer", answer), mention("hint", hint)), reported)
    result = evaluate_one(candidate_with(Criterion.RENAL, renal), Criterion.RENAL)
    assert result.value is value
    assert result.quotes == (quote("answer"),)


@pytest.mark.parametrize("reported", [0, 1])
def test_ca5_one_certain_use_of_insulin_is_enough(reported):
    """The other phrase may be about a relative, but it does not contradict the first."""
    insulin = Readings(
        (
            mention("surely the patient", InsulinUse.USES),
            mention("perhaps a relative", InsulinUse.USES, can_exclude=False),
        ),
        reported,
    )
    result = evaluate_one(candidate_with(Criterion.INSULIN, insulin), Criterion.INSULIN)
    assert result.value is Value.MET
    assert result.quotes == (quote("surely the patient"),)


def test_several_uses_that_may_be_of_a_relative_do_not_discard():
    use = mention("perhaps a relative", InsulinUse.USES, can_exclude=False)
    facts = candidate_with(Criterion.INSULIN, Readings((use, use)))
    assert evaluate_one(facts, Criterion.INSULIN).value is Value.UNKNOWN


@pytest.mark.parametrize("reported", [0, 1])
@pytest.mark.parametrize(
    ("_", "certain", "unsure"),
    [
        case("rate 22, perhaps someone else's severe failure", exactly("22"), SEVERE),
        case("rate 22, perhaps someone else's dialysis", exactly("22"), DIALYSIS),
        case("severe failure, perhaps someone else's rate 22", SEVERE, exactly("22")),
    ],
)
def test_renal_mention_that_agrees_does_not_weaken_a_certain_one(_, certain, unsure, reported):
    renal = Readings(
        (mention("certain", certain), mention("unsure", unsure, can_exclude=False)), reported
    )
    result = evaluate_one(candidate_with(Criterion.RENAL, renal), Criterion.RENAL)
    assert result.value is Value.MET
    assert result.quotes == (quote("certain"),)
