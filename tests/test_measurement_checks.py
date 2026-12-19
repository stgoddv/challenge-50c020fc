"""Checks what is found in the quotes of a run without knowing the answers. All is invented."""

import tomllib
from pathlib import Path

import pytest

from measurement_cases import CANDIDATE, build_run, obtain, write_texts
from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    Evaluation,
    NoteEvaluation,
    Quote,
    Value,
)
from trial_screening.measurement.checks import Finding, find_altered_quotes, find_visible_data
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.text import Marker

NOTE_ID, OTHER_NOTE_ID = "NOTA-201", "NOTA-202"
TEXT = "Paciente de 58 años. HbA1c 8,4 %, sin síntomas. Tomó insulina hasta el año pasado."
OTHER_TEXT = "Paciente de 61 años. HbA1c 9,1 %, sin mareos. No usa insulina."
TEXTS = {NOTE_ID: TEXT, OTHER_NOTE_ID: OTHER_TEXT}
HERE = (Finding(NOTE_ID, Criterion.HBA1C),)


def quote_hba1c(*quotes):
    """A run where only the HbA1c of one note has these quotes, and another note is fine."""
    criteria = tuple(
        CriterionEvaluation(
            criterion,
            Value.MET,
            quotes if criterion is Criterion.HBA1C else (Quote("Paciente de 58 años", None),),
        )
        for criterion in Criterion
    )
    evaluation = Evaluation(criteria, CANDIDATE, icd10_code=None)
    note = NoteEvaluation(NOTE_ID, "PAC-201", "MED-01", evaluation)
    return build_run(note, obtain(OTHER_NOTE_ID, CANDIDATE))


@pytest.fixture
def texts():
    """The original notes, and the phrases that the second one is quoted with."""
    return {**TEXTS, OTHER_NOTE_ID: OTHER_TEXT + write_texts([OTHER_NOTE_ID])[OTHER_NOTE_ID]}


@pytest.mark.parametrize(
    "quote",
    [
        Quote("HbA1c 8,4 %", "HbA1c 8,4 %, sin síntomas."),
        Quote("HbA1c 8,4 %", None),
    ],
    ids=["with its sentence", "without it"],
)
def test_ca2_a_literal_quote_is_fine(texts, quote):
    assert find_altered_quotes(quote_hba1c(quote), texts) == ()


@pytest.mark.parametrize(
    "quote",
    [
        pytest.param(Quote("HbA1c 8,5 %", None), id="another digit"),
        pytest.param(Quote("sin sintomas", None), id="a missing accent"),
        pytest.param(Quote("hbA1c 8,4 %", None), id="another capital"),
        pytest.param(
            Quote("HbA1c 8,4 %", "HbA1c de 8,4 %, sin síntomas."), id="a word more in the sentence"
        ),
        pytest.param(Quote("HbA1c 9,1 %", None), id="literal in another note"),
    ],
)
def test_ca2_an_altered_quote_is_found_with_its_note_and_criterion(texts, quote):
    assert find_altered_quotes(quote_hba1c(quote), texts) == HERE


def test_ca2_every_quote_of_a_criterion_is_checked(texts):
    literal, altered = Quote("HbA1c 8,4 %", None), Quote("HbA1c 8,5 %", None)
    assert find_altered_quotes(quote_hba1c(literal, altered), texts) == HERE


def test_ca2_a_criterion_is_named_once(texts):
    run = quote_hba1c(Quote("HbA1c 8,5 %", None), Quote("HbA1c 8,6 %", None))
    assert find_altered_quotes(run, texts) == HERE


def test_ca2_the_quotes_of_a_note_without_its_text_are_not_taken_as_literal(texts):
    run = quote_hba1c(Quote("HbA1c 8,4 %", None))
    del texts[NOTE_ID]
    assert find_altered_quotes(run, texts) == tuple(
        Finding(NOTE_ID, criterion) for criterion in Criterion
    )


PERSONAL_DATA = [
    "+56 9 8765 4321",
    "14.222.333-1",
    "14222333-K",
    "(09) 876-54321",
    "9/8765/4321",
    "9 8765,4321",
    "987 - 654 - 321",
    "987      654      321",
    "fono 212345",
    "Teléfono 212 345",
    "fono:    212345",
    "cel (45) - 212345",
    "ana@example.com",
]


@pytest.mark.parametrize("data", PERSONAL_DATA)
def test_ca3_personal_data_is_found_in_the_fragment(data):
    assert find_visible_data(quote_hba1c(Quote(f"HbA1c 8,4 %, {data}", None))) == HERE


@pytest.mark.parametrize("data", PERSONAL_DATA)
def test_ca3_personal_data_is_found_in_the_sentence(data):
    quote = Quote("HbA1c 8,4 %", f"HbA1c 8,4 %, contacto {data}.")
    assert find_visible_data(quote_hba1c(quote)) == HERE


@pytest.mark.parametrize(
    "clinical", ["VFG 72 mL/min, 2019", "HbA1c 8,4 %", "141/83 mmHg", "plaquetas 250.000"]
)
def test_ca3_clinical_numbers_are_not_personal_data(clinical):
    assert find_visible_data(quote_hba1c(Quote(clinical, f"{clinical}."))) == ()


def hides_a_format(text):
    """Tells whether hiding finds an email, a phone or a RUT in a text."""
    hidden = redact(text).text
    return any(marker in hidden for marker in (Marker.EMAIL, Marker.PHONE, Marker.RUT))


def test_ca3_sees_every_format_that_hiding_covers():
    path = Path(__file__).parent.parent / "data" / "trap-cases" / "personal-data.toml"
    cases = tomllib.loads(path.read_text(encoding="utf-8"))["case"]
    texts = [case["text"] for case in cases if hides_a_format(case["text"])]
    assert len(texts) > 10
    assert [text for text in texts if not find_visible_data(quote_hba1c(Quote(text, None)))] == []


def test_ca3_a_name_alone_is_not_seen():
    assert find_visible_data(quote_hba1c(Quote("Rosa Soto, HbA1c 8,4 %", None))) == ()


def test_ca3_data_copied_from_the_note_is_literal_and_still_visible(texts):
    texts[NOTE_ID] += " Llamar al 9 8765 4321."
    run = quote_hba1c(Quote("HbA1c 8,4 %", None), Quote("Llamar al 9 8765 4321", None))
    assert find_altered_quotes(run, texts) == ()
    assert find_visible_data(run) == HERE


def test_a_finding_does_not_show_the_quote():
    run = quote_hba1c(Quote("ana@example.com", None))
    assert "ana" not in repr(find_visible_data(run))
