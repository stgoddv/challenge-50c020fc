"""Checks the whole flow with the assistant and an invented model: ask, record, evaluate, repeat."""

import json
import re
from pathlib import Path

import pytest

from assistant_cases import (
    BLOCKED_TEXT,
    CANDIDATE_TEXT,
    INSULIN_TEXT,
    MODEL_NAME,
    UNANSWERED_TEXT,
    InventedModel,
    answer_with,
    find,
)
from test_screening import batch_of, dump, get_criterion
from trial_screening.assistant import claude, ollama
from trial_screening.assistant.recording import RecordingError
from trial_screening.domain import (
    Criterion,
    Evaluator,
    Outcome,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
)
from trial_screening.notes.reading import NoteBatch
from trial_screening.privacy.redaction import redact
from trial_screening.screening import record_answers, run_screening
from trial_screening.storage import StorageError, load_run

SOURCE = Path("own.toml")
BATCH = batch_of(CANDIDATE_TEXT, INSULIN_TEXT, BLOCKED_TEXT, UNANSWERED_TEXT)


@pytest.fixture
def database(tmp_path):
    return tmp_path / "results.db"


@pytest.fixture
def record(tmp_path):
    """Asks an invented model about some notes, and returns the path of the recording."""

    def record_batch(batch, ask, client=ollama):
        fingerprint = client.compute_fingerprint()
        return record_answers(batch, ask, MODEL_NAME, fingerprint, tmp_path / "recorded")

    return record_batch


@pytest.fixture
def evaluate(database):
    """Evaluates some notes from a recording, and returns the run as it was saved."""

    def evaluate_batch(batch, recording):
        run_id, run = run_screening(batch, SOURCE, Evaluator.ASSISTANT, database, recording)
        assert load_run(database, run_id) == run
        return run

    return evaluate_batch


def test_each_note_is_evaluated_with_what_the_model_found(record, evaluate):
    path = record(BATCH, InventedModel())
    run = evaluate(BATCH, path)
    assert (run.model, run.recording_file) == (MODEL_NAME, path.name)
    assert [(each.note_id, each.evaluation.outcome) for each in run.evaluations] == [
        ("NOTA-101", Outcome.CANDIDATE),
        ("NOTA-102", Outcome.NOT_CANDIDATE),
    ]
    insulin = get_criterion(run.evaluations[1].evaluation, Criterion.INSULIN)
    assert (insulin.value, insulin.quotes[0].fragment) == (Value.MET, "usa insulina NPH")
    assert run.unprocessed == (
        UnprocessedNote(3, "NOTA-103", UnprocessedReason.POSSIBLE_PERSONAL_DATA),
        UnprocessedNote(4, "NOTA-104", UnprocessedReason.NO_MODEL_ANSWER),
    )


def test_repeating_from_the_recording_gives_the_same(record, evaluate):
    path = record(BATCH, InventedModel())
    first, second = evaluate(BATCH, path), evaluate(BATCH, path)
    assert second.evaluations == first.evaluations
    assert second.unprocessed == first.unprocessed
    assert second.notes_fingerprint == first.notes_fingerprint


def test_r6_only_hidden_texts_are_sent_and_recorded(record):
    model = InventedModel()
    path = record(BATCH, model)
    exchanges = json.loads(path.read_text(encoding="utf-8"))["exchanges"]
    sent = [CANDIDATE_TEXT, redact(INSULIN_TEXT).text, UNANSWERED_TEXT]
    assert list(dict.fromkeys(model.received)) == sent
    assert [exchange["sent_text"] for exchange in exchanges] == sent
    recorded = path.read_text(encoding="utf-8")
    assert "Rosa" not in recorded
    assert "Soto" not in recorded
    assert BLOCKED_TEXT not in recorded


def test_the_progress_counts_every_note_also_the_ones_that_are_not_sent(tmp_path):
    progress = []
    record_answers(
        BATCH,
        InventedModel(),
        MODEL_NAME,
        ollama.compute_fingerprint(),
        tmp_path,
        lambda position, total: progress.append((position, total)),
    )
    assert progress == [(1, 4), (2, 4), (3, 4), (4, 4)]


def test_the_recording_is_named_with_its_time(record):
    path = record(batch_of(CANDIDATE_TEXT), InventedModel())
    assert re.fullmatch(r"\d{8}-\d{6}\.json", path.name)


