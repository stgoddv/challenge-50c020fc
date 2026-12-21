"""Checks what is accepted from the model with no second reader: only its quote and what it holds.

No model runs: its answer is written here. The note is about a woman who would be a candidate, and
each case changes the sentence of one criterion.
"""

import json
from dataclasses import asdict

import pytest

from eligibility_cases import case
from trial_screening.assistant.extraction import FACT_NAMES, ExtractedFact, FactStatus
from trial_screening.assistant.recording import Exchange, Recording
from trial_screening.domain import Criterion, Outcome, Sex, UnknownReason, Value, Verification
from trial_screening.eligibility import evaluate
from trial_screening.notes.quotes import keep_literal_quotes
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText
from trial_screening.screening import find_facts

NOTE_ID = "NOTA-101"
NOT_FOUND = ExtractedFact("", FactStatus.NOT_FOUND, "")


def found(value, fragment):
    return ExtractedFact(fragment, FactStatus.FOUND, value)


SENTENCES = {
    Criterion.AGE: "Paciente mujer de 45 años.",
    Criterion.DIAGNOSIS: "Diabetes mellitus tipo 2 diagnosticada en marzo de 2020.",
    Criterion.HBA1C: "HbA1c 8,4 %.",
    Criterion.PREGNANCY: "Test de embarazo negativo.",
    Criterion.RENAL: "VFG estimada 72 mL/min.",
    Criterion.INSULIN: "No usa insulina.",
    Criterion.OTHER_STUDY: "No participa en otros estudios clínicos.",
}
FACTS = {
    Criterion.AGE: {"age": found("45 años", "45 años")},
    Criterion.DIAGNOSIS: {
        "diabetes_type": found("type_2", "Diabetes mellitus tipo 2"),
        "diagnosis_date": found("marzo de 2020", "diagnosticada en marzo de 2020"),
    },
    Criterion.HBA1C: {"hba1c": found("8,4 %", "HbA1c 8,4 %")},
    Criterion.PREGNANCY: {"pregnancy": found("not_pregnant", "Test de embarazo negativo")},
    Criterion.RENAL: {"renal": found("72 mL/min", "VFG estimada 72 mL/min")},
    Criterion.INSULIN: {"insulin": found("does_not_use", "No usa insulina")},
    Criterion.OTHER_STUDY: {
        "other_study": found("none", "No participa en otros estudios clínicos"),
    },
}

ABBREVIATED = "DM2 diagnosticada en 2018."
ABBREVIATED_FACTS = {
    "diabetes_type": found("type_2", "DM2"),
    "diagnosis_date": found("2018", "DM2 diagnosticada en 2018"),
}
CONTROL_EXAM = "HbA1c de control: 8,4 %."

ACCEPTED = (Value.MET, Outcome.CANDIDATE, None)
DISCARDED = (Value.NOT_MET, Outcome.NOT_CANDIDATE, None)
UNVERIFIED = (Value.UNKNOWN, Outcome.REVIEW, UnknownReason.UNVERIFIED)
DOUBTFUL = (Value.UNKNOWN, Outcome.REVIEW, UnknownReason.DOUBTFUL)
MISSING = (Value.UNKNOWN, Outcome.REVIEW, UnknownReason.MISSING)


def evaluate_unverified(criterion, sentence, facts):
    """Returns the evaluation of the base note with one sentence and its facts changed."""
    text = " ".join((SENTENCES | {criterion: sentence}).values())
    sent = AuthorizedText(redact(text))
    answered = {
        name: fact for each in (FACTS | {criterion: facts}).values() for name, fact in each.items()
    }
    answer = json.dumps({name: asdict(answered.get(name, NOT_FOUND)) for name in FACT_NAMES})
    exchange = Exchange(NOTE_ID, sent.text, answer, None, 0, 0, 0)
    recording = Recording("invented:1b", "5b1f", (exchange,))
    found_facts = find_facts(recording, NOTE_ID, Verification.NONE, sent, Sex.FEMALE)
    return evaluate(keep_literal_quotes(found_facts, text))


@pytest.mark.parametrize(
    ("criterion", "sentence", "facts", "expected"),
    [
        case(
            "a fact that the code does not recognize is accepted",
            Criterion.DIAGNOSIS,
            ABBREVIATED,
            ABBREVIATED_FACTS,
            ACCEPTED,
        ),
        case(
            "a value that discards is accepted too",
            Criterion.HBA1C,
            "HbA1c de control: 11,2 %.",
            {"hba1c": found("11,2 %", "HbA1c de control: 11,2 %")},
            DISCARDED,
        ),
        case(
            "a quote that is not in the note",
            Criterion.HBA1C,
            CONTROL_EXAM,
            {"hba1c": found("8,4 %", "HbA1c 8,4 %")},
            UNVERIFIED,
        ),
        case(
            "a number that is not in its quote",
            Criterion.HBA1C,
            CONTROL_EXAM,
            {"hba1c": found("8,4 %", "HbA1c de control")},
            UNVERIFIED,
        ),
        case(
            "a date that is not in its quote",
            Criterion.DIAGNOSIS,
            ABBREVIATED,
            ABBREVIATED_FACTS | {"diagnosis_date": found("2018", "DM2 diagnosticada")},
            UNVERIFIED,
        ),
        case(
            "a fact that the model doubts, with its quote in the note",
            Criterion.HBA1C,
            CONTROL_EXAM,
            {"hba1c": ExtractedFact("HbA1c de control: 8,4 %", FactStatus.UNCLEAR, "8,4 %")},
            DOUBTFUL,
        ),
        case(
            "a fact that the model did not find",
            Criterion.HBA1C,
            CONTROL_EXAM,
            {"hba1c": NOT_FOUND},
            MISSING,
        ),
    ],
)
def test_without_verification_only_the_quote_and_what_it_contains_are_checked(
    criterion, sentence, facts, expected
):
    evaluation = evaluate_unverified(criterion, sentence, facts)
    result = next(each for each in evaluation.criteria if each.criterion is criterion)
    assert (result.value, evaluation.outcome, result.unknown_reason) == expected
