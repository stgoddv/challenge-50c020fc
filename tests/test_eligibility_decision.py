"""Checks the classification of a patient, what caused it and the disease code."""

from collections import Counter
from dataclasses import replace
from itertools import product

import pytest

from eligibility_cases import (
    ACCEPTED_VALUES,
    CANDIDATE,
    NOT_MENTIONED,
    candidate_with,
    case,
    days,
    exactly,
    mention,
    once,
    outcome_by_r4,
    quote,
    type_2,
)
from trial_screening import eligibility
from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    NoReading,
    NoteFacts,
    Outcome,
    Readings,
    Sex,
    UnknownReason,
    Value,
)

POSSIBLE_VALUES = [
    list(Value) if criterion is Criterion.PREGNANCY else [Value.MET, Value.NOT_MET, Value.UNKNOWN]
    for criterion in Criterion
]
ALL_COMBINATIONS = [
    dict(zip(Criterion, values, strict=True)) for values in product(*POSSIBLE_VALUES)
]
VALUES_OF_A_CANDIDATE = {
    Criterion.AGE: Value.MET,
    Criterion.DIAGNOSIS: Value.MET,
    Criterion.HBA1C: Value.MET,
    Criterion.PREGNANCY: Value.NOT_MET,
    Criterion.RENAL: Value.NOT_MET,
    Criterion.INSULIN: Value.NOT_MET,
    Criterion.OTHER_STUDY: Value.NOT_MET,
}
VALUES_WITH_INSULIN = VALUES_OF_A_CANDIDATE | {Criterion.INSULIN: Value.MET}

NOTHING_IN_THE_NOTE = NoteFacts(
    sex=Sex.FEMALE, **{criterion.value: NOT_MENTIONED for criterion in Criterion}
)


def values_of(criteria: tuple[CriterionEvaluation, ...]) -> dict[Criterion, Value]:
    """The value of each criterion."""
    return {each.criterion: each.value for each in criteria}


def test_r4_decides_every_combination():
    wrong = [
        values
        for values in ALL_COMBINATIONS
        if eligibility.decide(values) is not outcome_by_r4(values)
    ]
    assert wrong == []


def test_r4_gives_the_number_of_combinations_counted_by_hand():
    """Two lists of values are accepted, and 3 x 2**6 have no reason to discard the patient."""
    outcomes = Counter(map(eligibility.decide, ALL_COMBINATIONS))
    assert outcomes == {
        Outcome.CANDIDATE: 2,
        Outcome.REVIEW: 3 * 2**6 - 2,
        Outcome.NOT_CANDIDATE: 2916 - 3 * 2**6,
    }


def test_causes_are_what_discards_or_else_what_is_unknown():
    for values in ALL_COMBINATIONS:
        unknown = {criterion for criterion in Criterion if values[criterion] is Value.UNKNOWN}
        discards = {
            criterion
            for criterion in Criterion
            if criterion not in unknown and values[criterion] not in ACCEPTED_VALUES[criterion]
        }
        causes = eligibility.find_causes(values)
        assert set(causes) == (discards or unknown), values
        assert len(causes) == len(set(causes)), values


@pytest.mark.parametrize(
    ("_", "changes", "outcome", "causes"),
    [
        case("R4 candidate", {}, Outcome.CANDIDATE, set()),
        case(
            "R4 man",
            {Criterion.PREGNANCY: Value.NOT_APPLICABLE},
            Outcome.CANDIDATE,
            set(),
        ),
        case(
            "CA4 without HbA1c",
            {Criterion.HBA1C: Value.UNKNOWN},
            Outcome.REVIEW,
            {Criterion.HBA1C},
        ),
        case(
            "CA5 with insulin",
            {Criterion.INSULIN: Value.MET},
            Outcome.NOT_CANDIDATE,
            {Criterion.INSULIN},
        ),
        case(
            "4.3 with insulin and without HbA1c",
            {Criterion.INSULIN: Value.MET, Criterion.HBA1C: Value.UNKNOWN},
            Outcome.NOT_CANDIDATE,
            {Criterion.INSULIN},
        ),
        case(
            "4.3 outside the age and the HbA1c",
            {Criterion.AGE: Value.NOT_MET, Criterion.HBA1C: Value.NOT_MET},
            Outcome.NOT_CANDIDATE,
            {Criterion.AGE, Criterion.HBA1C},
        ),
    ],
)
def test_outcome_and_causes(_, changes, outcome, causes):
    values = VALUES_OF_A_CANDIDATE | changes
    assert eligibility.decide(values) is outcome
    assert set(eligibility.find_causes(values)) == causes


BROKEN_INPUT = (ValueError, KeyError)
OTHER_VALUES = pytest.mark.parametrize(
    "values",
    [
        pytest.param(VALUES_OF_A_CANDIDATE, id="other values fine"),
        pytest.param(VALUES_WITH_INSULIN, id="already discarded"),
    ],
)


@pytest.mark.parametrize("missing", Criterion)
@OTHER_VALUES
def test_a_missing_criterion_fails_instead_of_deciding(missing, values):
    incomplete = {key: value for key, value in values.items() if key is not missing}
    with pytest.raises(BROKEN_INPUT):
        eligibility.decide(incomplete)


