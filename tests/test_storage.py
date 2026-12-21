"""Checks what the database keeps, what it rejects and how it fails. All the data is invented."""

import re
import sqlite3
import traceback
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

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
from trial_screening.storage import (
    SavedRun,
    StorageError,
    list_runs,
    load_alerts,
    load_run,
    save_alerts,
    save_response,
    save_run,
)

PERSONAL_DATA = "Rosa Soto"
BODY = "PAC-812 podría calificar. Confirmar, es dudoso: edad («año 61»)."
ALERT_DATE = datetime(2026, 12, 19, 16, 0, tzinfo=UTC)


def quote(fragment):
    """The quote of a fragment whose sentence has nothing to hide."""
    return Quote(fragment, f"{fragment}.")


def answer(criterion, value, *quotes):
    return CriterionEvaluation(criterion, value, quotes)


def unknown(criterion, reason, *quotes, part=None):
    return CriterionEvaluation(criterion, Value.UNKNOWN, quotes, reason, part)


def not_applicable(reason):
    return CriterionEvaluation(
        Criterion.PREGNANCY, Value.NOT_APPLICABLE, not_applicable_reason=reason
    )


DISCARDED = Evaluation(
    criteria=(
        answer(Criterion.AGE, Value.MET, quote("Señor de 58 años")),
        answer(Criterion.DIAGNOSIS, Value.MET, quote("diabetes tipo 2 diagnosticada en 2015")),
        unknown(
            Criterion.HBA1C,
            UnknownReason.DOUBTFUL,
            quote("HbA1c 11,2 % en marzo"),
            quote("HbA1c 8,9 % en noviembre"),
        ),
        not_applicable(NotApplicableReason.MALE),
        unknown(Criterion.RENAL, UnknownReason.MISSING),
        answer(Criterion.INSULIN, Value.MET, Quote("usa insulina", None)),
        unknown(
            Criterion.OTHER_STUDY,
            UnknownReason.INCOMPLETE,
            quote("Participó en un estudio que terminó en junio de 2026"),
            part=MissingPart.EXACT_DATE,
        ),
    ),
    outcome=Outcome.NOT_CANDIDATE,
    icd10_code="E11",
)
TO_REVIEW = Evaluation(
    criteria=(
        answer(Criterion.AGE, Value.MET, quote("Mujer de 61 años")),
        unknown(
            Criterion.DIAGNOSIS,
            UnknownReason.INCOMPLETE,
            quote("diabetes desde 2018"),
            part=MissingPart.DIABETES_TYPE,
        ),
        unknown(Criterion.HBA1C, UnknownReason.UNVERIFIED),
        not_applicable(NotApplicableReason.OVER_AGE_LIMIT),
        answer(Criterion.RENAL, Value.NOT_MET, quote("VFG estimada 72 mL/min")),
        answer(Criterion.INSULIN, Value.NOT_MET, quote("No usa insulina")),
        unknown(
            Criterion.OTHER_STUDY,
            UnknownReason.INCOMPLETE,
            quote("Participó en un estudio"),
            part=MissingPart.STUDY_DATE,
        ),
    ),
    outcome=Outcome.REVIEW,
    icd10_code=None,
)
RUN = Run(
    evaluator=Evaluator.KEYWORD_RULE,
    source_file="data/niñez/notas.csv",
    notes_fingerprint="5c1e",
    started_at=datetime(2026, 12, 19, 15, 30, 12, 345678, tzinfo=UTC),
    version="3f7a",
    evaluations=(
        NoteEvaluation("NOTA-202", "PAC-811", "MED-41", DISCARDED),
        NoteEvaluation("NOTA-201", "PAC-812", "MED-42", TO_REVIEW),
    ),
    unprocessed=(
        UnprocessedNote(9, None, UnprocessedReason.MALFORMED_ROW),
        UnprocessedNote(4, "NOTA-204", UnprocessedReason.POSSIBLE_PERSONAL_DATA),
        UnprocessedNote(5, "NOTA-205", UnprocessedReason.INTERNAL_ERROR),
    ),
)

ASSISTANT_RUN = replace(
    RUN,
    evaluator=Evaluator.ASSISTANT,
    model="gemma4:e4b@c6eb396dbd59",
    recording_file="data/recorded/20261219-153012.json",
    verification=Verification.CODE,
)


