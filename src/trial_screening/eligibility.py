"""Applies the criteria of the study to the facts of a note, and classifies the patient."""

from collections.abc import Callable, Mapping
from dataclasses import replace
from decimal import Decimal

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    DiabetesType,
    Diagnosis,
    Evaluation,
    InsulinUse,
    MissingPart,
    NoReading,
    NotApplicableReason,
    NoteFacts,
    Outcome,
    ParticipationStatus,
    PregnancyStatus,
    Reading,
    Readings,
    RenalStatement,
    Sex,
    StudyParticipation,
    UnknownReason,
    Value,
)
from trial_screening.study.thresholds import (
    MAXIMUM_AGE,
    MAXIMUM_AGE_FOR_PREGNANCY,
    MAXIMUM_HBA1C,
    MINIMUM_AGE,
    MINIMUM_FILTRATION_RATE,
    MINIMUM_HBA1C,
    ONE_YEAR_BEFORE_REFERENCE,
    SIX_MONTHS_BEFORE_REFERENCE,
    TYPE_2_DIABETES_ICD10,
)

# An inclusion discards when it is not met, and an exclusion when it is.
DISCARDING_VALUES = {
    Criterion.AGE: Value.NOT_MET,
    Criterion.DIAGNOSIS: Value.NOT_MET,
    Criterion.HBA1C: Value.NOT_MET,
    Criterion.PREGNANCY: Value.MET,
    Criterion.RENAL: Value.MET,
    Criterion.INSULIN: Value.MET,
    Criterion.OTHER_STUDY: Value.MET,
}


def evaluate(facts: NoteFacts) -> Evaluation:
    """Evaluates the seven criteria and classifies the patient."""
    criteria = evaluate_criteria(facts)
    values = {evaluation.criterion: evaluation.value for evaluation in criteria}
    return Evaluation(criteria, decide(values), _find_disease_code(facts.diagnosis))


def evaluate_criteria(facts: NoteFacts) -> tuple[CriterionEvaluation, ...]:
    """Returns the value of the seven criteria, in the order of Criterion."""
    return (
        _evaluate_mentions(Criterion.AGE, facts.age, _judge_age),
        _evaluate_mentions(Criterion.DIAGNOSIS, facts.diagnosis, _judge_diagnosis),
        _evaluate_mentions(Criterion.HBA1C, facts.hba1c, _judge_hba1c),
        _evaluate_pregnancy(facts),
        _evaluate_mentions(Criterion.RENAL, facts.renal, _judge_renal),
        _evaluate_mentions(Criterion.INSULIN, facts.insulin, _judge_insulin),
        _evaluate_mentions(Criterion.OTHER_STUDY, facts.other_study, _judge_other_study),
    )


def decide(values: Mapping[Criterion, Value]) -> Outcome:
    """Classifies the patient. A reason to discard weighs more than a missing answer."""
    _check_values(values)
    if _find_discarding(values):
        return Outcome.NOT_CANDIDATE
    if _find_unknown(values):
        return Outcome.REVIEW
    return Outcome.CANDIDATE


def find_causes(values: Mapping[Criterion, Value]) -> tuple[Criterion, ...]:
    """Returns the criteria that explain the outcome. A candidate has none."""
    _check_values(values)
    return _find_discarding(values) or _find_unknown(values)


# The facts that only the model reads


def find_unverified(facts: NoteFacts) -> tuple[Criterion, ...]:
    """Returns the criteria without an answer because the code did not confirm the model."""
    return tuple(
        evaluation.criterion
        for evaluation in evaluate_criteria(facts)
        if evaluation.unknown_reason is UnknownReason.UNVERIFIED
    )


def add_unless_discarding(facts: NoteFacts, added: Mapping[Criterion, Readings]) -> NoteFacts:
    """Adds the facts that only the model reads, except each one that changes what discards.

    With it, no criterion may start to discard the patient. None may stop either: an age that only
    the model reads does not undo a pregnancy that the code did read.
    """
    discarding = _list_discarding(facts)
    # One by one: together, an age that is left out could hide a pregnancy that discards.
    accepted = {
        criterion.value: readings
        for criterion, readings in added.items()
        if _list_discarding(replace(facts, **{criterion.value: readings})) == discarding
    }
    return replace(facts, **accepted)


def _list_discarding(facts: NoteFacts) -> tuple[Criterion, ...]:
    """Returns the criteria that discard the patient with these facts."""
    return _find_discarding({each.criterion: each.value for each in evaluate_criteria(facts)})


