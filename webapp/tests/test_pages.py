"""Walks through the pages as each user, without a browser. All the patients are invented."""

import shutil
from dataclasses import replace
from pathlib import Path

import pytest
import streamlit as st
from sample_project import (
    CANDIDATE,
    DISCARDED,
    DOCTOR,
    NOTES,
    OTHER_PATIENT,
    REVIEW,
    UNPROCESSED,
    build_run,
    save_sample,
)
from streamlit import config
from streamlit.testing.v1 import AppTest

import components
from commands import EvaluationProcess
from trial_screening import cli
from trial_screening.assistant import claude, ollama
from trial_screening.domain import DoctorResponse, Evaluator, Outcome, Verification
from trial_screening.storage import StorageError, load_alerts

OPERATOR, DOCTOR_PAGE, TEAM = "operator_page.py", "doctor_page.py", "team_page.py"

APP = Path(components.__file__).with_name("app.py")


@pytest.fixture(autouse=True)
def answer_at_once(monkeypatch):
    """A test presses a button sooner than a person."""
    monkeypatch.setattr(components, "MINIMUM_READING_SECONDS", 0)


@pytest.fixture
def open_page():
    """Opens the app and enters as a user, as someone does from the first page."""
    # Only the command that starts the server reads the file with the configuration.
    config.set_option("server.address", "127.0.0.1")

    def open_as(page=None):
        app = AppTest.from_file(APP, default_timeout=30).run()
        if page:
            app.button(key=f"press_{page}").click().run()
        check_no_fault(app)
        return app

    return open_as


def check_no_fault(app):
    """Fails if a page had an error that is not one of those it expects."""
    assert not app.exception
    assert not [each.value for each in app.error if "internal_error" in each.value]


def read_page(app):
    """Everything that a page says, in its order."""
    texts = [element.value for element in (*app.main, *app.error) if hasattr(element, "value")]
    return "\n".join(str(text) for text in texts)


def find_buttons(app):
    """The labels of the buttons that can be pressed."""
    return [button.label for button in app.button if not button.disabled]


def choose(app, label, option):
    """Chooses an option of a list."""
    next(each for each in app.selectbox if each.label == label).select(option).run()
    check_no_fault(app)


def press(app, label):
    """Presses a button or a card, by the name that a screen reader says."""
    next(button for button in app.button if button.label == label).click().run()
    check_no_fault(app)


def open_patient(app, patient_id):
    """Presses the card of a patient."""
    press(app, f"Abrir {patient_id}")


def respond(app, run_id, patient_id, response):
    """Presses the button of a decision, which exists only while that patient is in view."""
    app.button(key=f"respond_{run_id}_{patient_id}_{response}").click().run()
    check_no_fault(app)


def open_alerts(open_page, run_id, doctor_id=DOCTOR):
    """The page of a doctor, with their patients."""
    app = open_page(DOCTOR_PAGE)
    choose(app, "Evaluación", run_id)
    choose(app, "Médico", doctor_id)
    return app


def get_responses(run_id, patient_id):
    """What is saved about an alert."""
    alerts = {alert.patient_id: alert for alert in load_alerts(cli.DATABASE, run_id)}
    return [each.response for each in alerts[patient_id].responses]


# The first page


def test_the_first_page_offers_the_three_users_and_says_where_to_begin(open_page):
    app = open_page()
    assert find_buttons(app) == [
        "Entrar como Operador",
        "Entrar como Médico",
        "Entrar como Equipo científico",
    ]
    assert "Todavía no hay resultados" in app.info[0].value
    save_sample(build_run())
    assert not open_page().info


def test_the_app_does_not_open_to_the_network(open_page, monkeypatch):
    original = st.get_option
    monkeypatch.setattr(
        st, "get_option", lambda key: "0.0.0.0" if key == "server.address" else original(key)
    )
    app = open_page()
    assert "solo se puede abrir en este equipo" in app.error[0].value
    assert not app.button


def test_from_another_folder_it_says_what_to_do(open_page, project):
    (project / cli.OFFICIAL_NOTES).unlink()
    app = open_page()
    assert "Abre la aplicación desde la carpeta del proyecto" in app.error[0].value
    assert not app.button


