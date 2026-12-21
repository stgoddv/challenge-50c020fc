"""Checks the measurement from end to end: evaluate, save, measure and report.

The runs are made with the keyword rule. Their notes are invented, our own cases or the official
ones without an official answer.
"""

import io
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

from trial_screening.cli import main
from trial_screening.screening import compute_version

PROJECT = Path(__file__).parent.parent
DEMANDING_NOTES = "data/trap-cases/demanding-notes.toml"
CANDIDATE_ID, OTHER_CANDIDATE_ID = "NOTA-001", "NOTA-002"

EMAIL, PHONE, RUT = "ana.soto@example.com", "+56 9 8765 4321", "14.222.333-1"
LOOK_AT_IT = "**Por mirar a mano, posible dato personal:"
NO_LIST = "falta buscar nombres con una lista hecha aparte"
OWN_NOTE = f"""
[[note]]
nota_id = "CASO-001"
paciente_id = "PAC-801"
sexo_biologico_codigo = "1"
medico_id = "MED-01"
texto = "Paciente de 58 años. No usa insulina. Datos de contacto: {EMAIL}, {PHONE}, {RUT}."

[note.expected]
resultado = "revisar"
edad = "cumple"
diagnostico = "sin_info"
hba1c = "sin_info"
embarazo = "no_aplica"
renal = "sin_info"
insulina = "no_cumple"
otro_estudio = "sin_info"
"""


@pytest.fixture
def database(tmp_path, monkeypatch):
    """A new database for the commands, which run from the root of the project."""
    path = tmp_path / "results.db"
    monkeypatch.chdir(PROJECT)
    monkeypatch.setattr("trial_screening.cli.DATABASE", path)
    return path


@pytest.fixture
def run(database, capsys):
    """Runs a command and returns its exit code and what it printed."""

    def run_command(*arguments):
        capsys.readouterr()
        code = main(arguments)
        output = capsys.readouterr()
        return code, output.out, output.err

    return run_command


@pytest.fixture
def unlabeled_run(run):
    """The run 1, with the 30 notes without an official answer."""
    assert run("evaluate", "--notes", "unlabeled", "--evaluator", "keyword_rule")[0] == 0


