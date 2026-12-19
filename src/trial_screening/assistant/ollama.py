"""Asks the model, which runs on this computer. Nothing else in the project uses the network."""

import json
from contextlib import closing
from dataclasses import dataclass, field
from hashlib import sha256
from http import HTTPStatus
from http.client import HTTPConnection, HTTPException
from importlib import resources

from trial_screening.assistant.extraction import build_schema
from trial_screening.privacy.review import AuthorizedText

# Fixed, because an address taken from the environment could be another computer.
HOST = "127.0.0.1"
PORT = 11434
# The first answer can take minutes, while the model loads.
MAXIMUM_WAIT_SECONDS = 600

MODEL = "gemma4:e4b"
# An answer takes some 400 tokens. The limit stops one that repeats itself without end.
OPTIONS = {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 1500}
INSTRUCTIONS = (resources.files(__package__) / "instructions.md").read_text("utf-8")

SHOWN_DIGEST_LENGTH = 12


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


def describe_model() -> str:
    """Returns the name of the model and the start of its digest, which changes with its weights."""
    try:
        installed = {each["name"]: each["digest"] for each in _call("GET", "/api/tags")["models"]}
        return f"{MODEL}@{installed[MODEL][:SHOWN_DIGEST_LENGTH]}"
    except (KeyError, TypeError):
        raise ModelError from None


def compute_fingerprint() -> str:
    """Returns a fingerprint of everything that is asked, except the note."""
    return sha256(_build_request("")).hexdigest()


def ask_ollama(text: AuthorizedText) -> ModelAnswer:
    """Asks the model for the facts of a note, or raises ModelError if it does not answer."""
    if not isinstance(text, AuthorizedText):
        # The original note also has a text, and would be sent as it is.
        raise TypeError("only an authorized text can be sent")
    match _call("POST", "/api/chat", _build_request(text.text)):
        case {
            "message": {"content": str(content)},
            "prompt_eval_count": int(input_tokens),
            "eval_count": int(output_tokens),
        }:
            return ModelAnswer(content, input_tokens, output_tokens)
    raise ModelError


def _build_request(text: str) -> bytes:
    """Returns the whole request for a note."""
    request = {
        "model": MODEL,
        "stream": False,
        "think": False,
        "format": build_schema(),
        "options": OPTIONS,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": f"<nota>\n{text}\n</nota>"},
        ],
    }
    return json.dumps(request).encode()


def _call(method: str, path: str, body: bytes | None = None) -> object:
    """Calls the service and returns its reply, or raises ModelError."""
    headers = {"Content-Type": "application/json"}
    try:
        # Unlike urllib, it does not send the note to the proxy of the environment, and does not
        # follow a redirection to another computer.
        with closing(HTTPConnection(HOST, PORT, timeout=MAXIMUM_WAIT_SECONDS)) as connection:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            if response.status != HTTPStatus.OK:
                raise ModelError
            return json.loads(response.read())
    except (OSError, HTTPException, ValueError):
        # The original error may repeat the reply.
        raise ModelError from None
