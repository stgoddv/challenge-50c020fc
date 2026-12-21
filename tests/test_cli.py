"""Checks what the command accepts, what it prints and how it ends. All the notes are invented."""

import io
import json
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from assistant_cases import CANDIDATE_TEXT, InventedModel, answer_with, find
from trial_screening.assistant import claude, ollama
from trial_screening.assistant.model import ModelAnswer, ModelError
from trial_screening.cli import main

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
REPEAT_UNLABELED = ["evaluate", "--notes", "unlabeled"]
REPEAT_OWN = ["evaluate", "--own-notes", "own.toml"]
ASK_ABOUT_UNLABELED = [*REPEAT_UNLABELED, "--model", "ollama"]
ASK_ABOUT_OWN = [*REPEAT_OWN, "--model", "ollama"]
OTHER_WAYS = "Para preguntarle a un modelo: --model ollama o --model claude.\n"
OLLAMA_NOT_READY = (
    "Error: model_not_ready\nOllama tiene que estar corriendo, con gemma4:e4b descargado.\n"
)
CLAUDE_NOT_READY = (
    "Error: model_not_ready\n"
    "Claude Code tiene que estar instalado, y con la sesión de una suscripción iniciada "
    "(claude auth login).\n"
)
UNREADABLE_RECORDING = (
    "Error: unreadable_recording\n"
    "La grabación no existe o no se puede leer. Sin --recording se usa "
    f"data/recorded/ollama.json.\n{OTHER_WAYS}"
)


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
        "Corrida 1, regla simple: 1 nota evaluada y 2 no procesadas.\n"
        "  fila 4: malformed_row\n"
        "  fila 2, NOTA-102: possible_personal_data\n"
    )
    assert "data/official/notas_clinicas.csv" in dump(project)


