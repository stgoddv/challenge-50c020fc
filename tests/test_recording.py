"""Checks the retries with an invented model, and that a recording gives back what it kept."""

import json
import traceback
from dataclasses import fields, replace

import pytest

from trial_screening.assistant import recording as recording_module
from trial_screening.assistant.extraction import Extraction
from trial_screening.assistant.model import ModelAnswer, ModelError
from trial_screening.assistant.recording import (
    Exchange,
    Recording,
    RecordingError,
    RecordingProblem,
    ask_with_retries,
    find_exchange,
    load_recording,
    save_recording,
)
from trial_screening.domain import UnprocessedReason
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText

PERSONAL_DATA = "Eulogia Quilodrán"
FINGERPRINT = "5b1f"
# A recording may be of any of the two models.
FINGERPRINTS = {"0a77", FINGERPRINT}
NOT_FOUND = {"fragment": "", "status": "not_found", "value": ""}
NO_FACTS = {each.name: NOT_FOUND for each in fields(Extraction)}
INVENTED_AGE = {"fragment": "99 años", "status": "found", "value": "99 años"}
# Well formed, and with a fragment that is not in the text.
CONTENT = json.dumps(NO_FACTS | {"age": INVENTED_AGE}, ensure_ascii=False)
GOOD = ModelAnswer(CONTENT, 1000, 400)
CUT = ModelAnswer(CONTENT[:40], 1000, 1500)


def authorize(text):
    return AuthorizedText(redact(text))


TEXT = authorize("Paciente de 58 años.")
OTHER_TEXT = authorize("No usa insulina.")
ANSWERED = Exchange("NOTA-101", TEXT.text, CONTENT, None, 1000, 400, 6210)
FAILED = Exchange(
    "NOTA-102", OTHER_TEXT.text, None, UnprocessedReason.NO_MODEL_ANSWER, 0, 0, 1_800_000
)
WITHDRAWN = Exchange(
    "NOTA-103", None, None, UnprocessedReason.POSSIBLE_PERSONAL_DATA, 1000, 400, 6000
)
RECORDING = Recording("gemma4:e4b@c6eb396dbd59", FINGERPRINT, (ANSWERED, FAILED, WITHDRAWN))


