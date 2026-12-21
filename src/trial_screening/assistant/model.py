"""What all the models share: the question, the message, the answer and the failure."""

from dataclasses import dataclass, field
from importlib import resources

from trial_screening.assistant.extraction import FACT_NAMES

INSTRUCTIONS = (resources.files(__package__) / "instructions.md").read_text("utf-8")


@dataclass(frozen=True)
class Question:
    """The instructions that go with a note, and the facts that the answer has to bring."""

    instructions: str
    facts: tuple[str, ...] = FACT_NAMES


@dataclass(frozen=True)
class ModelAnswer:
    """What the model answered to a note, and its tokens."""

    content: str = field(repr=False)
    input_tokens: int
    output_tokens: int


class ModelError(Exception):
    """The model did not answer, or is not installed. It never carries the original message."""

    def __init__(self) -> None:
        """Uses a fixed code as the whole message."""
        super().__init__("model_not_ready")


def write_message(text: str) -> str:
    """Returns the message with a note, between the marks that the instructions name."""
    return f"<nota>\n{text}\n</nota>"
