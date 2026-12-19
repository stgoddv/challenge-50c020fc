"""Checks the commands that alert the doctors and show a saved run. All the notes are invented."""

import re
import sqlite3
from contextlib import closing

import pytest

from assistant_cases import (
    BLOCKED_TEXT,
    CANDIDATE_TEXT,
    INSULIN_TEXT,
    MODEL_NAME,
    PERSONAL_DATA,
    InventedModel,
    answer_with,
    find,
)
from trial_screening.cli import main

TO_REVIEW_TEXT = "Paciente de 47 años. Suspendió insulina."
MODEL = InventedModel(
    {
        "58 años": InventedModel().answers["58 años"],
        "insulina NPH": InventedModel().answers["insulina NPH"],
        "47 años": answer_with(age=find("47 años", "47 años")),
    }
)
NOTES = (
    ("PAC-801", "MED-01", CANDIDATE_TEXT),
    ("PAC-802", "MED-01", INSULIN_TEXT),
    ("PAC-803", "MED-02", TO_REVIEW_TEXT),
    ("PAC-804", "MED-03", BLOCKED_TEXT),
)
DATE = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d UTC")
VIEWS = (
    ("list-alerts", "--doctor", "MED-01"),
    ("show-patient", "--patient", "PAC-801"),
    ("list-missing",),
)
COMMANDS = (
    *VIEWS,
    ("generate-alerts",),
    ("respond-alert", "--patient", "PAC-801", "--response", "seen"),
)