class InventedModel:
    """Gives these answers in order, and fails where there is none."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.received = []

    def __call__(self, text):
        self.received.append(text)
        answer = self.answers.pop(0)
        if answer is None:
            raise ModelError
        return answer


@pytest.fixture
def clock(monkeypatch):
    """A clock that advances one second each time it is read."""
    seconds = iter(range(100))
    monkeypatch.setattr(recording_module, "monotonic", lambda: next(seconds))


@pytest.fixture
def path(tmp_path):
    return tmp_path / "recorded" / "20261219-150210.json"


# Retries


def test_a_good_answer_is_kept_as_it_came(clock):
    model = InventedModel(GOOD)
    assert ask_with_retries(model, "NOTA-101", TEXT) == Exchange(
        "NOTA-101", "Paciente de 58 años.", CONTENT, None, 1000, 400, 1000
    )
    assert model.received == [TEXT]


def test_d40_an_answer_after_two_failures_adds_the_tokens_of_every_attempt():
    model = InventedModel(None, CUT, GOOD)
    exchange = ask_with_retries(model, "NOTA-101", TEXT)
    assert (exchange.answer, exchange.failure) == (CONTENT, None)
    assert (exchange.input_tokens, exchange.output_tokens) == (2000, 1900)
    assert model.received == [TEXT] * 3


def test_the_time_is_the_one_of_every_attempt(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(recording_module, "monotonic", lambda: now[0])
    model = InventedModel(None, GOOD)

    def ask_slowly(text):
        now[0] += 2.5
        return model(text)

    assert ask_with_retries(ask_slowly, "NOTA-101", TEXT).duration_ms == 5000


@pytest.mark.parametrize(
    ("answers", "failure"),
    [
        pytest.param((None, None, None), UnprocessedReason.NO_MODEL_ANSWER, id="no answer"),
        pytest.param((CUT, CUT, CUT), UnprocessedReason.INVALID_MODEL_ANSWER, id="invalid"),
        pytest.param((None, None, CUT), UnprocessedReason.INVALID_MODEL_ANSWER, id="last invalid"),
        pytest.param((CUT, CUT, None), UnprocessedReason.NO_MODEL_ANSWER, id="last without answer"),
    ],
)
def test_d40_after_three_failures_the_last_one_says_why(answers, failure):
    """A fourth answer, a good one, is there so that asking once more would be noticed."""
    model = InventedModel(*answers, GOOD)
    exchange = ask_with_retries(model, "NOTA-101", TEXT)
    assert (exchange.answer, exchange.failure) == (None, failure)
    assert exchange.output_tokens == 1500 * answers.count(CUT)
    assert len(model.received) == 3


def test_d40_a_well_formed_answer_is_never_asked_again():
    """Its fragment is not in the note. That is for the verification to say, not to ask again."""
    model = InventedModel(GOOD, GOOD)
    ask_with_retries(model, "NOTA-101", TEXT)
    assert len(model.received) == 1


# The file


def test_a_recording_is_read_exactly_as_it_was_saved(path):
    save_recording(path, RECORDING)
    assert load_recording(path, FINGERPRINTS) == RECORDING


def test_d25_the_file_keeps_what_was_sent_and_one_outcome_for_a_person_to_read(path):
    save_recording(path, replace(RECORDING, exchanges=(ANSWERED, FAILED)))
    content = path.read_text(encoding="utf-8")
    assert json.loads(content) == {
        "model": "gemma4:e4b@c6eb396dbd59",
        "fingerprint": "5b1f",
        "exchanges": [
            {
                "note_id": "NOTA-101",
                "sent_text": "Paciente de 58 años.",
                "answer": CONTENT,
                "failure": None,
                "input_tokens": 1000,
                "output_tokens": 400,
                "duration_ms": 6210,
            },
            {
                "note_id": "NOTA-102",
                "sent_text": "No usa insulina.",
                "answer": None,
                "failure": "no_model_answer",
                "input_tokens": 0,
                "output_tokens": 0,
                "duration_ms": 1_800_000,
            },
        ],
    }
    assert '\n      "sent_text": "Paciente de 58 años.",\n' in content


def test_a_recording_never_replaces_another(path):
    save_recording(path, RECORDING)
    with pytest.raises(RecordingError) as raised:
        save_recording(path, replace(RECORDING, exchanges=()))
    assert raised.value.problem is RecordingProblem.NOT_WRITTEN
    assert load_recording(path, FINGERPRINTS) == RECORDING


def test_d69_a_folder_that_cannot_be_used_does_not_show_its_path(tmp_path):
    file = tmp_path / PERSONAL_DATA
    file.touch()
    with pytest.raises(RecordingError) as raised:
        save_recording(file / "recording.json", RECORDING)
    assert_hides_the_detail(raised.value, "recording_not_written")


def test_a_recording_made_with_other_instructions_is_outdated(path):
    save_recording(path, RECORDING)
    with pytest.raises(RecordingError) as raised:
        load_recording(path, {"9c2e", "0a77"})
    assert str(raised.value) == "outdated_recording"


def assert_hides_the_detail(error, code):
    """Checks that nothing printed about the error tells more than its fixed code."""
    assert str(error) == code
    assert PERSONAL_DATA not in "".join(traceback.format_exception(error))


def describe_exchange(**changes):
    """Returns a recording with one exchange that has other fields, as it goes in the file."""
    exchange = {
        "note_id": "NOTA-101",
        "sent_text": PERSONAL_DATA,
        "answer": PERSONAL_DATA,
        "failure": None,
        "input_tokens": 1,
        "output_tokens": 1,
        "duration_ms": 1,
    }
    return json.dumps({"model": "m", "fingerprint": FINGERPRINT, "exchanges": [exchange | changes]})


def test_the_exchange_of_the_broken_files_is_valid(path):
    """Without this, a case below could be rejected for another reason."""
    path.parent.mkdir()
    path.write_text(describe_exchange(), encoding="utf-8")
    assert len(load_recording(path, FINGERPRINTS).exchanges) == 1


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(PERSONAL_DATA, id="not a JSON"),
        pytest.param(json.dumps([PERSONAL_DATA]), id="a list"),
        pytest.param(json.dumps({"model": PERSONAL_DATA}), id="parts missing"),
        pytest.param(describe_exchange(note=PERSONAL_DATA), id="one more field"),
        pytest.param(describe_exchange(failure=PERSONAL_DATA), id="another failure"),
        pytest.param(describe_exchange(answer=None), id="no answer and no reason"),
        pytest.param(describe_exchange(failure="no_model_answer"), id="an answer and a failure"),
        pytest.param(describe_exchange(sent_text=None), id="an answer to a withdrawn text"),
        pytest.param(
            describe_exchange(answer=None, failure="possible_personal_data"),
            id="a withdrawn answer that left its text",
        ),
        pytest.param(
            describe_exchange(answer=None, failure="no_model_answer", sent_text=None),
            id="a text withdrawn with another reason",
        ),
    ],
)
def test_d69_a_broken_recording_is_an_error_that_does_not_repeat_it(path, content):
    path.parent.mkdir()
    path.write_text(content, encoding="utf-8")
    with pytest.raises(RecordingError) as raised:
        load_recording(path, FINGERPRINTS)
    assert_hides_the_detail(raised.value, "unreadable_recording")


def test_a_recording_with_a_repeated_note_is_not_read(path):
    """Taking the first one could hide a good answer behind a failure."""
    path.parent.mkdir()
    content = json.loads(describe_exchange())
    content["exchanges"] *= 2
    path.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(RecordingError) as raised:
        load_recording(path, FINGERPRINTS)
    assert_hides_the_detail(raised.value, "unreadable_recording")


def test_a_recording_with_the_key_of_a_second_round_is_not_read(path):
    """The reading is strict: a part that is not known could hide texts that nothing checks."""
    path.parent.mkdir()
    content = json.loads(describe_exchange())
    content["second_round"] = {"fingerprint": "551977002b", "exchanges": []}
    path.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(RecordingError) as raised:
        load_recording(path, FINGERPRINTS)
    assert_hides_the_detail(raised.value, "unreadable_recording")


def test_d69_a_recording_that_is_not_there_does_not_show_its_path(tmp_path):
    with pytest.raises(RecordingError) as raised:
        load_recording(tmp_path / PERSONAL_DATA, FINGERPRINTS)
    assert_hides_the_detail(raised.value, "unreadable_recording")


def test_a_recording_does_not_show_its_texts():
    shown = repr(RECORDING)
    assert "58 años" not in shown
    assert "insulina" not in shown
    assert "99 años" not in shown


# Finding a note


def test_each_note_is_found_by_its_id_even_if_others_are_not_asked_for():
    assert find_exchange(RECORDING, "NOTA-102", OTHER_TEXT) == FAILED
    assert find_exchange(RECORDING, "NOTA-101", TEXT) == ANSWERED


def test_d26_a_note_published_without_its_text_is_found_with_its_reason():
    assert find_exchange(RECORDING, "NOTA-103", TEXT) == WITHDRAWN


@pytest.mark.parametrize(
    ("note_id", "text", "code"),
    [
        pytest.param("NOTA-109", TEXT, "incomplete_recording", id="note that is missing"),
        pytest.param("NOTA-101", OTHER_TEXT, "outdated_recording", id="another text was sent"),
        pytest.param("NOTA-102", TEXT, "outdated_recording", id="the failure of another text"),
    ],
)
def test_d25_a_note_without_its_own_outcome_is_an_error(note_id, text, code):
    with pytest.raises(RecordingError) as raised:
        find_exchange(RECORDING, note_id, text)
    assert str(raised.value) == code