@pytest.fixture
def database(tmp_path):
    """The path of a database that does not exist yet, in a folder that does not either."""
    return tmp_path / "output" / "results.db"


def execute(database, statement):
    """Runs one statement on the file, as someone outside the program would."""
    with closing(sqlite3.connect(database)) as connection, connection:
        return connection.execute(statement).fetchall()


def run_with(evaluation):
    """A run whose only note has this evaluation."""
    return replace(RUN, evaluations=(NoteEvaluation("NOTA-203", "PAC-813", "MED-43", evaluation),))


def run_with_criterion(changed):
    """A run whose only note has this answer for one criterion."""
    criteria = tuple(
        changed if each.criterion is changed.criterion else each for each in TO_REVIEW.criteria
    )
    return run_with(replace(TO_REVIEW, criteria=criteria))


def test_a_run_is_read_exactly_as_it_was_saved(database):
    assert load_run(database, save_run(database, RUN)) == RUN


def test_each_code_returns_in_its_own_field(database):
    first = load_run(database, save_run(database, RUN)).evaluations[0]

    assert (first.note_id, first.patient_id, first.doctor_id) == ("NOTA-202", "PAC-811", "MED-41")


def test_the_start_is_saved_in_utc(database):
    started_at = datetime(2026, 12, 19, 22, 0, tzinfo=timezone(timedelta(hours=-3)))

    save_run(database, replace(RUN, started_at=started_at))

    assert execute(database, "SELECT started_at FROM runs") == [("2026-12-20T01:00:00+00:00",)]


def test_a_run_does_not_change_the_previous_ones(database):
    other = replace(RUN, version="9b1c", evaluations=RUN.evaluations[:1], unprocessed=())

    first_id, second_id = save_run(database, RUN), save_run(database, other)

    assert first_id != second_id
    assert load_run(database, first_id) == RUN
    assert load_run(database, second_id) == other


def test_the_saved_runs_are_listed_with_all_their_notes(database):
    other = replace(RUN, source_file="own.toml", evaluations=RUN.evaluations[:1], unprocessed=())
    first_id, second_id = save_run(database, RUN), save_run(database, other)

    evaluator, started_at = RUN.evaluator, RUN.started_at
    assert list_runs(database) == (
        SavedRun(first_id, evaluator, "data/niñez/notas.csv", started_at, note_count=5),
        SavedRun(second_id, evaluator, "own.toml", started_at, note_count=1),
    )


def test_listing_the_runs_does_not_create_a_database(database):
    assert list_runs(database) == ()
    assert not database.exists()


def test_a_run_without_notes_is_saved(database):
    empty = replace(RUN, evaluations=(), unprocessed=())

    assert load_run(database, save_run(database, empty)) == empty


def unknown_by(reason):
    """An unknown diagnosis with this reason, and what the reason has to bring."""
    has_phrase = reason in (UnknownReason.INCOMPLETE, UnknownReason.DOUBTFUL)
    part = MissingPart.DIAGNOSIS_DATE if reason is UnknownReason.INCOMPLETE else None
    phrases = (quote("diabetes tipo 2"),) if has_phrase else ()
    return unknown(Criterion.DIAGNOSIS, reason, *phrases, part=part)


def incomplete_by(part):
    """An incomplete diagnosis that needs this part."""
    return unknown(Criterion.DIAGNOSIS, UnknownReason.INCOMPLETE, quote("diabetes"), part=part)


ANSWER_BY_VALUE = {
    Value.MET: answer(Criterion.PREGNANCY, Value.MET, quote("Cursa embarazo")),
    Value.NOT_MET: answer(Criterion.PREGNANCY, Value.NOT_MET, quote("Sin embarazo")),
    Value.UNKNOWN: unknown(Criterion.PREGNANCY, UnknownReason.MISSING),
    Value.NOT_APPLICABLE: not_applicable(NotApplicableReason.MALE),
}