def test_each_evaluation_is_another_run(project, capsys):
    assert [main(EVALUATE_OWN), main(EVALUATE_OWN)] == [0, 0]
    assert capsys.readouterr().out == (
        "Corrida 1, regla simple: 1 nota evaluada y 0 no procesadas.\n"
        "Corrida 2, regla simple: 1 nota evaluada y 0 no procesadas.\n"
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
        pytest.param(["evaluate"], id="d18: nothing at all"),
        pytest.param(["evaluate", "--model", "ollama"], id="d18: a model without selection"),
        pytest.param([*EVALUATE_UNLABELED, "--count-only"], id="evaluate and count"),
        pytest.param(
            [*REPEAT_UNLABELED, "--evaluator", "assistant", "--count-only"],
            id="the evaluator by default and count",
        ),
        pytest.param(
            ["evaluate", "--notes", PERSONAL_DATA, "--count-only"], id="d69: another selection"
        ),
        pytest.param([*EVALUATE_OWN, PERSONAL_DATA], id="d69: one argument more"),
        pytest.param([*EVALUATE_OWN, "--recording", PERSONAL_DATA], id="rule with a recording"),
        pytest.param(
            ["evaluate", "--notes", "unlabeled", "--count-only", "--recording", "a.json"],
            id="count with a recording",
        ),
        pytest.param([*EVALUATE_OWN, "--model", "claude"], id="rule with a model"),
        pytest.param([*EVALUATE_OWN, "--model", "recording"], id="rule with the model by default"),
        pytest.param(
            [*REPEAT_UNLABELED, "--count-only", "--model", "claude"], id="count with a model"
        ),
        pytest.param([*ASK_ABOUT_OWN, "--recording", "a.json"], id="ask and repeat"),
        pytest.param([*REPEAT_OWN, "--model", PERSONAL_DATA], id="d69: another model"),
        pytest.param([*REPEAT_OWN, "--verify", PERSONAL_DATA], id="d69: another strategy"),
        pytest.param([*EVALUATE_OWN, "--verify", "code"], id="rule with a strategy"),
        pytest.param(
            [*REPEAT_UNLABELED, "--count-only", "--verify", "code"], id="count with a strategy"
        ),
        pytest.param(
            [*ASK_ABOUT_OWN, "--recording", "a.json", "--verify", "none"],
            id="ask and repeat without a second round",
        ),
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

    monkeypatch.setattr("trial_screening.keyword_rule.find_facts", fail)
    main(EVALUATE_UNLABELED)

    output = capsys.readouterr()
    everything = output.out + output.err + dump(project)
    assert "NOTA-101: internal_error" in output.out
    assert "Rosa" not in everything
    assert "Soto" not in everything


# The assistant, with an invented model


@pytest.fixture
def replace_model(monkeypatch):
    """Puts an invented model, installed and running, in the place of the real one."""

    def replace(model, client=ollama):
        monkeypatch.setattr(client, "describe_model", lambda: "invented:1b@0123")
        monkeypatch.setattr(client, f"ask_{name_of(client)}", model)
        return model

    return replace


@pytest.fixture
def stop_ollama(monkeypatch):
    """Sends the calls to a port where nothing listens."""
    with closing(socket.socket()) as free:
        free.bind(("127.0.0.1", 0))
        monkeypatch.setattr(ollama, "PORT", free.getsockname()[1])
        yield


def name_of(client):
    """Returns how a model is chosen in the command."""
    return client.__name__.split(".")[-1]


def forbid_models(monkeypatch):
    """Makes any question to a model fail."""
    for client in (ollama, claude):
        monkeypatch.setattr(client, "describe_model", None)
        monkeypatch.setattr(client, f"ask_{name_of(client)}", None)


def find_recordings(project):
    return list((project / "data" / "recorded").glob("*"))


def test_the_assistant_asks_records_and_evaluates(project, capsys, replace_model):
    replace_model(InventedModel({"insulina": answer_with(insulin=find("usa insulina", "uses"))}))
    assert main(ASK_ABOUT_UNLABELED) == 0
    [recording] = find_recordings(project)
    assert capsys.readouterr().out == (
        "Preguntando al modelo. La primera respuesta puede tardar minutos.\n"
        "Nota 1 de 2\n"
        "Nota 2 de 2\n"
        f"Grabación: data/recorded/{recording.name}\n"
        "Corrida 1, asistente: 1 nota evaluada y 2 no procesadas.\n"
        "  fila 4: malformed_row\n"
        "  fila 2, NOTA-102: possible_personal_data\n"
        "Avisos guardados: 0.\n"
    )
    assert f"data/recorded/{recording.name}" in dump(project)


def test_asking_claude_says_that_the_text_goes_out(project, capsys, replace_model):
    replace_model(InventedModel({"insulina": answer_with()}), claude)
    assert main([*REPEAT_OWN, "--model", "claude"]) == 0
    [recording] = find_recordings(project)
    assert capsys.readouterr().out == (
        "Preguntando a Claude. El texto de las notas, ya sin los datos personales que se ocultan, "
        "sale de este equipo hacia un servicio externo. Tarda entre 4 y 10 segundos por nota.\n"
        "Nota 1 de 1\n"
        f"Grabación: data/recorded/{recording.name}\n"
        "Corrida 1, asistente: 1 nota evaluada y 0 no procesadas.\n"
        "Avisos guardados: 1.\n"
    )


def test_the_progress_is_written_as_soon_as_each_note_ends(project, monkeypatch, replace_model):
    """Another program reads it while the model is asked, so it cannot wait in the buffer."""
    other = OWN_NOTE.replace("001", "002").replace("801", "802")
    (project / "own.toml").write_text(OWN_NOTE + other, encoding="utf-8")
    output = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(output))
    answer = InventedModel({"insulina": answer_with()})
    progress_when_asked = []

    def ask(text):
        lines = output.getvalue().decode("utf-8").splitlines()
        progress_when_asked.append([line for line in lines if line.startswith("Nota ")])
        return answer(text)

    replace_model(ask)
    assert main(ASK_ABOUT_OWN) == 0
    assert progress_when_asked == [[], ["Nota 1 de 2"]]


def test_the_answers_are_kept_if_the_output_is_closed_while_asking(
    project, capsys, monkeypatch, replace_model
):
    """The recording is written at the end, so stopping halfway would lose every answer."""

    class ClosedOutput(io.StringIO):
        def reconfigure(self, **_):
            pass

        def flush(self):
            raise BrokenPipeError

    other = OWN_NOTE.replace("001", "002").replace("801", "802")
    (project / "own.toml").write_text(OWN_NOTE + other, encoding="utf-8")
    answer = InventedModel({"insulina": answer_with()})

    def ask(text):
        patch.setattr(sys, "stdout", ClosedOutput())
        return answer(text)

    replace_model(ask)
    with monkeypatch.context() as patch:
        assert main(ASK_ABOUT_OWN) == 1
    assert len(answer.received) == 2
    [recording] = find_recordings(project)
    capsys.readouterr()
    assert main([*REPEAT_OWN, "--recording", str(recording)]) == 0
    assert "2 notas evaluadas y 0 no procesadas" in capsys.readouterr().out


