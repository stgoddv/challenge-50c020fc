"""Walks through the pages as each user, without a browser. All the patients are invented."""

import re
from datetime import UTC, datetime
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
    save_press,
    save_sample,
)
from streamlit import config
from streamlit.testing.v1 import AppTest

import components
from commands import CommandError, EvaluationProcess
from evaluation_cases import build_note, missing
from measurement_text import describe_time_and_cost
from strategies import OFFICIAL_COST, STRATEGY_NAMES
from trial_screening import cli
from trial_screening.alerts import record_response
from trial_screening.assistant import claude, ollama
from trial_screening.domain import (
    Criterion,
    DoctorResponse,
    Evaluator,
    Outcome,
    Verification,
)
from trial_screening.storage import StorageError, load_alerts

OPERATOR, DOCTOR_PAGE, TEAM = "operator_page.py", "doctor_page.py", "team_page.py"

APP = Path(components.__file__).with_name("app.py")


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


def open_alerts(open_page, doctor_id=DOCTOR):
    """The page of a doctor, with their patients in the first evaluation."""
    app = open_page(DOCTOR_PAGE)
    choose(app, "Evaluación", 1)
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


def test_d82_no_evaluation_is_chosen_beforehand_and_its_name_is_short(open_page):
    save_press()
    save_sample(build_run(Evaluator.KEYWORD_RULE))
    [choice] = open_page(DOCTOR_PAGE).selectbox
    assert choice.value is None
    assert choice.options == ["N.º 1 · 4 notas · 2026-12-20 15:02 UTC"]


def test_the_doctor_sees_and_answers_only_the_alerts_of_the_strategy_for_doctors(open_page):
    """The strategy without verification also creates alerts, and here it says something else."""
    other = build_note(missing(Criterion.RENAL), patient_id=CANDIDATE, outcome=Outcome.REVIEW)
    run_ids = save_press(first_note=other)
    code, other = run_ids[Verification.CODE], run_ids[Verification.NONE]
    app = open_alerts(open_page)
    open_patient(app, CANDIDATE)
    respond(app, code, CANDIDATE, DoctorResponse.ACCEPTED)
    bodies = {run_id: load_alerts(cli.DATABASE, run_id)[0].body for run_id in (code, other)}
    texts = [text.value for text in app.text]
    assert bodies[code] in texts
    assert bodies[other] not in texts
    assert get_responses(code, CANDIDATE) == ["seen", "accepted"]
    assert get_responses(other, CANDIDATE) == []


def test_an_evaluation_without_the_strategy_for_doctors_is_for_nobody(open_page):
    save_sample(build_run(verification=Verification.NONE))
    assert "Todavía no hay avisos" in open_page(DOCTOR_PAGE).info[0].value
    assert "Todavía no hay evaluaciones" in open_page(TEAM).info[0].value


@pytest.mark.parametrize("page", [DOCTOR_PAGE, TEAM, OPERATOR])
def test_no_page_names_a_strategy_while_nothing_fails(open_page, page):
    save_press()
    app = open_alerts(open_page) if page == DOCTOR_PAGE else open_page(page)
    shown = read_page(app) + str([each.options for each in app.selectbox])
    assert not [name for name in STRATEGY_NAMES.values() if name in shown]


def test_hu1_a_doctor_sees_their_alerts_and_none_of_another(open_page):
    save_sample(build_run())
    page = read_page(open_alerts(open_page))
    assert "Avisos de tus pacientes: 2\n" in page
    assert "Sin aviso: 1\n" in page
    for patient_id in (CANDIDATE, REVIEW, DISCARDED):
        assert f"**{patient_id}**" in page
    assert OTHER_PATIENT not in page


def list_alerted(app):
    """The patients that the doctor can open, in the order of the page."""
    return [
        label.removeprefix("Abrir ") for label in find_buttons(app) if label.startswith("Abrir")
    ]


def test_the_alerts_open_without_a_filter_and_offer_the_groups_that_exist(open_page):
    save_sample(build_run())
    app = open_alerts(open_page)
    [filter_] = app.button_group
    assert [option.content for option in filter_.proto.options] == [
        "Posible candidato: 1",
        "Revisar: 1",
        "No candidato: 1",
    ]
    assert filter_.value is None
    assert list_alerted(app) == [CANDIDATE, REVIEW, DISCARDED]


