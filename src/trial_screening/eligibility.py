"""Applies the criteria of the study to the facts of a note, and classifies the patient."""

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from decimal import Decimal

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    DateRange,
    DiabetesType,
    Diagnosis,
    Evaluation,
    InsulinUse,
    MissingPart,
    NoReading,
    NotApplicableReason,
    NoteFacts,
    NumberRange,
    Outcome,
    ParticipationStatus,
    PregnancyStatus,
    Quote,
    Reading,
    Readings,
    RenalStatement,
    Sex,
    StudyParticipation,
    UnknownReason,
    Value,
)
from trial_screening.study.reference_date import REFERENCE_DATE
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

INSULIN_VALUES = {
    InsulinUse.USES: Value.MET,
    InsulinUse.DOES_NOT_USE: Value.NOT_MET,
    InsulinUse.STOPPED: Value.NOT_MET,
    InsulinUse.PLANNED: Value.NOT_MET,
    InsulinUse.NOT_IN_MEDICATION_LIST: Value.NOT_MET,
}

# What each statement suggests. It must agree with any filtration rate in the same note.
SUGGESTED_RENAL_VALUES = {
    RenalStatement.SEVERE_FAILURE: Value.MET,
    RenalStatement.DIALYSIS: Value.MET,
    RenalStatement.NO_SEVERE_FAILURE: Value.NOT_MET,
    RenalStatement.NORMAL_FUNCTION: Value.NOT_MET,
}

# They point to a value, but only the number or the words of the criterion answer it.
RENAL_HINTS = (RenalStatement.NORMAL_FUNCTION, RenalStatement.DIALYSIS)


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
        _evaluate_renal(facts.renal),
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
        return _explain_no_reading(criterion, readings)
    reported = readings.mentions[readings.reported]
    evaluation = judge(reported)
    if any(judge(mention).value is not evaluation.value for mention in readings.mentions):
        return _doubtful(criterion, _collect_quotes(readings.mentions))
    if evaluation.value is not DISCARDING_VALUES[criterion] or reported.can_exclude:
        return evaluation
    for mention in readings.mentions:
        if mention.can_exclude:
            return judge(mention)
    return _doubtful(criterion, reported.quotes)


def _collect_quotes(mentions: Sequence[Reading]) -> tuple[Quote, ...]:
    """Returns the quotes of every mention, without repeating any."""
    return tuple(dict.fromkeys(quote for mention in mentions for quote in mention.quotes))


def _explain_no_reading(criterion: Criterion, no_reading: NoReading) -> CriterionEvaluation:
    """Leaves the criterion unknown for the same reason the note gave no answer."""
    return CriterionEvaluation(
        criterion,
        Value.UNKNOWN,
        no_reading.quotes,
        unknown_reason=no_reading.reason,
        missing_part=no_reading.missing_part,
    )


def _explain_no_date(
    criterion: Criterion, quotes: tuple[Quote, ...], no_date: NoReading, missing_part: MissingPart
) -> CriterionEvaluation:
    """Leaves the criterion unknown because of its date, when the note does name the fact."""
    if no_date.reason is UnknownReason.MISSING:
        return _incomplete(criterion, quotes, missing_part)
    return _explain_no_reading(criterion, no_date)


def _doubtful(criterion: Criterion, quotes: tuple[Quote, ...]) -> CriterionEvaluation:
    """Leaves the criterion unknown until someone confirms what the note says."""
    return CriterionEvaluation(
        criterion, Value.UNKNOWN, quotes, unknown_reason=UnknownReason.DOUBTFUL
    )


def _incomplete(
    criterion: Criterion, quotes: tuple[Quote, ...], missing_part: MissingPart
) -> CriterionEvaluation:
    """Leaves the criterion unknown until someone provides the missing part."""
    return CriterionEvaluation(
        criterion,
        Value.UNKNOWN,
        quotes,
        unknown_reason=UnknownReason.INCOMPLETE,
        missing_part=missing_part,
    )


# The rule of each criterion


def _judge_age(mention: Reading[NumberRange]) -> CriterionEvaluation:
    """Is met from the minimum to the maximum age, both included."""
    return _judge_interval(Criterion.AGE, mention, MINIMUM_AGE, MAXIMUM_AGE)


def _judge_hba1c(mention: Reading[NumberRange]) -> CriterionEvaluation:
    """Is met from the minimum to the maximum HbA1c, both included."""
    return _judge_interval(Criterion.HBA1C, mention, MINIMUM_HBA1C, MAXIMUM_HBA1C)


def _judge_interval(
    criterion: Criterion, mention: Reading[NumberRange], minimum: Decimal, maximum: Decimal
) -> CriterionEvaluation:
    """Answers only if every possible number is inside the interval, or every one is outside."""
    number = mention.content
    if _is_at_least(number, minimum) and _is_at_most(number, maximum):
        return CriterionEvaluation(criterion, Value.MET, mention.quotes)
    if _is_below(number, minimum) or _is_above(number, maximum):
        return CriterionEvaluation(criterion, Value.NOT_MET, mention.quotes)
    return _incomplete(criterion, mention.quotes, MissingPart.EXACT_VALUE)