def test_claude_is_told_that_the_text_goes_out_before_the_first_question(
    project, capsys, replace_model
):
    def check_notice(text):
        assert "sale de este equipo" in capsys.readouterr().out
        raise KeyboardInterrupt

    replace_model(check_notice, claude)
    assert main([*REPEAT_OWN, "--model", "claude"]) == 130


@pytest.mark.parametrize("client", [ollama, claude])
def test_a_recorded_run_is_repeated_without_the_model(
    project, capsys, replace_model, monkeypatch, client
):
    replace_model(InventedModel({"insulina": answer_with()}), client)
    main([*REPEAT_OWN, "--model", name_of(client)])
    [recording] = find_recordings(project)
    fingerprint = json.loads(recording.read_text(encoding="utf-8"))["fingerprint"]
    assert fingerprint == client.compute_fingerprint()
    capsys.readouterr()
    forbid_models(monkeypatch)
    assert main([*REPEAT_OWN, "--recording", str(recording)]) == 0
    assert capsys.readouterr().out == (
        "Corrida 2, asistente: 1 nota evaluada y 0 no procesadas.\nAvisos guardados: 1.\n"
    )
    assert find_recordings(project) == [recording]


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param([], id="the shortest command"),
        pytest.param(["--model", "recording"], id="the default, written"),
        pytest.param(["--evaluator", "assistant"], id="only the evaluator"),
    ],
)
def test_without_choosing_a_model_the_published_recording_is_used(
    project, capsys, replace_model, monkeypatch, arguments
):
    replace_model(InventedModel({"insulina": answer_with()}))
    main(ASK_ABOUT_OWN)
    [recording] = find_recordings(project)
    recording.rename(recording.with_name("ollama.json"))
    capsys.readouterr()
    forbid_models(monkeypatch)
    assert main([*REPEAT_OWN, *arguments]) == 0
    assert capsys.readouterr().out == (
        "Corrida 2, asistente: 1 nota evaluada y 0 no procesadas.\nAvisos guardados: 1.\n"
    )
    assert "data/recorded/ollama.json" in dump(project)


def test_without_a_published_recording_the_command_says_what_to_do(project, capsys, monkeypatch):
    forbid_models(monkeypatch)
    assert main(REPEAT_OWN) == 1
    output = capsys.readouterr()
    assert (output.out, output.err) == ("", UNREADABLE_RECORDING)
    assert not (project / "output").exists()


def test_a_recording_without_a_note_says_to_use_a_model(project, capsys, replace_model):
    replace_model(InventedModel({"insulina": answer_with()}))
    main(ASK_ABOUT_OWN)
    [recording] = find_recordings(project)
    capsys.readouterr()
    assert main([*REPEAT_UNLABELED, "--recording", str(recording)]) == 1
    assert capsys.readouterr().err == (
        "Error: incomplete_recording\n"
        "La grabación no trae todas las notas pedidas. Otra se indica con --recording.\n"
        f"{OTHER_WAYS}"
    )


def test_a_recording_of_another_text_says_to_use_a_model(project, capsys, replace_model):
    replace_model(InventedModel({"insulina": answer_with()}))
    main(ASK_ABOUT_OWN)
    [recording] = find_recordings(project)
    (project / "own.toml").write_text(OWN_NOTE.replace("Usa", "No usa"), encoding="utf-8")
    capsys.readouterr()
    assert main([*REPEAT_OWN, "--recording", str(recording)]) == 1
    assert capsys.readouterr().err == (
        "Error: outdated_recording\n"
        f"La grabación se hizo con otras instrucciones o con otro texto.\n{OTHER_WAYS}"
    )


def test_an_answer_that_cannot_be_written_fails_only_in_its_note(project, capsys, replace_model):
    """The recording has the answers of all the notes, and would not be saved."""
    other = OWN_NOTE.replace("001", "002").replace("801", "802").replace("Usa", "No usa")
    (project / "own.toml").write_text(OWN_NOTE + other, encoding="utf-8")
    half_emoji = answer_with(insulin=find("\ud83d", "uses"))
    replace_model(InventedModel({"No usa": answer_with(), "Usa": half_emoji}))
    assert main(ASK_ABOUT_OWN) == 0
    assert capsys.readouterr().out.endswith(
        "Corrida 1, asistente: 1 nota evaluada y 1 no procesada.\n"
        "  fila 1, CASO-001: invalid_model_answer\n"
        "Avisos guardados: 1.\n"
    )