def test_d6_a_note_that_cannot_be_hidden_does_not_stop_the_others(record, evaluate, monkeypatch):
    def fail_in_one(text):
        if text == INSULIN_TEXT:
            raise RuntimeError
        return redact(text)

    monkeypatch.setattr("trial_screening.screening.redact", fail_in_one)
    batch = batch_of(CANDIDATE_TEXT, INSULIN_TEXT)
    run = evaluate(batch, record(batch, InventedModel()))
    assert [each.note_id for each in run.evaluations] == ["NOTA-101"]
    assert run.unprocessed == (UnprocessedNote(2, "NOTA-102", UnprocessedReason.INTERNAL_ERROR),)


def test_a_recording_with_more_notes_serves_for_some_of_them(record, evaluate):
    path = record(BATCH, InventedModel())
    run = evaluate(NoteBatch(BATCH.notes[1:2], ()), path)
    assert [each.note_id for each in run.evaluations] == ["NOTA-102"]


@pytest.mark.parametrize(
    ("batch", "code"),
    [
        pytest.param(batch_of(CANDIDATE_TEXT, INSULIN_TEXT), "incomplete_recording", id="missing"),
        pytest.param(batch_of(INSULIN_TEXT), "outdated_recording", id="another text"),
    ],
)
def test_d25_a_note_without_its_own_outcome_stops_the_run(record, evaluate, database, batch, code):
    path = record(batch_of(CANDIDATE_TEXT), InventedModel())
    with pytest.raises(RecordingError) as raised:
        evaluate(batch, path)
    assert str(raised.value) == code
    assert not database.exists()


@pytest.mark.parametrize("client", [ollama, claude])
def test_a_recording_of_any_of_the_models_serves(record, evaluate, client):
    batch = batch_of(CANDIDATE_TEXT)
    run = evaluate(batch, record(batch, InventedModel(), client))
    assert [each.evaluation.outcome for each in run.evaluations] == [Outcome.CANDIDATE]


@pytest.mark.parametrize(
    ("client", "fingerprint"), [(ollama, "2bd6b45855620eac"), (claude, "89baf3c8e0452df5")]
)
def test_what_is_asked_changes_only_on_purpose(client, fingerprint):
    """If it did, ask again, publish the new recording and write its fingerprint here."""
    assert client.compute_fingerprint().startswith(fingerprint)


@pytest.mark.parametrize("client", [ollama, claude])
def test_other_instructions_stop_the_run(record, evaluate, monkeypatch, client):
    path = record(batch_of(CANDIDATE_TEXT), InventedModel(), client)
    monkeypatch.setattr(client, "INSTRUCTIONS", "Copia los datos.")
    with pytest.raises(RecordingError) as raised:
        evaluate(batch_of(CANDIDATE_TEXT), path)
    assert str(raised.value) == "outdated_recording"


def test_a_recorded_answer_without_the_right_form_is_not_an_error_of_ours(record, evaluate):
    batch = batch_of(CANDIDATE_TEXT)
    path = record(batch, InventedModel())
    content = json.loads(path.read_text(encoding="utf-8"))
    content["exchanges"][0]["answer"] = "{"
    path.write_text(json.dumps(content), encoding="utf-8")
    assert evaluate(batch, path).unprocessed == (
        UnprocessedNote(1, "NOTA-101", UnprocessedReason.INVALID_MODEL_ANSWER),
    )


def test_if_the_database_fails_the_recording_can_still_be_used(record, evaluate, tmp_path):
    batch = batch_of(CANDIDATE_TEXT)
    path = record(batch, InventedModel())
    with pytest.raises(StorageError):
        run_screening(batch, SOURCE, Evaluator.ASSISTANT, tmp_path, path)
    assert len(evaluate(batch, path).evaluations) == 1


def test_ca2_a_fragment_invented_by_the_model_is_not_saved(record, evaluate, database):
    batch = batch_of(CANDIDATE_TEXT)
    invented = answer_with(insulin=find("Usa glargina", "uses"), hba1c=find("HbA1c 6,1 %", "6,1 %"))
    run = evaluate(batch, record(batch, InventedModel({"58 años": invented})))
    evaluation = run.evaluations[0].evaluation
    for criterion in (Criterion.INSULIN, Criterion.HBA1C):
        assert get_criterion(evaluation, criterion).unknown_reason is UnknownReason.UNVERIFIED
    assert evaluation.outcome is Outcome.REVIEW
    assert "glargina" not in dump(database)
    assert "6,1 %" not in dump(database)
