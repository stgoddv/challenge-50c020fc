"""Checks that a published recording can still be repeated, with every note that it has.

It has the notes with an official answer. So a failure says only how many notes do not match, or
which report, without any code or text.
"""

import json
import re
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import pytest

from trial_screening import cli
from trial_screening.assistant import claude, ollama
from trial_screening.assistant.recording import load_recording
from trial_screening.domain import Evaluator
from trial_screening.notes.reading import NoteSelection, read_official_notes
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText
from trial_screening.screening import run_screening

PROJECT = Path(__file__).parent.parent
OFFICIAL_NOTES = ("--notes", "all")
NEW_NOTES = ("--own-notes", "data/trap-cases/second-reserved-notes.toml")


def would_be_sent(exchange, texts):
    """Tells whether the text that was sent is the one that would be sent today."""
    if exchange.sent_text is None:
        # A person withdrew it, so there is nothing to compare.
        return True
    try:
        return AuthorizedText(redact(texts[exchange.note_id])).text == exchange.sent_text
    except Exception:
        # In a failure, pytest would show the arguments of the function that raised it: the note.
        return False


@pytest.mark.parametrize(("name", "client"), [("ollama", ollama), ("claude", claude)])
def test_every_note_of_a_published_recording_can_be_repeated(name, client):
    path = PROJECT / cli.RECORDINGS / f"{name}.json"
    exchanges = load_recording(path, {client.compute_fingerprint()}).exchanges
    notes, labels = PROJECT / cli.OFFICIAL_NOTES, PROJECT / cli.OFFICIAL_LABELS
    batch = read_official_notes(notes, labels, NoteSelection.ALL)
    texts = {note.note_id: note.text for note in batch.notes}
    not_repeatable = sum(not would_be_sent(exchange, texts) for exchange in exchanges)
    assert not_repeatable == 0


@pytest.mark.parametrize(
    ("name", "report"),
    [
        ("ollama", "3-segunda-medicion-modelo-local.md"),
        ("claude", "4-segunda-medicion-claude-haiku.md"),
        ("ollama", "10-tercera-medicion-modelo-local.md"),
    ],
)
def test_rnf5_the_published_figures_can_be_obtained_again(name, report, tmp_path, monkeypatch):
    """Evaluates and measures again from the recording, and compares every table of results."""
    recording = (cli.RECORDINGS / f"{name}.json").as_posix()
    commands = (
        ("evaluate", *OFFICIAL_NOTES, "--recording", recording),
        ("evaluate", *OFFICIAL_NOTES, "--evaluator", "keyword_rule"),
        ("measure", "--official", "--run", "1", "--compare-with", "2"),
    )
    require_published_figures(commands, report, tmp_path, monkeypatch)


@pytest.mark.parametrize(
    ("name", "notes", "report"),
    [
        ("new-notes/ollama", NEW_NOTES, "7-tercera-medicion-estrategias-modelo-local.md"),
        ("new-notes/claude", NEW_NOTES, "8-tercera-medicion-estrategias-claude-haiku.md"),
        ("ollama", OFFICIAL_NOTES, "11-tercera-medicion-oficial-estrategias-modelo-local.md"),
        ("claude", OFFICIAL_NOTES, "12-tercera-medicion-oficial-estrategias-claude-haiku.md"),
    ],
)
def test_rnf5_the_published_comparisons_can_be_obtained_again(
    name, notes, report, tmp_path, monkeypatch
):
    """Evaluates with every way to confirm a fact, in the order of the published columns."""
    recording = (cli.RECORDINGS / f"{name}.json").as_posix()
    official = ("--official",) if notes == OFFICIAL_NOTES else ()
    commands = (
        *(
            ("evaluate", *notes, "--recording", recording, "--verify", verification)
            for verification in ("none", "code", "second-round")
        ),
        ("evaluate", *notes, "--evaluator", "keyword_rule"),
        ("compare", *official, "--runs", "1", "2", "3", "4"),
    )
    require_published_figures(commands, report, tmp_path, monkeypatch)


def test_rnf5_the_published_errors_on_the_new_notes_can_be_obtained_again(tmp_path, monkeypatch):
    recording = (cli.RECORDINGS / "new-notes/ollama.json").as_posix()
    commands = (
        ("evaluate", *NEW_NOTES, "--recording", recording),
        ("evaluate", *NEW_NOTES, "--evaluator", "keyword_rule"),
        ("measure", "--run", "1", "--compare-with", "2"),
    )
    report = "9-tercera-medicion-notas-nuevas.md"
    require_published_figures(commands, report, tmp_path, monkeypatch)


@pytest.mark.parametrize(
    ("name", "digest"), [("ollama", "13d4d921edf3ebda"), ("claude", "12f3077abd20c5c3")]
)
def test_by_default_every_criterion_and_quote_is_the_same_as_when_it_was_published(
    name, digest, tmp_path
):
    """The figures of a report could stay the same although two notes changed."""
    notes, labels = PROJECT / cli.OFFICIAL_NOTES, PROJECT / cli.OFFICIAL_LABELS
    batch = read_official_notes(notes, labels, NoteSelection.ALL)
    path = PROJECT / cli.RECORDINGS / f"{name}.json"
    _, run = run_screening(batch, notes, Evaluator.ASSISTANT, tmp_path / "results.db", path)
    results = json.dumps([asdict(note) for note in run.evaluations], ensure_ascii=False)
    assert sha256(results.encode()).hexdigest()[:16] == digest


def require_published_figures(commands, report, tmp_path, monkeypatch):
    """Runs the commands on a new database, the last one with a report, and compares its tables."""
    monkeypatch.chdir(PROJECT)
    monkeypatch.setattr(cli, "DATABASE", tmp_path / "results.db")
    repeated = tmp_path / "report.md"
    *evaluations, write_report = commands
    for command in (*evaluations, (*write_report, "--report", str(repeated))):
        assert cli.main(command) == 0
    published = read_figures(PROJECT / "reports" / report)
    assert published
    is_equal = read_figures(repeated) == published
    assert is_equal, f"the recording no longer gives the figures of reports/{report}"


def read_figures(path):
    """Returns the rows of a report that do not depend on the date, the run or a private list."""
    rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line[:1] == "|"]
    # CA3 needs the list of personal data, which is not published.
    kept = [row for row in rows if " UTC | " not in row and not row.startswith("| CA3.")]
    return [re.sub(r"Corrida \d+", "", row) for row in kept]