def write_note(number, patient_id, doctor_id, text):
    return f"""
[[note]]
nota_id = "CASO-00{number}"
paciente_id = "{patient_id}"
sexo_biologico_codigo = "1"
medico_id = "{doctor_id}"
texto = "{text}"
"""


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    """Runs a command in an empty project and returns its exit code and what it printed."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("trial_screening.assistant.ollama.describe_model", lambda: MODEL_NAME)
    monkeypatch.setattr("trial_screening.assistant.ollama.ask_ollama", MODEL)

    def run_command(*arguments):
        capsys.readouterr()
        code = main(arguments)
        output = capsys.readouterr()
        return code, DATE.sub("DATE", output.out), output.err

    return run_command


@pytest.fixture
def evaluated(run, tmp_path):
    """The run 1, of the assistant, and the run 2, of the keyword rule."""
    notes = "".join(write_note(number, *note) for number, note in enumerate(NOTES, start=1))
    (tmp_path / "own.toml").write_text(notes, encoding="utf-8")
    for option in (("--model", "ollama"), ("--evaluator", "keyword_rule")):
        assert run("evaluate", "--own-notes", "own.toml", *option)[0] == 0


def test_hu1_from_the_run_to_the_answer_of_the_doctor(run, evaluated):
    generate = ("generate-alerts", "--run", "1")
    assert run(*generate) == (0, "Corrida 1. Avisos nuevos: 2. Ya estaban: 0.\n", "")
    assert run(*generate) == (0, "Corrida 1. Avisos nuevos: 0. Ya estaban: 2.\n", "")

    mine = ("list-alerts", "--run", "1", "--doctor", "MED-01")
    code, text, error = run(*mine)
    assert (code, error) == (0, "")
    assert text.startswith(
        "Corrida 1, asistente, DATE\n\nAvisos de MED-01: 1\n\n"
        "PAC-801. Estado: generado, DATE\n"
        "PAC-801 podría calificar para el estudio EST-01. Se cumple: «58 años», "
    )
    assert text.endswith(
        f"Sin aviso, porque quedaron como «no candidato»: 1 (PAC-802)\n\n{UNPROCESSED_WARNING}"
    )
    # Reading them does not mark them as seen.
    assert run(*mine)[1] == text

    for response, shown in (
        ("seen", "visto"),
        ("accepted", "aceptó evaluar"),
        ("dismissed", "descartó"),
    ):
        answer = ("respond-alert", "--run", "1", "--patient", "PAC-801", "--response", response)
        assert run(*answer) == (0, f"Corrida 1, PAC-801. Se registró: {shown}.\n", "")
        assert run(*mine)[1] == text.replace("generado", shown)


def test_hu2_and_hu3_the_detail_and_the_missing_data(run, evaluated):
    code, detail, _ = run("show-patient", "--run", "1", "--patient", "PAC-802")
    assert code == 0
    assert "PAC-802: no candidato\nCausa: Uso de insulina\n" in detail
    code, missing, _ = run("list-missing", "--run", "1")
    assert code == 0
    assert "  PAC-803  MED-02  revisar       HbA1c. No está en la nota: pedirlo\n" in missing
    assert missing.endswith(
        "Notas que no se pudieron procesar: 1\n  CASO-004: posible dato personal\n"
    )


UNPROCESSED_WARNING = (
    "La corrida tiene notas sin procesar, y no se sabe de qué paciente ni de qué médico son. "
    "Se ven con «list-missing».\n"
)


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        (("show-patient", "--patient", "PAC-804"), "patient_not_found"),
        (("list-alerts", "--doctor", "MED-03"), "doctor_not_found"),
    ],
)
def test_who_is_not_there_could_be_of_an_unprocessed_note(run, evaluated, arguments, code):
    assert run(*arguments, "--run", "1") == (1, "", f"Error: {code}\n{UNPROCESSED_WARNING}")


def test_a_patient_that_is_not_there_when_every_note_was_processed(run, tmp_path):
    note = write_note(1, "PAC-801", "MED-01", CANDIDATE_TEXT)
    (tmp_path / "own.toml").write_text(note, encoding="utf-8")
    run("evaluate", "--own-notes", "own.toml", "--evaluator", "keyword_rule")
    command = ("show-patient", "--run", "1", "--patient", "PAC-804")
    assert run(*command) == (1, "", "Error: patient_not_found\n")


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        pytest.param(("generate-alerts", "--run", "2"), "not_an_assistant_run", id="d82 rule"),
        pytest.param(
            ("list-alerts", "--run", "1", "--doctor", PERSONAL_DATA),
            f"doctor_not_found\n{UNPROCESSED_WARNING.strip()}",
            id="d69 doctor",
        ),
        pytest.param(
            ("respond-alert", "--run", "1", "--patient", PERSONAL_DATA, "--response", "seen"),
            "alert_not_found",
            id="d69 patient",
        ),
        pytest.param(
            ("respond-alert", "--run", "1", "--patient", "PAC-802", "--response", "seen"),
            "alert_not_found",
            id="d71 a discarded patient has no alert",
        ),
    ],
)
def test_what_cannot_be_done_stops_with_a_code(run, evaluated, arguments, code):
    run("generate-alerts", "--run", "1")
    assert run(*arguments) == (1, "", f"Error: {code}\n")


@pytest.mark.parametrize("command", COMMANDS, ids=lambda command: command[0])
def test_d82_the_run_is_always_chosen(run, evaluated, command):
    code, shown, error = run(*command)
    assert (code, shown) == (2, "")
    assert error.startswith("Error: run_required\nCorridas disponibles")
    code, shown, error = run(*command, "--run", "3")
    assert (code, shown) == (1, "")
    assert error.startswith("Error: run_not_found\nCorridas disponibles")


@pytest.mark.parametrize("command", COMMANDS, ids=lambda command: command[0])
def test_without_any_run_nothing_is_created(run, tmp_path, command):
    code, _, error = run(*command, "--run", "1")
    assert code == 1
    assert error.startswith("Error: run_not_found\nNo hay corridas guardadas.")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(("list-alerts", "--run", "1"), id="no doctor"),
        pytest.param(("show-patient", "--run", "1"), id="no patient"),
        pytest.param(("respond-alert", "--run", "1", "--patient", "PAC-801"), id="no response"),
        pytest.param(
            ("respond-alert", "--run", "1", "--patient", "PAC-801", "--response", PERSONAL_DATA),
            id="d69 another response",
        ),
        pytest.param(("list-missing", "--run", PERSONAL_DATA), id="d69 not a number"),
    ],
)
def test_invalid_arguments_stop_without_repeating_them(run, evaluated, capsys, arguments):
    with pytest.raises(SystemExit) as stop:
        run(*arguments)
    output = capsys.readouterr()
    assert (stop.value.code, output.out) == (2, "")
    assert output.err.startswith("Error: invalid_arguments\nusage: trial-screening")
    assert PERSONAL_DATA not in output.err


def test_showing_changes_nothing_of_what_is_saved(run, evaluated, tmp_path):
    run("generate-alerts", "--run", "1")
    database = tmp_path / "output" / "results.db"
    before = database.read_bytes()
    for view in VIEWS:
        assert run(*view, "--run", "1")[0] == 0
    assert database.read_bytes() == before


def test_r6_a_name_of_a_note_never_reaches_an_alert_nor_a_view(run, evaluated):
    run("generate-alerts", "--run", "1")
    commands = [
        *(("list-alerts", "--doctor", doctor_id) for doctor_id in ("MED-01", "MED-02")),
        *(("show-patient", "--patient", patient_id) for patient_id, _, _ in NOTES),
        ("list-missing",),
    ]
    printed = "".join("".join(run(*each, "--run", "1")[1:]) for each in commands)
    assert "usa insulina NPH" in printed
    assert "Rosa" not in printed
    assert "Soto" not in printed


# The measurement of the alerts

EXPECTED = """
[note.expected]
resultado = "candidato"
edad = "cumple"
diagnostico = "cumple"
hba1c = "cumple"
embarazo = "no_aplica"
renal = "no_cumple"
insulina = "no_cumple"
otro_estudio = "no_cumple"
"""


@pytest.fixture
def measure(run, tmp_path):
    """Evaluates a candidate with the assistant, and returns what measuring says of a condition."""
    note = write_note(1, "PAC-801", "MED-01", CANDIDATE_TEXT) + EXPECTED
    (tmp_path / "own.toml").write_text(note, encoding="utf-8")
    run("evaluate", "--own-notes", "own.toml", "--model", "ollama")

    def read_condition(name):
        code, report, _ = run("measure", "--run", "1")
        assert code == 0
        [row] = [line for line in report.splitlines() if line.startswith(f"| {name}.")]
        return row.split(" | ")[-1].removesuffix(" |")

    return read_condition


def test_ca6_a_run_is_measured_with_its_alerts(run, measure):
    assert measure("CA6") == "**No se cumple: CASO-001**"
    run("generate-alerts", "--run", "1")
    assert measure("CA6") == "Se cumple, en 1 nota"


@pytest.mark.parametrize(
    ("old", "new", "condition", "state"),
    [
        pytest.param("La ", "y " * 30 + "La ", "CA6", "**No se cumple: CASO-001**", id="too long"),
        pytest.param(
            "8,4", "8,5", "CA2", "**No se cumple: CASO-001 (el aviso)**", id="an altered quote"
        ),
        pytest.param(
            "La decisión",
            "Llamar al 9 8765 4321",
            "CA3",
            "**Por mirar a mano, posible dato personal: CASO-001 (el aviso)**; "
            "falta que una persona busque nombres",
            id="a phone",
        ),
    ],
)
def test_a_fault_in_a_saved_alert_is_reported(run, measure, tmp_path, old, new, condition, state):
    run("generate-alerts", "--run", "1")
    assert measure(condition) != state
    with closing(sqlite3.connect(tmp_path / "output" / "results.db")) as connection, connection:
        connection.execute("UPDATE alerts SET body = replace(body, ?, ?)", (old, new))
    assert measure(condition) == state
