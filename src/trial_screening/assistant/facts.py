"""Reads the first answer that was recorded about a note, or says why there is none."""

from trial_screening.assistant.extraction import Extraction, InvalidAnswerError, read_answer
from trial_screening.assistant.recording import Exchange
from trial_screening.domain import UnprocessedReason


class UnansweredError(Exception):
    """There is no usable answer about a note. It says why, never what was sent."""

    def __init__(self, reason: UnprocessedReason) -> None:
        """Uses the reason as the whole message."""
        super().__init__(reason.value)
        self.reason = reason


def read_exchange(exchange: Exchange) -> Extraction:
    """Returns what the model answered about a note, or raises UnansweredError."""
    if exchange.failure is not None:
        raise UnansweredError(exchange.failure)
    try:
        return read_answer(exchange.answer)
    except InvalidAnswerError:
        raise UnansweredError(UnprocessedReason.INVALID_MODEL_ANSWER) from None
