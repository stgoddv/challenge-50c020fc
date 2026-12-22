"""The page of the doctor: their alerts, what supports each one, and the response."""

from collections.abc import Mapping, Sequence
from datetime import datetime

import streamlit as st

from components import (
    EVALUATION_NUMBER,
    bring_into_view,
    choose_outcome,
    choose_patient,
    choose_remembered,
    get_open_note,
    list_evaluations,
    load_saved_run,
    show_criteria,
    show_note_title,
    show_nothing_yet,
    show_title,
)
from run_rows import describe_evaluation, describe_history, lacks_alerts, write_date
from trial_screening import cli
from trial_screening.alerts import mark_as_seen, record_response, require_own_patient
from trial_screening.domain import (
    Alert,
    DoctorResponse,
    NoteEvaluation,
    Outcome,
    Run,
)
from trial_screening.storage import StorageError, load_alerts

# The outcomes the doctor can filter by. The patients who are not candidates have no alert, and
# are listed apart.
LISTED_OUTCOMES = (Outcome.CANDIDATE, Outcome.REVIEW, Outcome.NOT_CANDIDATE)
# That the doctor saw it is registered by opening it.
DECISION_BUTTONS = {
    DoctorResponse.ACCEPTED: "Acepto evaluar",
    DoctorResponse.DISMISSED: "Descarto",
}
# The style draws its dot: a symbol of the font could come out empty, and the icons of Streamlit
# are never filled.
NEW_ALERT = '<span class="new-alert">Nuevo</span>'
RESPONSE_STATUSES = {
    DoctorResponse.SEEN: ":material/visibility: Visto",
    DoctorResponse.ACCEPTED: ":green[:material/check: Aceptado]",
    DoctorResponse.DISMISSED: ":gray[:material/close: Descartado]",
}


def main() -> None:
    """Asks for the evaluation and the doctor, and shows a list with the detail next to it."""
    show_title(
        "Mis avisos",
        "Pacientes tuyos que podrían calificar para el estudio EST-01, con la frase de la nota "
        "que lo respalda. La decisión es tuya.",
    )
    # Only the run of the strategy for doctors is shown here. The others are only to compare.
    evaluations = {each.number: each for each in list_evaluations() if each.run_for_doctors}
    if not evaluations:
        show_nothing_yet("Todavía no hay avisos. Aparecen cuando el operador evalúa las notas.")
        return
    left, right = st.columns([3, 2])
    with left:
        # None is chosen beforehand, so that nobody reads another one by mistake.
        names = {number: describe_evaluation(each) for number, each in evaluations.items()}
        number = choose_remembered("Evaluación", names, EVALUATION_NUMBER, "Elige una evaluación")
    if number is None:
        return
    saved = evaluations[number].run_for_doctors
    run_id, run = saved.run_id, load_saved_run(saved)
    doctor_ids = sorted({note.doctor_id for note in run.evaluations})
    with right:
        doctor_id = choose_remembered(
            "Médico", {each: each for each in doctor_ids}, "doctor_id", "Elige tu código"
        )
    if run.unprocessed:
        st.warning(
            "Algunas notas no se pudieron procesar, y una podría ser de un paciente tuyo. "
            "Las ve el equipo científico."
        )
    if doctor_id is not None:
        _show_patients(run_id, run, doctor_id)


def _show_patients(run_id: int, run: Run, doctor_id: str) -> None:
    """Shows the patients of a doctor, and the detail of the open one."""
    alerts = {alert.patient_id: alert for alert in load_alerts(cli.DATABASE, run_id)}
    notes = [note for note in run.evaluations if note.doctor_id == doctor_id]
    list_key = f"doctor_{run_id}_{doctor_id}"
    left, right = st.columns([2, 3], gap="large")
    with left:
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
    st.subheader(f"Avisos de tus pacientes: {len(alerted)}", anchor=False)
    if lacks_alerts(run, alerts):
        st.warning("Faltan avisos de esta evaluación por crear. Avísale al operador.")
    elif not alerted:
        st.markdown("No tienes avisos en esta evaluación.")
    dates = {code: write_date(_get_last_change(alert)) for code, alert in alerts.items()}
    statuses = {code: _describe_status(alert) for code, alert in alerts.items()}
    outcome = _choose_outcome(list_key, [*alerted, *discarded])
    if outcome is not Outcome.NOT_CANDIDATE:
        shown = [note for note in alerted if outcome in (None, note.evaluation.outcome)]
        choose_patient(list_key, shown, dates, statuses)
    if discarded and outcome in (None, Outcome.NOT_CANDIDATE):
        st.subheader(f"Sin aviso: {len(discarded)}", anchor=False)
        st.caption("No califican para el estudio. Puedes revisar por qué.")
        choose_patient(list_key, discarded, {})


def _choose_outcome(list_key: str, notes: Sequence[NoteEvaluation]) -> Outcome | None:
    """Offers a button for each outcome that has patients, even if only one does."""
    counts = {
        outcome: sum(note.evaluation.outcome is outcome for note in notes)
        for outcome in LISTED_OUTCOMES
    }
    counts = {outcome: count for outcome, count in counts.items() if count}
    # Opens with everyone: filtering is up to the doctor.
    return choose_outcome(f"outcome_{list_key}", counts, default=None) if counts else None


def _describe_status(alert: Alert) -> str:
    """Returns what the doctor did with an alert, with an icon."""
    current = alert.current_response
    return RESPONSE_STATUSES[current.response] if current else NEW_ALERT


def _get_last_change(alert: Alert) -> datetime:
    """Returns since when an alert has its status."""
    return (alert.current_response or alert).created_at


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
    """Saves a decision and shows the page again, with the status that it gives."""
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