def test_the_filter_shows_only_the_chosen_group(open_page):
    save_sample(build_run())
    app = open_alerts(open_page)
    app.button_group[0].set_value(Outcome.REVIEW).run()
    check_no_fault(app)
    assert list_alerted(app) == [REVIEW]
    assert "Avisos de tus pacientes: 2\n" in read_page(app)
    assert "Sin aviso: 1\n" not in read_page(app)
    app.button_group[0].set_value(Outcome.CANDIDATE).run()
    assert list_alerted(app) == [CANDIDATE]
    app.button_group[0].set_value(Outcome.NOT_CANDIDATE).run()
    assert list_alerted(app) == [DISCARDED]
    assert "Sin aviso: 1\n" in read_page(app)
    app.button_group[0].set_value(None).run()
    assert list_alerted(app) == [CANDIDATE, REVIEW, DISCARDED]


def test_a_group_without_patients_has_no_button(open_page):
    save_sample(build_run(notes=(NOTES[0], NOTES[2])))
    [filter_] = open_alerts(open_page).button_group
    assert [option.content for option in filter_.proto.options] == [
        "Posible candidato: 1",
        "No candidato: 1",
    ]


def test_without_alerts_the_discarded_can_still_be_filtered(open_page):
    save_sample(build_run(notes=NOTES[2:3]))
    [filter_] = open_alerts(open_page).button_group
    assert [option.content for option in filter_.proto.options] == ["No candidato: 1"]


def test_d148_opening_an_alert_shows_it_as_it_was_saved_and_marks_it_once(open_page):
    run_id = save_sample(build_run())
    app = open_alerts(open_page)
    assert get_responses(run_id, REVIEW) == []
    assert read_page(app).count('class="new-alert"') == 2
    open_patient(app, REVIEW)
    open_patient(app, CANDIDATE)
    open_patient(app, REVIEW)
    app.run()
    saved = {alert.patient_id: alert.body for alert in load_alerts(cli.DATABASE, run_id)}
    assert saved[REVIEW] in [text.value for text in app.text]
    assert get_responses(run_id, REVIEW) == ["seen"]
    assert "Nuevo" not in read_page(app)


@pytest.mark.parametrize(
    ("responses", "status"),
    [
        ((), "Nuevo"),
        ((DoctorResponse.SEEN,), "Visto"),
        ((DoctorResponse.SEEN, DoctorResponse.ACCEPTED), "Aceptado"),
        ((DoctorResponse.DISMISSED, DoctorResponse.SEEN), "Descartado"),
    ],
    ids=["none", "seen", "accepted", "seen after deciding"],
)
def test_r7_each_card_says_what_the_doctor_did(open_page, responses, status):
    run_id = save_sample(build_run(notes=NOTES[:1]))
    for response in responses:
        record_response(cli.DATABASE, run_id, CANDIDATE, response)
    page = read_page(open_alerts(open_page))
    names = ("Nuevo", "Visto", "Aceptado", "Descartado")
    assert [name for name in names if re.search(rf"\b{name}\b", page)] == [status]


def test_d148_an_alert_is_not_marked_for_a_patient_opened_as_the_team(open_page):
    """The doctor has not pressed it, even if it was open in the page of another user."""
    run_id = save_sample(build_run())
    team = open_page(TEAM)
    open_patient(team, REVIEW)
    assert "Aviso" not in read_page(team).splitlines()
    # The bar of pages is not among what this tool can press.
    app = open_page()
    app.session_state["open_patient"] = team.session_state["open_patient"]
    press(app, "Entrar como Médico")
    choose(app, "Evaluación", 1)
    choose(app, "Médico", DOCTOR)
    assert "Elige un paciente de la lista" in read_page(app)
    assert get_responses(run_id, REVIEW) == []


def test_d148_the_detail_is_shown_even_if_it_cannot_be_marked(open_page, monkeypatch):
    save_sample(build_run())
    app = open_alerts(open_page)

    def fail(*_, **__):
        raise StorageError

    monkeypatch.setattr("trial_screening.alerts.mark_as_seen", fail)
    open_patient(app, REVIEW)
    assert "falta la fecha del diagnóstico" in read_page(app)
    assert app.toast[0].value == cli.NOT_MARKED_AS_SEEN


def test_r3_a_quote_is_shown_as_it_is_and_not_as_markdown(open_page):
    save_sample(build_run())
    app = open_alerts(open_page)
    open_patient(app, DISCARDED)
    quote = "«VFG < 30 mL/min, *grave*, $5, según el control de hoy.»"
    assert quote in [text.value for text in app.text]
    assert not [each for each in app.markdown if "*grave*" in each.value]