# The doctor


def test_without_runs_the_doctor_is_told_to_wait(open_page):
    assert "Todavía no hay avisos" in open_page(DOCTOR_PAGE).info[0].value


@pytest.mark.parametrize("page", [DOCTOR_PAGE, TEAM])
def test_without_runs_a_button_leads_to_evaluate_the_notes(open_page, page):
    app = open_page(page)
    press(app, "Ir a evaluar las notas")
    assert "Evaluar las notas" in app.title[0].value


def test_d82_no_run_is_chosen_beforehand_and_the_keyword_rule_is_not_offered(open_page):
    run_id = save_sample(build_run())
    save_sample(build_run(Evaluator.KEYWORD_RULE))
    [choice] = open_page(DOCTOR_PAGE).selectbox
    assert choice.value is None
    assert len(choice.options) == 1
    assert choice.options[0].startswith(f"N.º {run_id} · asistente")


def test_hu1_a_doctor_sees_their_alerts_and_none_of_another(open_page):
    page = read_page(open_alerts(open_page, save_sample(build_run())))
    assert "Avisos: 2\n" in page
    assert "Sin aviso: 1\n" in page
    for patient_id in (CANDIDATE, REVIEW, DISCARDED):
        assert f"**{patient_id}**" in page
    assert OTHER_PATIENT not in page


def test_d148_opening_an_alert_shows_it_as_it_was_saved_and_marks_it_once(open_page):
    run_id = save_sample(build_run())
    app = open_alerts(open_page, run_id)
    assert get_responses(run_id, REVIEW) == []
    assert read_page(app).count("sin ver · ") == 2
    open_patient(app, REVIEW)
    open_patient(app, CANDIDATE)
    open_patient(app, REVIEW)
    app.run()
    saved = {alert.patient_id: alert.body for alert in load_alerts(cli.DATABASE, run_id)}
    assert saved[REVIEW] in [text.value for text in app.text]
    assert get_responses(run_id, REVIEW) == ["seen"]
    assert "sin ver" not in read_page(app)


def test_d148_an_alert_is_not_marked_for_a_patient_opened_as_the_team(open_page):
    """The doctor has not pressed it, even if it was open in the page of another user."""
    run_id = save_sample(build_run())
    team = open_page(TEAM)
    choose(team, "Evaluación", run_id)
    open_patient(team, REVIEW)
    assert "Aviso" not in read_page(team).splitlines()
    # The bar of pages is not among what this tool can press.
    app = open_page()
    for name in ("run_id", "open_patient"):
        app.session_state[name] = team.session_state[name]
    press(app, "Entrar como Médico")
    choose(app, "Médico", DOCTOR)
    assert "Elige un paciente de la lista" in read_page(app)
    assert get_responses(run_id, REVIEW) == []


def test_d148_the_detail_is_shown_even_if_it_cannot_be_marked(open_page, monkeypatch):
    app = open_alerts(open_page, save_sample(build_run()))

    def fail(*_, **__):
        raise StorageError

    monkeypatch.setattr("trial_screening.alerts.mark_as_seen", fail)
    open_patient(app, REVIEW)
    assert "Causa: Diagnóstico, Uso de insulina" in read_page(app)
    assert app.toast[0].value == cli.NOT_MARKED_AS_SEEN


def test_r3_a_quote_is_shown_as_it_is_and_not_as_markdown(open_page):
    app = open_alerts(open_page, save_sample(build_run()))
    open_patient(app, DISCARDED)
    quote = "«VFG < 30 mL/min, *grave*, $5, según el control de hoy.»"
    assert quote in [text.value for text in app.text]
    assert not [each for each in app.markdown if "*grave*" in each.value]


def test_r7_each_decision_is_saved_only_for_its_patient(open_page):
    run_id = save_sample(build_run())
    app = open_alerts(open_page, run_id)
    open_patient(app, REVIEW)
    for response in (DoctorResponse.DISMISSED, DoctorResponse.ACCEPTED):
        respond(app, run_id, REVIEW, response)
    assert get_responses(run_id, REVIEW) == ["seen", "dismissed", "accepted"]
    assert get_responses(run_id, CANDIDATE) == []
    assert "Acepto evaluar" not in find_buttons(app)
    assert "aceptó evaluar · " in read_page(app)


