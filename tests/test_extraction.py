"""Checks that an answer of the model is read only when it has the form that was asked."""

import json
from dataclasses import fields

import pytest

from trial_screening.assistant.extraction import (
    CHOICES,
    ExtractedFact,
    Extraction,
    FactStatus,
    InvalidAnswerError,
    build_schema,
    read_answer,
)
from trial_screening.domain import Criterion, InsulinUse
from trial_screening.study.names import MENTION_NAMES

FACT_NAMES = [each.name for each in fields(Extraction)]
NOT_FOUND = {"fragment": "", "status": "not_found", "value": ""}
ANSWER = {name: NOT_FOUND for name in FACT_NAMES} | {
    "age": {"fragment": "61 años", "status": "found", "value": "61 años"},
    "insulin": {"fragment": "Sin insulina", "status": "found", "value": "does_not_use"},
}


def change_age(**changes) -> dict:
    """Returns the answer with other fields in the age."""
    return ANSWER | {"age": ANSWER["age"] | changes}


def test_an_answer_is_read_with_the_words_of_the_model():
    extraction = read_answer(json.dumps(ANSWER))
    assert extraction.age == ExtractedFact("61 años", FactStatus.FOUND, "61 años")
    assert extraction.insulin.value == InsulinUse.DOES_NOT_USE
    assert extraction.study_date.status is FactStatus.NOT_FOUND


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(json.dumps(ANSWER)[:200], id="cut"),
        pytest.param("", id="empty"),
        pytest.param("[]", id="a list"),
        pytest.param("[" * 100_000, id="too nested"),
        pytest.param(json.dumps({"age": ANSWER["age"]}), id="facts missing"),
        pytest.param(json.dumps(ANSWER | {"weight": NOT_FOUND}), id="one more fact"),
        pytest.param(
            json.dumps(ANSWER | {"age": {"status": "found", "value": "61"}}), id="field missing"
        ),
        pytest.param(json.dumps(change_age(note="")), id="one more field"),
        pytest.param(json.dumps(change_age(value=61)), id="a number"),
        pytest.param(json.dumps(ANSWER | {"age": None}), id="nothing in a fact"),
        pytest.param(
            json.dumps(change_age(value="\ud83d"), ensure_ascii=False), id="half of an emoji"
        ),
        pytest.param(json.dumps(change_age(status="yes")), id="another status"),
        pytest.param(
            json.dumps(ANSWER | {"insulin": ANSWER["insulin"] | {"value": "maybe"}}),
            id="a word out of the list",
        ),
    ],
)
def test_an_answer_with_another_form_is_rejected(answer):
    with pytest.raises(InvalidAnswerError):
        read_answer(answer)


def test_a_rejected_answer_is_not_repeated():
    """The answer may carry a name, and the error ends up on the screen."""
    with pytest.raises(InvalidAnswerError) as failure:
        read_answer(json.dumps(change_age(status="Eulogia Quilodrán")))
    assert "Eulogia" not in f"{failure.value!r} {failure.value.__cause__}"
    assert failure.value.__suppress_context__


def test_the_schema_asks_for_every_fact_with_its_evidence_first():
    schema = build_schema()
    assert schema["required"] == FACT_NAMES
    for name, fact in schema["properties"].items():
        assert fact["required"] == ["fragment", "status", "value"]
        assert not fact["additionalProperties"]
        assert ("enum" in fact["properties"]["value"]) == (name in CHOICES)


def test_every_criterion_has_names():
    assert list(MENTION_NAMES) == list(Criterion)
    assert all(MENTION_NAMES.values())