RUN_WITH_EACH_VALUE = [
    (Evaluator.ASSISTANT, ASSISTANT_RUN),
    (Evaluator.KEYWORD_RULE, RUN),
    *((each, run_with(replace(TO_REVIEW, outcome=each))) for each in Outcome),
    *((each, run_with_criterion(ANSWER_BY_VALUE[each])) for each in Value),
    *((each, run_with_criterion(unknown_by(each))) for each in UnknownReason),
    *((each, run_with_criterion(incomplete_by(each))) for each in MissingPart),
    *((each, run_with_criterion(not_applicable(each))) for each in NotApplicableReason),
    *(
        (each, replace(RUN, unprocessed=(UnprocessedNote(7, "NOTA-207", each),)))
        for each in UnprocessedReason
    ),
]


@pytest.mark.parametrize(
    "run",
    [
        pytest.param(run, id=f"{type(value).__name__}.{value.name}")
        for value, run in RUN_WITH_EACH_VALUE
    ],
)
def test_the_database_accepts_every_value_of_the_code(database, run):
    """The lists are written twice, in the code and in the tables, and have to agree."""
    assert load_run(database, save_run(database, run)) == run


# Rows that the database accepts. Each rejected case changes only what it tests.
VALID_ROWS = {
    "runs": {
        "evaluator": "keyword_rule",
        "source_file": "notas.csv",
        "notes_fingerprint": "5c1e",
        "started_at": "2026-12-19T15:30:12+00:00",
        "version": "3f7a",
        "model": None,
        "recording_file": None,
    },
    "evaluations": {
        "run_id": 1,
        "note_id": "NOTA-298",
        "patient_id": "PAC-897",
        "doctor_id": "MED-76",
        "outcome": "candidate",
        "icd10_code": "E11",
    },
    "criterion_evaluations": {
        "evaluation_id": 100,
        "criterion": "pregnancy",
        "value": "met",
        "unknown_reason": None,
        "missing_part": None,
        "not_applicable_reason": None,
    },
    "quotes": {
        "criterion_evaluation_id": 1,
        "fragment": "No usa insulina",
        "full_sentence": None,
    },
    "unprocessed_notes": {
        "run_id": 1,
        "row_number": 12,
        "note_id": "NOTA-212",
        "reason": "malformed_row",
    },
    "alerts": {
        "evaluation_id": 100,
        "body": "PAC-898 podría calificar.",
        "created_at": "2026-12-19T16:00:00+00:00",
    },
    "alert_responses": {
        "alert_id": 1,
        "response": "seen",
        "created_at": "2026-12-19T17:00:00+00:00",
    },
}


@pytest.fixture
def connection(database):
    """A database with a saved run, its alert, and an evaluation without criteria nor alert."""
    save_alerts(database, save_run(database, RUN), {"PAC-812": BODY}, ALERT_DATE)
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        insert(connection, "evaluations", id=100, note_id="NOTA-299", patient_id="PAC-898")
        yield connection


def insert(connection, table, **changes):
    """Inserts the valid row of a table with some of its columns changed."""
    row = VALID_ROWS[table] | changes
    marks = ", ".join("?" * len(row))
    connection.execute(
        f"INSERT INTO {table} ({', '.join(row)}) VALUES ({marks})", tuple(row.values())
    )


@pytest.mark.parametrize("table", VALID_ROWS)
def test_the_valid_rows_are_accepted(connection, table):
    """Without this, a case below could be rejected for another reason."""
    insert(connection, table)