def test_r7_a_late_click_never_answers_for_the_patient_that_was_just_opened(open_page):
    """The click on the buttons of one patient arrives when another one is already open."""
    run_id = save_sample(build_run())
    app = open_alerts(open_page, run_id)
    open_patient(app, REVIEW)
    late = app.button(key=f"respond_{run_id}_{REVIEW}_accepted").click()
    late_state = app.session_state["open_patient"]
    app.session_state["open_patient"] = (late_state[0], CANDIDATE, late_state[2])
    late.run()
    assert f"{CANDIDATE} podría calificar" in read_page(app)
    assert get_responses(run_id, REVIEW) == ["seen"]
    assert get_responses(run_id, CANDIDATE) == ["seen"]


def test_r7_the_second_click_that_opened_a_patient_is_not_an_answer(open_page, monkeypatch):
    monkeypatch.setattr(components, "MINIMUM_READING_SECONDS", 60)
    run_id = save_sample(build_run())
    app = open_alerts(open_page, run_id)
    open_patient(app, REVIEW)
    respond(app, run_id, REVIEW, DoctorResponse.ACCEPTED)
    assert get_responses(run_id, REVIEW) == ["seen"]
    assert "No se registró nada" in app.warning[0].value


def test_r7_a_double_click_registers_a_decision_once(open_page):
    """Another tab that was open before still has the button."""
    run_id = save_sample(build_run())
    tabs = [open_alerts(open_page, run_id) for _ in range(2)]
    for app in tabs:
        open_patient(app, REVIEW)
    for app in tabs:
        respond(app, run_id, REVIEW, DoctorResponse.ACCEPTED)
    assert get_responses(run_id, REVIEW) == ["seen", "accepted"]


def test_a_discarded_patient_has_the_reason_and_nothing_to_answer(open_page):
    app = open_alerts(open_page, save_sample(build_run()))
    open_patient(app, DISCARDED)
    page = read_page(app)
    assert "Causa: Función renal, Uso de insulina" in page
    assert "así que queda fuera del estudio" in page
    assert "Acepto evaluar" not in find_buttons(app)


def test_the_doctor_is_warned_of_what_may_be_missing(open_page):
    run_id = save_sample(build_run(unprocessed=UNPROCESSED), with_alerts=False)
    warnings = [each.value for each in open_alerts(open_page, run_id).warning]
    assert "una podría ser de un paciente tuyo" in warnings[0]
    assert "Faltan avisos" in warnings[1]


def test_a_doctor_without_alerts_is_told_so(open_page):
    app = open_alerts(open_page, save_sample(build_run(notes=NOTES[2:3])))
    assert "No tienes avisos en esta evaluación." in read_page(app)


def test_a_database_that_cannot_be_read_is_explained(open_page, project):
    save_sample(build_run())
    app = open_page()
    (project / cli.DATABASE).write_text("this is not a database", encoding="utf-8")
    press(app, "Entrar como Médico")
    assert app.error[0].value.endswith("(Código: storage_error)")


# The scientific team


def test_without_runs_the_team_is_told_who_makes_them(open_page):
    assert "Las hace el operador" in open_page(TEAM).info[0].value


def test_s15_the_team_sees_any_patient_but_not_what_a_doctor_answers(open_page):
    app = open_page(TEAM)
    run_id = save_sample(build_run())
    app.run()
    choose(app, "Evaluación", run_id)
    open_patient(app, OTHER_PATIENT)
    page = read_page(app)
    assert all(f"**{note.patient_id}**" in page for note in NOTES)
    assert "«Usa insulina, según el control de hoy.»\n«No usa insulina, según" in page
    assert "Acepto evaluar" not in page
    assert "sin ver" not in page
    assert get_responses(run_id, OTHER_PATIENT) == []


def test_the_patients_can_be_filtered_by_outcome(open_page):
    run_id = save_sample(build_run())
    app = open_page(TEAM)
    choose(app, "Evaluación", run_id)
    app.button_group[0].set_value(Outcome.CANDIDATE).run()
    opening = [label for label in find_buttons(app) if label.startswith("Abrir")]
    assert opening == [f"Abrir {CANDIDATE}"]