def _check_values(values: Mapping[Criterion, Value]) -> None:
    """Raises when a criterion is absent or has a value it cannot take."""
    for criterion in Criterion:
        if criterion not in values:
            raise ValueError(f"{criterion}: the value is absent")
        if values[criterion] == Value.NOT_APPLICABLE and criterion != Criterion.PREGNANCY:
            raise ValueError(f"{criterion}: only pregnancy can be not applicable")


def _find_discarding(values: Mapping[Criterion, Value]) -> tuple[Criterion, ...]:
    """Returns the criteria whose value discards the patient."""
    return tuple(
        criterion for criterion in Criterion if values[criterion] == DISCARDING_VALUES[criterion]
    )


def _find_unknown(values: Mapping[Criterion, Value]) -> tuple[Criterion, ...]:
    """Returns the criteria without an answer."""
    return tuple(criterion for criterion in Criterion if values[criterion] == Value.UNKNOWN)


# From the mentions of a criterion to its value


def _evaluate_mentions[Content](
    criterion: Criterion,
    readings: Readings[Content] | NoReading,
    judge: Callable[[Reading[Content]], CriterionEvaluation],
) -> CriterionEvaluation:
    """Judges each mention on its own and returns the value they agree on."""
    if isinstance(readings, NoReading):
        return _leave_unknown(criterion, readings)
    evaluations = [judge(mention) for mention in readings.mentions]
    if len({evaluation.value for evaluation in evaluations}) == 1:
        return evaluations[readings.reported]
    quotes = dict.fromkeys(quote for mention in readings.mentions for quote in mention.quotes)
    return _leave_unknown(criterion, NoReading(UnknownReason.DOUBTFUL, quotes=tuple(quotes)))


def _answer(criterion: Criterion, mention: Reading, is_met: bool) -> CriterionEvaluation:
    """Answers the criterion with the quotes of the mention."""
    return CriterionEvaluation(criterion, Value.MET if is_met else Value.NOT_MET, mention.quotes)


def _leave_unknown(criterion: Criterion, no_reading: NoReading) -> CriterionEvaluation:
    """Leaves the criterion without an answer, for the reason the note gave none."""
    return CriterionEvaluation(
        criterion,
        Value.UNKNOWN,
        no_reading.quotes,
        unknown_reason=no_reading.reason,
        missing_part=no_reading.missing_part,
    )


def _incomplete(
    criterion: Criterion, mention: Reading, missing_part: MissingPart
) -> CriterionEvaluation:
    """Leaves the criterion unknown until someone provides the missing part."""
    no_reading = NoReading(UnknownReason.INCOMPLETE, missing_part, mention.quotes)
    return _leave_unknown(criterion, no_reading)


def _explain_no_date(
    criterion: Criterion, mention: Reading, no_date: NoReading, missing_part: MissingPart
) -> CriterionEvaluation:
    """Leaves the criterion unknown because of its date, when the note does name the fact."""
    if no_date.reason is UnknownReason.MISSING:
        return _incomplete(criterion, mention, missing_part)
    return _leave_unknown(criterion, no_date)


# The rule of each criterion


def _judge_age(mention: Reading[Decimal]) -> CriterionEvaluation:
    """Is met from the minimum to the maximum age, both included."""
    return _answer(Criterion.AGE, mention, MINIMUM_AGE <= mention.content <= MAXIMUM_AGE)


def _judge_diagnosis(mention: Reading[Diagnosis]) -> CriterionEvaluation:
    """Is met by type 2 diabetes diagnosed at least one year before the reference date."""
    match mention.content.type:
        case DiabetesType.TYPE_1:
            return _answer(Criterion.DIAGNOSIS, mention, is_met=False)
        case DiabetesType.TYPE_2:
            return _judge_type_2_date(mention)
        case DiabetesType.UNSPECIFIED:
            return _incomplete(Criterion.DIAGNOSIS, mention, MissingPart.DIABETES_TYPE)


def _judge_type_2_date(mention: Reading[Diagnosis]) -> CriterionEvaluation:
    """Answers only if every possible day is on the same side of the one-year limit."""
    diagnosed = mention.content.date
    if isinstance(diagnosed, NoReading):
        return _explain_no_date(Criterion.DIAGNOSIS, mention, diagnosed, MissingPart.DIAGNOSIS_DATE)
    if diagnosed.latest <= ONE_YEAR_BEFORE_REFERENCE:
        return _answer(Criterion.DIAGNOSIS, mention, is_met=True)
    if diagnosed.earliest > ONE_YEAR_BEFORE_REFERENCE:
        return _answer(Criterion.DIAGNOSIS, mention, is_met=False)
    return _incomplete(Criterion.DIAGNOSIS, mention, MissingPart.EXACT_DATE)


