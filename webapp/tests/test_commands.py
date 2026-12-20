"""Checks the process of an evaluation with invented programs, and the real commands."""

import sys
import time

import pytest
from sample_project import build_run, save_sample, write_notes

import commands
from commands import (
    EvaluationProcess,
    explain_error,
    find_error,
    find_progress,
    find_saved_run,
    measure,
    read_log,
)
from trial_screening import cli
from trial_screening.storage import list_runs, load_run

NOTES = """\
nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto
NOTA-101,PAC-901,7,1,MED-03,"Paciente de 58 años. Usa insulina NPH."
NOTA-102,PAC-902,7,1,MED-03,Control sin novedades.
"""
# The answer of one note, whatever its code is.
ANSWERS = """\
nota_id,resultado,edad,diagnostico,hba1c,embarazo,renal,insulina,otro_estudio
{},revisar,sin_info,sin_info,sin_info,no_aplica,sin_info,sin_info,sin_info
"""
WAIT_SECONDS = 30


@pytest.fixture
def evaluation():
    """The evaluation of the app, which never stays running after a test."""
    process = EvaluationProcess()
    yield process
    process.cancel()


def use_program(monkeypatch, code):
    """Puts this program in the place of the command."""
    monkeypatch.setattr(commands, "PROGRAM", (sys.executable, "-c", code))


def wait_until(condition):
    """Waits for something that another process does."""
    limit = time.monotonic() + WAIT_SECONDS
    while not condition():
        assert time.monotonic() < limit, "it took too long"
        time.sleep(0.05)


def test_rf1_the_keyword_rule_evaluates_the_notes_with_and_without_an_official_answer(
    project, evaluation
):
    write_notes(project, NOTES)
    (project / cli.OFFICIAL_LABELS).write_text("nota_id\nNOTA-102\n", encoding="utf-8")
    evaluation.start("Regla simple", ("--evaluator", "keyword_rule"))
    wait_until(lambda: not evaluation.is_running)
    assert evaluation.exit_code == 0, read_log()
    [saved] = list_runs(cli.DATABASE)
    assert find_saved_run(read_log()) == saved.run_id
    assert [note.note_id for note in load_run(cli.DATABASE, saved.run_id).evaluations] == [
        "NOTA-101",
        "NOTA-102",
    ]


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


def test_the_saved_run_is_the_one_that_the_command_names():
    output = "Grabación: data/recorded/1.json\nCorrida 7, asistente: 30 notas evaluadas"
    assert find_saved_run(output) == 7
    assert find_saved_run("Nota 7 de 30\nError: model_not_ready") is None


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


def test_a_failure_is_explained_without_the_options_of_the_command(project, evaluation):
    write_notes(project, NOTES)
    (project / cli.OFFICIAL_LABELS).write_text("nota_id\nNOTA-102\n", encoding="utf-8")
    evaluation.start("Grabación", ("--model", "recording", "--recording", "nothing.json"))
    wait_until(lambda: not evaluation.is_running)
    assert evaluation.exit_code == 1
    message = explain_error(find_error(read_log()))
    assert message.startswith("El archivo de la grabación no está")
    assert "--" not in message


def test_a_failure_without_a_code_is_also_explained():
    assert explain_error(find_error("")) == "Ocurrió un error que no se esperaba. (Código: unknown)"


def test_a_run_that_cannot_be_measured_says_why():
    is_measured, message = measure(save_sample(build_run()), None, is_official=False)
    assert not is_measured
    assert message.endswith("(Código: unreadable_recording)")


@pytest.mark.parametrize(
    ("is_official", "title"),
    [
        (True, "# Medición: 1 notas con respuesta oficial"),
        (False, "# Medición: 1 notas sin etiqueta oficial"),
    ],
)
def test_d123_a_run_is_measured_with_the_answers_that_were_chosen(
    project, evaluation, is_official, title
):
    write_notes(project, NOTES)
    for path, note_id in ((cli.OFFICIAL_LABELS, "NOTA-102"), (cli.UNLABELED_ANSWERS, "NOTA-101")):
        (project / path).parent.mkdir(parents=True, exist_ok=True)
        (project / path).write_text(ANSWERS.format(note_id), encoding="utf-8")
    evaluation.start("Regla simple", ("--evaluator", "keyword_rule"))
    wait_until(lambda: not evaluation.is_running)
    run_id = find_saved_run(read_log())
    is_measured, report = measure(run_id, None, is_official)
    assert is_measured, report
    assert report.splitlines()[0] == title
