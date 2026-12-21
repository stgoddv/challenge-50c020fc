"""Saves runs and alerts in a SQLite database and reads them back, never the text of a note."""

import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from trial_screening.domain import (
    Alert,
    AlertResponse,
    Criterion,
    CriterionEvaluation,
    DoctorResponse,
    Evaluation,
    Evaluator,
    MissingPart,
    NotApplicableReason,
    NoteEvaluation,
    Outcome,
    Quote,
    Run,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
    Verification,
)

# A CHECK that gives NULL passes: that is why some conditions use IS instead of =.
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    evaluator TEXT NOT NULL CHECK (evaluator IN ('assistant', 'keyword_rule')),
    source_file TEXT NOT NULL CHECK (source_file <> ''),
    notes_fingerprint TEXT NOT NULL CHECK (notes_fingerprint <> ''),
    started_at TEXT NOT NULL,
    version TEXT NOT NULL CHECK (version <> ''),
    model TEXT CHECK (model <> ''),
    recording_file TEXT CHECK (recording_file <> ''),
    verification TEXT CHECK (verification IN ('none', 'code', 'second-round')),
    CHECK ((evaluator = 'assistant') = (model IS NOT NULL)),
    CHECK ((evaluator = 'assistant') = (recording_file IS NOT NULL)),
    CHECK ((evaluator = 'assistant') = (verification IS NOT NULL))
) STRICT;

CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES runs (id),
    note_id TEXT NOT NULL,
    patient_id TEXT NOT NULL,
    doctor_id TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('candidate', 'not_candidate', 'review')),
    icd10_code TEXT CHECK (icd10_code = 'E11'),
    UNIQUE (run_id, note_id),
    UNIQUE (run_id, patient_id)
) STRICT;

CREATE TABLE IF NOT EXISTS criterion_evaluations (
    id INTEGER PRIMARY KEY,
    evaluation_id INTEGER NOT NULL REFERENCES evaluations (id),
    criterion TEXT NOT NULL CHECK (
        criterion IN ('age', 'diagnosis', 'hba1c', 'pregnancy', 'renal', 'insulin', 'other_study')
    ),
    value TEXT NOT NULL CHECK (value IN ('met', 'not_met', 'unknown', 'not_applicable')),
    unknown_reason TEXT CHECK (
        unknown_reason IN ('missing', 'doubtful', 'incomplete', 'unverified')
    ),
    missing_part TEXT CHECK (
        missing_part IN ('exact_date', 'diabetes_type', 'diagnosis_date', 'study_date')
    ),
    not_applicable_reason TEXT CHECK (not_applicable_reason IN ('male', 'over_age_limit')),
    UNIQUE (evaluation_id, criterion),
    CHECK ((value = 'unknown') = (unknown_reason IS NOT NULL)),
    CHECK ((unknown_reason IS 'incomplete') = (missing_part IS NOT NULL)),
    CHECK ((value = 'not_applicable') = (not_applicable_reason IS NOT NULL)),
    CHECK (value <> 'not_applicable' OR criterion = 'pregnancy')
) STRICT;

CREATE TABLE IF NOT EXISTS quotes (
    id INTEGER PRIMARY KEY,
    criterion_evaluation_id INTEGER NOT NULL REFERENCES criterion_evaluations (id),
    fragment TEXT NOT NULL CHECK (trim(fragment) <> ''),
    full_sentence TEXT CHECK (trim(full_sentence) <> '')
) STRICT;