def test_hu3_the_missing_data_and_the_notes_not_processed_are_listed(open_page):
    run_id = save_sample(build_run(unprocessed=UNPROCESSED))
    app = open_page(TEAM)
    choose(app, "Evaluación", run_id)
    missing, unprocessed = (table.value for table in app.table)
    assert list(missing["Paciente"]) == [REVIEW, REVIEW, OTHER_PATIENT]
    assert list(missing["Qué hacer"]) == ["completarlo", "pedirlo", "confirmarlo"]
    assert list(unprocessed["Nota"]) == ["NOTA-409"]


def test_the_measurement_offers_only_comparable_runs(open_page):
    run_id = save_sample(build_run())
    app = open_page(TEAM)
    choose(app, "Evaluación", run_id)
    assert "falta una evaluación de la regla simple" in app.info[0].value
    other_id = save_sample(build_run(Evaluator.KEYWORD_RULE))
    save_sample(build_run(Evaluator.KEYWORD_RULE, notes=NOTES[:1]))
    app.run()
    comparison = next(each for each in app.selectbox if each.label == "Comparar con")
    assert [option.split(" · ")[0] for option in comparison.options] == [f"N.º {other_id}"]


def test_hu5_the_report_is_shown_by_parts(open_page, monkeypatch):
    report = "# Medición\n\nCuesta $5 y $6.\n\n## Resultado\n\n28 de 30\n\n## Errores\n\nNinguno"
    monkeypatch.setattr("commands.measure", lambda *_: (True, report))
    run_id = save_sample(build_run())
    app = open_page(TEAM)
    choose(app, "Evaluación", run_id)
    press(app, "Medir")
    page = read_page(app)
    assert "Resultado\n28 de 30" in page
    assert r"Cuesta \$5 y \$6." in page
    assert "Errores" in [each.label for each in app.expander]


def test_a_measurement_that_fails_says_why(open_page):
    run_id = save_sample(build_run())
    app = open_page(TEAM)
    choose(app, "Evaluación", run_id)
    press(app, "Medir")
    assert "No se pudo medir. El archivo de la grabación no está" in app.error[0].value


def test_hu5_the_official_answers_are_the_usual_choice_and_can_be_changed(open_page, monkeypatch):
    asked = []

    def measure(*choice):
        asked.append(choice)
        return True, "# Medición"

    monkeypatch.setattr("commands.measure", measure)
    run_id = save_sample(build_run())
    app = open_page(TEAM)
    choose(app, "Evaluación", run_id)
    press(app, "Medir")
    assert "Medición\n" in read_page(app)
    app.radio[0].set_value(False).run()
    assert "Medición\n" not in read_page(app)
    press(app, "Medir")
    assert asked == [(run_id, None, True), (run_id, None, False)]


def test_a_run_of_our_own_notes_does_not_offer_the_official_answers(open_page):
    run = replace(build_run(), source_file="data/trap-cases/invented.toml")
    run_id = save_sample(run)
    app = open_page(TEAM)
    choose(app, "Evaluación", run_id)
    assert "Medir" in find_buttons(app)
    assert not app.radio


def test_the_published_reports_follow_the_order_and_the_names_of_their_index(open_page, project):
    """They are shown even without a run of one's own."""
    assert "No se encuentran los reportes" in read_page(open_page(TEAM))
    reports = {
        "README.md": "# Resultados\n\n[Segunda](2.md), [Primera](1.md), [salida](demo.txt) y "
        "[plan](../docs/plan.md)\n\n## Resumen\n\nEmpataron",
        "1.md": "# Medición: 30 notas\n\n## Errores\n\nNinguno",
        "2.md": "# Medición: 10 casos",
        "3.md": "# Sin publicar",
    }
    (project / "reports").mkdir()
    for name, content in reports.items():
        (project / "reports" / name).write_text(content, encoding="utf-8")
    app = open_page(TEAM)
    assert [each.label for each in app.expander] == ["Segunda", "Primera", "Errores"]
    page = read_page(app)
    assert "Segunda, Primera, salida y plan" in page
    assert "Resumen\nEmpataron" in page
    assert "Medición: 30 notas" in page
    assert "Sin publicar" not in page