def _judge_diagnosis(mention: Reading[Diagnosis]) -> CriterionEvaluation:
    """Is met by type 2 diabetes diagnosed at least one year before the reference date."""
    match mention.content.type:
        case DiabetesType.TYPE_1:
            return CriterionEvaluation(Criterion.DIAGNOSIS, Value.NOT_MET, mention.quotes)
        case DiabetesType.TYPE_2:
            return _judge_type_2_date(mention)
        case DiabetesType.UNSPECIFIED:
            return _incomplete(Criterion.DIAGNOSIS, mention.quotes, MissingPart.DIABETES_TYPE)
        case DiabetesType.PREDIABETES | DiabetesType.GESTATIONAL:
            return _doubtful(Criterion.DIAGNOSIS, mention.quotes)


def _judge_type_2_date(mention: Reading[Diagnosis]) -> CriterionEvaluation:
    """Is met when at least one year went by since the diagnosis."""
    diagnosed = mention.content.date
    if isinstance(diagnosed, NoReading):
        return _explain_no_date(
            Criterion.DIAGNOSIS, mention.quotes, diagnosed, MissingPart.DIAGNOSIS_DATE
        )
    if _starts_after(diagnosed, REFERENCE_DATE):
        return _doubtful(Criterion.DIAGNOSIS, mention.quotes)
    if _starts_after(diagnosed, ONE_YEAR_BEFORE_REFERENCE):
        return CriterionEvaluation(Criterion.DIAGNOSIS, Value.NOT_MET, mention.quotes)
    if diagnosed.latest is not None and diagnosed.latest <= ONE_YEAR_BEFORE_REFERENCE:
        return CriterionEvaluation(Criterion.DIAGNOSIS, Value.MET, mention.quotes)
    return _incomplete(Criterion.DIAGNOSIS, mention.quotes, MissingPart.EXACT_DATE)


def _find_disease_code(diagnosis: Readings[Diagnosis] | NoReading) -> str | None:
    """Returns the code of type 2 diabetes if the note names it and no other type."""
    if isinstance(diagnosis, NoReading):
        return None
    types = {mention.content.type for mention in diagnosis.mentions}
    return TYPE_2_DIABETES_ICD10 if types == {DiabetesType.TYPE_2} else None


def _evaluate_pregnancy(facts: NoteFacts) -> CriterionEvaluation:
    """Checks whether pregnancy applies before reading what the note says about it."""
    if facts.sex is Sex.MALE:
        return _pregnancy_not_applicable(NotApplicableReason.MALE)
    if _is_surely_over_pregnancy_age(facts.age):
        return _pregnancy_not_applicable(NotApplicableReason.OVER_AGE_LIMIT)
    return _evaluate_mentions(Criterion.PREGNANCY, facts.pregnancy, _judge_pregnancy)


def _is_surely_over_pregnancy_age(age: Readings[NumberRange] | NoReading) -> bool:
    """Tells whether every age in the note is over the limit and surely of the patient."""
    if isinstance(age, NoReading):
        return False
    return all(
        mention.can_exclude and _is_above(mention.content, MAXIMUM_AGE_FOR_PREGNANCY)
        for mention in age.mentions
    )


def _pregnancy_not_applicable(reason: NotApplicableReason) -> CriterionEvaluation:
    """Explains why pregnancy is not evaluated."""
    return CriterionEvaluation(
        Criterion.PREGNANCY, Value.NOT_APPLICABLE, not_applicable_reason=reason
    )


def _judge_pregnancy(mention: Reading[PregnancyStatus]) -> CriterionEvaluation:
    """Is met by a current pregnancy. A previous one says nothing about today."""
    match mention.content:
        case PregnancyStatus.PREGNANT:
            return CriterionEvaluation(Criterion.PREGNANCY, Value.MET, mention.quotes)
        case PregnancyStatus.NOT_PREGNANT:
            return CriterionEvaluation(Criterion.PREGNANCY, Value.NOT_MET, mention.quotes)
        case PregnancyStatus.PREVIOUS_ONLY:
            return _incomplete(Criterion.PREGNANCY, mention.quotes, MissingPart.CURRENT_VALUE)


