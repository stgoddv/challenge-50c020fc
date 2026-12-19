"""Checks the verification with whole notes, and answers made from what the keyword rule reads.

It tells whether the second reader understands how the notes are written, not whether a model
does. Only counts and our own codes are compared, so that a failure does not show a note.
"""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import fields, replace
from datetime import date
from decimal import Decimal

import pytest

from test_screening import ADJUSTMENT_PATH, DATA, read_adjustment, read_unlabeled
from trial_screening import keyword_rule
from trial_screening.assistant.extraction import (
    CHOICES,
    ExtractedFact,
    Extraction,
    FactStatus,
)
from trial_screening.assistant.verification import verify
from trial_screening.domain import (
    Criterion,
    DateRange,
    Diagnosis,
    Evaluation,
    NoReading,
    Note,
    NoteFacts,
    RenalStatement,
    StudyParticipation,
    Value,
)
from trial_screening.eligibility import evaluate
from trial_screening.measurement.answers import Answers, read_csv_answers, read_own_answers
from trial_screening.notes.quotes import keep_literal_quotes
from trial_screening.notes.values import MONTH_NUMBERS
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText

UNLABELED_ANSWERS = DATA / "expected" / "unlabeled-notes.csv"
NOT_FOUND = ExtractedFact("", FactStatus.NOT_FOUND, "")
MONTH_NAMES = {number: name for name, number in MONTH_NUMBERS.items()}
NUMBERS = ("28", "39 años", "11,2 %")
DATES = ("2010", "marzo de 2026", "2026")


def write_value(content: object) -> str:
    """Writes a number, a period or a word as a model would copy it."""
    if isinstance(content, Decimal):
        return str(content).replace(".", ",")
    if isinstance(content, DateRange):
        return write_period(content.earliest, content.latest)
    return str(content)


def write_period(first: date, last: date) -> str:
    same_month = first.month == last.month
    return f"{MONTH_NAMES[first.month]} de {first.year}" if same_month else str(first.year)


def answer_like_the_rule(facts: NoteFacts) -> dict[str, ExtractedFact]:
    """Returns the nine facts that a model would give if it read the same as the keyword rule."""
    answer = {each.name: NOT_FOUND for each in fields(Extraction)}
    for criterion in Criterion:
        readings = getattr(facts, criterion)
        if isinstance(readings, NoReading):
            continue
        mention = readings.mentions[readings.reported]
        for name, content in name_facts(criterion, mention.content):
            answer[name] = ExtractedFact(
                mention.quotes[0].fragment, FactStatus.FOUND, write_value(content)
            )
    return answer


def name_facts(criterion: Criterion, content: object) -> Iterator[tuple[str, object]]:
    """Splits what the rule reads into the facts that a model is asked for."""
    if isinstance(content, Diagnosis):
        yield "diabetes_type", content.type
    elif isinstance(content, StudyParticipation):
        yield "other_study", content.status
    else:
        yield criterion.value, content
        return
    if isinstance(content.date, DateRange):
        yield "diagnosis_date" if criterion is Criterion.DIAGNOSIS else "study_date", content.date


def evaluate_answer(note: Note, text: AuthorizedText, answer: Mapping) -> Evaluation:
    facts = verify(Extraction(**answer), text, note.sex)
    return evaluate(keep_literal_quotes(facts, note.text))


def read_with_the_rule(note: Note) -> tuple[AuthorizedText, NoteFacts]:
    text = AuthorizedText(redact(note.text))
    return text, keyword_rule.find_facts(text, note.sex)


def find_differences(notes: Iterable[Note], expected: Answers) -> set[tuple[str, str]]:
    """Returns the note and the name of each answer that is not the expected one."""
    differences = set()
    for note in notes:
        text, facts = read_with_the_rule(note)
        evaluation = evaluate_answer(note, text, answer_like_the_rule(facts))
        right = expected[note.note_id]
        if evaluation.outcome is not right.outcome:
            differences.add((note.note_id, "outcome"))
        differences |= {
            (note.note_id, each.criterion.value)
            for each in evaluation.criteria
            if each.value is not right.values[each.criterion]
        }
    return differences


def test_the_second_reader_understands_every_unlabeled_note():
    notes = read_unlabeled().notes
    differences = find_differences(notes, read_csv_answers(UNLABELED_ANSWERS))
    assert (len(notes), len(differences)) == (30, 0)


def test_only_an_answer_that_was_already_wrong_differs_in_the_adjustment_notes():
    assert find_differences(read_adjustment().notes, read_own_answers(ADJUSTMENT_PATH)) == {
        ("CASO-004", "insulin"),
        ("CASO-004", "outcome"),
        ("CASO-011", "insulin"),
        ("CASO-011", "outcome"),
    }


def alter(name: str, fact: ExtractedFact) -> Iterator[ExtractedFact]:
    """Changes the value, or one letter of the fragment."""
    if fact.status is not FactStatus.FOUND:
        return
    if name in CHOICES:
        values = tuple(CHOICES[name])
    elif name.endswith("_date"):
        values = DATES
    else:
        values = (*NUMBERS, *RenalStatement) if name == "renal" else NUMBERS
    for value in values:
        if value != fact.value:
            yield replace(fact, value=str(value))
    middle = len(fact.fragment) // 2
    yield replace(fact, fragment=f"{fact.fragment[:middle]}x{fact.fragment[middle + 1 :]}")


@pytest.mark.parametrize("read", [read_unlabeled, read_adjustment])
def test_r5_an_altered_answer_never_leads_to_another_value(read):
    altered = wrong = 0
    for note in read().notes:
        text, facts = read_with_the_rule(note)
        answer = answer_like_the_rule(facts)
        original = evaluate_answer(note, text, answer).criteria
        for name, fact in answer.items():
            for other in alter(name, fact):
                changed = evaluate_answer(note, text, answer | {name: other}).criteria
                altered += 1
                wrong += any(
                    after.value not in (before.value, Value.UNKNOWN)
                    for before, after in zip(original, changed, strict=True)
                )
    assert altered > 300
    assert wrong == 0
