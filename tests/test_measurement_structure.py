"""Checks who can see the expected answers, and that measuring does not reuse what it checks."""

import ast
from pathlib import Path

import trial_screening

PACKAGE = Path(trial_screening.__file__).parent
MEASUREMENT = "trial_screening.measurement"
CHECKED_BY_MEASUREMENT = (
    "trial_screening.privacy",
    "trial_screening.notes.quotes",
    "trial_screening.keyword_rule",
    "trial_screening.eligibility",
    "trial_screening.alerts",
)


def find_imports(path):
    """Returns the modules a file imports. "from a import b" counts as "a" and as "a.b"."""
    modules = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports would hide the module from this check"
            modules.add(node.module)
            modules.update(f"{node.module}.{alias.name}" for alias in node.names)
    return modules


def imports_any(path, forbidden):
    """Tells whether a file imports one of the modules, or something inside them."""
    return any(
        module == name or module.startswith(f"{name}.")
        for module in find_imports(path)
        for name in forbidden
    )


def split_files():
    """Returns the files of the measurement, and all the others."""
    files = set(PACKAGE.rglob("*.py"))
    own = {path for path in files if path.is_relative_to(PACKAGE / "measurement")}
    return own, files - own


def test_only_the_command_uses_the_measurement():
    _, others = split_files()
    users = {path.name for path in others if imports_any(path, (MEASUREMENT,))}
    assert users <= {"cli.py"}


def test_the_measurement_does_not_use_what_it_checks():
    own, _ = split_files()
    assert own
    assert [path.name for path in own if imports_any(path, CHECKED_BY_MEASUREMENT)] == []
