"""Reads the notes of a file, sets invalid rows apart and selects which ones to process."""

import csv
import io
import json
import re
import tomllib
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from pathlib import Path

from trial_screening.domain import Note, Sex, UnprocessedNote, UnprocessedReason

NOTE_ID = "nota_id"
PATIENT_ID = "paciente_id"
SEX_CODE = "sexo_biologico_codigo"
DOCTOR_ID = "medico_id"
TEXT = "texto"
REQUIRED_COLUMNS = (NOTE_ID, PATIENT_ID, SEX_CODE, DOCTOR_ID, TEXT)

OFFICIAL_NOTE_ID = re.compile(r"NOTA-[0-9]{3}")
OWN_NOTE_ID = re.compile(r"CASO-[0-9]{3}")
VALID_PATIENT_ID = re.compile(r"PAC-[0-9]{3}")
VALID_DOCTOR_ID = re.compile(r"MED-[0-9]{2}")

# Nobody sees them, and one in the middle of a phone or a name keeps it from being hidden. A control
# character can also change what the doctor sees on the screen.
HIDDEN_CATEGORIES = {"Cc", "Cf", "Mn"}
VISIBLE_CONTROLS = "\t\r\n"
# They look like a space and no pattern takes them for one: Hangul fillers and an empty Braille.
FALSE_SPACES = "\u115f\u1160\u3164\uffa0\u2800"

SEX_BY_CODE = {
    "1": Sex.MALE,
    "2": Sex.FEMALE,
    "3": Sex.INTERSEX,
    "93": Sex.NOT_REPORTED,
    "99": Sex.UNKNOWN,
}

type Row = Mapping[str, object]


class NoteSelection(StrEnum):
    """Which notes of the official file to process. There is no default, on purpose."""

    UNLABELED = "unlabeled"
    LABELED = "labeled"
    ALL = "all"


class NoteFileProblem(StrEnum):
    """Why a whole file cannot be read."""

    UNREADABLE = "unreadable"
    INVALID_FORMAT = "invalid_format"
    MISSING_COLUMN = "missing_column"
    REPEATED_NOTE = "repeated_note"
    REPEATED_PATIENT = "repeated_patient"
    NO_LABELS = "no_labels"
    LABEL_WITHOUT_NOTE = "label_without_note"
    INVALID_ANSWER = "invalid_answer"


class NoteFileError(Exception):
    """Stops the reading. It carries a fixed code, never a value or a path."""

    def __init__(self, problem: NoteFileProblem) -> None:
        """Uses the code as the whole message."""
        super().__init__(problem.value)
        self.problem = problem


@dataclass(frozen=True)
class NoteBatch:
    """The selected notes, and the rows that could not be read as a note."""

    notes: tuple[Note, ...]
    unprocessed: tuple[UnprocessedNote, ...]


def read_official_notes(notes_path: Path, labels_path: Path, selection: NoteSelection) -> NoteBatch:
    """Reads the official notes, selected by whether they have an official answer."""
    selection = NoteSelection(selection)
    rows = _read_csv_rows(notes_path)
    _reject_repeated(rows)
    labeled_ids = _read_labeled_ids(labels_path)
    if not labeled_ids <= {row[NOTE_ID] for row in rows}:
        raise NoteFileError(NoteFileProblem.LABEL_WITHOUT_NOTE)
    results = _read_rows(rows, OFFICIAL_NOTE_ID)
    return _group(result for result in results if _is_selected(result, selection, labeled_ids))


def read_own_notes(path: Path) -> NoteBatch:
    """Reads a whole TOML file of our own notes, ignoring their expected answers."""
    return _group(_read_rows(read_own_rows(path), OWN_NOTE_ID))


def read_own_rows(path: Path) -> list[Row]:
    """Returns every note of a TOML file as it is written, with its expected answer."""
    try:
        rows = tomllib.loads(_read_text(path)).get("note")
    except tomllib.TOMLDecodeError:
        raise NoteFileError(NoteFileProblem.INVALID_FORMAT) from None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise NoteFileError(NoteFileProblem.INVALID_FORMAT)
    _reject_repeated(rows)
    return rows


def compute_fingerprint(texts: Mapping[str, str]) -> str:
    """Returns a fingerprint that changes with any note id or text, but not with their order."""
    return sha256(json.dumps(sorted(texts.items())).encode()).hexdigest()


def read_csv_records(path: Path) -> tuple[list[str], list[list[str]]]:
    """Returns the header and the records of a CSV file, without its blank lines."""
    lines = io.StringIO(_read_text(path), newline="")
    try:
        # Strict, because an unclosed quote would silently swallow the notes that follow.
        records = [record for record in csv.reader(lines, strict=True) if record]
    except csv.Error:
        raise NoteFileError(NoteFileProblem.INVALID_FORMAT) from None
    if not records:
        raise NoteFileError(NoteFileProblem.INVALID_FORMAT)
    return records[0], records[1:]