def test_without_the_model_the_command_stops_before_asking(project, capsys, stop_ollama):
    assert main(ASK_ABOUT_OWN) == 1
    output = capsys.readouterr()
    assert (output.out, output.err) == ("", OLLAMA_NOT_READY)
    assert find_recordings(project) == []
    assert not (project / "output").exists()


def test_without_claude_code_the_command_stops_before_asking(project, capsys, monkeypatch):
    monkeypatch.setenv("PATH", str(project))
    assert main([*REPEAT_OWN, "--model", "claude"]) == 1
    output = capsys.readouterr()
    assert (output.out, output.err) == ("", CLAUDE_NOT_READY)
    assert find_recordings(project) == []
    assert not (project / "output").exists()


def test_an_interrupted_question_leaves_nothing(project, capsys, replace_model):
    def interrupt(text):
        raise KeyboardInterrupt

    replace_model(interrupt)
    assert main(ASK_ABOUT_OWN) == 130
    assert capsys.readouterr().err == "Error: interrupted\n"
    assert find_recordings(project) == []
    assert not (project / "output").exists()


def test_a_recording_that_cannot_be_used_shows_only_a_code(project, capsys):
    (project / "broken.json").write_text(f'{{"model": "{PERSONAL_DATA}"}}', encoding="utf-8")
    assert main([*REPEAT_OWN, "--recording", "broken.json"]) == 1
    output = capsys.readouterr()
    assert (output.out, output.err) == ("", UNREADABLE_RECORDING)
    assert not (project / "output").exists()


def test_d69_a_name_that_the_model_writes_does_not_appear_in_any_output(
    project, capsys, replace_model
):
    """It writes the name in a fragment, in an answer with another form and in its failure."""

    def fail(text):
        raise ModelError from RuntimeError(PERSONAL_DATA)

    in_a_fragment = answer_with(insulin=find(f"{PERSONAL_DATA} usa insulina", "uses"))
    for model in (
        InventedModel({"insulina": in_a_fragment}),
        InventedModel({"insulina": PERSONAL_DATA}),
        fail,
    ):
        replace_model(model)
        # A recording is named with its second.
        for recording in find_recordings(project):
            recording.unlink()
        assert main(ASK_ABOUT_OWN) == 0

    output = capsys.readouterr()
    everything = output.out + output.err + dump(project)
    assert "CASO-001: invalid_model_answer" in output.out
    assert "CASO-001: no_model_answer" in output.out
    assert "Rosa" not in everything
    assert "Soto" not in everything


# How the facts are confirmed

OPEN_NOTE = OWN_NOTE.replace("Usa insulina.", "Toma solo metformina.")
ONLY_THE_MODEL_READS_IT = {"insulin": find("Toma solo metformina", "does_not_use")}


def answer_both_rounds(text, question=None):
    """An invented model that says the same if it is asked again."""
    if question is None:
        return ModelAnswer(answer_with(**ONLY_THE_MODEL_READS_IT), 1000, 400)
    return ModelAnswer(json.dumps(ONLY_THE_MODEL_READS_IT), 900, 60)


def test_a_recording_without_a_second_round_says_how_to_complete_it(project, capsys, replace_model):
    (project / "own.toml").write_text(OPEN_NOTE, encoding="utf-8")
    replace_model(answer_both_rounds)
    main(ASK_ABOUT_OWN)
    [first] = find_recordings(project)
    first = first.rename(first.with_name("first.json"))
    by_second_round = [*REPEAT_OWN, "--verify", "second-round", "--recording", str(first)]
    capsys.readouterr()

    assert main(by_second_round) == 1
    error = capsys.readouterr().err
    assert error.startswith("Error: no_second_round\n")
    assert "--model ollama --recording ARCHIVO --verify second-round" in error

    assert main([*by_second_round, "--model", "ollama"]) == 0
    [completed] = set(find_recordings(project)) - {first}
    assert capsys.readouterr().out == (
        "Preguntando al modelo. La primera respuesta puede tardar minutos.\n"
        "Nota 1 de 1\n"
        f"Grabación: data/recorded/{completed.name}\n"
        "Corrida 2, asistente, segunda ronda: 1 nota evaluada y 0 no procesadas.\n"
        "Avisos guardados: 1.\n"
    )
    assert main([*by_second_round[:-1], str(completed)]) == 0