def _find_disease_code(diagnosis: Readings[Diagnosis] | NoReading) -> str | None:
    """Returns the code of type 2 diabetes if the note names it and no other type."""
    if isinstance(diagnosis, NoReading):
        return None
    types = {mention.content.type for mention in diagnosis.mentions}
    return TYPE_2_DIABETES_ICD10 if types == {DiabetesType.TYPE_2} else None


def _judge_hba1c(mention: Reading[Decimal]) -> CriterionEvaluation:
    """Is met from the minimum to the maximum HbA1c, both included."""
    return _answer(Criterion.HBA1C, mention, MINIMUM_HBA1C <= mention.content <= MAXIMUM_HBA1C)


def _evaluate_pregnancy(facts: NoteFacts) -> CriterionEvaluation:
    """Checks whether pregnancy applies before reading what the note says about it."""
    if facts.sex is Sex.MALE:
        return _pregnancy_not_applicable(NotApplicableReason.MALE)
    if _is_over_pregnancy_age(facts.age):
        return _pregnancy_not_applicable(NotApplicableReason.OVER_AGE_LIMIT)
    return _evaluate_mentions(Criterion.PREGNANCY, facts.pregnancy, _judge_pregnancy)


def _is_over_pregnancy_age(age: Readings[Decimal] | NoReading) -> bool:
    """Tells whether the note gives an age, and every age it gives is over the limit."""
    if isinstance(age, NoReading):
        return False
    return all(mention.content > MAXIMUM_AGE_FOR_PREGNANCY for mention in age.mentions)


def _pregnancy_not_applicable(reason: NotApplicableReason) -> CriterionEvaluation:
    """Explains why pregnancy is not evaluated."""
    return CriterionEvaluation(
        Criterion.PREGNANCY, Value.NOT_APPLICABLE, not_applicable_reason=reason
    )


def _judge_pregnancy(mention: Reading[PregnancyStatus]) -> CriterionEvaluation:
    """Is met by a current pregnancy."""
    return _answer(Criterion.PREGNANCY, mention, mention.content is PregnancyStatus.PREGNANT)


def _judge_renal(mention: Reading[Decimal | RenalStatement]) -> CriterionEvaluation:
    """Is met by a filtration rate below the limit, or by the words of the criterion."""
    if isinstance(mention.content, RenalStatement):
        is_severe = mention.content is RenalStatement.SEVERE_FAILURE
    else:
        is_severe = mention.content < MINIMUM_FILTRATION_RATE
    return _answer(Criterion.RENAL, mention, is_severe)


def _judge_insulin(mention: Reading[InsulinUse]) -> CriterionEvaluation:
    """Is met when the patient uses insulin."""
    return _answer(Criterion.INSULIN, mention, mention.content is InsulinUse.USES)


def _judge_other_study(mention: Reading[StudyParticipation]) -> CriterionEvaluation:
    """Is met by a current participation, or by a past one within the last six months."""
    match mention.content.status:
        case ParticipationStatus.CURRENT:
            return _answer(Criterion.OTHER_STUDY, mention, is_met=True)
        case ParticipationStatus.NONE:
            return _answer(Criterion.OTHER_STUDY, mention, is_met=False)
        case ParticipationStatus.PAST:
            return _judge_past_participation(mention)


def _judge_past_participation(mention: Reading[StudyParticipation]) -> CriterionEvaluation:
    """Answers only if every possible day is on the same side of the six-month limit."""
    participated = mention.content.date
    if isinstance(participated, NoReading):
        return _explain_no_date(
            Criterion.OTHER_STUDY, mention, participated, MissingPart.STUDY_DATE
        )
    if participated.earliest >= SIX_MONTHS_BEFORE_REFERENCE:
        return _answer(Criterion.OTHER_STUDY, mention, is_met=True)
    if participated.latest < SIX_MONTHS_BEFORE_REFERENCE:
        return _answer(Criterion.OTHER_STUDY, mention, is_met=False)
    return _incomplete(Criterion.OTHER_STUDY, mention, MissingPart.EXACT_DATE)