def _read_text(path: Path) -> str:
    """Returns the content of a file, with its line breaks as they are."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            return file.read()
    except (OSError, UnicodeDecodeError):
        # The original error repeats the path or the bytes of the notes.
        raise NoteFileError(NoteFileProblem.UNREADABLE) from None


def _read_csv_rows(path: Path) -> list[Row]:
    """Returns each record by column. One with the wrong length keeps only its id."""
    header, records = read_csv_records(path)
    if not set(REQUIRED_COLUMNS) <= set(header):
        raise NoteFileError(NoteFileProblem.MISSING_COLUMN)
    rows = []
    for record in records:
        row = dict(zip(header, record, strict=False))
        if len(record) != len(header):
            # Its values may be under another column.
            row = {NOTE_ID: row.get(NOTE_ID)}
        rows.append(row)
    return rows


def _read_labeled_ids(path: Path) -> set[str]:
    """Returns the note ids of the official answers. Nothing else leaves this function."""
    header, records = read_csv_records(path)
    if NOTE_ID not in header:
        raise NoteFileError(NoteFileProblem.MISSING_COLUMN)
    if any(len(record) != len(header) for record in records):
        # Its note id may be missing or under another column.
        raise NoteFileError(NoteFileProblem.INVALID_FORMAT)
    position = header.index(NOTE_ID)
    ids = {record[position] for record in records}
    if not ids:
        # Without ids, every labeled note would pass as unlabeled.
        raise NoteFileError(NoteFileProblem.NO_LABELS)
    return ids


def _reject_repeated(rows: Sequence[Row]) -> None:
    """Stops if two rows share a note or a patient: choosing one is a clinical decision."""
    for column, problem in (
        (NOTE_ID, NoteFileProblem.REPEATED_NOTE),
        (PATIENT_ID, NoteFileProblem.REPEATED_PATIENT),
    ):
        values = [value for row in rows if isinstance(value := row.get(column), str) and value]
        if len(values) != len(set(values)):
            raise NoteFileError(problem)


def _read_rows(rows: Sequence[Row], valid_note_id: re.Pattern) -> list[Note | UnprocessedNote]:
    """Reads every row, numbered from 1 without counting the header."""
    return [_read_row(number, row, valid_note_id) for number, row in enumerate(rows, start=1)]


def _read_row(row_number: int, row: Row, valid_note_id: re.Pattern) -> Note | UnprocessedNote:
    """Turns a row into a note, or sets it apart if any of its values is not valid."""
    note_id, patient_id, sex_code, doctor_id, text = (row.get(name) for name in REQUIRED_COLUMNS)
    has_valid_id = _matches(valid_note_id, note_id)
    if (
        has_valid_id
        and _matches(VALID_PATIENT_ID, patient_id)
        and _matches(VALID_DOCTOR_ID, doctor_id)
        and isinstance(sex_code, str)
        and sex_code in SEX_BY_CODE
        and _is_readable(text)
    ):
        return Note(row_number, note_id, patient_id, SEX_BY_CODE[sex_code], doctor_id, text)
    reason = UnprocessedReason.MALFORMED_ROW
    return UnprocessedNote(row_number, note_id if has_valid_id else None, reason)


def _matches(pattern: re.Pattern, value: object) -> bool:
    """Tells whether a value is a text with exactly this form."""
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _is_readable(text: object) -> bool:
    """Tells whether there is a text where every character can be seen for what it is."""
    # An accent stored apart would split a name in two, and part of it would not be hidden.
    return (
        isinstance(text, str)
        and bool(text.strip())
        and unicodedata.is_normalized("NFC", text)
        and not any(map(_is_hidden, text))
    )


def _is_hidden(character: str) -> bool:
    """Tells whether a character is not seen, or looks like a space without being one."""
    if character in VISIBLE_CONTROLS:
        return False
    return character in FALSE_SPACES or unicodedata.category(character) in HIDDEN_CATEGORIES


def _is_selected(
    result: Note | UnprocessedNote, selection: NoteSelection, labeled_ids: set[str]
) -> bool:
    """Tells whether to process a row. One without a valid id is always reported."""
    if selection is NoteSelection.ALL or result.note_id is None:
        return True
    return (result.note_id in labeled_ids) == (selection is NoteSelection.LABELED)


def _group(results: Iterable[Note | UnprocessedNote]) -> NoteBatch:
    """Separates the notes from the rows that were set apart."""
    notes, unprocessed = [], []
    for result in results:
        (notes if isinstance(result, Note) else unprocessed).append(result)
    return NoteBatch(tuple(notes), tuple(unprocessed))