def test_a_recording_is_not_completed_by_another_model(project, capsys, replace_model):
    replace_model(answer_both_rounds)
    replace_model(answer_both_rounds, claude)
    main(ASK_ABOUT_OWN)
    [recording] = find_recordings(project)
    arguments = ["--recording", str(recording), "--verify", "second-round", "--model", "claude"]
    capsys.readouterr()
    assert main([*REPEAT_OWN, *arguments]) == 1
    assert capsys.readouterr().err == (
        "Error: recording_of_another_model\n"
        "La grabación es de otro modelo. La segunda ronda se le pregunta al mismo que respondió "
        "la primera.\n"
    )
    assert find_recordings(project) == [recording]


def test_a_run_that_nobody_verified_creates_no_alerts(project, capsys, replace_model):
    (project / "own.toml").write_text(OPEN_NOTE, encoding="utf-8")
    replace_model(answer_both_rounds)
    assert main([*ASK_ABOUT_OWN, "--verify", "none"]) == 0
    output = capsys.readouterr().out
    assert output.endswith(
        "Corrida 1, asistente, sin confirmar: 1 nota evaluada y 0 no procesadas.\n"
    )
    assert main(["generate-alerts", "--run", "1"]) == 1
    assert capsys.readouterr().err == "Error: not_a_verified_run\n"


def test_a_run_of_the_assistant_is_measured_next_to_the_keyword_rule(
    project, capsys, replace_model
):
    expected = """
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
    note = OWN_NOTE.replace("Usa insulina.", CANDIDATE_TEXT) + expected
    (project / "own.toml").write_text(note, encoding="utf-8")
    replace_model(InventedModel())
    main(ASK_ABOUT_OWN)
    main(EVALUATE_OWN)
    capsys.readouterr()
    assert main(["measure", "--run", "1", "--compare-with", "2"]) == 0
    report = capsys.readouterr().out
    assert "Corrida 1, asistente" in report
    assert "Corrida 2, regla simple" in report
    assert "| **1 de 1** | **1 de 1** |" in report


def test_the_measurement_reads_the_recording_and_the_list_of_a_person(
    project, capsys, replace_model
):
    expected = "[note.expected]\nresultado = 'revisar'\n" + "".join(
        f"{name} = 'sin_info'\n"
        for name in (
            "edad",
            "diagnostico",
            "hba1c",
            "embarazo",
            "renal",
            "insulina",
            "otro_estudio",
        )
    )
    note = OWN_NOTE.replace("Usa insulina.", f"La paciente Sra. {PERSONAL_DATA} viene bien.")
    (project / "own.toml").write_text(note + expected, encoding="utf-8")
    (project / "list.txt").write_text(f"CASO-001,{PERSONAL_DATA}\n", encoding="utf-8")
    replace_model(InventedModel({"viene": answer_with()}))
    main(ASK_ABOUT_OWN)
    capsys.readouterr()

    measure = ["measure", "--run", "1", "--personal-data", "list.txt"]
    assert main(measure) == 0
    assert "Tampoco lo de una lista hecha aparte: 1 dato, de 1 nota |" in capsys.readouterr().out

    assert main([*measure, "--repeat", "1"]) == 1
    assert capsys.readouterr().err == "Error: runs_not_comparable\n"
    assert main([*measure, "--repeat", "9"]) == 1
    assert capsys.readouterr().err.startswith("Error: run_not_found\n")

    [recording] = find_recordings(project)
    sent = recording.read_text(encoding="utf-8").replace("[NOMBRE]", "Soto")
    recording.write_text(sent, encoding="utf-8")
    assert main(measure) == 0
    output = capsys.readouterr().out
    assert "posible dato personal: CASO-001 (lo enviado al modelo)" in output
    assert "Soto" not in output

    recording.unlink()
    assert main(measure) == 1
    assert capsys.readouterr().err == "Error: unreadable_recording\n"


@pytest.mark.parametrize("module", ["trial_screening", "trial_screening.cli"])
def test_python_runs_the_package_as_the_command(project, module):
    finished = subprocess.run(
        [sys.executable, "-m", module, "measure"], capture_output=True, encoding="utf-8"
    )
    assert finished.returncode == 2
    assert finished.stderr.startswith("Error: run_required\n")
