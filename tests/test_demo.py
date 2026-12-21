"""Checks the demo as whoever has only Python runs it: in another process, without the package."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from assistant_cases import CANDIDATE_TEXT, MODEL_NAME, InventedModel
from trial_screening import cli
from trial_screening.assistant import ollama
from trial_screening.notes.reading import NoteSelection, read_official_notes
from trial_screening.screening import record_answers

PROJECT = Path(__file__).parent.parent
# The demo shows this doctor and this patient.
NOTES = f"""\
nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto
NOTA-101,PAC-340,7,1,MED-06,"{CANDIDATE_TEXT}"
NOTA-102,PAC-902,7,1,MED-06,El paciente usa insulina NPH.
"""
# Only the first one has an official answer.
LABELS = """\
nota_id,resultado,edad,diagnostico,hba1c,embarazo,renal,insulina,otro_estudio
NOTA-101,candidato,cumple,cumple,cumple,no_aplica,no_cumple,no_cumple,no_cumple
"""

DATE = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d UTC")


@pytest.fixture
def project(tmp_path):
    """A copy of the project with invented official notes, and without their recording."""
    shutil.copy(PROJECT / "demo.py", tmp_path)
    shutil.copytree(PROJECT / "src", tmp_path / "src", ignore=shutil.ignore_patterns("__pycache__"))
    for path, content in (
        (tmp_path / cli.OFFICIAL_NOTES, NOTES),
        (tmp_path / cli.OFFICIAL_LABELS, LABELS),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    # These notes are ours, so the published ones are used.
    for name in (
        "data/trap-cases/second-reserved-notes.toml",
        "data/recorded/new-notes/ollama.json",
    ):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(PROJECT / name, tmp_path / name)
    return tmp_path


@pytest.fixture
def recording(project):
    """The published recording, with the answers of an invented model."""
    batch = read_official_notes(
        project / cli.OFFICIAL_NOTES, project / cli.OFFICIAL_LABELS, NoteSelection.ALL
    )
    fingerprint = ollama.compute_fingerprint()
    path = record_answers(batch, InventedModel(), MODEL_NAME, fingerprint, project / cli.RECORDINGS)
    return path.rename(project / cli.PUBLISHED_RECORDING)


def run_python(*arguments):
    """Runs Python without the installed packages. Returns its exit code and what it printed."""
    finished = subprocess.run(
        [sys.executable, "-S", *map(str, arguments)], capture_output=True, encoding="utf-8"
    )
    return finished.returncode, finished.stdout, finished.stderr


def test_the_demo_shows_every_step_and_can_be_repeated(project, recording):
    for _ in range(2):
        code, output, errors = run_python(project / "demo.py")
        assert (code, errors) == (0, "")
        assert re.findall(r"^\$ trial-screening (\S+)", output, re.MULTILINE) == [
            "evaluate",
            "list-alerts",
            "show-patient",
            "evaluate",
            "measure",
            *["evaluate"] * 4,
            "compare",
        ]
        assert "Corrida 1, asistente: 2 notas evaluadas y 0 no procesadas." in output
        assert "Corrida 2, regla simple: 2 notas evaluadas y 0 no procesadas." in output
        assert "PAC-340 podría calificar para el estudio EST-01." in output
        assert "| **Resultados correctos** | 27 o más (meta propia) | **1 de 1" in output
        assert "Los resultados son solo de las 1 notas con respuesta oficial." in output
        assert "CA3. Ningún dato personal a la vista | Pendiente" in output
        assert "Aciertos por criterio" not in output
        assert "# Comparación: 12 casos propios" in output


def test_the_published_output_is_the_one_of_today(tmp_path):
    """The dates change each time. A failure does not show the output, which quotes the notes."""
    shutil.copy(PROJECT / "demo.py", tmp_path)
    for folder in ("src", "data"):
        shutil.copytree(PROJECT / folder, tmp_path / folder)
    code, output, errors = run_python(tmp_path / "demo.py")
    assert (code, errors) == (0, "")
    published = (PROJECT / "reports/salida-demo.txt").read_text(encoding="utf-8")
    is_current = DATE.sub("", published) == DATE.sub("", output)
    assert is_current, "reports/salida-demo.txt is old: save the output of demo.py in it again"


def test_the_demo_does_not_touch_the_runs_of_the_user(project, recording):
    database = project / cli.DATABASE
    database.parent.mkdir()
    database.write_text("the runs of the user", encoding="utf-8")
    assert run_python(project / "demo.py")[0] == 0
    assert database.read_text(encoding="utf-8") == "the runs of the user"


@pytest.mark.parametrize("name", ["demo.db", "demo-report.md"])
def test_a_file_that_cannot_be_replaced_stops_the_demo(project, recording, name):
    """A folder with its name cannot be removed as a file, like one open in another program."""
    (project / "output" / name).mkdir(parents=True)
    code, output, errors = run_python(project / "demo.py")
    assert (code, output) == (1, "")
    assert errors.startswith(f"No se puede reemplazar output/{name}.")
    assert "Traceback" not in errors


def test_without_a_recording_the_demo_says_what_to_do(project):
    code, output, errors = run_python(project / "demo.py")
    assert (code, output) == (1, "")
    assert errors.startswith("Falta la grabación publicada del modelo")
    assert "--evaluator keyword_rule" in errors
    assert not (project / "output").exists()


def test_a_recording_of_other_instructions_stops_the_demo(project, recording):
    content = recording.read_text(encoding="utf-8")
    recording.write_text(content.replace(ollama.compute_fingerprint(), "5b1f"), encoding="utf-8")
    code, output, errors = run_python(project / "demo.py")
    assert code == 1
    assert "list-alerts" not in output
    assert errors.startswith("Error: outdated_recording\n")
    assert errors.endswith("evaluate --notes all --model ollama\n")
    assert "Traceback" not in errors


def test_an_older_python_is_told_which_one_it_needs(project, recording):
    program = "import runpy, sys; sys.version_info = (3, 11); runpy.run_path(sys.argv[1])"
    code, output, errors = run_python("-c", program, project / "demo.py")
    assert (code, output) == (1, "")
    assert errors.startswith("Se necesita Python 3.12 o superior")