CREATE TABLE IF NOT EXISTS unprocessed_notes (
    id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES runs (id),
    row_number INTEGER NOT NULL CHECK (row_number >= 1),
    note_id TEXT,
    reason TEXT NOT NULL CHECK (
        reason IN (
            'malformed_row', 'possible_personal_data', 'no_model_answer', 'invalid_model_answer',
            'internal_error'
        )
    ),
    UNIQUE (run_id, row_number),
    UNIQUE (run_id, note_id)
) STRICT;

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY,
    evaluation_id INTEGER NOT NULL UNIQUE REFERENCES evaluations (id),
    body TEXT NOT NULL CHECK (trim(body) <> ''),
    created_at TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS alert_responses (
    id INTEGER PRIMARY KEY,
    alert_id INTEGER NOT NULL REFERENCES alerts (id),
    response TEXT NOT NULL CHECK (response IN ('seen', 'accepted', 'dismissed')),
    created_at TEXT NOT NULL
) STRICT;
"""

# Before this column, the assistant always verified with the code.
ADD_VERIFICATION = """
BEGIN IMMEDIATE;
ALTER TABLE runs ADD COLUMN verification TEXT
    CHECK (verification IN ('none', 'code', 'second-round'));
UPDATE runs SET verification = 'code' WHERE evaluator = 'assistant';
COMMIT;
"""

LIST_RUNS = """
SELECT runs.*,
    (SELECT count(*) FROM evaluations WHERE run_id = runs.id)
    + (SELECT count(*) FROM unprocessed_notes WHERE run_id = runs.id) AS note_count