def test_every_published_report_is_in_the_index(open_page, project):
    """One that is not would never be seen in the app."""
    published = Path(components.__file__).parent.parent / "reports"
    shutil.copytree(published, project / "reports")
    labels = [each.label for each in open_page(TEAM).expander]
    reports = [path for path in published.glob("*.md") if path.name != "README.md"]
    shown = sorted(int(label.split(".")[0]) for label in labels if label[0].isdigit())
    assert shown == sorted(int(path.name.split("-")[0]) for path in reports)


# The operator


@pytest.fixture
def started(monkeypatch):
    """What was asked to evaluate. Nothing runs."""
    calls = []
    monkeypatch.setattr(EvaluationProcess, "start", lambda _, *given: calls.append(given))
    return calls


def test_without_a_recording_or_a_model_only_the_keyword_rule_can_run(open_page, started):
    app = open_page(OPERATOR)
    assert find_buttons(app) == [
        "Cómo preparar Ollama",
        "Cómo preparar Claude",
        "Elegir Regla simple",
    ]
    press(app, "Elegir Regla simple")
    press(app, "Evaluar")
    assert started == [("Regla simple", ("--evaluator", "keyword_rule"))]


def test_a_model_that_is_not_ready_explains_how_to_prepare_it(open_page, monkeypatch):
    app = open_page(OPERATOR)
    press(app, "Cómo preparar Ollama")
    assert f"ollama pull {ollama.MODEL}" in "".join(each.value for each in app.markdown)
    monkeypatch.setattr(ollama, "describe_model", lambda: "ready")
    next(button for button in app.button if button.label == "Volver a comprobar").click().run()
    assert "Cómo preparar Ollama" not in find_buttons(app)
    assert "Elegir Ollama" in find_buttons(app)


def test_the_published_recording_goes_first_and_is_the_usual_choice(open_page, project, started):
    for name in ("20261219-170000", "20261218-090000", "ollama"):
        path = project / cli.RECORDINGS / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    app = open_page(OPERATOR)
    assert app.selectbox[0].options == [
        "ollama (publicada)",
        "20261219-170000",
        "20261218-090000",
    ]
    press(app, "Evaluar")
    [(_, options)] = started
    assert options == ("--model", "recording", "--recording", "data/recorded/ollama.json")


def test_hu4_claude_is_never_the_usual_choice_and_warns_before_sending(
    open_page, started, monkeypatch
):
    monkeypatch.setattr(claude, "describe_model", lambda: "claude")
    app = open_page(OPERATOR)
    assert "Enviar a Claude y evaluar" not in find_buttons(app)
    press(app, "Elegir Claude")
    assert "se envía a un servicio externo" in app.warning[0].value
    assert not started
    next(button for button in app.button if button.label.startswith("Enviar")).click().run()
    assert started == [("Claude", ("--model", "claude"))]


def show_ended(monkeypatch, output, exit_code=0, is_cancelled=False):
    """Leaves the operator with an evaluation that ended like this."""
    monkeypatch.setattr(EvaluationProcess, "exit_code", property(lambda _: exit_code))
    monkeypatch.setattr("commands.read_log", lambda: output)
    original = EvaluationProcess.__init__

    def start_ended(self):
        original(self)
        self.is_cancelled = is_cancelled

    monkeypatch.setattr(EvaluationProcess, "__init__", start_ended)


def test_the_end_shows_the_figures_and_leads_to_the_alerts_of_that_run(open_page, monkeypatch):
    """A newer run, made in a terminal, is not taken for its result."""
    run_id = save_sample(build_run(unprocessed=UNPROCESSED))
    save_sample(build_run())
    show_ended(monkeypatch, f"Corrida {run_id}, asistente: 4 notas evaluadas")
    app = open_page(OPERATOR)
    assert [metric.value for metric in app.metric] == ["4", "1", "3"]
    assert app.success[0].value == f"Evaluación n.º {run_id} guardada."
    press(app, "Ver como médico")
    assert app.selectbox[0].value == run_id