def test_r7_each_decision_is_saved_only_for_its_patient(open_page):
    run_id = save_sample(build_run())
    app = open_alerts(open_page)
    open_patient(app, REVIEW)
    for response in (DoctorResponse.DISMISSED, DoctorResponse.ACCEPTED):
        respond(app, run_id, REVIEW, response)
    assert get_responses(run_id, REVIEW) == ["seen", "dismissed", "accepted"]
    assert get_responses(run_id, CANDIDATE) == []
    assert "Acepto evaluar" not in find_buttons(app)
    assert ": Aceptado]" in read_page(app)


def test_r7_a_late_click_never_answers_for_the_patient_that_was_just_opened(open_page):
    """The click on the buttons of one patient arrives when another one is already open."""
    run_id = save_sample(build_run())
    app = open_alerts(open_page)
    open_patient(app, REVIEW)
    late = app.button(key=f"respond_{run_id}_{REVIEW}_accepted").click()
    late_state = app.session_state["open_patient"]
    app.session_state["open_patient"] = (late_state[0], CANDIDATE)
    late.run()
    assert f"{CANDIDATE} podría calificar" in read_page(app)
    assert get_responses(run_id, REVIEW) == ["seen"]
    assert get_responses(run_id, CANDIDATE) == ["seen"]


def test_a_decision_is_saved_as_soon_as_the_alert_is_open(open_page):
    """Nobody asked to wait: the buttons are the same ones from the first moment."""
    run_id = save_sample(build_run())
    app = open_alerts(open_page)
    open_patient(app, REVIEW)
    respond(app, run_id, REVIEW, DoctorResponse.DISMISSED)
    assert get_responses(run_id, REVIEW) == ["seen", "dismissed"]
    assert not app.warning


def find_scripts(app):
    """The scripts that the page asks the browser to run."""
    return [each.proto.body for each in app.get("html") if "<script>" in each.proto.body]


def test_the_page_moves_to_the_detail_only_when_it_was_opened(open_page):
    """Opening an alert marks it as seen and shows the page again: it moves only once."""
    save_sample(build_run())
    app = open_alerts(open_page)
    open_patient(app, REVIEW)
    assert len(find_scripts(app)) == 1
    assert "detail_to_show" not in app.session_state
    app.run()
    assert not find_scripts(app)


def test_r7_a_double_click_registers_a_decision_once(open_page):
    """Another tab that was open before still has the button."""
    run_id = save_sample(build_run())
    tabs = [open_alerts(open_page) for _ in range(2)]
    for app in tabs:
        open_patient(app, REVIEW)
    for app in tabs:
        respond(app, run_id, REVIEW, DoctorResponse.ACCEPTED)
    assert get_responses(run_id, REVIEW) == ["seen", "accepted"]


def test_a_discarded_patient_has_the_reason_and_nothing_to_answer(open_page):
    save_sample(build_run())
    app = open_alerts(open_page)
    open_patient(app, DISCARDED)
    page = read_page(app)
    assert "**Motivo del descarte:** función renal, uso de insulina" in page
    assert "Falta por pedir" not in page
    assert "así que queda fuera del estudio" in page
    assert "Acepto evaluar" not in find_buttons(app)


def test_the_doctor_is_warned_of_what_may_be_missing(open_page):
    save_sample(build_run(unprocessed=UNPROCESSED), with_alerts=False)
    warnings = [each.value for each in open_alerts(open_page).warning]
    assert "una podría ser de un paciente tuyo" in warnings[0]
    assert "NOTA-" not in warnings[0]
    assert "Faltan avisos" in warnings[1]


def test_a_doctor_without_alerts_is_told_so(open_page):
    save_sample(build_run(notes=NOTES[2:3]))
    app = open_alerts(open_page)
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


def show_everyone(app):
    """Takes off the filter of the patients."""
    app.button_group[0].set_value(None).run()
    check_no_fault(app)


def list_patients(app):
    """The patients whose card can be pressed."""
    labels = find_buttons(app)
    return [label.removeprefix("Abrir ") for label in labels if label.startswith("Abrir")]


def test_s15_the_team_sees_any_patient_but_not_what_a_doctor_answers(open_page):
    run_id = save_sample(build_run())
    app = open_page(TEAM)
    show_everyone(app)
    open_patient(app, OTHER_PATIENT)
    page = read_page(app)
    assert all(f"**{note.patient_id}**" in page for note in NOTES)
    assert "«Usa insulina, según el control de hoy.»\n«No usa insulina, según" in page
    assert "Acepto evaluar" not in page
    assert "Nuevo" not in page
    assert get_responses(run_id, OTHER_PATIENT) == []