FROM runs ORDER BY id
"""

# Without an evaluation or an alert for the patient they give NULL, and the table rejects it.
INSERT_ALERT = """
INSERT INTO alerts (evaluation_id, body, created_at)
VALUES ((SELECT id FROM evaluations WHERE run_id = ? AND patient_id = ?), ?, ?)
"""
INSERT_RESPONSE = """
INSERT INTO alert_responses (alert_id, response, created_at)
VALUES (
    (
        SELECT alerts.id FROM alerts JOIN evaluations ON evaluations.id = evaluation_id
        WHERE run_id = ? AND patient_id = ?
    ),
    ?, ?
)
"""
SELECT_ALERTS = """
SELECT alerts.*, patient_id FROM alerts JOIN evaluations ON evaluations.id = evaluation_id
WHERE run_id = ? ORDER BY evaluation_id
"""


class StorageError(Exception):
    """The database could not be used. It never carries the original message."""

    def __init__(self) -> None:
        """Uses a fixed code as the whole message."""
        super().__init__("storage_error")


@dataclass(frozen=True)
class SavedRun:
    """What identifies a saved run, to choose one."""

    run_id: int
    evaluator: Evaluator
    source_file: str
    started_at: datetime
    note_count: int
    verification: Verification | None = None

    @property
    def is_for_doctors(self) -> bool:
        """Whether its results may reach a doctor, as in the whole run."""
        return self.verification not in (None, Verification.NONE)


def save_run(database: Path, run: Run) -> int:
    """Saves a whole run or nothing of it, and returns its number."""
    with _hide_error_details():
        database.parent.mkdir(parents=True, exist_ok=True)
        with closing(_connect(database)) as connection:
            _prepare_tables(connection)
            with connection:
                return _insert_run(connection, run)


def load_run(database: Path, run_id: int) -> Run | None:
    """Returns a run as it was saved, or None if there is no run with that number."""
    with _open_existing(database) as connection:
        return _read_run(connection, run_id)


def list_runs(database: Path) -> tuple[SavedRun, ...]:
    """Returns the saved runs, the oldest first. Without a database there is none."""
    if not database.is_file():
        return ()
    with _open_existing(database) as connection:
        rows = connection.execute(LIST_RUNS).fetchall()
        return tuple(
            SavedRun(
                run_id=row["id"],
                evaluator=Evaluator(row["evaluator"]),
                source_file=row["source_file"],
                started_at=datetime.fromisoformat(row["started_at"]),
                note_count=row["note_count"],
                verification=_read_optional(Verification, row["verification"]),
            )
            for row in rows
        )


def save_alerts(
    database: Path, run_id: int, bodies: Mapping[str, str], created_at: datetime
) -> None:
    """Saves the text of the alert of each patient of a run, all of them or none."""
    with _open_existing(database) as connection, connection:
        for patient_id, body in bodies.items():
            connection.execute(INSERT_ALERT, (run_id, patient_id, body, _write_utc(created_at)))


def load_alerts(database: Path, run_id: int) -> tuple[Alert, ...]:
    """Returns the alerts of a run with their responses, in the order of its notes."""
    with _open_existing(database) as connection:
        rows = connection.execute(SELECT_ALERTS, (run_id,)).fetchall()
        return tuple(_read_alert(connection, row) for row in rows)


def save_response(database: Path, run_id: int, patient_id: str, response: AlertResponse) -> None:
    """Adds a response to the alert of a patient, after the ones it already has."""
    with _open_existing(database) as connection, connection:
        date = _write_utc(response.created_at)
        connection.execute(INSERT_RESPONSE, (run_id, patient_id, response.response, date))


@contextmanager
def _open_existing(database: Path) -> Iterator[sqlite3.Connection]:
    """Opens a database that must be there already, and hides the details of any failure."""
    if not database.is_file():
        # Connecting would create an empty database.
        raise StorageError
    with _hide_error_details(), closing(_connect(database)) as connection:
        _prepare_tables(connection)
        yield connection


def _prepare_tables(connection: sqlite3.Connection) -> None:
    """Creates what is missing: the database may be new, or from before a table or a column."""
    connection.executescript(SCHEMA)
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(runs)")}
    if "verification" not in columns:
        connection.executescript(ADD_VERIFICATION)


@contextmanager
def _hide_error_details() -> Iterator[None]:
    """Replaces any failure by one with a fixed code."""
    try:
        yield
    except (sqlite3.Error, OSError, ValueError, IndexError):
        # A database of an earlier version may not have a column, and that is an IndexError.
        # The original error may repeat the path or a saved value.
        raise StorageError from None


def _connect(database: Path) -> sqlite3.Connection:
    """Opens a connection that checks the relations and gives the columns by name."""
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    # SQLite does not check them by default, and ignores this inside a transaction.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _write_utc(date: datetime) -> str:
    """Returns the text that a column keeps for a date."""
    return date.astimezone(UTC).isoformat()


def _insert(connection: sqlite3.Connection, table: str, **values: str | int | None) -> int:
    """Inserts a row and returns its id. The table and the columns are names from this module."""
    columns = ", ".join(values)
    marks = ", ".join("?" * len(values))
    statement = f"INSERT INTO {table} ({columns}) VALUES ({marks})"
    return connection.execute(statement, tuple(values.values())).lastrowid


def _insert_run(connection: sqlite3.Connection, run: Run) -> int:
    """Inserts a run with all its notes."""
    run_id = _insert(
        connection,
        "runs",
        evaluator=run.evaluator,
        source_file=run.source_file,
        notes_fingerprint=run.notes_fingerprint,
        started_at=_write_utc(run.started_at),
        version=run.version,
        model=run.model,
        recording_file=run.recording_file,
        verification=run.verification,
    )
    for evaluation in run.evaluations:
        _insert_evaluation(connection, run_id, evaluation)
    for note in run.unprocessed:
        _insert(
            connection,
            "unprocessed_notes",
            run_id=run_id,
            row_number=note.row_number,
            note_id=note.note_id,
            reason=note.reason,
        )
    return run_id


def _insert_evaluation(connection: sqlite3.Connection, run_id: int, note: NoteEvaluation) -> None:
    """Inserts the result of a note with its criteria."""
    evaluation_id = _insert(
        connection,
        "evaluations",
        run_id=run_id,
        note_id=note.note_id,
        patient_id=note.patient_id,
        doctor_id=note.doctor_id,
        outcome=note.evaluation.outcome,
        icd10_code=note.evaluation.icd10_code,
    )
    for criterion in note.evaluation.criteria:
        _insert_criterion(connection, evaluation_id, criterion)


def _insert_criterion(
    connection: sqlite3.Connection, evaluation_id: int, evaluation: CriterionEvaluation
) -> None:
    """Inserts the value of a criterion with its quotes."""
    criterion_evaluation_id = _insert(
        connection,
        "criterion_evaluations",
        evaluation_id=evaluation_id,
        criterion=evaluation.criterion,
        value=evaluation.value,
        unknown_reason=evaluation.unknown_reason,
        missing_part=evaluation.missing_part,
        not_applicable_reason=evaluation.not_applicable_reason,
    )
    for quote in evaluation.quotes:
        _insert(
            connection,
            "quotes",
            criterion_evaluation_id=criterion_evaluation_id,
            fragment=quote.fragment,
            full_sentence=quote.full_sentence,
        )


def _read_run(connection: sqlite3.Connection, run_id: int) -> Run | None:
    """Reads a run with all its notes, in the order they were saved."""
    run = connection.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        return None
    evaluations = connection.execute(
        "SELECT * FROM evaluations WHERE run_id = ? ORDER BY id", (run_id,)
    )
    unprocessed = connection.execute(
        "SELECT * FROM unprocessed_notes WHERE run_id = ? ORDER BY id", (run_id,)
    )
    return Run(
        evaluator=Evaluator(run["evaluator"]),
        source_file=run["source_file"],
        notes_fingerprint=run["notes_fingerprint"],
        started_at=datetime.fromisoformat(run["started_at"]),
        version=run["version"],
        model=run["model"],
        recording_file=run["recording_file"],
        verification=_read_optional(Verification, run["verification"]),
        evaluations=tuple(_read_evaluation(connection, row) for row in evaluations),
        unprocessed=tuple(
            UnprocessedNote(row["row_number"], row["note_id"], UnprocessedReason(row["reason"]))
            for row in unprocessed
        ),
    )


def _read_evaluation(connection: sqlite3.Connection, row: sqlite3.Row) -> NoteEvaluation:
    """Reads the criteria of an evaluation and puts its result together."""
    criteria = connection.execute(
        "SELECT * FROM criterion_evaluations WHERE evaluation_id = ? ORDER BY id", (row["id"],)
    )
    return NoteEvaluation(
        note_id=row["note_id"],
        patient_id=row["patient_id"],
        doctor_id=row["doctor_id"],
        evaluation=Evaluation(
            criteria=tuple(_read_criterion(connection, criterion) for criterion in criteria),
            outcome=Outcome(row["outcome"]),
            icd10_code=row["icd10_code"],
        ),
    )


def _read_criterion(connection: sqlite3.Connection, row: sqlite3.Row) -> CriterionEvaluation:
    """Reads the quotes of a criterion and puts its evaluation together."""
    quotes = connection.execute(
        "SELECT * FROM quotes WHERE criterion_evaluation_id = ? ORDER BY id", (row["id"],)
    )
    return CriterionEvaluation(
        criterion=Criterion(row["criterion"]),
        value=Value(row["value"]),
        quotes=tuple(Quote(quote["fragment"], quote["full_sentence"]) for quote in quotes),
        unknown_reason=_read_optional(UnknownReason, row["unknown_reason"]),
        missing_part=_read_optional(MissingPart, row["missing_part"]),
        not_applicable_reason=_read_optional(NotApplicableReason, row["not_applicable_reason"]),
    )


def _read_alert(connection: sqlite3.Connection, row: sqlite3.Row) -> Alert:
    """Reads the responses to an alert, in the order they were registered."""
    responses = connection.execute(
        "SELECT * FROM alert_responses WHERE alert_id = ? ORDER BY id", (row["id"],)
    )
    return Alert(
        patient_id=row["patient_id"],
        body=row["body"],
        created_at=datetime.fromisoformat(row["created_at"]),
        responses=tuple(
            AlertResponse(
                DoctorResponse(each["response"]), datetime.fromisoformat(each["created_at"])
            )
            for each in responses
        ),
    )


def _read_optional[Member: StrEnum](kind: type[Member], value: str | None) -> Member | None:
    """Turns a column that may be empty into its value."""
    return None if value is None else kind(value)
