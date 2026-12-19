"""Obtains the facts of a note from its recorded answer, and accepts only what the note supports."""

from trial_screening.assistant.extraction import read_answer
from trial_screening.assistant.recording import Recording, find_exchange
from trial_screening.assistant.verification import verify
from trial_screening.domain import NoteFacts, Sex, UnprocessedReason
from trial_screening.privacy.review import AuthorizedText


class UnansweredError(Exception):
    """There is no answer about a note. It says why, never what was sent."""

    def __init__(self, reason: UnprocessedReason) -> None:
        """Uses the reason as the whole message."""
        super().__init__(reason.value)
        self.reason = reason


def find_facts(recording: Recording, note_id: str, text: AuthorizedText, sex: Sex) -> NoteFacts:
    """Returns the verified facts of a note, or raises UnansweredError if none was recorded."""
    exchange = find_exchange(recording, note_id, text)
    if exchange.failure is not None:
        raise UnansweredError(exchange.failure)
    return verify(read_answer(exchange.answer), text, sex)
