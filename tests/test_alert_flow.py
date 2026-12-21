"""Checks which patients get an alert, and that nothing is repeated or lost. All are invented."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from evaluation_cases import answer, build_note, missing
from trial_screening import alerts
from trial_screening.alerts import (
    AlertError,
    generate_alerts,
    mark_as_seen,
    record_response,
    write_alert,
)
from trial_screening.domain import (
    Criterion,
    DoctorResponse,
    Evaluator,
    Outcome,
    Run,
    UnprocessedNote,
    UnprocessedReason,
    Value,
    Verification,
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
    verification=Verification.CODE,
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
    no_model = {"model": None, "recording_file": None, "verification": None}
    by_rule = replace(RUN, evaluator=Evaluator.KEYWORD_RULE, **no_model)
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


@pytest.fixture
def alerted(database):
    """The number of a run with its alerts, which nobody answered yet."""
    run_id = save_run(database, RUN)
    generate_alerts(database, run_id, RUN)
    return run_id


def read_responses(database, run_id):
    """Returns what was answered to each alert."""
    return {
        each.patient_id: [response.response for response in each.responses]
        for each in load_alerts(database, run_id)
    }


def test_d148_opening_a_patient_marks_only_their_alert_and_only_once(database, alerted):
    started_at = datetime.now(UTC)
    for _ in range(2):
        mark_as_seen(database, alerted, RUN, doctor_id="MED-04", patient_id="PAC-902")
    assert read_responses(database, alerted) == {"PAC-901": [], "PAC-902": [DoctorResponse.SEEN]}
    [_, seen] = load_alerts(database, alerted)
    assert started_at <= seen.responses[0].created_at <= datetime.now(UTC)


@pytest.mark.parametrize("response", [DoctorResponse.ACCEPTED, DoctorResponse.DISMISSED])
def test_d148_opening_a_patient_adds_nothing_after_a_decision(database, alerted, response):
    record_response(database, alerted, "PAC-902", response)
    mark_as_seen(database, alerted, RUN, doctor_id="MED-04", patient_id="PAC-902")
    assert read_responses(database, alerted)["PAC-902"] == [response]


def test_d148_a_patient_without_an_alert_changes_nothing(database, alerted):
    doctor_id = DISCARDED.doctor_id
    mark_as_seen(database, alerted, RUN, doctor_id=doctor_id, patient_id="PAC-903")
    assert read_responses(database, alerted) == {"PAC-901": [], "PAC-902": []}


@pytest.mark.parametrize(
    ("doctor_id", "patient_id"),
    [
        pytest.param("MED-04", "PAC-901", id="of another doctor"),
        pytest.param("MED-04", "PAC-903", id="discarded, of another doctor"),
        pytest.param("MED-99", "PAC-902", id="unknown doctor"),
        pytest.param("MED-04", "PAC-999", id="unknown patient"),
    ],
)
def test_d148_only_the_doctor_of_the_patient_can_mark_it(database, alerted, doctor_id, patient_id):
    with pytest.raises(AlertError, match="^not_a_patient_of_doctor$"):
        mark_as_seen(database, alerted, RUN, doctor_id=doctor_id, patient_id=patient_id)
    assert read_responses(database, alerted) == {"PAC-901": [], "PAC-902": []}


@pytest.mark.parametrize("patient_id", ["PAC-903", "PAC-999"], ids=["discarded", "unknown"])
def test_a_response_to_an_alert_that_does_not_exist_is_rejected(database, patient_id):
    run_id = save_run(database, RUN)
    generate_alerts(database, run_id, RUN)
    with pytest.raises(AlertError, match="^alert_not_found$"):
        record_response(database, run_id, patient_id, DoctorResponse.SEEN)
    assert all(each.responses == () for each in load_alerts(database, run_id))


def test_a_run_that_nobody_verified_never_alerts_a_doctor(database):
    unverified = replace(RUN, verification=Verification.NONE)
    run_id = save_run(database, unverified)
    with pytest.raises(AlertError, match="^not_a_verified_run$"):
        generate_alerts(database, run_id, unverified)
    assert load_alerts(database, run_id) == ()


def test_a_run_with_a_second_round_alerts_as_any_other(database):
    run = replace(RUN, verification=Verification.SECOND_ROUND)
    assert generate_alerts(database, save_run(database, run), run) == (2, 0)
