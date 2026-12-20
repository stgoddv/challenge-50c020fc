"""The page of the scientific team: any patient, the missing data and the measurements."""

import re
from pathlib import Path

import streamlit as st

from commands import measure
from components import (
    LIST_HEIGHT,
    bring_into_view,
    choose_patient,
    choose_run,
    get_open_note,
    show_criteria,
    show_note_title,
    show_nothing_yet,
    show_table,
    show_title,
)
from run_rows import describe_run, list_missing, list_unprocessed
from trial_screening import cli
from trial_screening.domain import Evaluator, Outcome, Run
from trial_screening.measurement.measuring import MeasurementError, require_comparable
from trial_screening.storage import SavedRun, list_runs, load_run
from trial_screening.study.wording import OUTCOME_NAMES

REPORTS = Path("reports")
# It gives the order and the names of the others.
REPORTS_INDEX = REPORTS / "README.md"
# A link to another file of the project, which the app does not serve.
LOCAL_LINK = re.compile(r"\[([^\]]+)\]\((?!http)([^)]+)\)")
# The rest of the report is folded.
OPEN_SECTIONS = ("Resultado", "Condiciones obligatorias")


def main() -> None:
    """Shows the saved runs and, apart, the reports that come with the project."""
    show_title(
        "Equipo científico",
        "La evidencia de cada paciente, los datos que hay que pedir y cuánto acierta el sistema.",
    )
    evaluations, published = st.tabs(["Evaluaciones", "Resultados publicados"])
    with evaluations:
        _show_evaluations()
    with published:
        _show_published()


def _show_evaluations() -> None:
    """Asks for a run and shows it in three tabs."""
    saved_runs = list_runs(cli.DATABASE)
    if not saved_runs:
        show_nothing_yet("Todavía no hay evaluaciones. Las hace el operador.")
        return
    run_id = choose_run(saved_runs)
    if run_id is None:
        return
    run = load_run(cli.DATABASE, run_id)
    patients, missing, measurement = st.tabs(["Pacientes", "Datos que faltan", "Medición"])
    with patients:
        _show_patients(run_id, run)
    with missing:
        _show_missing(run)
    with measurement:
        _show_measurement(run_id, run, saved_runs)


def _show_patients(run_id: int, run: Run) -> None:
    """Shows the patients with the chosen outcome, and the detail of the open one.

    It never marks an alert as seen: only its doctor does.
    """
    if run.unprocessed:
        st.warning(
            f"Notas que no se pudieron procesar: {len(run.unprocessed)}. "
            "Están en «Datos que faltan»."
        )
    outcome = st.pills(
        "Resultado",
        list(Outcome),
        format_func=lambda each: f"{OUTCOME_NAMES[each].capitalize()}: {_count(run, each)}",
    )
    notes = [note for note in run.evaluations if outcome in (None, note.evaluation.outcome)]
    list_key = f"team_{run_id}"
    left, right = st.columns([2, 3], gap="large")
    with left.container(height=LIST_HEIGHT, border=False):
        choose_patient(list_key, notes, {note.patient_id: note.doctor_id for note in notes})
    note = get_open_note(list_key, notes)
    with right:
        if note is None:
            st.markdown("Elige un paciente de la lista para ver su detalle.")
            return
        show_note_title(note)
        show_criteria(note)
        bring_into_view()


def _count(run: Run, outcome: Outcome) -> int:
    """Returns how many patients have an outcome."""
    return sum(note.evaluation.outcome is outcome for note in run.evaluations)


def _show_missing(run: Run) -> None:
    """Shows which data to ask for, and the notes that were not evaluated."""
    missing = list_missing(run)
    if missing:
        st.markdown("Primero van los pacientes por revisar: en ellos, el dato puede decidir.")
        show_table(missing)
    else:
        st.markdown("A los pacientes evaluados no les falta ningún dato.")
    if run.unprocessed:
        st.subheader("Notas que no se pudieron procesar", anchor=False)
        show_table(list_unprocessed(run))