def test_the_team_begins_with_the_newest_evaluation(open_page):
    save_press()
    save_press()
    [choice] = open_page(TEAM).selectbox
    assert choice.options[choice.index].startswith("N.º 2 ")


def test_hu3_the_patients_to_review_go_first_with_what_to_ask_for(open_page):
    save_sample(build_run(unprocessed=UNPROCESSED))
    app = open_page(TEAM)
    assert list_patients(app) == [REVIEW, OTHER_PATIENT]
    page = read_page(app)
    assert f"{DOCTOR} · Falta: diagnóstico, uso de insulina" in page
    assert "posible dato personal (NOTA-409)" in app.warning[0].value
    open_patient(app, REVIEW)
    missing_data = (
        "diagnóstico (falta la fecha del diagnóstico), uso de insulina (la nota no lo dice)"
    )
    assert f"**Falta por pedir:** {missing_data}" in read_page(app)


def test_hu3_the_detail_of_a_patient_who_is_out_also_says_what_is_missing(open_page):
    out = [each for each in NOTES[2].evaluation.criteria if each.criterion is Criterion.INSULIN]
    note = build_note(
        missing(Criterion.HBA1C), *out, patient_id=DISCARDED, outcome=Outcome.NOT_CANDIDATE
    )
    save_sample(build_run(notes=(note,)))
    app = open_page(TEAM)
    assert "Falta: " not in read_page(app)
    open_patient(app, DISCARDED)
    page = read_page(app)
    assert "**Motivo del descarte:** uso de insulina" in page
    assert "**Falta por pedir:** HbA1c (la nota no lo dice)" in page


def test_the_patients_can_be_filtered_by_outcome(open_page):
    save_sample(build_run())
    app = open_page(TEAM)
    app.button_group[0].set_value(Outcome.CANDIDATE).run()
    assert list_patients(app) == [CANDIDATE]
    show_everyone(app)
    assert list_patients(app) == [note.patient_id for note in NOTES]


def test_without_anyone_to_review_the_list_does_not_open_empty(open_page):
    save_sample(build_run(notes=(NOTES[0], NOTES[2])))
    assert list_patients(open_page(TEAM)) == [CANDIDATE, DISCARDED]


def open_measurement(app):
    """Opens the tab of the measurement."""
    app.session_state["team_tabs"] = "Medición"
    app.run()
    check_no_fault(app)
    return app


def write_comparison(*columns, unprocessed=()):
    """A table like the one of the command, with the right outcomes of each run.

    "unprocessed" has the notes that each run left out, in order. A run without one has none.
    """
    names = (
        "Candidatos descartados por error",
        "Otros descartes equivocados",
        "**Resultados correctos**",
        "Candidatos falsos",
        "Revisión innecesaria",
        "No procesadas",
        "Criterios correctos, de 7 por nota",
        "Segundos por nota (mediana / máximo)",
    )
    left_out = [*unprocessed, *[0] * (len(columns) - len(unprocessed))]
    cells = [
        (
            "1 de 10",
            "2 de 6",
            f"**{right} de 30**",
            "3",
            str(30 - right - 6),
            str(out),
            "1 de 2",
            "5",
        )
        for right, out in zip(columns, left_out, strict=True)
    ]
    return "\n".join(f"| {' | '.join(row)} |" for row in zip(names, *cells, strict=True))


@pytest.fixture
def compared(monkeypatch):
    """What was asked to compare. Nothing runs."""
    calls = []

    def compare(run_ids):
        calls.append(list(run_ids))
        return write_comparison(*range(20, 20 + len(run_ids)))

    monkeypatch.setattr("commands.compare_with_official", compare)
    return calls


def test_hu5_the_measurement_has_a_row_for_each_strategy_of_the_evaluation(open_page, compared):
    save_press()
    run_ids = save_press()
    app = open_page(TEAM)
    assert compared == []
    open_measurement(app)
    app.run()
    unverified, verified, rule = (
        run_ids[each] for each in (Verification.NONE, Verification.CODE, Evaluator.KEYWORD_RULE)
    )
    assert compared == [[unverified, verified, rule]]
    page = read_page(app)
    costs = {each: describe_time_and_cost(each, OFFICIAL_COST) for each in STRATEGY_NAMES}
    rows = [line for line in page.splitlines() if " de 30 | " in line]
    assert rows == [
        f"| IA | **3** | 3 | 4 | 20 de 30 | {costs[Verification.NONE]} |",
        f"| IA con verificación extra | **3** | 3 | 3 | 21 de 30 | {costs[Verification.CODE]} |",
        f"| Palabras clave | **3** | 3 | 2 | 22 de 30 | {costs[Evaluator.KEYWORD_RULE]} |",
    ]
    assert "evaluación n.º 2" in page
    assert "Prueba más exigente: 48 notas" in page