@pytest.fixture
def own_run(run, tmp_path, monkeypatch):
    """The run 1, with a note of our own in a project of its own."""
    (tmp_path / "own.toml").write_text(OWN_NOTE, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert run("evaluate", "--own-notes", "own.toml", "--evaluator", "keyword_rule")[0] == 0


def execute(database, statement, *values):
    """Changes one row of the database, as a fault in the program would."""
    with closing(sqlite3.connect(database)) as connection, connection:
        assert connection.execute(statement, values).rowcount == 1


def set_outcome(database, note_id, outcome):
    execute(database, "UPDATE evaluations SET outcome = ? WHERE note_id = ?", outcome, note_id)


FIND_CRITERION = """
SELECT criterion_evaluations.id FROM criterion_evaluations
JOIN evaluations ON evaluations.id = evaluation_id WHERE note_id = ? AND criterion = ?
"""


def set_value(database, note_id, criterion, value):
    statement = f"UPDATE criterion_evaluations SET value = ? WHERE id = ({FIND_CRITERION})"
    execute(database, statement, value, note_id, criterion)


def read_quote(database, note_id, criterion):
    """Returns the fragment and the sentence of a criterion with a single quote."""
    statement = f"""
        SELECT fragment, full_sentence FROM quotes
        WHERE criterion_evaluation_id = ({FIND_CRITERION})
    """
    with closing(sqlite3.connect(database)) as connection:
        (quote,) = connection.execute(statement, (note_id, criterion)).fetchall()
    return quote


def set_quote(database, note_id, criterion, fragment, sentence=None):
    statement = f"""
        UPDATE quotes SET fragment = ?, full_sentence = ?
        WHERE criterion_evaluation_id = ({FIND_CRITERION})
    """
    execute(database, statement, fragment, sentence, note_id, criterion)


def find_row(report, start):
    """Returns the only line that starts with a text."""
    (line,) = [line for line in report.splitlines() if line.startswith(start)]
    return line


# The keyword rule, from end to end. Only counts and the codes of our own cases are compared.


def test_the_keyword_rule_is_right_in_the_30_unlabeled_notes(run, unlabeled_run):
    code, report, error = run("measure", "--run", "1")
    assert (code, error) == (0, "")
    assert report.startswith("# Medición: 30 notas sin etiqueta oficial\n")
    assert find_row(report, "| **Resultados correctos**").endswith("| **30 de 30** |")
    # The seven criteria, and the notes with nothing wrong.
    assert report.count("| 30 de 30 |") == 8
    assert find_row(report, "| CA2.").endswith("| Se cumple, en 184 citas |")
    assert find_row(report, "| CA3.").startswith("| CA3. Ningún dato personal a la vista | Pendi")
    assert report.endswith("No hay errores.\n")


def test_the_keyword_rule_discards_eight_of_our_own_cases_by_error(run):
    run("evaluate", "--own-notes", DEMANDING_NOTES, "--evaluator", "keyword_rule")
    _, report, _ = run("measure", "--run", "1")
    assert report.startswith("# Medición: 48 casos propios\n")
    assert find_row(report, "| Candidatos descartados por error").endswith(
        "5 de 21, fuera del límite** |"
    )
    assert find_row(report, "| **Resultados correctos**").endswith("| **23 de 48** |")
    assert find_row(report, "| Uso de insulina (exclusión) | 28 de 48: 2 inventados, 12 omitidos")
    # Every note that is not fully correct has its own errors, and 13 of the 48 are.
    titles = [line for line in report.splitlines() if line.startswith("### ")]
    assert len(titles) == 48 - 13


def test_measuring_again_gives_the_same_report(run, unlabeled_run):
    assert run("measure", "--run", "1") == run("measure", "--run", "1")


# Faults put on purpose in a run that had none


def change_a_digit(fragment, sentence):
    return fragment.replace("1", "2", 1) if "1" in fragment else fragment + "1", sentence


def drop_the_accents(fragment, sentence):
    return fragment.replace("ñ", "n"), sentence


def add_a_word(fragment, sentence):
    return fragment, f"{sentence} Además."


@pytest.mark.parametrize("alter", [change_a_digit, drop_the_accents, add_a_word])
def test_ca2_an_altered_quote_is_detected(run, database, unlabeled_run, alter):
    original = read_quote(database, CANDIDATE_ID, "age")
    altered = alter(*original)
    assert altered != original
    set_quote(database, CANDIDATE_ID, "age", *altered)
    code, report, _ = run("measure", "--run", "1")
    assert code == 0
    assert find_row(report, "| CA2.").endswith("| **No se cumple: NOTA-001 (Edad)** |")


def test_ca2_a_quote_from_another_note_is_detected(run, database, unlabeled_run):
    fragment, _ = read_quote(database, OTHER_CANDIDATE_ID, "diagnosis")
    assert fragment != read_quote(database, CANDIDATE_ID, "diagnosis")[0]
    set_quote(database, CANDIDATE_ID, "diagnosis", fragment)
    _, report, _ = run("measure", "--run", "1")
    assert find_row(report, "| CA2.").endswith("| **No se cumple: NOTA-001 (Diagnóstico)** |")


def test_ca1_a_discarded_candidate_is_the_first_error(run, database, unlabeled_run):
    set_outcome(database, CANDIDATE_ID, "not_candidate")
    _, report, _ = run("measure", "--run", "1")
    assert find_row(report, "| CA1.").endswith("| **No se cumple: NOTA-001** |")
    assert find_row(report, "| Candidatos descartados").endswith(
        "| **1 de 10, fuera del límite** |"
    )
    assert find_row(report, "| **Resultados correctos**").endswith("| **29 de 30** |")
    assert find_row(report, "### 1.").startswith("### 1. NOTA-001: se esperaba «posible candidato»")


@pytest.mark.parametrize("data", [EMAIL, PHONE, RUT])
def test_ca3_visible_data_is_detected_and_never_shown(run, database, unlabeled_run, data):
    """The note also has an error, so the report would show its quote."""
    set_quote(database, CANDIDATE_ID, "hba1c", f"HbA1c 8,4 %, {data}")
    set_value(database, CANDIDATE_ID, "hba1c", "not_met")
    set_outcome(database, CANDIDATE_ID, "not_candidate")
    _, report, error = run("measure", "--run", "1")
    assert find_row(report, "| CA3.").endswith(f"| {LOOK_AT_IT} NOTA-001 (HbA1c)**; {NO_LIST} |")
    assert "| no cumple | cita no mostrada: posible dato personal |" in report
    assert data not in report + error


@pytest.mark.parametrize("data", [EMAIL, PHONE, RUT])
def test_ca3_data_copied_from_the_note_is_literal_and_still_detected(run, database, own_run, data):
    set_quote(database, "CASO-001", "insulin", data)
    _, report, error = run("measure", "--run", "1")
    assert find_row(report, "| CA2.").endswith("| Se cumple, en 2 citas |")
    place = "CASO-001 (Uso de insulina)"
    assert find_row(report, "| CA3.").endswith(f"| {LOOK_AT_IT} {place}**; {NO_LIST} |")
    assert data not in report + error


def test_ca3_a_name_alone_is_not_seen_and_the_condition_stays_pending(run, database, unlabeled_run):
    set_quote(database, CANDIDATE_ID, "hba1c", "Rosa Soto")
    _, report, _ = run("measure", "--run", "1")
    assert "| Pendiente: " in find_row(report, "| CA3.")


# The command


def test_two_runs_are_shown_side_by_side(run, database, unlabeled_run):
    run("evaluate", "--notes", "unlabeled", "--evaluator", "keyword_rule")
    execute(
        database,
        "UPDATE evaluations SET outcome = 'review' WHERE run_id = 2 AND note_id = ?",
        CANDIDATE_ID,
    )
    code, report, _ = run("measure", "--run", "1", "--compare-with", "2")
    assert code == 0
    assert find_row(report, "| **Resultados correctos**").endswith(
        "| **30 de 30** | **29 de 30** |"
    )
    assert "corrida 1: NOTA-001. Solo acierta la corrida 2: ninguna nota." in report


def test_the_report_says_if_the_code_is_not_the_one_of_the_run(run, database, unlabeled_run):
    warning = "**Se midió con otra versión del código:**"
    assert warning not in run("measure", "--run", "1")[1]
    execute(database, "UPDATE runs SET version = 'other' WHERE id = 1")
    code, report, _ = run("measure", "--run", "1")
    assert code == 0
    version = compute_version(PROJECT / "src" / "trial_screening")[:12]
    assert f"{warning} {version}, y no con la de la corrida.\n" in report


def change_the_file(database):
    execute(database, "UPDATE runs SET source_file = 'other.csv' WHERE id = 2")


def change_the_version(database):
    execute(database, "UPDATE runs SET version = 'other' WHERE id = 2")


def change_a_note(database):
    execute(
        database,
        "UPDATE evaluations SET note_id = 'NOTA-999' WHERE run_id = 2 AND note_id = ?",
        CANDIDATE_ID,
    )


@pytest.mark.parametrize("change", [change_the_file, change_the_version, change_a_note])
def test_two_runs_made_in_other_conditions_are_not_compared(run, database, unlabeled_run, change):
    run("evaluate", "--notes", "unlabeled", "--evaluator", "keyword_rule")
    change(database)
    result = run("measure", "--run", "1", "--compare-with", "2")
    assert result == (1, "", "Error: runs_not_comparable\n")


def test_d69_a_saved_report_shows_only_the_name_of_its_file(run, database, unlabeled_run, tmp_path):
    path = tmp_path / "report.md"
    _, shown, _ = run("measure", "--run", "1")
    saved = "report.md: 30 notas sin etiqueta oficial\n"
    assert run("measure", "--run", "1", "--report", str(path)) == (0, saved, "")
    assert path.read_text(encoding="utf-8") == shown


def test_a_report_is_never_replaced(run, database, unlabeled_run, tmp_path):
    path = tmp_path / "report.md"
    run("measure", "--run", "1", "--report", str(path))
    shown = path.read_text(encoding="utf-8")
    set_outcome(database, CANDIDATE_ID, "review")
    result = run("measure", "--run", "1", "--report", str(path))
    assert result == (1, "", "Error: report_exists\n")
    assert path.read_text(encoding="utf-8") == shown


@pytest.mark.parametrize(
    ("arguments", "code", "problem"),
    [
        pytest.param([], 2, "run_required", id="no run"),
        pytest.param(["--run", "9"], 1, "run_not_found", id="unknown run"),
        pytest.param(["--run", "1", "--compare-with", "9"], 1, "run_not_found", id="unknown other"),
    ],
)
def test_d82_without_a_valid_run_the_command_lists_the_saved_ones(
    run, database, unlabeled_run, arguments, code, problem
):
    run("evaluate", "--own-notes", DEMANDING_NOTES, "--evaluator", "keyword_rule")
    for run_id in (1, 2):
        started_at = f"2026-12-20T15:0{run_id}:30+00:00"
        execute(database, "UPDATE runs SET started_at = ? WHERE id = ?", started_at, run_id)
    assert run("measure", *arguments) == (
        code,
        "",
        f"Error: {problem}\n"
        "Corridas disponibles, con su fecha en hora UTC:\n"
        "  1  regla simple  30 notas  2026-12-20 15:01  data/official/notas_clinicas.csv\n"
        f"  2  regla simple  48 notas  2026-12-20 15:02  {DEMANDING_NOTES}\n",
    )


def test_without_any_run_the_command_says_so_and_creates_nothing(run, database):
    code, output, error = run("measure", "--run", "1")
    assert (code, output) == (1, "")
    assert error.startswith("Error: run_not_found\nNo hay corridas guardadas.")
    assert not database.exists()


ANOTHER_NOTE = OWN_NOTE.replace("CASO-001", "CASO-002").replace("PAC-801", "PAC-802")


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(OWN_NOTE.replace("No usa", "Ayer inició glargina. No usa"), id="text"),
        pytest.param(OWN_NOTE.replace("CASO-001", "CASO-002"), id="code"),
        pytest.param(OWN_NOTE + ANOTHER_NOTE, id="one note more"),
    ],
)
def test_a_run_whose_notes_have_changed_is_not_measured_nor_compared(
    run, own_run, tmp_path, content
):
    (tmp_path / "own.toml").write_text(content, encoding="utf-8")
    run("evaluate", "--own-notes", "own.toml", "--evaluator", "keyword_rule")
    assert run("measure", "--run", "1") == (1, "", "Error: notes_changed\n")
    assert run("measure", "--run", "2")[0] == 0
    result = run("measure", "--run", "1", "--compare-with", "2")
    assert result == (1, "", "Error: runs_not_comparable\n")