@pytest.mark.parametrize(
    ("table", "changes", "constraint"),
    [
        pytest.param("runs", {"evaluator": "other"}, "evaluator IN", id="evaluator"),
        pytest.param("runs", {"source_file": ""}, "source_file <> ''", id="empty source file"),
        pytest.param("runs", {"version": ""}, "version <> ''", id="empty version"),
        pytest.param("runs", {"model": ""}, "model <> ''", id="empty model"),
        pytest.param("runs", {"recording_file": ""}, "recording_file <> ''", id="empty recording"),
        pytest.param(
            "runs",
            {"evaluator": "assistant", "recording_file": "a.json"},
            "(evaluator = 'assistant') = (model IS NOT NULL)",
            id="assistant without its model",
        ),
        pytest.param(
            "runs",
            {"evaluator": "assistant", "model": "m"},
            "(evaluator = 'assistant') = (recording_file IS NOT NULL)",
            id="assistant without its recording",
        ),
        pytest.param(
            "runs",
            {"model": "m"},
            "(evaluator = 'assistant') = (model IS NOT NULL)",
            id="keyword rule with a model",
        ),
        pytest.param(
            "runs", {"notes_fingerprint": ""}, "notes_fingerprint <> ''", id="empty fingerprint"
        ),
        pytest.param("evaluations", {"run_id": 999}, "FOREIGN KEY", id="evaluation of no run"),
        pytest.param(
            "evaluations",
            {"note_id": "NOTA-201"},
            "UNIQUE constraint failed: evaluations.run_id, evaluations.note_id",
            id="repeated note",
        ),
        pytest.param(
            "evaluations",
            {"patient_id": "PAC-811"},
            "UNIQUE constraint failed: evaluations.run_id, evaluations.patient_id",
            id="repeated patient",
        ),
        pytest.param("evaluations", {"outcome": "candidato"}, "outcome IN", id="outcome"),
        pytest.param(
            "evaluations", {"icd10_code": "E10"}, "icd10_code = 'E11'", id="other disease code"
        ),
        pytest.param(
            "criterion_evaluations",
            {"evaluation_id": 999},
            "FOREIGN KEY",
            id="criterion of no evaluation",
        ),
        pytest.param(
            "criterion_evaluations",
            {"evaluation_id": 1},
            "UNIQUE constraint failed: criterion_evaluations.evaluation_id",
            id="repeated criterion",
        ),
        pytest.param(
            "criterion_evaluations", {"criterion": "edad"}, "criterion IN", id="criterion"
        ),
        pytest.param("criterion_evaluations", {"value": "cumple"}, "value IN", id="value"),
        pytest.param(
            "criterion_evaluations",
            {"value": "unknown", "unknown_reason": "other"},
            "unknown_reason IN",
            id="unknown reason",
        ),
        pytest.param(
            "criterion_evaluations",
            {"value": "unknown", "unknown_reason": "incomplete", "missing_part": "other"},
            "missing_part IN",
            id="missing part",
        ),
        pytest.param(
            "criterion_evaluations",
            {"value": "not_applicable", "not_applicable_reason": "other"},
            "not_applicable_reason IN",
            id="reason not to apply",
        ),
        pytest.param(
            "criterion_evaluations",
            {"value": "unknown"},
            "(value = 'unknown') = ",
            id="unknown without its reason",
        ),
        pytest.param(
            "criterion_evaluations",
            {"unknown_reason": "missing"},
            "(value = 'unknown') = ",
            id="answer with an unknown reason",
        ),
        pytest.param(
            "criterion_evaluations",
            {"value": "unknown", "unknown_reason": "incomplete"},
            "(unknown_reason IS 'incomplete') = ",
            id="incomplete without its part",
        ),
        pytest.param(
            "criterion_evaluations",
            {"value": "unknown", "unknown_reason": "doubtful", "missing_part": "exact_date"},
            "(unknown_reason IS 'incomplete') = ",
            id="doubt with a missing part",
        ),
        pytest.param(
            "criterion_evaluations",
            {"missing_part": "exact_date"},
            "(unknown_reason IS 'incomplete') = ",
            id="answer with a missing part",
        ),
        pytest.param(
            "criterion_evaluations",
            {"value": "not_applicable"},
            "(value = 'not_applicable') = ",
            id="not applicable without its reason",
        ),
        pytest.param(
            "criterion_evaluations",
            {"not_applicable_reason": "male"},
            "(value = 'not_applicable') = ",
            id="answer with a reason not to apply",
        ),
        pytest.param(
            "criterion_evaluations",
            {"criterion": "age", "value": "not_applicable", "not_applicable_reason": "male"},
            "value <> 'not_applicable' OR",
            id="only pregnancy can be not applicable",
        ),
        pytest.param(
            "quotes", {"criterion_evaluation_id": 999}, "FOREIGN KEY", id="quote of no criterion"
        ),
        pytest.param("quotes", {"fragment": "  "}, "trim(fragment)", id="blank fragment"),
        pytest.param("quotes", {"full_sentence": ""}, "trim(full_sentence)", id="empty sentence"),
        pytest.param(
            "unprocessed_notes", {"run_id": 999}, "FOREIGN KEY", id="unprocessed note of no run"
        ),
        pytest.param("unprocessed_notes", {"row_number": 0}, "row_number >= 1", id="row zero"),
        pytest.param("unprocessed_notes", {"reason": "other"}, "reason IN", id="reason"),
        pytest.param(
            "unprocessed_notes",
            {"row_number": 4},
            "UNIQUE constraint failed: unprocessed_notes.run_id, unprocessed_notes.row_number",
            id="repeated row",
        ),
        pytest.param(
            "unprocessed_notes",
            {"note_id": "NOTA-204"},
            "UNIQUE constraint failed: unprocessed_notes.run_id, unprocessed_notes.note_id",
            id="repeated unprocessed note",
        ),
        pytest.param(
            "unprocessed_notes", {"row_number": "four"}, "cannot store TEXT", id="text as a number"
        ),
        pytest.param("alerts", {"evaluation_id": 999}, "FOREIGN KEY", id="alert of no evaluation"),
        pytest.param(
            "alerts",
            {"evaluation_id": 2},
            "UNIQUE constraint failed: alerts.evaluation_id",
            id="d80 a second alert",
        ),
        pytest.param("alerts", {"body": " "}, "trim(body)", id="blank alert"),
        pytest.param(
            "alert_responses", {"alert_id": 999}, "FOREIGN KEY", id="response to no alert"
        ),
        pytest.param("alert_responses", {"response": "visto"}, "response IN", id="response"),
    ],
)
def test_the_database_rejects_what_no_reader_could_rely_on(connection, table, changes, constraint):
    with pytest.raises(sqlite3.IntegrityError, match=re.escape(constraint)):
        insert(connection, table, **changes)