# The measurement


def _show_measurement(run_id: int, run: Run, saved_runs: list[SavedRun]) -> None:
    """Asks for the answers and for a run of the keyword rule, and measures."""
    if run.evaluator is not Evaluator.ASSISTANT:
        st.markdown("Para medir, elige una evaluación del asistente. Esta es la comparación.")
        return
    is_official = _choose_answers(run)
    names = {
        saved.run_id: describe_run(saved)
        for saved in reversed(saved_runs)
        if saved.evaluator is Evaluator.KEYWORD_RULE and _is_comparable(run, saved.run_id)
    }
    other_id = None
    if names:
        other_id = st.selectbox("Comparar con", list(names), format_func=names.get)
    else:
        st.info(
            "Para comparar falta una evaluación de la regla simple, hecha con la misma versión "
            "del programa. La hace el operador."
        )
    choice = (run_id, other_id, is_official)
    if st.button("Medir", type="primary"):
        with st.spinner("Midiendo…"):
            st.session_state["measurement"] = (choice, *measure(*choice))
    measured_choice, is_measured, text = st.session_state.get("measurement", (None, False, ""))
    if measured_choice != choice:
        return
    if is_measured:
        st.caption("En el reporte, «corrida» es una evaluación, y CA, un criterio de aceptación.")
        _show_report(text)
    else:
        st.error(f"No se pudo medir. {text}")


def _choose_answers(run: Run) -> bool:
    """Asks which answers to compare with. Returns whether they are the official ones."""
    if Path(run.source_file) != cli.OFFICIAL_NOTES:
        # A file of our own has only its own answers.
        return False
    is_official = st.radio(
        "Comparar con las respuestas",
        [True, False],
        format_func={True: "Oficiales, de 30 notas", False: "Nuestras, de las otras 30"}.get,
        horizontal=True,
    )
    if is_official:
        st.caption(
            "No se usaron para construir el sistema, y no se muestran: el reporte da los totales, "
            "y solo si hay un error dice qué se esperaba en esa nota."
        )
    else:
        st.caption(
            "Con esas notas se construyó el sistema: sirven para encontrar errores, no para decir "
            "cuánto acierta."
        )
    return is_official


def _is_comparable(run: Run, other_id: int) -> bool:
    """Tells whether the other run read the same notes with the same code."""
    try:
        require_comparable(run, load_run(cli.DATABASE, other_id))
    except MeasurementError:
        return False
    return True


def _show_published() -> None:
    """Shows the summary of the published reports, and then each one, in the order it gives."""
    if not REPORTS_INDEX.is_file():
        st.markdown("No se encuentran los reportes. Vienen con el proyecto, en `reports/`.")
        return
    index = REPORTS_INDEX.read_text(encoding="utf-8")
    _show_report(LOCAL_LINK.sub(r"\1", index), is_folded=False)
    st.subheader("Los reportes completos", anchor=False)
    for name, target in LOCAL_LINK.findall(index):
        path = REPORTS / target
        if path.parent == REPORTS and path.suffix == ".md":
            with st.expander(name):
                _show_report(path.read_text(encoding="utf-8"))


def _show_report(report: str, is_folded: bool = True) -> None:
    """Shows a report, with its details folded unless it is said otherwise."""
    # Between two of them, Markdown would show a formula.
    introduction, *sections = report.replace("$", r"\$").split("\n## ")
    title, _, summary = introduction.partition("\n")
    st.subheader(title.removeprefix("# "), anchor=False)
    st.markdown(summary)
    for section in sections:
        title, _, content = section.partition("\n")
        if title in OPEN_SECTIONS or not is_folded:
            st.subheader(title, anchor=False)
            st.markdown(content)
        else:
            with st.expander(title):
                st.markdown(content)


main()