def test_the_unprocessed_notes_are_said_under_the_table_by_strategy(open_page, monkeypatch):
    monkeypatch.setattr(
        "commands.compare_with_official",
        lambda run_ids: write_comparison(20, 21, 22, unprocessed=(3, 0, 1)),
    )
    save_press()
    page = read_page(open_measurement(open_page(TEAM)))
    assert "IA: 3 notas sin procesar. Palabras clave: 1 nota sin procesar. No cuentan" in page
    assert "IA con verificación extra: 0" not in page


def test_without_unprocessed_notes_nothing_is_said_about_them(open_page, compared):
    save_press()
    assert "sin procesar" not in read_page(open_measurement(open_page(TEAM)))


def test_a_new_database_does_not_show_the_figures_of_the_previous_one(open_page, compared, project):
    """It repeats the numbers of the runs."""
    save_press()
    open_measurement(open_page(TEAM))
    (project / cli.DATABASE).unlink()
    save_press(started_at=datetime(2026, 12, 21, 9, 0, tzinfo=UTC))
    app = open_measurement(open_page(TEAM))
    assert len(compared) == 2
    assert "2026-12-21 09:00" in app.selectbox[0].options[0]


def test_the_measurement_says_which_model_answered(open_page, compared):
    save_press(model="claude-haiku-5-5")
    page = read_page(open_measurement(open_page(TEAM)))
    assert "Respondió el modelo Claude Haiku 5.5. Calculada con la evaluación n.º 1" in page


def test_an_evaluation_with_two_models_is_not_measured(open_page, compared):
    """The press of the app cannot make it, but two commands in a row can."""
    save_sample(build_run(verification=Verification.CODE, model="other:7b"))
    save_sample(build_run(verification=Verification.NONE))
    app = open_measurement(open_page(TEAM))
    assert "modelos distintos" in app.error[0].value
    assert compared == []
    assert "Candidatos descartados" not in read_page(app)


def test_a_strategy_that_is_missing_is_said_in_the_measurement(open_page, compared):
    save_sample(build_run())
    page = read_page(open_measurement(open_page(TEAM)))
    assert compared == [[1]]
    assert "quedó sin: IA; Palabras clave." in page


@pytest.mark.parametrize(
    ("result", "code"),
    [("| otra | tabla |", "unreadable_figures"), (None, "no_answers_for_run")],
)
def test_a_measurement_that_fails_says_why_and_shows_no_figure(
    open_page, monkeypatch, result, code
):
    def compare(_):
        if result is None:
            raise CommandError(code)
        return result

    monkeypatch.setattr("commands.compare_with_official", compare)
    save_press()
    app = open_measurement(open_page(TEAM))
    assert app.error[0].value.startswith("No se pudo medir.")
    assert code in app.error[0].value
    assert ("no se pueden leer" in app.error[0].value) == (code == "unreadable_figures")
    assert "Candidatos descartados" not in read_page(app)


# The operator


@pytest.fixture
def started(monkeypatch):
    """What was asked to evaluate. Nothing runs."""
    calls = []
    monkeypatch.setattr(EvaluationProcess, "start", lambda _, *given: calls.append(given))
    return calls


def test_without_a_recording_or_a_model_nothing_can_run(open_page):
    app = open_page(OPERATOR)
    assert find_buttons(app) == ["Cómo preparar Ollama", "Cómo preparar Claude"]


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


def test_the_end_shows_the_figures_and_leads_to_its_alerts(open_page, monkeypatch):
    """A newer run, made in a terminal, is not taken for its result."""
    save_press()
    run_ids = save_press(unprocessed=UNPROCESSED)
    save_sample(build_run())
    output = "\n".join(f"Corrida {run_id}, asistente: 4 notas" for run_id in run_ids.values())
    show_ended(monkeypatch, output)
    app = open_page(OPERATOR)
    assert [metric.value for metric in app.metric] == ["4", "1", "3"]
    assert app.success[0].value == "Evaluación n.º 2 guardada."
    press(app, "Ver como médico")
    assert app.selectbox[0].value == 2


