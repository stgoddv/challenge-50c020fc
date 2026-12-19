"""The page of the doctor: their alerts, what supports each one, and the response."""

from collections.abc import Mapping, Sequence

import streamlit as st

from components import (
    LIST_HEIGHT,
    bring_into_view,
    choose_patient,
    choose_remembered,
    choose_run,
    get_open_note,
    is_just_opened,
    show_criteria,
    show_note_title,
    show_nothing_yet,
    show_title,
)
from run_rows import describe_history, describe_status, lacks_alerts
from trial_screening import cli
from trial_screening.alerts import mark_as_seen, record_response, require_own_patient
from trial_screening.domain import (
    Alert,
    DoctorResponse,
    Evaluator,
    NoteEvaluation,
    Outcome,
    Run,
)
from trial_screening.storage import StorageError, list_runs, load_alerts, load_run

# That the doctor saw it is registered by opening it.
DECISION_BUTTONS = {
    DoctorResponse.ACCEPTED: "Acepto evaluar",
    DoctorResponse.DISMISSED: "Descarto",
}


def main() -> None:
    """Asks for the run and the doctor, and shows a list with the detail next to it."""
    show_title(
        "Mis avisos",
        "Pacientes tuyos que podrían calificar para el estudio EST-01, con la frase de la nota "
        "que lo respalda. La decisión es tuya.",
    )
    # The keyword rule is only for comparing: it creates no alerts.
    runs = [each for each in list_runs(cli.DATABASE) if each.evaluator is Evaluator.ASSISTANT]
    if not runs:
        show_nothing_yet("Todavía no hay avisos. Aparecen cuando el operador evalúa las notas.")
        return
    left, right = st.columns([3, 2])
    with left:
        run_id = choose_run(runs)
    if run_id is None:
        return
    run = load_run(cli.DATABASE, run_id)
    doctor_ids = sorted({note.doctor_id for note in run.evaluations})
    with right:
        doctor_id = choose_remembered(
            "Médico", {each: each for each in doctor_ids}, "doctor_id", "Elige tu código"
        )
    if run.unprocessed:
        st.warning(
            "Algunas notas no se pudieron procesar, y una podría ser de un paciente tuyo. "
            "Las ve el equipo científico, en «Datos que faltan»."
        )
    if doctor_id is not None:
        _show_patients(run_id, run, doctor_id)


def _show_patients(run_id: int, run: Run, doctor_id: str) -> None:
    """Shows the patients of a doctor, and the detail of the open one."""
    alerts = {alert.patient_id: alert for alert in load_alerts(cli.DATABASE, run_id)}
    notes = [note for note in run.evaluations if note.doctor_id == doctor_id]
    list_key = f"doctor_{run_id}_{doctor_id}"
    left, right = st.columns([2, 3], gap="large")
    with left.container(height=LIST_HEIGHT, border=False):
        _show_list(list_key, run, notes, alerts)
    note = get_open_note(list_key, notes)
    with right:
        if note is None:
            st.markdown("Elige un paciente de la lista para ver su detalle.")
            return
        require_own_patient(run, doctor_id=doctor_id, patient_id=note.patient_id)
        show_note_title(note)
        alert = alerts.get(note.patient_id)
        if alert:
            _show_alert(run_id, alert)
        show_criteria(note)
        bring_into_view()
    if alert and not alert.responses:
        _mark_as_seen(run_id, run, doctor_id, note.patient_id)


def _show_list(
    list_key: str, run: Run, notes: Sequence[NoteEvaluation], alerts: Mapping[str, Alert]
) -> None:
    """Shows the patients with an alert first, and then the ones who were discarded."""
    alerted = [note for note in notes if note.patient_id in alerts]
    discarded = [note for note in notes if note.evaluation.outcome is Outcome.NOT_CANDIDATE]
    st.subheader(f"Avisos: {len(alerted)}", anchor=False)
    if lacks_alerts(run, alerts):
        st.warning("Faltan avisos de esta evaluación por crear. Avísale al operador.")
    elif not alerted:
        st.markdown("No tienes avisos en esta evaluación.")
    statuses = {note.patient_id: describe_status(alerts[note.patient_id]) for note in alerted}
    choose_patient(list_key, alerted, statuses)
    if discarded:
        st.subheader(f"Sin aviso: {len(discarded)}", anchor=False)
        st.caption("No califican para el estudio. Puedes revisar por qué.")
        choose_patient(list_key, discarded, {})


def _show_alert(run_id: int, alert: Alert) -> None:
    """Shows an alert as it was saved, and registers the decision."""
    st.subheader("Aviso", anchor=False)
    with st.container(key="panel_alert"):
        # As plain text: Markdown would change a quote that has to be literal.
        st.text(alert.body)
    current = alert.current_response
    with st.container(horizontal=True):
        for response, label in DECISION_BUTTONS.items():
            is_current = current is not None and current.response is response
            button_type = "primary" if response is DoctorResponse.ACCEPTED else "secondary"
            # With the patient in the key, a late click on the previous one does nothing.
            key = f"respond_{run_id}_{alert.patient_id}_{response}"
            # Disabled, it also ignores the second click of a double one.
            if st.button(label, key=key, type=button_type, disabled=is_current):
                _register(run_id, alert.patient_id, response)
    if alert.responses:
        st.caption(f"Registrado: {describe_history(alert)}.")


def _register(run_id: int, patient_id: str, response: DoctorResponse) -> None:
    """Saves a decision, unless the click was meant for the list that was there a moment ago."""
    if is_just_opened():
        st.warning("No se registró nada, porque el aviso recién se abrió. Léelo y responde.")
        return
    record_response(cli.DATABASE, run_id, patient_id, response)
    st.rerun()


def _mark_as_seen(run_id: int, run: Run, doctor_id: str, patient_id: str) -> None:
    """Registers that the doctor saw the alert, once its detail is shown."""
    try:
        mark_as_seen(cli.DATABASE, run_id, run, doctor_id=doctor_id, patient_id=patient_id)
    except StorageError:
        # Over the page: a warning inside it would move the buttons, or be out of sight.
        st.toast(cli.NOT_MARKED_AS_SEEN)
        return
    st.rerun()


main()
