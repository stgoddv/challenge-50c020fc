"""Asks Claude through Claude Code, with the subscription of whoever runs it. The note goes out."""

import json
import os
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from trial_screening.assistant.extraction import build_schema
from trial_screening.assistant.model import (
    INSTRUCTIONS,
    ModelAnswer,
    ModelError,
    Question,
    write_message,
)
from trial_screening.privacy.review import AuthorizedText

# The full name, because an alias may mean another model tomorrow.
MODEL = "claude-haiku-5-5"
MAXIMUM_WAIT_SECONDS = 180

INSTRUCTIONS_FILE = "instructions.md"
OPTIONS = (
    "--print",
    # These three leave out the instructions, memory, plugins, hooks, settings and servers of
    # whoever runs it.
    "--safe-mode",
    "--restricted",
    "--strict-mcp-config",
    "--no-session-persistence",
    "--tools",
    "",
    "--effort",
    "medium",
    "--output-format",
    "json",
    # In a file, because on Windows an argument cannot have more than one line.
    "--system-prompt-file",
    INSTRUCTIONS_FILE,
)
SETTINGS = {
    # The attempts are counted by the one who asks, the same for every model.
    "MAX_STRUCTURED_OUTPUT_RETRIES": "1",
    "CLAUDE_CODE_MAX_RETRIES": "0",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
}

# They could charge to an API key, send the note to another address or change the model.
REMOVED_PREFIXES = ("ANTHROPIC_", "CLAUDE", "BETA_TRACING_")
# Where the subscription is, when it is not in the usual place.
KEPT_VARIABLES = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN"}
# Any other way to sign in charges for each call.
SUBSCRIPTION_SIGN_INS = {"claude.ai", "oauth_token"}

# How Claude Code says that the model answered, but not with the form that was asked.
ANOTHER_FORM = "error_max_structured_output_retries"
# What goes through the cache comes apart.
INPUT_TOKENS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def describe_model() -> str:
    """Returns the name of the model, or raises ModelError without a subscription signed in."""
    match _run_claude(["auth", "status"]):
        case {"loggedIn": True, "authMethod": str(method)} if method in SUBSCRIPTION_SIGN_INS:
            return MODEL
    raise ModelError


def compute_fingerprint() -> str:
    """Returns a fingerprint of everything that is asked first, except the note."""
    request = [_build_arguments(Question(INSTRUCTIONS)), SETTINGS, INSTRUCTIONS, write_message("")]
    return sha256(json.dumps(request).encode()).hexdigest()


def ask_claude(text: AuthorizedText, question: Question | None = None) -> ModelAnswer:
    """Asks for every fact of a note, or another question. Without an answer, raises ModelError."""
    if not isinstance(text, AuthorizedText):
        # The original note also has a text, and would be sent as it is.
        raise TypeError("only an authorized text can be sent")
    question = question or Question(INSTRUCTIONS)
    message = write_message(text.text)
    reply = _run_claude(_build_arguments(question), message, question.instructions)
    try:
        if not _is_answered(reply):
            raise ModelError
        usage = reply["usage"]
        input_tokens = sum(usage[name] for name in INPUT_TOKENS)
        output_tokens = usage["output_tokens"]
        if not isinstance(output_tokens, int):
            raise ModelError
        return ModelAnswer(_read_content(reply), input_tokens, output_tokens)
    except (KeyError, TypeError, RecursionError):
        raise ModelError from None


def _is_answered(reply: dict) -> bool:
    """Tells whether this model answered, even with another form."""
    if reply["subtype"] == ANOTHER_FORM:
        # Here Claude Code does not say which model it was, and there is no answer to record.
        return True
    # With any other model, the recording would name one that did not answer.
    return not reply["is_error"] and list(reply["modelUsage"]) == [MODEL]


def _read_content(reply: dict) -> str:
    """Returns the answer as the text of a JSON, or an empty text if it has another form."""
    answer = reply.get("structured_output")
    if reply["is_error"] or answer is None:
        return ""
    return json.dumps(answer, ensure_ascii=False)


def _build_arguments(question: Question) -> list[str]:
    """Returns the arguments of a question. The note is not here: other programs can see them."""
    schema = json.dumps(build_schema(question.facts))
    return [*OPTIONS, "--model", MODEL, "--json-schema", schema]


def _build_environment() -> dict[str, str]:
    """Returns the environment without what could change who answers or who pays."""
    names = [
        name
        for name in os.environ
        if name in KEPT_VARIABLES or not name.startswith(REMOVED_PREFIXES)
    ]
    return {name: os.environ[name] for name in names} | SETTINGS


def _run_claude(arguments: list[str], message: str = "", instructions: str = "") -> object:
    """Runs Claude Code in a new folder and returns its reply, or raises ModelError."""
    # Windows would look first in the current folder, and run whatever file has that name there.
    os.environ["NODEFAULTCURRENTDIRECTORYINEXEPATH"] = "1"
    program = shutil.which("claude")
    # An empty entry or a dot in the PATH also means the current folder, and gives a relative path.
    if program is None or not os.path.isabs(program):
        raise ModelError
    try:
        with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            (Path(folder) / INSTRUCTIONS_FILE).write_bytes(instructions.encode())
            finished = subprocess.run(
                [program, *arguments],
                input=message.encode(),
                capture_output=True,
                cwd=folder,
                env=_build_environment(),
                timeout=MAXIMUM_WAIT_SECONDS,
            )
        # The exit code is not looked at: a failed answer also comes as a reply, with its tokens.
        return json.loads(finished.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
        # The original error may repeat the reply or a path.
        raise ModelError from None
