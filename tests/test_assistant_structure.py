"""Checks what the assistant may know and who may use the network, by looking at the imports."""

import ast
from pathlib import Path

import pytest

import trial_screening
from trial_screening.assistant.ollama import INSTRUCTIONS
from trial_screening.domain import Criterion
from trial_screening.study.names import MENTION_NAMES

PACKAGE = Path(trial_screening.__file__).parent
NETWORK_MODULES = {"asyncio", "ftplib", "http", "smtplib", "socket", "ssl", "subprocess", "urllib"}
# With any of these, the assistant could answer what decides instead of what the note says.
FORBIDDEN_MODULES = (
    "trial_screening.study.thresholds",
    "trial_screening.eligibility",
    "trial_screening.keyword_rule",
    "trial_screening.measurement",
)


def find_imported_names(path):
    """Returns every module a file imports, and every name it takes from one."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports would hide the module from this check"
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_r6_only_the_clients_of_the_models_can_take_a_note_out():
    users = {
        path.relative_to(PACKAGE).as_posix()
        for path in PACKAGE.rglob("*.py")
        if NETWORK_MODULES & {name.split(".")[0] for name in find_imported_names(path)}
    }
    assert users == {"assistant/claude.py", "assistant/ollama.py"}


@pytest.mark.parametrize(
    "path", sorted((PACKAGE / "assistant").glob("*.py")), ids=lambda path: path.stem
)
def test_d2_the_assistant_does_not_know_limits_or_answers(path):
    assert not [name for name in find_imported_names(path) if name.startswith(FORBIDDEN_MODULES)]


@pytest.mark.parametrize("criterion", Criterion)
def test_the_instructions_name_everything_that_the_verification_looks_for(criterion):
    assert [name for name in MENTION_NAMES[criterion] if name not in INSTRUCTIONS] == []