@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("runs", "evaluator"),
        ("runs", "source_file"),
        ("runs", "started_at"),
        ("runs", "version"),
        ("evaluations", "run_id"),
        ("evaluations", "note_id"),
        ("evaluations", "patient_id"),
        ("evaluations", "doctor_id"),
        ("evaluations", "outcome"),
        ("criterion_evaluations", "evaluation_id"),
        ("criterion_evaluations", "criterion"),
        ("criterion_evaluations", "value"),
        ("quotes", "criterion_evaluation_id"),
        ("quotes", "fragment"),
        ("unprocessed_notes", "run_id"),
        ("unprocessed_notes", "row_number"),
        ("unprocessed_notes", "reason"),
        ("alerts", "evaluation_id"),
        ("alerts", "body"),
        ("alerts", "created_at"),
        ("alert_responses", "alert_id"),
        ("alert_responses", "response"),
        ("alert_responses", "created_at"),
    ],
)
def test_a_required_column_cannot_be_empty(connection, table, column):
    with pytest.raises(sqlite3.IntegrityError, match=f"NOT NULL constraint failed: .*{column}"):
        insert(connection, table, **{column: None})


def test_if_the_last_note_fails_nothing_of_the_run_is_saved(database):
    repeated_patient = replace(RUN.evaluations[0], note_id="NOTA-203")
    failing = replace(RUN, evaluations=(*RUN.evaluations, repeated_patient))

    with pytest.raises(StorageError):
        save_run(database, failing)

    for table in VALID_ROWS:
        assert execute(database, f"SELECT * FROM {table}") == []


def test_a_failed_run_leaves_the_previous_one_untouched(database):
    run_id = save_run(database, RUN)

    with pytest.raises(StorageError):
        save_run(database, replace(RUN, unprocessed=RUN.unprocessed * 2))

    assert load_run(database, run_id) == RUN


def test_the_relations_between_tables_are_checked_when_saving(database):
    """SQLite ignores them unless each connection asks for it."""
    save_run(database, RUN)
    execute(
        database,
        "CREATE TRIGGER lose_the_run AFTER INSERT ON evaluations"
        " BEGIN UPDATE evaluations SET run_id = 999 WHERE id = NEW.id; END",
    )

    with pytest.raises(StorageError):
        save_run(database, RUN)


def test_a_run_that_does_not_exist_is_none(database):
    run_id = save_run(database, RUN)

    assert load_run(database, run_id + 1) is None


def test_reading_does_not_create_the_database(database):
    database.parent.mkdir()

    with pytest.raises(StorageError):
        load_run(database, 1)

    assert not database.exists()