def _evaluate_renal(
    readings: Readings[NumberRange | RenalStatement] | NoReading,
) -> CriterionEvaluation:
    """Checks that rates and statements agree, and answers with those that settle the criterion."""
    if isinstance(readings, NoReading):
        return _explain_no_reading(Criterion.RENAL, readings)
    if len({_suggest_renal_value(mention) for mention in readings.mentions}) > 1:
        return _doubtful(Criterion.RENAL, _collect_quotes(readings.mentions))
    # "On dialysis" does not answer the criterion, but it does not weaken "severe failure" either.
    answers = [mention for mention in readings.mentions if mention.content not in RENAL_HINTS]
    reported = readings.mentions[readings.reported]
    position = answers.index(reported) if reported in answers else 0
    settled = Readings(tuple(answers), position) if answers else readings
    return _evaluate_mentions(Criterion.RENAL, settled, _judge_renal)


def _suggest_renal_value(mention: Reading[NumberRange | RenalStatement]) -> Value:
    """Returns the value a mention points to, even if it is not enough to answer."""
    if isinstance(mention.content, RenalStatement):
        return SUGGESTED_RENAL_VALUES[mention.content]
    return _judge_renal(mention).value


def _judge_renal(mention: Reading[NumberRange | RenalStatement]) -> CriterionEvaluation:
    """Accepts a filtration rate or the words of the criterion. Any other needs the number."""
    match mention.content:
        case NumberRange() as rate if _is_below(rate, MINIMUM_FILTRATION_RATE):
            return CriterionEvaluation(Criterion.RENAL, Value.MET, mention.quotes)
        case NumberRange() as rate if _is_at_least(rate, MINIMUM_FILTRATION_RATE):
            return CriterionEvaluation(Criterion.RENAL, Value.NOT_MET, mention.quotes)
        case NumberRange():
            return _incomplete(Criterion.RENAL, mention.quotes, MissingPart.EXACT_VALUE)
        case RenalStatement.SEVERE_FAILURE:
            return CriterionEvaluation(Criterion.RENAL, Value.MET, mention.quotes)
        case RenalStatement.NO_SEVERE_FAILURE:
            return CriterionEvaluation(Criterion.RENAL, Value.NOT_MET, mention.quotes)
        case RenalStatement.NORMAL_FUNCTION | RenalStatement.DIALYSIS:
            return _incomplete(Criterion.RENAL, mention.quotes, MissingPart.CURRENT_VALUE)


def _judge_insulin(mention: Reading[InsulinUse]) -> CriterionEvaluation:
    """Is met only by a current use."""
    return CriterionEvaluation(Criterion.INSULIN, INSULIN_VALUES[mention.content], mention.quotes)


def _judge_other_study(mention: Reading[StudyParticipation]) -> CriterionEvaluation:
    """Is met by a current participation, or by one that ended within the excluding period."""
    match mention.content.status:
        case ParticipationStatus.CURRENT:
            return CriterionEvaluation(Criterion.OTHER_STUDY, Value.MET, mention.quotes)
        case ParticipationStatus.NONE | ParticipationStatus.INVITED:
            return CriterionEvaluation(Criterion.OTHER_STUDY, Value.NOT_MET, mention.quotes)
        case ParticipationStatus.ENDED:
            return _judge_study_end(mention)


def _judge_study_end(mention: Reading[StudyParticipation]) -> CriterionEvaluation:
    """Is met when the other study ended within the last six months."""
    ended = mention.content.end_date
    if isinstance(ended, NoReading):
        return _explain_no_date(
            Criterion.OTHER_STUDY, mention.quotes, ended, MissingPart.STUDY_END_DATE
        )
    if _starts_after(ended, REFERENCE_DATE):
        return _doubtful(Criterion.OTHER_STUDY, mention.quotes)
    if ended.earliest is not None and ended.earliest >= SIX_MONTHS_BEFORE_REFERENCE:
        return CriterionEvaluation(Criterion.OTHER_STUDY, Value.MET, mention.quotes)
    if ended.latest is not None and ended.latest < SIX_MONTHS_BEFORE_REFERENCE:
        return CriterionEvaluation(Criterion.OTHER_STUDY, Value.NOT_MET, mention.quotes)
    return _incomplete(Criterion.OTHER_STUDY, mention.quotes, MissingPart.EXACT_DATE)


# Comparisons that hold for every number or day the text allows


def _is_at_least(number: NumberRange, limit: Decimal) -> bool:
    """Tells whether every number is the limit or more."""
    return number.lower is not None and number.lower >= limit


def _is_at_most(number: NumberRange, limit: Decimal) -> bool:
    """Tells whether every number is the limit or less."""
    return number.upper is not None and number.upper <= limit


def _is_below(number: NumberRange, limit: Decimal) -> bool:
    """Tells whether every number is less than the limit."""
    if number.upper is None:
        return False
    return number.upper < limit or (number.upper == limit and not number.upper_included)


def _is_above(number: NumberRange, limit: Decimal) -> bool:
    """Tells whether every number is more than the limit."""
    if number.lower is None:
        return False
    return number.lower > limit or (number.lower == limit and not number.lower_included)


def _starts_after(days: DateRange, limit: date) -> bool:
    """Tells whether every day is later than the limit."""
    return days.earliest is not None and days.earliest > limit
