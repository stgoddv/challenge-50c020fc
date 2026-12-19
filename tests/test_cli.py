"""Checks what the command accepts, what it prints and how it ends. All the notes are invented."""

import sqlite3
from contextlib import closing

import pytest

from trial_screening.cli import main
from trial_screening.domain import Evaluator
from trial_screening.screening import FACT_FINDERS

PERSONAL_DATA = "Rosa Soto"
OFFICIAL_NOTES = f"""\
nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto
NOTA-101,PAC-901,7,2,MED-01,La paciente Sra. {PERSONAL_DATA} usa insulina.
NOTA-102,PAC-902,7,2,MED-01,La paciente Sra. {PERSONAL_DATA} trae glicemia +56 mg/dL.
NOTA-103,PAC-903,7,2,MED-01,Usa insulina.
{PERSONAL_DATA},PAC-904,7,2,MED-01,Usa insulina.
"""
LABELS = "nota_id,resultado\nNOTA-103,no_candidato\n"
OWN_NOTE = """
[[note]]
nota_id = "CASO-001"
paciente_id = "PAC-801"
sexo_biologico_codigo = "2"
medico_id = "MED-01"
texto = "Usa insulina."
"""
EVALUATE_UNLABELED = ["evaluate", "--notes", "unlabeled", "--evaluator", "keyword_rule"]
EVALUATE_OWN = ["evaluate", "--own-notes", "own.toml", "--evaluator", "keyword_rule"]


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A project folder with invented notes in the place of the official ones."""
    official = tmp_path / "data" / "official"
    official.mkdir(parents=True)
    (official / "notas_clinicas.csv").write_text(OFFICIAL_NOTES, encoding="utf-8")
    (official / "etiquetas.csv").write_text(LABELS, encoding="utf-8")
    (tmp_path / "own.toml").write_text(OWN_NOTE, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def dump(project):
    """Returns everything the database holds, as text."""
    with closing(sqlite3.connect(project / "output" / "results.db")) as connection:
        return "\n".join(connection.iterdump())


def test_evaluating_saves_the_run_and_says_what_was_not_processed(project, capsys):
    assert main(EVALUATE_UNLABELED) == 0
    assert capsys.readouterr().out == (
        "Corrida 1, con la regla simple: 1 nota evaluada y 2 no procesadas.\n"
        "  fila 4: malformed_row\n"
        "  fila 2, NOTA-102: possible_personal_data\n"
    )
    assert "data/official/notas_clinicas.csv" in dump(project)


def test_each_evaluation_is_another_run(project, capsys):
    assert [main(EVALUATE_OWN), main(EVALUATE_OWN)] == [0, 0]
    assert capsys.readouterr().out == (
        "Corrida 1, con la regla simple: 1 nota evaluada y 0 no procesadas.\n"
        "Corrida 2, con la regla simple: 1 nota evaluada y 0 no procesadas.\n"
    )


def test_counting_shows_only_counts_and_saves_nothing(project, capsys):
    assert main(["evaluate", "--notes", "unlabeled", "--count-only"]) == 0
    assert capsys.readouterr().out == (
        "Notas leídas: 2\n"
        "Filas apartadas: 1\n"
        "Notas con algún dato oculto: 2\n"
        "Notas bloqueadas por la revisión: 1\n"
        "No se evaluó ni se envió nada.\n"
    )
    assert not (project / "output").exists()


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param([], id="no command"),
        pytest.param(["evaluate", "--evaluator", "keyword_rule"], id="d18: no selection"),
        pytest.param(["evaluate", "--count-only"], id="d18: a count without selection"),
        pytest.param([*EVALUATE_UNLABELED, "--own-notes", "own.toml"], id="d19: both groups"),
        pytest.param(["evaluate", "--notes", "unlabeled"], id="nothing to do"),
        pytest.param([*EVALUATE_UNLABELED, "--count-only"], id="evaluate and count"),
        pytest.param(
            ["evaluate", "--notes", PERSONAL_DATA, "--count-only"], id="d69: another selection"
        ),
        pytest.param([*EVALUATE_OWN, PERSONAL_DATA], id="d69: one argument more"),
    ],
)
def test_invalid_arguments_stop_without_repeating_them(project, capsys, arguments):
    with pytest.raises(SystemExit) as stop:
        main(arguments)
    output = capsys.readouterr()
    assert stop.value.code == 2
    assert output.out == ""
    assert output.err.startswith("Error: invalid_arguments\nusage: trial-screening")
    assert PERSONAL_DATA not in output.err
    assert not (project / "output").exists()


def remove_notes(project):
    (project / "data" / "official" / "notas_clinicas.csv").unlink()


def block_the_database(project):
    (project / "output").write_text("not a folder", encoding="utf-8")


@pytest.mark.parametrize(
    ("break_project", "code"), [(remove_notes, "unreadable"), (block_the_database, "storage_error")]
)
def test_a_failure_that_stops_the_command_shows_only_its_code(project, capsys, break_project, code):
    break_project(project)
    assert main(EVALUATE_UNLABELED) == 1
    output = capsys.readouterr()
    assert (output.out, output.err) == ("", f"Error: {code}\n")


def test_d69_an_unexpected_error_shows_only_a_code(project, capsys, monkeypatch):
    def fail(*_):
        raise RuntimeError(f"cannot use {PERSONAL_DATA}")

    monkeypatch.setattr("trial_screening.cli.run_screening", fail)
    assert main(EVALUATE_UNLABELED) == 1
    output = capsys.readouterr()
    assert (output.out, output.err) == ("", "Error: internal_error\n")


def test_an_interrupted_command_shows_only_a_code(project, capsys, monkeypatch):
    def interrupt(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr("trial_screening.cli.run_screening", interrupt)
    assert main(EVALUATE_UNLABELED) == 130
    output = capsys.readouterr()
    assert (output.out, output.err) == ("", "Error: interrupted\n")


def test_d69_a_name_in_a_note_does_not_appear_in_any_output(project, capsys, monkeypatch):
    """The name is in an evaluated note, in a blocked one and in a malformed row."""
    main(EVALUATE_UNLABELED)

    def fail(text, sex):
        raise RuntimeError(f"cannot read {PERSONAL_DATA}")

    monkeypatch.setitem(FACT_FINDERS, Evaluator.KEYWORD_RULE, fail)
    main(EVALUATE_UNLABELED)

    output = capsys.readouterr()
    everything = output.out + output.err + dump(project)
    assert "NOTA-101: internal_error" in output.out
    assert "Rosa" not in everything
    assert "Soto" not in everything