def assert_hides_the_detail(error):
    """Checks that nothing printed about the error tells more than its fixed code."""
    assert str(error) == "storage_error"
    printed = "".join(traceback.format_exception(error))
    assert PERSONAL_DATA not in printed
    assert "sqlite3." not in printed


def test_d69_a_database_that_cannot_be_opened_does_not_show_its_path(tmp_path):
    folder = tmp_path / PERSONAL_DATA
    folder.mkdir()

    for use in (lambda: save_run(folder, RUN), lambda: load_run(folder, 1)):
        with pytest.raises(StorageError) as raised:
            use()
        assert_hides_the_detail(raised.value)


def test_d69_a_folder_that_cannot_be_created_does_not_show_its_path(tmp_path):
    file = tmp_path / PERSONAL_DATA
    file.touch()

    with pytest.raises(StorageError) as raised:
        save_run(file / "results.db", RUN)

    assert_hides_the_detail(raised.value)


def test_d69_a_file_that_is_not_a_database_does_not_show_its_content(database):
    database.parent.mkdir()
    database.write_text(f"{PERSONAL_DATA}\n" * 100, encoding="utf-8")

    for use in (lambda: save_run(database, RUN), lambda: load_run(database, 1)):
        with pytest.raises(StorageError) as raised:
            use()
        assert_hides_the_detail(raised.value)


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(f"UPDATE runs SET started_at = '{PERSONAL_DATA}'", id="invalid date"),
        pytest.param("DELETE FROM criterion_evaluations WHERE id = 7", id="six criteria"),
        pytest.param("DELETE FROM quotes WHERE id = 1", id="answer without its quote"),
        pytest.param("DROP TABLE quotes", id="missing table"),
        pytest.param("ALTER TABLE runs RENAME COLUMN model TO other", id="missing column"),
    ],
)
def test_d69_a_damaged_run_is_an_error_and_not_a_result(database, damage):
    run_id = save_run(database, RUN)
    execute(database, damage)

    with pytest.raises(StorageError) as raised:
        load_run(database, run_id)

    assert_hides_the_detail(raised.value)


def test_the_file_is_free_after_each_use(database):
    """Windows does not let anyone move a file that a connection still holds."""
    run_id = save_run(database, RUN)
    load_run(database, run_id)
    with pytest.raises(StorageError):
        save_run(database, replace(RUN, version=""))

    database.rename(database.with_name("moved.db"))


# Alerts and what the doctors answered


def test_r7_an_alert_keeps_every_response_in_order(database):
    run_id = save_run(database, RUN)
    save_alerts(database, run_id, {"PAC-812": BODY}, ALERT_DATE)
    # The dates go backwards: what counts is the order in which they were registered.
    responses = tuple(
        AlertResponse(response, ALERT_DATE - timedelta(hours=hours))
        for hours, response in enumerate((*DoctorResponse, DoctorResponse.SEEN))
    )
    for each in responses:
        save_response(database, run_id, "PAC-812", each)
    assert load_alerts(database, run_id) == (Alert("PAC-812", BODY, ALERT_DATE, responses),)


def test_d80_each_run_has_its_own_alerts_and_responses(database):
    first_id, second_id = save_run(database, RUN), save_run(database, RUN)
    save_alerts(database, first_id, {"PAC-812": BODY}, ALERT_DATE)
    assert load_alerts(database, second_id) == ()
    save_alerts(database, second_id, {"PAC-812": "Otro texto"}, ALERT_DATE)
    seen = AlertResponse(DoctorResponse.SEEN, ALERT_DATE)
    save_response(database, second_id, "PAC-812", seen)
    assert load_alerts(database, first_id) == (Alert("PAC-812", BODY, ALERT_DATE),)
    assert load_alerts(database, second_id) == (
        Alert("PAC-812", "Otro texto", ALERT_DATE, (seen,)),
    )


def test_the_dates_of_an_alert_are_saved_in_utc(database):
    local = datetime(2026, 12, 19, 22, 0, tzinfo=timezone(timedelta(hours=-3)))
    run_id = save_run(database, RUN)
    save_alerts(database, run_id, {"PAC-812": BODY}, local)
    save_response(database, run_id, "PAC-812", AlertResponse(DoctorResponse.SEEN, local))
    for table in ("alerts", "alert_responses"):
        assert execute(database, f"SELECT created_at FROM {table}") == [
            ("2026-12-20T01:00:00+00:00",)
        ]