def test_a_run_is_not_measured_with_another_file_of_the_same_name(run, own_run, tmp_path):
    """Of a file outside the project, only its name is saved."""
    outside = tmp_path.parent / "outside"
    outside.mkdir(exist_ok=True)
    changed = OWN_NOTE.replace("No usa insulina", "Usa insulina")
    (outside / "own.toml").write_text(changed, encoding="utf-8")
    path = str(outside / "own.toml")
    run("evaluate", "--own-notes", path, "--evaluator", "keyword_rule")
    assert run("measure", "--run", "2") == (1, "", "Error: notes_changed\n")


def test_a_corrected_answer_does_not_invalidate_the_run(run, own_run, tmp_path):
    before = run("measure", "--run", "1")[1]
    corrected = OWN_NOTE.replace('insulina = "no_cumple"', 'insulina = "cumple"')
    assert corrected != OWN_NOTE
    (tmp_path / "own.toml").write_text(corrected, encoding="utf-8")
    code, after, _ = run("measure", "--run", "1")
    assert code == 0
    assert find_row(before, "| Uso de insulina (exclusión) | 1 de 1")
    assert find_row(after, "| Uso de insulina (exclusión) | 0 de 1")


def test_a_run_whose_file_is_not_there_is_not_measured(run, own_run, tmp_path):
    (tmp_path / "own.toml").unlink()
    assert run("measure", "--run", "1") == (1, "", "Error: unreadable\n")


