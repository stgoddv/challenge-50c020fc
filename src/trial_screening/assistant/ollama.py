"""Asks the model that runs on this computer. What it receives does not go out."""

import json
from contextlib import closing
from hashlib import sha256
from http import HTTPStatus
from http.client import HTTPConnection, HTTPException

from trial_screening.assistant.extraction import build_schema
from trial_screening.assistant.model import (
    INSTRUCTIONS,
    ModelAnswer,
    ModelError,
    Question,
    write_message,
)
from trial_screening.privacy.review import AuthorizedText

# Fixed, because an address taken from the environment could be another computer.
HOST = "127.0.0.1"
PORT = 11434
# The first answer can take minutes, while the model loads.
MAXIMUM_WAIT_SECONDS = 600

MODEL = "gemma4:e4b"
# An answer takes some 400 tokens. The limit stops one that repeats itself without end.
OPTIONS = {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 1500}

SHOWN_DIGEST_LENGTH = 12


def describe_model() -> str:
    """Returns the name of the model and the start of its digest, which changes with its weights."""
    try:
        installed = {each["name"]: each["digest"] for each in _call("GET", "/api/tags")["models"]}
        return f"{MODEL}@{installed[MODEL][:SHOWN_DIGEST_LENGTH]}"
    except (KeyError, TypeError):
        raise ModelError from None


def compute_fingerprint() -> str:
    """Returns a fingerprint of everything that is asked first, except the note."""
    return sha256(_build_request("")).hexdigest()


def ask_ollama(text: AuthorizedText, question: Question | None = None) -> ModelAnswer:
    """Asks for every fact of a note, or another question. Without an answer, raises ModelError."""
    if not isinstance(text, AuthorizedText):
        # The original note also has a text, and would be sent as it is.
        raise TypeError("only an authorized text can be sent")
    match _call("POST", "/api/chat", _build_request(text.text, question)):
        case {
            "message": {"content": str(content)},
            "prompt_eval_count": int(input_tokens),
            "eval_count": int(output_tokens),
        }:
            return ModelAnswer(content, input_tokens, output_tokens)
    raise ModelError


def _build_request(text: str, question: Question | None = None) -> bytes:
    """Returns the whole request for a note."""
    question = question or Question(INSTRUCTIONS)
    request = {
        "model": MODEL,
        "stream": False,
        "think": False,
        "format": build_schema(question.facts),
        "options": OPTIONS,
        "messages": [
            {"role": "system", "content": question.instructions},
            {"role": "user", "content": write_message(text)},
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
    except (OSError, HTTPException, ValueError, RecursionError):
        # The original error may repeat the reply.
        raise ModelError from None