@pytest.mark.parametrize(
    "criterion", [criterion for criterion in Criterion if criterion is not Criterion.PREGNANCY]
)
@OTHER_VALUES
def test_only_pregnancy_can_be_not_applicable(criterion, values):
    with pytest.raises(BROKEN_INPUT):
        eligibility.decide(values | {criterion: Value.NOT_APPLICABLE})


def test_the_base_patient_is_a_candidate_with_a_quote_for_each_criterion():
    evaluation = eligibility.evaluate(CANDIDATE)
    assert evaluation.outcome is Outcome.CANDIDATE
    assert values_of(evaluation.criteria) == VALUES_OF_A_CANDIDATE
    for result in evaluation.criteria:
        assert result.quotes == getattr(CANDIDATE, result.criterion.value).mentions[0].quotes


@pytest.mark.parametrize(
    "facts",
    [
        pytest.param(CANDIDATE, id="everything in the note"),
        pytest.param(NOTHING_IN_THE_NOTE, id="nothing in the note"),
    ],
)
def test_evaluation_has_the_seven_criteria_in_order(facts):
    criteria = eligibility.evaluate_criteria(facts)
    assert [result.criterion for result in criteria] == list(Criterion)
    assert eligibility.evaluate(facts).criteria == criteria


def test_s10_an_empty_note_is_reviewed_because_of_the_seven_criteria():
    evaluation = eligibility.evaluate(NOTHING_IN_THE_NOTE)
    assert evaluation.outcome is Outcome.REVIEW
    assert set(eligibility.find_causes(values_of(evaluation.criteria))) == set(Criterion)


def test_ca4_note_without_hba1c_is_reviewed():
    evaluation = eligibility.evaluate(candidate_with(Criterion.HBA1C, NOT_MENTIONED))
    hba1c = CriterionEvaluation(
        Criterion.HBA1C, Value.UNKNOWN, unknown_reason=UnknownReason.MISSING
    )
    assert evaluation.outcome is Outcome.REVIEW
    assert hba1c in evaluation.criteria
    assert eligibility.find_causes(values_of(evaluation.criteria)) == (Criterion.HBA1C,)


USES_INSULIN = once("usa insulina NPH", InsulinUse.USES)


@pytest.mark.parametrize(
    "facts",
    [
        pytest.param(replace(CANDIDATE, insulin=USES_INSULIN), id="other criteria fine"),
        pytest.param(replace(NOTHING_IN_THE_NOTE, insulin=USES_INSULIN), id="others missing"),
    ],
)
def test_ca5_note_with_insulin_is_discarded_with_its_phrase(facts):
    evaluation = eligibility.evaluate(facts)
    insulin = CriterionEvaluation(Criterion.INSULIN, Value.MET, (quote("usa insulina NPH"),))
    assert evaluation.outcome is Outcome.NOT_CANDIDATE
    assert insulin in evaluation.criteria
    assert eligibility.find_causes(values_of(evaluation.criteria)) == (Criterion.INSULIN,)


OLD_DATE = days("2015-01-01", "2015-12-31")
RECENT_DATE = days("2026-03-01", "2026-03-31")
NO_DATE = NoReading(UnknownReason.MISSING)
UNVERIFIED_DATE = NoReading(UnknownReason.UNVERIFIED)


@pytest.mark.parametrize(
    ("phrase", "diagnosis", "code"),
    [
        case("type 2, old", type_2(OLD_DATE), "E11"),
        case("D60 type 2, too recent", type_2(RECENT_DATE), "E11"),
        case("D60 type 2, no date", type_2(NO_DATE), "E11"),
        case("D60 type 2, unverified date", type_2(UNVERIFIED_DATE), "E11"),
        case("type 1", Diagnosis(DiabetesType.TYPE_1, OLD_DATE), None),
        case("no type", Diagnosis(DiabetesType.UNSPECIFIED, OLD_DATE), None),
        case("prediabetes", Diagnosis(DiabetesType.PREDIABETES, OLD_DATE), None),
        case("gestational", Diagnosis(DiabetesType.GESTATIONAL, OLD_DATE), None),
    ],
)
def test_code_of_the_diagnosis(phrase, diagnosis, code):
    facts = candidate_with(Criterion.DIAGNOSIS, once(phrase, diagnosis))
    assert eligibility.evaluate(facts).icd10_code == code


@pytest.mark.parametrize("reason", [UnknownReason.MISSING, UnknownReason.UNVERIFIED])
def test_no_code_without_a_verified_diagnosis(reason):
    assert (
        eligibility.evaluate(candidate_with(Criterion.DIAGNOSIS, NoReading(reason))).icd10_code
        is None
    )


@pytest.mark.parametrize(
    ("_", "second", "code"),
    [
        case("type 2 twice, with different dates", type_2(RECENT_DATE), "E11"),
        case("types 2 and 1", Diagnosis(DiabetesType.TYPE_1, OLD_DATE), None),
    ],
)
@pytest.mark.parametrize("reported", [0, 1])
def test_code_with_two_mentions_of_diabetes(_, second, code, reported):
    diagnosis = Readings((mention("first", type_2(OLD_DATE)), mention("second", second)), reported)
    assert eligibility.evaluate(candidate_with(Criterion.DIAGNOSIS, diagnosis)).icd10_code == code


def test_d60_the_code_does_not_depend_on_the_other_criteria():
    evaluation = eligibility.evaluate(candidate_with(Criterion.AGE, once("80", exactly("80"))))
    assert (evaluation.outcome, evaluation.icd10_code) == (Outcome.NOT_CANDIDATE, "E11")