@pytest.mark.parametrize("patient_id", ["PAC-812", "PAC-899"], ids=["repeated", "not in the run"])
def test_if_one_alert_cannot_be_saved_none_is(database, patient_id):
    run_id = save_run(database, RUN)
    save_alerts(database, run_id, {"PAC-812": BODY}, ALERT_DATE)
    with pytest.raises(StorageError):
        save_alerts(database, run_id, {"PAC-811": BODY, patient_id: BODY}, ALERT_DATE)
    assert [each.patient_id for each in load_alerts(database, run_id)] == ["PAC-812"]


def test_a_response_to_an_alert_that_does_not_exist_is_not_saved(database):
    run_id = save_run(database, RUN)
    with pytest.raises(StorageError):
        save_response(database, run_id, "PAC-812", AlertResponse(DoctorResponse.SEEN, ALERT_DATE))
    assert execute(database, "SELECT * FROM alert_responses") == []


def test_a_database_from_before_the_alerts_gets_its_tables(database):
    run_id = save_run(database, RUN)
    for table in ("alert_responses", "alerts"):
        execute(database, f"DROP TABLE {table}")
    assert load_alerts(database, run_id) == ()
    save_alerts(database, run_id, {"PAC-812": BODY}, ALERT_DATE)
    assert load_alerts(database, run_id) == (Alert("PAC-812", BODY, ALERT_DATE),)


QUOTES_OF_A_CRITERION = "EXPLAIN QUERY PLAN SELECT * FROM quotes WHERE criterion_evaluation_id = 1"


def test_the_quotes_of_a_criterion_are_found_with_an_index(database):
    save_run(database, RUN)
    [[*_, plan]] = execute(database, QUOTES_OF_A_CRITERION)
    assert "USING INDEX" in plan


def test_a_database_from_before_the_index_of_the_quotes_gets_it(database):
    save_run(database, RUN)
    execute(database, "DROP INDEX quotes_by_criterion")
    assert "SCAN" in execute(database, QUOTES_OF_A_CRITERION)[0][-1]
    assert load_run(database, 1) == RUN
    assert "USING INDEX" in execute(database, QUOTES_OF_A_CRITERION)[0][-1]


def make_it_older(database):
    """Leaves the table of runs as it was before it had the way of verifying."""
    [[sql]] = execute(database, "SELECT sql FROM sqlite_master WHERE name = 'runs'")
    lines = [line for line in sql.splitlines() if "verification" not in line]
    # The line that was the last one had a comma after it.
    older = "\n".join(lines).replace(
        "(recording_file IS NOT NULL)),", "(recording_file IS NOT NULL))"
    )
    assert older.count("\n") == sql.count("\n") - 2
    with closing(sqlite3.connect(database)) as connection:
        columns = "id, evaluator, source_file, notes_fingerprint, started_at, version, model"
        rows = connection.execute(f"SELECT {columns}, recording_file FROM runs").fetchall()
        connection.executescript(f"DROP TABLE runs; {older};")
        connection.executemany(f"INSERT INTO runs VALUES ({', '.join('?' * 8)})", rows)
        connection.commit()


@pytest.mark.parametrize("use", [list_runs, lambda database: load_run(database, 1)])
def test_in_a_database_from_before_the_strategies_the_assistant_verified_with_the_code(
    database, use
):
    save_run(database, ASSISTANT_RUN)
    save_run(database, RUN)
    make_it_older(database)
    use(database)
    assert load_run(database, 1) == ASSISTANT_RUN
    assert load_run(database, 2) == RUN
    assert [each.verification for each in list_runs(database)] == [Verification.CODE, None]
    unverified = replace(ASSISTANT_RUN, verification=Verification.NONE)
    assert load_run(database, save_run(database, unverified)) == unverified


def test_the_database_rejects_a_strategy_that_does_not_exist(database):
    save_run(database, ASSISTANT_RUN)
    with pytest.raises(sqlite3.IntegrityError):
        execute(database, "UPDATE runs SET verification = 'other'")
    with pytest.raises(sqlite3.IntegrityError):
        execute(database, "UPDATE runs SET verification = NULL")
