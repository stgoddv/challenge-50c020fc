"""Checks what the web app may use, and its configuration, by looking at its files."""

import ast
import tomllib
from pathlib import Path

import pytest

import commands
from trial_screening.notes.reading import NoteSelection

WEBAPP = Path(commands.__file__).parent
MODULES = sorted(WEBAPP.glob("*.py"))
CONFIGURATION = tomllib.loads((WEBAPP / ".streamlit/config.toml").read_text(encoding="utf-8"))
# With any of these, a page could show a note, its personal data or what was sent to the model.
FORBIDDEN_NAMES = {
    "sqlite3",
    "trial_screening.domain.Note",
    "trial_screening.notes.reading.read_official_notes",
    "trial_screening.notes.reading.read_own_notes",
    "trial_screening.assistant.recording.read_recording",
    "trial_screening.assistant.recording.load_recording",
    "trial_screening.screening",
    "trial_screening.privacy",
    "trial_screening.measurement.answers",
}


def find_imported_names(path):
    """Returns every module a file imports, and every name it takes from one."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.stem)
def test_d89_no_page_can_read_a_note(path):
    assert not find_imported_names(path) & FORBIDDEN_NAMES


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.stem)
def test_no_page_reads_the_official_answers(path):
    """Only the command of measuring does, in another process, and the page shows its report."""
    content = path.read_text(encoding="utf-8")
    assert "OFFICIAL_LABELS" not in content
    assert "etiquetas" not in content
    assert "--official" not in content or path.stem == "commands"


def test_rf1_every_note_is_evaluated():
    """Until the official measurement ended, it was only the notes without an official answer."""
    assert commands.NOTE_SELECTION is NoteSelection.ALL


def test_only_this_computer_can_open_it_and_nothing_goes_out():
    assert CONFIGURATION["server"]["address"] == "127.0.0.1"
    assert CONFIGURATION["browser"]["gatherUsageStats"] is False
    assert CONFIGURATION["client"]["showErrorDetails"] == "none"
    assert CONFIGURATION["server"]["showEmailPrompt"] is False
    assert CONFIGURATION["logger"]["hideWelcomeMessage"] is True
    for font in CONFIGURATION["theme"]["fontFaces"]:
        assert (WEBAPP / font["url"].removeprefix("app/")).is_file()
    assert "http" not in (WEBAPP / "style.css").read_text(encoding="utf-8")
    # Streamlit asks another computer for the icon of the tab, unless it is a file.
    assert "page_icon=ICON" in (WEBAPP / "app.py").read_text(encoding="utf-8")
    assert (WEBAPP / "static/icon.svg").is_file()