def test_d69_an_invalid_number_of_run_is_not_repeated(database, capsys):
    with pytest.raises(SystemExit) as stop:
        main(["measure", "--run", "Rosa Soto"])
    output = capsys.readouterr()
    assert stop.value.code == 2
    assert output.err.startswith("Error: invalid_arguments\n")
    assert "Rosa" not in output.err


def test_an_interrupted_measurement_shows_only_a_code(run, unlabeled_run, monkeypatch):
    def interrupt(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr("trial_screening.cli.measure_run", interrupt)
    assert run("measure", "--run", "1") == (130, "", "Error: interrupted\n")


def test_the_report_is_printed_in_utf_8_on_any_computer(database, unlabeled_run, monkeypatch):
    content = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(content, encoding="cp1252", newline=""))
    assert main(["measure", "--run", "1"]) == 0
    sys.stdout.flush()
    assert content.getvalue().decode("utf-8").startswith("# Medición")


def test_several_runs_are_compared_in_one_table(run, database, unlabeled_run, tmp_path):
    run("evaluate", "--notes", "unlabeled", "--evaluator", "keyword_rule")
    code, report, _ = run("compare", "--runs", "2", "1", "2")
    assert code == 0
    assert report.startswith("# Comparación: 30 notas sin etiqueta oficial\n")
    assert "|  | Corrida 2: Regla simple | Corrida 1: Regla simple |\n" in report
    assert "| **Resultados correctos** | **30 de 30** | **30 de 30** |\n" in report
    path = tmp_path / "comparison.md"
    assert run("compare", "--runs", "2", "1", "--report", str(path)) == (
        0,
        "comparison.md: 30 notas sin etiqueta oficial\n",
        "",
    )
    assert path.read_text(encoding="utf-8") == report


def test_d82_comparing_without_valid_runs_lists_the_saved_ones(run, unlabeled_run):
    code, output, error = run("compare")
    assert (code, output) == (2, "")
    assert error.startswith("Error: run_required\nCorridas disponibles")
    assert run("compare", "--runs", "1", "9")[2].startswith("Error: run_not_found\n")


def test_d124_runs_of_other_notes_are_not_compared(run, unlabeled_run):
    run("evaluate", "--own-notes", DEMANDING_NOTES, "--evaluator", "keyword_rule")
    assert run("compare", "--runs", "1", "2") == (1, "", "Error: runs_not_comparable\n")
