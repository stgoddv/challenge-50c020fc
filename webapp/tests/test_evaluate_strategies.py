"""Checks what one press of «Evaluar» leaves, with invented notes and an invented model."""

from contextlib import redirect_stderr, redirect_stdout

import pytest
from sample_project import write_notes

import commands
import evaluate_strategies
from assistant_cases import InventedModel, answer_with, find
from commands import (
    EvaluationProcess,
    compare_with_official,
    explain_error,
    find_error,
    read_log,
)
from figures import read_columns, read_figures
from strategies import EVALUATION_ORDER, group_runs
from trial_screening import cli
from trial_screening.assistant import ollama
from trial_screening.domain import Evaluator, Verification
from trial_screening.notes.reading import NoteSelection, read_official_notes
from trial_screening.screening import record_answers
from trial_screening.storage import list_runs, load_alerts, load_run

NOTES = """\
nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto
NOTA-101,PAC-901,7,1,MED-03,"Paciente de 58 años. Usa insulina NPH."
NOTA-102,PAC-902,7,1,MED-03,Control sin novedades.
"""
ANSWERS = """\
nota_id,resultado,edad,diagnostico,hba1c,embarazo,renal,insulina,otro_estudio
NOTA-102,revisar,sin_info,sin_info,sin_info,no_aplica,sin_info,sin_info,sin_info
"""
MODEL = "invented:1b"


@pytest.fixture(autouse=True)
def notes(project):
    """Two notes, and the official answer of one of them."""
    write_notes(project, NOTES)
    (project / cli.OFFICIAL_LABELS).write_text(ANSWERS, encoding="utf-8")


@pytest.fixture
def model():
    """A model that knows both notes."""
    insulin = find("Usa insulina NPH", "uses")
    return InventedModel(
        {
            "58 años": answer_with(age=find("58 años", "58 años"), insulin=insulin),
            "Control": answer_with(),
        }
    )


def record(model):
    """Leaves a recording, and returns its path as the page gives it."""
    batch = read_official_notes(cli.OFFICIAL_NOTES, cli.OFFICIAL_LABELS, NoteSelection.ALL)
    path = record_answers(batch, model, MODEL, ollama.compute_fingerprint(), cli.RECORDINGS)
    return path.as_posix()


def evaluate(*source):
    """Evaluates here, with what is printed in the log as in the other process."""
    commands.LOG.parent.mkdir(exist_ok=True)
    with (
        commands.LOG.open("w", encoding="utf-8") as log,
        redirect_stdout(log),
        redirect_stderr(log),
    ):
        return evaluate_strategies.main(source)


def test_rf1_one_press_evaluates_every_note_with_the_three_strategies(model):
    """Until the official measurement ended, it was only the notes without an official answer."""
    recording = record(model)
    evaluation = EvaluationProcess()
    evaluation.start("Grabación", ("--model", "recording", "--recording", recording))
    evaluation._process.wait(timeout=60)
    assert evaluation.exit_code == 0, read_log()
    [saved] = group_runs(list_runs(cli.DATABASE))
    assert not saved.missing
    assert commands.find_saved_runs(read_log()) == {run.run_id for run in saved.runs}
    for run in saved.runs:
        notes = load_run(cli.DATABASE, run.run_id).evaluations
        assert [note.note_id for note in notes] == ["NOTA-101", "NOTA-102"]


def test_a_model_is_asked_once_for_the_three_strategies(monkeypatch, model):
    monkeypatch.setattr(ollama, "describe_model", lambda: MODEL)
    monkeypatch.setattr(ollama, "ask_ollama", model)
    assert evaluate("--model", "ollama") == 0, read_log()
    assert len(model.received) == 2
    runs = [load_run(cli.DATABASE, saved.run_id) for saved in list_runs(cli.DATABASE)]
    assert [run.verification or run.evaluator for run in runs] == list(EVALUATION_ORDER)
    [recording] = cli.RECORDINGS.glob("*.json")
    assert [run.recording_file for run in runs] == [recording.as_posix()] * 2 + [None]


@pytest.mark.parametrize(
    ("source", "code"),
    [
        (("--model", "ollama"), "model_not_ready"),
        (("--model", "recording", "--recording", "nothing.json"), "unreadable_recording"),
    ],
)
def test_without_answers_nothing_is_saved(source, code):
    """The keyword rule alone would look like an evaluation."""
    assert evaluate(*source) == 1
    assert find_error(read_log()) == code
    # The advice of the command names its options, which nobody sees in the page.
    assert "--" not in explain_error(code)
    assert list_runs(cli.DATABASE) == ()


def test_the_others_are_saved_if_one_fails(monkeypatch, model):
    recording = record(model)
    evaluate_command = cli.main
    monkeypatch.setattr(
        cli, "main", lambda arguments: 1 if "none" in arguments else evaluate_command(arguments)
    )
    assert evaluate("--model", "recording", "--recording", recording) == 1
    [saved] = group_runs(list_runs(cli.DATABASE))
    assert saved.missing == (Verification.NONE,)


def test_every_strategy_of_the_assistant_creates_alerts_and_the_keyword_rule_does_not(model):
    evaluate("--model", "recording", "--recording", record(model))
    [saved] = group_runs(list_runs(cli.DATABASE))
    for strategy in (Verification.NONE, Verification.CODE):
        assert load_alerts(cli.DATABASE, saved.find_run(strategy).run_id)
    assert not load_alerts(cli.DATABASE, saved.find_run(Evaluator.KEYWORD_RULE).run_id)


def test_hu5_the_figures_come_from_the_official_answers_and_show_no_note(model):
    evaluate("--model", "recording", "--recording", record(model))
    comparison = compare_with_official([run.run_id for run in list_runs(cli.DATABASE)])
    assert "NOTA-102" not in comparison
    figures = read_figures(comparison)
    assert [(each.right_outcomes, each.total) for each in figures] == [(1, 1)] * 3
    right_values = [each["Criterios correctos, de 7 por nota"] for each in read_columns(comparison)]
    assert right_values == ["7 de 7"] * 3
