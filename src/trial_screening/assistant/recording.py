"""Asks with retries, and keeps what was sent and answered to repeat a run without the model."""

import json
from collections.abc import Callable, Set
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from time import monotonic

from trial_screening.assistant.extraction import InvalidAnswerError, read_answer
from trial_screening.assistant.ollama import ModelAnswer, ModelError
from trial_screening.domain import UnprocessedReason
from trial_screening.privacy.review import AuthorizedText

type AskModel = Callable[[AuthorizedText], ModelAnswer]

MAXIMUM_ATTEMPTS = 3


@dataclass(frozen=True)
class Exchange:
    """What was sent about a note, and its last answer or why there is none."""

    note_id: str
    # None when a person withdrew it, because it had personal data.
    sent_text: str | None = field(repr=False)
    answer: str | None = field(repr=False)
    failure: UnprocessedReason | None
    # Of every attempt, not only the last one.
    input_tokens: int
    output_tokens: int
    duration_ms: int

    def __post_init__(self) -> None:
        """Rejects an exchange with no single outcome, or a note that was only partly withdrawn."""
        if (self.answer is None) != (self.failure is not None):
            raise ValueError("an exchange has an answer or the reason why there is none")
        is_withdrawn = self.failure is UnprocessedReason.POSSIBLE_PERSONAL_DATA
        if (self.sent_text is None) != is_withdrawn:
            raise ValueError("a withdrawn note, and only that one, has no text")


@dataclass(frozen=True)
class Recording:
    """Every exchange of a run with one model and one set of instructions."""

    model: str
    fingerprint: str
    exchanges: tuple[Exchange, ...]

    def __post_init__(self) -> None:
        """Rejects two outcomes for the same note."""
        if len({each.note_id for each in self.exchanges}) != len(self.exchanges):
            raise ValueError("a recording has one exchange for each note")


class RecordingProblem(StrEnum):
    """Why a recording cannot be used."""

    NOT_WRITTEN = "recording_not_written"
    UNREADABLE = "unreadable_recording"
    OUTDATED = "outdated_recording"
    INCOMPLETE = "incomplete_recording"


class RecordingError(Exception):
    """Stops the run. It carries a fixed code, never a value or a path."""

    def __init__(self, problem: RecordingProblem) -> None:
        """Uses the code as the whole message."""
        super().__init__(problem.value)
        self.problem = problem


def ask_with_retries(ask: AskModel, note_id: str, text: AuthorizedText) -> Exchange:
    """Asks until there is an answer with the right form, or the attempts run out."""
    started = monotonic()
    answer = failure = None
    input_tokens = output_tokens = 0
    for _ in range(MAXIMUM_ATTEMPTS):
        try:
            received = ask(text)
            input_tokens += received.input_tokens
            output_tokens += received.output_tokens
            read_answer(received.content)
        except ModelError:
            failure = UnprocessedReason.NO_MODEL_ANSWER
        except InvalidAnswerError:
            failure = UnprocessedReason.INVALID_MODEL_ANSWER
        else:
            answer, failure = received.content, None
            break
    duration_ms = round((monotonic() - started) * 1000)
    return Exchange(note_id, text.text, answer, failure, input_tokens, output_tokens, duration_ms)


def save_recording(path: Path, recording: Recording) -> None:
    """Writes a recording in a new file. It never replaces one, which could not be recovered."""
    try:
        content = json.dumps(asdict(recording), ensure_ascii=False, indent=2).encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as file:
            file.write(content + b"\n")
    except (OSError, ValueError):
        # The original error repeats the path or the text.
        raise RecordingError(RecordingProblem.NOT_WRITTEN) from None


def read_recording(path: Path) -> Recording:
    """Reads a recording made with any instructions, or raises RecordingError."""
    try:
        return _build_recording(json.loads(path.read_bytes()))
    except (OSError, ValueError, TypeError, KeyError):
        # The original error repeats the path or what the file has.
        raise RecordingError(RecordingProblem.UNREADABLE) from None


def load_recording(path: Path, fingerprints: Set[str]) -> Recording:
    """Reads a recording to evaluate with it: made with what some model is asked today."""
    recording = read_recording(path)
    if recording.fingerprint not in fingerprints:
        raise RecordingError(RecordingProblem.OUTDATED)
    return recording


def find_exchange(recording: Recording, note_id: str, text: AuthorizedText) -> Exchange:
    """Returns what was recorded for a note, if it was about this same text."""
    for exchange in recording.exchanges:
        if exchange.note_id == note_id:
            if exchange.sent_text not in (None, text.text):
                raise RecordingError(RecordingProblem.OUTDATED)
            return exchange
    raise RecordingError(RecordingProblem.INCOMPLETE)


def _build_recording(content: dict) -> Recording:
    """Puts a recording together, or raises an error if a part is missing or not known."""
    exchanges = tuple(_build_exchange(each) for each in content["exchanges"])
    return Recording(**{**content, "exchanges": exchanges})


def _build_exchange(content: dict) -> Exchange:
    """Puts an exchange together, or raises an error if a field is missing or not known."""
    failure = None if content["failure"] is None else UnprocessedReason(content["failure"])
    return Exchange(**{**content, "failure": failure})