def test_a_failure_is_explained_and_an_older_run_is_not_taken_for_its_result(
    open_page, monkeypatch
):
    save_sample(build_run())
    show_ended(monkeypatch, "Error: model_not_ready\nOllama tiene que…", exit_code=1)
    app = open_page(OPERATOR)
    assert "El modelo no está disponible" in app.error[0].value
    assert not app.metric


def test_one_strategy_that_fails_is_named_and_the_rest_can_be_seen(open_page, monkeypatch):
    save_sample(build_run(verification=Verification.CODE))
    save_sample(build_run(Evaluator.KEYWORD_RULE))
    output = "Error: incomplete_recording\nCorrida 1, asistente\nCorrida 2, regla"
    show_ended(monkeypatch, output, exit_code=1)
    app = open_page(OPERATOR)
    message = app.error[0].value
    assert "n.º 1 quedó incompleta. No se pudo calcular: IA." in message
    assert "formas de comparar que se ven en «Medición»" in message
    assert "A la grabación le faltan notas" in message
    assert not app.success
    assert "Ver como médico" in find_buttons(app)
    assert "UTC · incompleta: no se pudo calcular todo" in read_page(app)


def test_a_run_saved_without_its_alerts_says_how_to_create_them(open_page, monkeypatch):
    run_id = save_sample(build_run(), with_alerts=False)
    output = f"Corrida {run_id}, asistente: 4 notas evaluadas\nError: storage_error"
    show_ended(monkeypatch, output, exit_code=1)
    app = open_page(OPERATOR)
    assert f"generate-alerts --run {run_id}" in app.warning[0].value


def test_a_cancelled_evaluation_is_not_shown_as_a_failure(open_page, monkeypatch):
    show_ended(monkeypatch, "", exit_code=1, is_cancelled=True)
    app = open_page(OPERATOR)
    assert app.warning[0].value == "La evaluación se canceló. No se guardó nada."
    assert not app.error


def test_one_that_was_cancelled_before_the_alerts_does_not_lead_to_them(open_page, monkeypatch):
    run_id = save_sample(build_run(verification=Verification.NONE))
    show_ended(monkeypatch, f"Corrida {run_id}, asistente", exit_code=1, is_cancelled=True)
    app = open_page(OPERATOR)
    assert app.warning[0].value == (
        "La evaluación se canceló. La evaluación n.º 1 quedó incompleta."
    )
    assert not app.metric
    assert "Ver como médico" not in find_buttons(app)


def test_a_run_where_nothing_was_evaluated_is_not_shown_as_a_success(open_page, monkeypatch):
    run_id = save_sample(build_run(notes=(), unprocessed=UNPROCESSED))
    show_ended(monkeypatch, f"Corrida {run_id}, asistente: 0 notas evaluadas")
    app = open_page(OPERATOR)
    assert "ninguna nota se pudo evaluar" in app.error[0].value
    assert not app.success


def test_each_press_is_one_line(open_page):
    save_press()
    save_press()
    lines = [line for line in read_page(open_page(OPERATOR)).splitlines() if "N.º" in line]
    assert [line.split(" · ")[:2] for line in lines] == [["N.º 2", "4 notas"], ["N.º 1", "4 notas"]]


def test_while_it_runs_only_the_progress_is_shown(open_page, monkeypatch):
    """What is being saved would look incomplete."""
    save_sample(build_run(verification=Verification.NONE))
    monkeypatch.setattr(EvaluationProcess, "is_running", True)
    monkeypatch.setattr("commands.read_log", lambda: "Nota 60 de 60")
    app = open_page(OPERATOR)
    assert find_buttons(app) == ["Cancelar"]
    assert "Evaluaciones guardadas" not in read_page(app)


# Faults


def test_an_unexpected_fault_is_explained_without_its_message(open_page, monkeypatch):
    def fail(*_):
        raise RuntimeError("a path or a saved value")

    save_sample(build_run())
    app = open_page()
    monkeypatch.setattr(EvaluationProcess, "exit_code", property(fail))
    app.button(key=f"press_{OPERATOR}").click().run()
    assert not app.exception
    assert [each.value for each in app.error] == [
        "Ocurrió un error que no se esperaba. (Código: internal_error)"
    ]


def test_the_newest_evaluation_goes_first(open_page):
    save_press()
    save_press()
    [choice] = open_page(DOCTOR_PAGE).selectbox
    assert [option.split(" · ")[0] for option in choice.options] == ["N.º 2", "N.º 1"]
