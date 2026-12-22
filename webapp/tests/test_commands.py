"""Checks the process of an evaluation with invented programs, and the real commands."""

import sys
import time

import pytest
from sample_project import build_run, save_sample

import commands
from commands import (
    CommandError,
    EvaluationProcess,
    compare_with_official,
    explain_error,
    find_error,
    find_progress,
    find_recording,
    find_saved_runs,
    read_log,
)

WAIT_SECONDS = 30


@pytest.fixture
def evaluation():
    """The evaluation of the app, which never stays running after a test."""
    process = EvaluationProcess()
    yield process
    process.cancel()


def use_program(monkeypatch, code):
    """Puts this program in the place of the command."""
    monkeypatch.setattr(commands, "EVALUATION", (sys.executable, "-c", code))


def wait_until(condition):
    """Waits for something that another process does."""
    limit = time.monotonic() + WAIT_SECONDS
    while not condition():
        assert time.monotonic() < limit, "it took too long"
        time.sleep(0.05)


def test_the_progress_is_read_while_it_runs(monkeypatch, evaluation):
    use_program(
        monkeypatch,
        "import time\nfor n in (1, 2): print(f'Nota {n} de 30', flush=True)\ntime.sleep(60)",
    )
    evaluation.start("Ollama", ())
    wait_until(lambda: find_progress(read_log()) == (2, 30))
    assert evaluation.is_running
    assert evaluation.exit_code is None


def test_a_command_that_does_not_say_its_progress_also_works():
    assert find_progress("") is None
    assert find_progress("Preguntando al modelo.\nCorrida 1, asistente: 30 notas") is None


def test_the_saved_runs_are_the_ones_that_the_command_names():
    output = (
        "Grabación: data/recorded/1.json\nCorrida 7, asistente: 30 notas evaluadas\n"
        "Avisos guardados: 3.\nCorrida 8, regla simple: 30 notas evaluadas"
    )
    assert find_saved_runs(output) == {7, 8}
    assert find_recording(output) == "data/recorded/1.json"
    assert find_saved_runs("Nota 7 de 30\nError: model_not_ready") == set()
    assert find_recording("Nota 7 de 30\nError: model_not_ready") is None


def test_there_is_only_one_evaluation_at_a_time(monkeypatch, evaluation):
    use_program(monkeypatch, "import time; print('first', flush=True); time.sleep(60)")
    evaluation.start("Ollama", ())
    wait_until(lambda: "first" in read_log())
    evaluation.start("Claude", ())
    assert evaluation.source == "Ollama"
    assert "first" in read_log()


def test_cancelling_stops_the_program_and_not_only_the_one_that_started_it(
    monkeypatch, evaluation, tmp_path
):
    """In Windows, the Python of an environment starts another one, which could stay."""
    signs = tmp_path / "signs"
    code = f"import time\nwhile True: open({str(signs)!r}, 'a').write('x'); time.sleep(0.05)"
    use_program(monkeypatch, code)
    evaluation.start("Ollama", ())
    wait_until(signs.exists)
    evaluation.cancel()
    assert evaluation.is_cancelled
    assert not evaluation.is_running
    time.sleep(0.3)
    size = signs.stat().st_size
    time.sleep(0.5)
    assert signs.stat().st_size == size


def test_a_failure_without_a_code_is_also_explained():
    assert explain_error(find_error("")) == "Ocurrió un error que no se esperaba. (Código: unknown)"


def test_a_run_that_cannot_be_measured_says_why():
    with pytest.raises(CommandError, match="^unreadable$"):
        compare_with_official([save_sample(build_run())])
