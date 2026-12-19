"""Builds the patients of the eligibility tests and checks one criterion at a time.

The base patient is a candidate to whom the seven criteria apply: each case changes only what it
tests. The rules never read the phrases, so most cases share the same one as their quote.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

import pytest

from trial_screening import eligibility
from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    DateRange,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    MissingPart,
    NoReading,
    NoteFacts,
    Outcome,
    ParticipationStatus,
    PregnancyStatus,
    Quote,
    Reading,
    Readings,
    Sex,
    StudyParticipation,
    UnknownReason,
    Value,
)

ACCEPTED_VALUES = {
    Criterion.AGE: {Value.MET},
    Criterion.DIAGNOSIS: {Value.MET},
    Criterion.HBA1C: {Value.MET},
    Criterion.PREGNANCY: {Value.NOT_MET, Value.NOT_APPLICABLE},
    Criterion.RENAL: {Value.NOT_MET},
    Criterion.INSULIN: {Value.NOT_MET},
    Criterion.OTHER_STUDY: {Value.NOT_MET},
}


def outcome_by_r4(values: Mapping[Criterion, Value]) -> Outcome:
    """R4 written from the candidate's side: what is neither accepted nor unknown discards."""
    not_accepted = {value for key, value in values.items() if value not in ACCEPTED_VALUES[key]}
    if not not_accepted:
        return Outcome.CANDIDATE
    return Outcome.REVIEW if not_accepted == {Value.UNKNOWN} else Outcome.NOT_CANDIDATE


@dataclass(frozen=True)
class Answer:
    """The expected value of a criterion and, when it is unknown, why."""

    value: Value
    unknown_reason: UnknownReason | None = None
    missing_part: MissingPart | None = None


MET = Answer(Value.MET)
NOT_MET = Answer(Value.NOT_MET)
NOT_IN_NOTE = Answer(Value.UNKNOWN, UnknownReason.MISSING)
DOUBTFUL = Answer(Value.UNKNOWN, UnknownReason.DOUBTFUL)
UNVERIFIED = Answer(Value.UNKNOWN, UnknownReason.UNVERIFIED)


def lacks(part: MissingPart) -> Answer:
    """An incomplete answer that needs this part."""
    return Answer(Value.UNKNOWN, UnknownReason.INCOMPLETE, part)


def case(description: str, *values: object):
    """A row of a table. Its description starts with the rule it comes from."""
    return pytest.param(*values, id=description)


def days(first: str, last: str) -> DateRange:
    """Any day from one to the other, both included."""
    return DateRange(date.fromisoformat(first), date.fromisoformat(last))


def on(day: str) -> DateRange:
    """A single day."""
    return days(day, day)


def type_2(when: DateRange | NoReading) -> Diagnosis:
    """Type 2 diabetes with its diagnosis date."""
    return Diagnosis(DiabetesType.TYPE_2, when)


def past(when: DateRange | NoReading) -> StudyParticipation:
    """A study the patient took part in, with its date or why the note does not give it."""
    return StudyParticipation(ParticipationStatus.PAST, when)


PHRASE = "Frase de la nota"


def quote(phrase: str) -> Quote:
    """The quote of a phrase that has nothing to hide."""
    return Quote(phrase, f"{phrase}.")


def mention[Content](phrase: str, content: Content) -> Reading[Content]:
    """One mention of a criterion, with its own quote."""
    return Reading(content, (quote(phrase),))


def once[Content](content: Content, phrase: str = PHRASE) -> Readings[Content]:
    """A criterion that the note mentions a single time."""
    return Readings((mention(phrase, content),))


NOT_MENTIONED = NoReading(UnknownReason.MISSING)

CANDIDATE = NoteFacts(
    sex=Sex.FEMALE,
    age=once(Decimal("45"), "Paciente mujer de 45 años"),
    diagnosis=once(
        type_2(days("2020-03-01", "2020-03-31")),
        "Diabetes mellitus tipo 2 diagnosticada en marzo de 2020",
    ),
    hba1c=once(Decimal("8.4"), "HbA1c 8,4 %"),
    pregnancy=once(PregnancyStatus.NOT_PREGNANT, "Test de embarazo negativo"),
    renal=once(Decimal("72"), "VFG estimada 72 mL/min"),
    insulin=once(InsulinUse.DOES_NOT_USE, "No usa insulina"),
    other_study=once(
        StudyParticipation(ParticipationStatus.NONE),
        "No participa en otros estudios clínicos",
    ),
)


def candidate_with(criterion: Criterion, content: Readings | NoReading) -> NoteFacts:
    """The base candidate with another content for one criterion."""
    return replace(CANDIDATE, **{criterion.value: content})


def evaluate_one(facts: NoteFacts, criterion: Criterion) -> CriterionEvaluation:
    """Evaluates a patient whose other six criteria are fine, and returns the one under test."""
    evaluation = eligibility.evaluate(facts)
    result = next(each for each in evaluation.criteria if each.criterion is criterion)
    assert evaluation.outcome is outcome_by_r4({criterion: result.value})
    return result


def assert_answer(facts: NoteFacts, criterion: Criterion, answer: Answer, *phrases: str) -> None:
    """Checks the value, why it is unknown, and that it shows these phrases and no other."""
    result = evaluate_one(facts, criterion)
    assert Answer(result.value, result.unknown_reason, result.missing_part) == answer
    assert sorted(each.fragment for each in result.quotes) == sorted(phrases)
    assert all(each == quote(each.fragment) for each in result.quotes)
