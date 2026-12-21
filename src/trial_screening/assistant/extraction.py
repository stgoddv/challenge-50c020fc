"""What the model is asked for about a note: nine facts, as it wrote them. None is verified here."""

import json
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, fields
from enum import StrEnum

from trial_screening.domain import (
    Criterion,
    DiabetesType,
    InsulinUse,
    ParticipationStatus,
    PregnancyStatus,
)


class FactStatus(StrEnum):
    """Whether the note gives a fact, according to the model."""

    FOUND = "found"
    NOT_FOUND = "not_found"
    UNCLEAR = "unclear"


@dataclass(frozen=True)
class ExtractedFact:
    """One fact, with the words of the model. Its fragment may not be in the note."""

    fragment: str = field(repr=False)
    status: FactStatus
    value: str = field(repr=False)


@dataclass(frozen=True)
class Extraction:
    """The nine facts of a note. Numbers and dates are text; the rest, a word of a closed list."""

    age: ExtractedFact
    diabetes_type: ExtractedFact
    diagnosis_date: ExtractedFact
    hba1c: ExtractedFact
    pregnancy: ExtractedFact
    renal: ExtractedFact
    insulin: ExtractedFact
    other_study: ExtractedFact
    study_date: ExtractedFact


FACT_NAMES = tuple(each.name for each in fields(Extraction))
# The first one is the fact itself, and the second, its date.
FACTS_BY_CRITERION: Mapping[Criterion, tuple[str, ...]] = {
    Criterion.AGE: ("age",),
    Criterion.DIAGNOSIS: ("diabetes_type", "diagnosis_date"),
    Criterion.HBA1C: ("hba1c",),
    Criterion.PREGNANCY: ("pregnancy",),
    Criterion.RENAL: ("renal",),
    Criterion.INSULIN: ("insulin",),
    Criterion.OTHER_STUDY: ("other_study", "study_date"),
}
_NOT_ASKED = ExtractedFact("", FactStatus.NOT_FOUND, "")

# The order of the members of each one is also asked: changing it makes the recordings useless.
CHOICES: Mapping[str, type[StrEnum]] = {
    "diabetes_type": DiabetesType,
    "pregnancy": PregnancyStatus,
    "insulin": InsulinUse,
    "other_study": ParticipationStatus,
}


class InvalidAnswerError(Exception):
    """The answer does not have the form that was asked. It never carries the answer."""


def build_schema(names: Collection[str] = FACT_NAMES) -> dict:
    """Returns the JSON schema of an answer with these facts, which the model has to follow."""
    return _describe_object({name: _describe_fact(name) for name in names})


def read_answer(answer: str, names: Collection[str] = FACT_NAMES) -> Extraction:
    """Reads an answer with exactly these facts, or raises InvalidAnswerError."""
    try:
        # Half of an emoji cannot be written in a file, and the recording has the whole run.
        answer.encode()
        facts = json.loads(answer)
        if set(facts) != set(names):
            raise ValueError
        read = {name: _read_fact(name, fact) for name, fact in facts.items()}
        return Extraction(**dict.fromkeys(FACT_NAMES, _NOT_ASKED) | read)
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        # The original error may repeat the answer.
        raise InvalidAnswerError from None


def _describe_fact(name: str) -> dict:
    """Returns the schema of a fact. Its value is a closed list when the fact has one."""
    text = {"type": "string"}
    value = {**text, "enum": _list_choices(name)} if name in CHOICES else text
    return _describe_object(
        {"fragment": text, "status": {**text, "enum": list(FactStatus)}, "value": value}
    )


def _describe_object(properties: dict) -> dict:
    """Returns the schema of an object with exactly these fields."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _list_choices(name: str) -> list[str]:
    """Returns the words a value can be, and the empty one for when there is no data."""
    return [*CHOICES[name], ""]


def _read_fact(name: str, fact: dict) -> ExtractedFact:
    """Reads one fact, or raises an error if it does not have the form that was asked."""
    if not all(isinstance(each, str) for each in fact.values()):
        raise ValueError
    if name in CHOICES and fact["value"] not in _list_choices(name):
        raise ValueError
    return ExtractedFact(**{**fact, "status": FactStatus(fact["status"])})
