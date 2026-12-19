"""Reads the expected answers. No other module does."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from trial_screening.domain import Criterion, Outcome, Value
from trial_screening.notes.reading import (
    NOTE_ID,
    OFFICIAL_NOTE_ID,
    OWN_NOTE_ID,
    NoteFileError,
    NoteFileProblem,
    Row,
    read_csv_records,
    read_own_rows,
)
from trial_screening.study.wording import CRITERION_BY_WORD, OUTCOME_BY_WORD, VALUE_BY_WORD

OUTCOME = "resultado"
EXPECTED = "expected"


@dataclass(frozen=True)
class ExpectedAnswer:
    """The right outcome of a note, and the right value of its seven criteria."""

    outcome: Outcome
    values: Mapping[Criterion, Value]


# By note id.
type Answers = Mapping[str, ExpectedAnswer]


def read_csv_answers(path: Path) -> Answers:
    """Reads the answers of a CSV file with the columns of the official one, in any order."""
    header, records = read_csv_records(path)
    if any(len(record) != len(header) for record in records):
        # Its values may be under another column.
        raise NoteFileError(NoteFileProblem.INVALID_ANSWER)
    rows = [dict(zip(header, record, strict=True)) for record in records]
    return _read_answers([(row.get(NOTE_ID), row) for row in rows])


def read_own_answers(path: Path) -> Answers:
    """Reads the answers written next to our own notes."""
    return _read_answers([(row.get(NOTE_ID), row.get(EXPECTED)) for row in read_own_rows(path)])


def _read_answers(rows: Sequence[tuple[object, object]]) -> Answers:
    """Puts together the answers of a file, from each note id and its words."""
    answers = {}
    for note_id, words in rows:
        if not _is_note_id(note_id) or not isinstance(words, dict):
            raise NoteFileError(NoteFileProblem.INVALID_ANSWER)
        if note_id in answers:
            raise NoteFileError(NoteFileProblem.REPEATED_NOTE)
        answers[note_id] = _read_answer(words)
    return answers


def _is_note_id(value: object) -> bool:
    """Tells whether a value is a note id. The report shows it, so it cannot be any other text."""
    return isinstance(value, str) and any(
        pattern.fullmatch(value) for pattern in (OFFICIAL_NOTE_ID, OWN_NOTE_ID)
    )


def _read_answer(words: Row) -> ExpectedAnswer:
    """Translates an answer. It does not check that the outcome follows from the values."""
    values = {
        criterion: _translate(words.get(name), VALUE_BY_WORD)
        for name, criterion in CRITERION_BY_WORD.items()
    }
    if any(
        value is Value.NOT_APPLICABLE and criterion is not Criterion.PREGNANCY
        for criterion, value in values.items()
    ):
        raise NoteFileError(NoteFileProblem.INVALID_ANSWER)
    return ExpectedAnswer(_translate(words.get(OUTCOME), OUTCOME_BY_WORD), values)


def _translate[Meaning](word: object, meanings: Mapping[str, Meaning]) -> Meaning:
    """Returns what an official word means. Any other word stops the reading."""
    if not isinstance(word, str) or word not in meanings:
        raise NoteFileError(NoteFileProblem.INVALID_ANSWER)
    return meanings[word]
