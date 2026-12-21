"""Checks that the package can be imported, and that it needs nothing else."""

import ast
import tomllib
from pathlib import Path

import trial_screening

PROJECT = Path(__file__).parent.parent
PACKAGE = Path(trial_screening.__file__).parent


def test_package_can_be_imported():
    assert trial_screening.__doc__


def test_the_program_needs_no_other_package():
    project = tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["dependencies"] == []


def test_d147_the_program_does_not_know_the_web_app():
    """It would stop working where the web app is not installed."""
    forbidden = {"streamlit", "webapp"} | {path.stem for path in (PROJECT / "webapp").glob("*.py")}
    imported = set()
    for path in PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module.split(".")[0])
    assert "trial_screening" in imported
    assert not imported & forbidden
