"""Measures against the official answers, from end to end, in a project where all is invented.

The runs are made without the command of evaluating, which reads whatever is in the current folder:
no fault here could evaluate the real notes.
"""

import csv

import pytest

from assistant_cases import BLOCKED_TEXT, CANDIDATE_TEXT, INSULIN_TEXT, MODEL_NAME, InventedModel
from trial_screening.assistant import ollama
from trial_screening.assistant.model import ModelAnswer
from trial_screening.cli import (
    DATABASE,
    OFFICIAL_LABELS,
    OFFICIAL_NOTES,
    UNLABELED_ANSWERS,
    main,
)
from trial_screening.domain import Evaluator
from trial_screening.notes.reading import NoteSelection, read_official_notes, read_own_notes
from trial_screening.screening import record_answers, run_screening

CRITERIA = ("edad", "diagnostico", "hba1c", "embarazo", "renal", "insulina", "otro_estudio")
NO_DATA = dict.fromkeys(CRITERIA, "sin_info") | {"embarazo": "no_aplica"}
CANDIDATE = {
    "resultado": "candidato",
    **dict.fromkeys(CRITERIA[:3], "cumple"),
    "embarazo": "no_aplica",
    **dict.fromkeys(CRITERIA[4:], "no_cumple"),
}

# In the first five there is, in this order: nothing wrong, a discarded candidate, a discarded
# patient to review, a wrong age with the right outcome, and a note that is not processed.
TEXTS = {
    "NOTA-101": CANDIDATE_TEXT,
    "NOTA-102": INSULIN_TEXT,
    "NOTA-103": "El paciente usa insulina NPH.",
    "NOTA-104": "Control. El paciente usa insulina NPH.",
    "NOTA-105": BLOCKED_TEXT,
    "NOTA-201": f"Sra. Ana Pino. {CANDIDATE_TEXT}",
    "NOTA-202": BLOCKED_TEXT,
}
ANSWERS = {
    "NOTA-101": CANDIDATE,
    "NOTA-102": CANDIDATE,
    "NOTA-103": {"resultado": "revisar", **NO_DATA},
    "NOTA-104": {"resultado": "no_candidato", **NO_DATA, "edad": "cumple", "insulina": "cumple"},
    "NOTA-105": {"resultado": "no_candidato", **NO_DATA, "insulina": "cumple"},
}
OWN_NOTE = """
[[note]]
nota_id = "CASO-001"
paciente_id = "PAC-801"
sexo_biologico_codigo = "1"
medico_id = "MED-01"
texto = "Usa insulina."
"""


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture(autouse=True)
def project(tmp_path, monkeypatch):
    """A project folder with invented notes and answers in the place of the official ones."""
    notes = [
        {
            "nota_id": note_id,
            "paciente_id": f"PAC-{note_id[-3:]}",
            "sexo_biologico_codigo": "1",
            "medico_id": "MED-01",
            "texto": text,
        }
        for note_id, text in TEXTS.items()
    ]
    write_csv(tmp_path / OFFICIAL_NOTES, notes)
    labels = [{"nota_id": note_id, **words} for note_id, words in ANSWERS.items()]
    write_csv(tmp_path / OFFICIAL_LABELS, labels)
    write_csv(tmp_path / UNLABELED_ANSWERS, [{"nota_id": "NOTA-201", **CANDIDATE}])
    (tmp_path / "own.toml").write_text(OWN_NOTE, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def read_notes(project, selection):
    return read_official_notes(project / OFFICIAL_NOTES, project / OFFICIAL_LABELS, selection)


def run_rule(project, selection=NoteSelection.ALL):
    batch = read_notes(project, selection)
    run_screening(batch, OFFICIAL_NOTES, Evaluator.KEYWORD_RULE, DATABASE)


def run_assistant(project, name):
    """Asks the invented model about every note. Each time it says that it read other tokens."""
    batch, model = read_notes(project, NoteSelection.ALL), InventedModel()

    def ask(text):
        return ModelAnswer(model(text).content, len(name), 400)

    folder = project / name
    folder.mkdir()
    recording = record_answers(batch, ask, MODEL_NAME, ollama.compute_fingerprint(), folder)
    run_screening(batch, OFFICIAL_NOTES, Evaluator.ASSISTANT, DATABASE, recording)


@pytest.fixture
def measure(capsys):
    """Measures the run 1 and returns its exit code and what it printed."""

    def run_command(*arguments):
        capsys.readouterr()
        code = main(["measure", "--run", "1", *arguments])
        output = capsys.readouterr()
        return code, output.out, output.err

    return run_command


def find_row(report, start):
    """Returns the only line that starts with a text."""
    (line,) = [line for line in report.splitlines() if line.startswith(start)]
    return line


def test_every_figure_is_of_the_notes_that_it_says(project, measure):
    """Five of the seven notes have an answer, and another five were sent to the model."""
    run_assistant(project, "main")
    run_rule(project)
    main(["generate-alerts", "--run", "1"])
    code, report, error = measure("--official", "--compare-with", "2")
    assert (code, error) == (0, "")
    assert report.startswith("# Medición: 5 notas con respuesta oficial\n")
    assert "La corrida leyó" not in report
    assert "Posibles candidatos: 2. No candidatos: 2. Por revisar: 1." in report
    assert "| 7, 5 con respuesta esperada, de `data/official/notas_clinicas.csv` |" in report
    for run_id in (1, 2):
        assert f"La corrida {run_id} no procesó otras notas, sin una respuesta" in report

    for start, figure in {
        "| Candidatos descartados por error |": "**1 de 2, fuera del límite**",
        "| **Resultados correctos** |": "**2 de 5, fuera del límite**",
        "| Correctas por completo,": "1 de 5",
        "| «Revisar» descartados por error |": "**1 de 1, fuera del límite**",
        "| Candidatos detectados |": "**1 de 2, fuera del límite**",
    }.items():
        # The same for the assistant and for the rule.
        assert find_row(report, start).count(f"| {figure}; ") == 2
    assert "de las 5 enviadas al modelo (mediana / máximo)" in find_row(report, "| Tiempo")

    for condition, state in {
        "CA1.": "**No se cumple: NOTA-102**",
        "CA4.": "**No se cumple: NOTA-103, NOTA-105**",
        "CA5.": "**No se cumple: NOTA-105**",
    }.items():
        assert find_row(report, f"| {condition}").endswith(f"| {state} | {state} |")
    assert "todas las procesadas: 5 en la corrida 1 y 5 en la corrida 2." in report
    assert "| Se cumple, en 5 notas |" in find_row(report, "| CA6.")

    titles = [line for line in report.splitlines() if line.startswith("### ")]
    assert [title.split(":")[0] for title in titles] == [
        "### 1. NOTA-102",
        "### 2. NOTA-103",
        "### 3. NOTA-105",
        "### 4. NOTA-104",
    ]


def test_ca3_and_ca6_are_checked_in_a_note_without_an_official_answer(project, measure):
    """Nobody generated the alerts, and the list lacks the name that this note has."""
    run_assistant(project, "main")
    (project / "list.txt").write_text("NOTA-102,Rosa Soto\n", encoding="utf-8")
    _, report, _ = measure("--official", "--personal-data", "list.txt")
    assert "Incompleta: se ocultó algo en NOTA-201" in find_row(report, "| CA3.")
    assert find_row(report, "| CA6.").endswith("| **No se cumple: NOTA-101, NOTA-201** |")

    with (project / "list.txt").open("a", encoding="utf-8") as file:
        file.write("NOTA-201,Ana Pino\n")
    _, report, _ = measure("--official", "--personal-data", "list.txt")
    assert find_row(report, "| CA3.").endswith("2 datos, de 2 notas |")
    assert "Pino" not in report


def test_the_repetitions_are_compared_only_in_the_notes_with_an_answer(project, measure):
    run_assistant(project, "main")
    run_assistant(project, "repetition")
    _, report, _ = measure("--official", "--repeat", "2")
    assert (
        "Mismo resultado en las corridas 1 y 2: 4 de 5 notas con respuesta oficial. Cambian "
        "o no se procesaron: NOTA-105 (no procesada, no procesada)."
    ) in report


def test_the_official_report_is_saved_as_it_is_shown(project, measure):
    run_rule(project)
    _, shown, _ = measure("--official")
    assert measure("--official", "--report", "report.md") == (
        0,
        "report.md: 5 notas con respuesta oficial\n",
        "",
    )
    assert (project / "report.md").read_text(encoding="utf-8") == shown


def test_a_run_of_only_the_labeled_notes_says_that_it_left_out_the_others(project, measure):
    run_rule(project, NoteSelection.LABELED)
    assert "**La corrida leyó 5 de las 7 notas del archivo.**" in measure("--official")[1]


def test_d123_without_the_option_the_same_run_is_compared_with_our_answers(project, measure):
    run_rule(project)
    _, report, _ = measure()
    assert report.startswith("# Medición: 1 notas sin etiqueta oficial\n")
    assert "respuesta oficial" not in report
    assert "NOTA-102" not in report


def test_d123_a_run_of_our_own_notes_has_no_official_answers(project, measure):
    source = project / "own.toml"
    run_screening(read_own_notes(source), source, Evaluator.KEYWORD_RULE, DATABASE)
    assert measure("--official") == (1, "", "Error: official_notes_required\n")


def test_a_run_without_any_labeled_note_is_not_measured_officially(project, measure):
    run_rule(project, NoteSelection.UNLABELED)
    assert measure("--official") == (1, "", "Error: no_answers_for_run\n")
