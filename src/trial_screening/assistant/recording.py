"""Asks with retries, and keeps what was sent and answered to repeat a run without the model."""

import json
from collections.abc import Callable, Collection, Set
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from time import monotonic

from trial_screening.assistant.extraction import FACT_NAMES, InvalidAnswerError, read_answer
from trial_screening.assistant.model import ModelAnswer, ModelError
from trial_screening.domain import Criterion, UnprocessedReason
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
class SecondExchange(Exchange):
    """What was asked again about a single criterion of a note."""

    criterion: Criterion


@dataclass(frozen=True)
class SecondRound:
    """Every question of the second round, and the fingerprint of how they were asked."""

    fingerprint: str
    exchanges: tuple[SecondExchange, ...]


@dataclass(frozen=True)
class Recording:
    """Every exchange of a run with one model and one set of instructions."""

    model: str
    fingerprint: str
    exchanges: tuple[Exchange, ...]
    second_round: SecondRound | None = None

    def __post_init__(self) -> None:
        """Rejects two outcomes for the same question, or a second one about another text."""
        sent_texts = {each.note_id: each.sent_text for each in self.exchanges}
        if len(sent_texts) != len(self.exchanges):
            raise ValueError("a recording has one exchange for each note")
        second = self.second_round.exchanges if self.second_round else ()
        if len({(each.note_id, each.criterion) for each in second}) != len(second):
            raise ValueError("a second round has one exchange for each criterion of a note")
        # A note that was withdrawn only from the first round would still show its text here.
        if any(sent_texts.get(each.note_id, "") != each.sent_text for each in second):
            raise ValueError("both rounds are about the same text")

    @property
    def every_exchange(self) -> tuple[Exchange, ...]:
        """What was sent and answered in both rounds."""
        return self.exchanges + (self.second_round.exchanges if self.second_round else ())


class RecordingProblem(StrEnum):
    """Why a recording cannot be used."""

    NOT_WRITTEN = "recording_not_written"
    UNREADABLE = "unreadable_recording"
    OUTDATED = "outdated_recording"
    INCOMPLETE = "incomplete_recording"
    NO_SECOND_ROUND = "no_second_round"
    OTHER_MODEL = "recording_of_another_model"


class RecordingError(Exception):
    """Stops the run. It carries a fixed code, never a value or a path."""

    def __init__(self, problem: RecordingProblem) -> None:
        """Uses the code as the whole message."""
        super().__init__(problem.value)
        self.problem = problem


def ask_with_retries(
    ask: AskModel, note_id: str, text: AuthorizedText, facts: Collection[str] = FACT_NAMES
) -> Exchange:
    """Asks until there is an answer with exactly these facts, or the attempts run out."""
    started = monotonic()
    answer = failure = None
    input_tokens = output_tokens = 0
    for _ in range(MAXIMUM_ATTEMPTS):
        try:
            received = ask(text)
            input_tokens += received.input_tokens
            output_tokens += received.output_tokens
            read_answer(received.content, facts)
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
        parts = asdict(recording)
        if recording.second_round is None:
            del parts["second_round"]
        content = json.dumps(parts, ensure_ascii=False, indent=2).encode()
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
    exchanges = tuple(Exchange(**_read_fields(each)) for each in content["exchanges"])
    second_round = content.get("second_round")
    if second_round is not None:
        second_exchanges = tuple(
            SecondExchange(**{**_read_fields(each), "criterion": Criterion(each["criterion"])})
            for each in second_round["exchanges"]
        )
        second_round = SecondRound(**{**second_round, "exchanges": second_exchanges})
    return Recording(**{**content, "exchanges": exchanges, "second_round": second_round})


def _read_fields(content: dict) -> dict:
    """Returns the fields of an exchange, with its failure as a reason."""
    failure = None if content["failure"] is None else UnprocessedReason(content["failure"])
    return {**content, "failure": failure}
