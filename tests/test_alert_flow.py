"""Checks which patients get an alert, and that nothing is repeated or lost. All are invented."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from evaluation_cases import answer, build_note, missing
from trial_screening import alerts
from trial_screening.alerts import AlertError, generate_alerts, record_response, write_alert
from trial_screening.domain import (
    Criterion,
    DoctorResponse,
    Evaluator,
    Outcome,
    Run,
    UnprocessedNote,
    UnprocessedReason,
    Value,
)
from trial_screening.storage import load_alerts, save_run

CANDIDATE = build_note(patient_id="PAC-901")
TO_REVIEW = build_note(
    missing(Criterion.HBA1C), patient_id="PAC-902", doctor_id="MED-04", outcome=Outcome.REVIEW
)
DISCARDED = build_note(
    answer(Criterion.INSULIN, Value.MET, "Usa insulina"),
    patient_id="PAC-903",
    outcome=Outcome.NOT_CANDIDATE,
)
RUN = Run(
    evaluator=Evaluator.ASSISTANT,
    source_file="own.toml",
    notes_fingerprint="5c1e",
    started_at=datetime(2026, 12, 20, 15, 2, tzinfo=UTC),
    version="3f9a",
    evaluations=(CANDIDATE, DISCARDED, TO_REVIEW),
    unprocessed=(UnprocessedNote(4, "NOTA-404", UnprocessedReason.NO_MODEL_ANSWER),),
    model="invented:1b@0123",
    recording_file="data/recorded/a.json",
)


@pytest.fixture
def database(tmp_path):
    return tmp_path / "results.db"


def test_s3_every_candidate_and_every_patient_to_review_gets_an_alert_and_nobody_else(database):
    run_id = save_run(database, RUN)
    assert generate_alerts(database, run_id, RUN) == (2, 0)
    assert [(each.patient_id, each.body) for each in load_alerts(database, run_id)] == [
        ("PAC-901", write_alert(CANDIDATE)),
        ("PAC-902", write_alert(TO_REVIEW)),
    ]


def test_generating_again_changes_nothing(database):
    run_id = save_run(database, RUN)
    generate_alerts(database, run_id, RUN)
    record_response(database, run_id, "PAC-901", DoctorResponse.ACCEPTED)
    before = load_alerts(database, run_id)
    assert generate_alerts(database, run_id, RUN) == (0, 2)
    assert load_alerts(database, run_id) == before


def test_d130_if_one_alert_fails_none_is_saved(database, monkeypatch):
    def fail_the_second(note):
        if note is TO_REVIEW:
            raise ValueError
        return write_alert(note)

    run_id = save_run(database, RUN)
    monkeypatch.setattr(alerts, "write_alert", fail_the_second)
    with pytest.raises(ValueError):
        generate_alerts(database, run_id, RUN)
    assert load_alerts(database, run_id) == ()


def test_d82_the_keyword_rule_never_alerts_a_doctor(database):
    by_rule = replace(RUN, evaluator=Evaluator.KEYWORD_RULE, model=None, recording_file=None)
    run_id = save_run(database, by_rule)
    with pytest.raises(AlertError, match="^not_an_assistant_run$"):
        generate_alerts(database, run_id, by_rule)
    assert load_alerts(database, run_id) == ()


def test_r7_each_response_is_added_to_the_alert_of_its_patient(database):
    run_id = save_run(database, RUN)
    generate_alerts(database, run_id, RUN)
    started_at = datetime.now(UTC)
    for response in DoctorResponse:
        record_response(database, run_id, "PAC-902", response)
    untouched, answered = load_alerts(database, run_id)
    assert untouched.responses == ()
    assert [each.response for each in answered.responses] == list(DoctorResponse)
    assert all(started_at <= each.created_at <= datetime.now(UTC) for each in answered.responses)


@pytest.mark.parametrize("patient_id", ["PAC-903", "PAC-999"], ids=["discarded", "unknown"])
def test_a_response_to_an_alert_that_does_not_exist_is_rejected(database, patient_id):
    run_id = save_run(database, RUN)
    generate_alerts(database, run_id, RUN)
    with pytest.raises(AlertError, match="^alert_not_found$"):
        record_response(database, run_id, patient_id, DoctorResponse.SEEN)
    assert all(each.responses == () for each in load_alerts(database, run_id))