def test_a_failure_is_explained_and_an_older_run_is_not_taken_for_its_result(
    open_page, monkeypatch
):
    save_sample(build_run())
    show_ended(monkeypatch, "Error: model_not_ready\nOllama tiene que…", exit_code=1)
    app = open_page(OPERATOR)
    assert "El modelo no está disponible" in app.error[0].value
    assert not app.metric


def test_a_run_saved_without_its_alerts_says_how_to_create_them(open_page, monkeypatch):
    run_id = save_sample(build_run(), with_alerts=False)
    output = f"Corrida {run_id}, asistente: 4 notas evaluadas\nError: storage_error"
    show_ended(monkeypatch, output, exit_code=1)
    app = open_page(OPERATOR)
    assert f"generate-alerts --run {run_id}" in app.warning[0].value


def test_a_cancelled_evaluation_is_not_shown_as_a_failure(open_page, monkeypatch):
    show_ended(monkeypatch, "", exit_code=1, is_cancelled=True)
    app = open_page(OPERATOR)
    assert app.warning[0].value == "La evaluación se canceló."
    assert not app.error


def test_a_run_where_nothing_was_evaluated_is_not_shown_as_a_success(open_page, monkeypatch):
    run_id = save_sample(build_run(notes=(), unprocessed=UNPROCESSED))
    show_ended(monkeypatch, f"Corrida {run_id}, asistente: 0 notas evaluadas")
    app = open_page(OPERATOR)
    assert "ninguna nota se pudo evaluar" in app.error[0].value
    assert not app.success


def test_a_run_of_the_keyword_rule_does_not_lead_to_the_doctor(open_page, monkeypatch):
    run_id = save_sample(build_run(Evaluator.KEYWORD_RULE))
    show_ended(monkeypatch, f"Corrida {run_id}, regla simple: 4 notas evaluadas")
    buttons = find_buttons(open_page(OPERATOR))
    assert "Ver como equipo científico" in buttons
    assert "Ver como médico" not in buttons


def test_the_second_round_is_chosen_by_whoever_evaluates(open_page, project, started):
    path = project / cli.PUBLISHED_RECORDING
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")
    app = open_page(OPERATOR)
    [choice] = app.radio
    assert choice.options == ["Confirma el código", "Segunda ronda"]
    choice.set_value(Verification.SECOND_ROUND).run()
    assert "Para descartar a un paciente sigue haciendo falta el código" in read_page(app)
    press(app, "Evaluar")
    [(_, options)] = started
    assert options[-2:] == ("--verify", "second-round")


def test_the_keyword_rule_does_not_ask_how_to_confirm(open_page, started):
    app = open_page(OPERATOR)
    press(app, "Elegir Regla simple")
    assert not app.radio


def test_each_run_says_how_it_was_confirmed(open_page):
    save_sample(build_run(verification=Verification.SECOND_ROUND))
    save_sample(build_run())
    page = read_page(open_page(OPERATOR))
    assert "N.º 1 · asistente, segunda ronda · 4 notas" in page
    assert "N.º 2 · asistente, confirma el código · 4 notas" in page


def test_a_run_that_was_not_confirmed_does_not_lead_to_the_doctor(open_page, monkeypatch):
    run_id = save_sample(build_run(verification=Verification.NONE))
    show_ended(monkeypatch, f"Corrida {run_id}, asistente, sin confirmar: 4 notas evaluadas")
    app = open_page(OPERATOR)
    assert "Ver como médico" not in find_buttons(app)
    assert not app.warning
    assert "Todavía no hay avisos" in open_page(DOCTOR_PAGE).info[0].value


# Faults


def test_an_unexpected_fault_is_explained_without_its_message(open_page, project):
    run_id = save_sample(build_run())
    app = open_page(TEAM)
    (project / "reports").mkdir()
    (project / "reports/README.md").write_bytes(b"\xff\xfe")
    app.selectbox[0].select(run_id).run()
    assert not app.exception
    assert [each.value for each in app.error] == [
        "Ocurrió un error que no se esperaba. (Código: internal_error)"
    ]


def test_the_newest_run_goes_first(open_page):
    save_sample(build_run())
    newest = save_sample(build_run())
    [choice] = open_page(DOCTOR_PAGE).selectbox
    assert choice.options[0].startswith(f"N.º {newest} ")
