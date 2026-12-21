"""The page of the scientific team: any patient, what to ask for, and how often it is right."""

from collections.abc import Mapping

import streamlit as st

from commands import CommandError, compare_with_official, explain_error
from components import (
    LIST_HEIGHT,
    bring_into_view,
    choose_outcome,
    choose_patient,
    get_open_note,
    list_evaluations,
    load_saved_run,
    show_criteria,
    show_note_title,
    show_nothing_yet,
    show_title,
    warn_of_unprocessed,
)
from figures import Figures, UnreadableFiguresError, read_figures
from measurement_text import TABLE_HEADER, describe_time_and_cost, read_measurement_text
from run_rows import describe_evaluation, name_missing, name_model
from strategies import (
    OFFICIAL_COST,
    STRATEGY_NAMES,
    SavedEvaluation,
    Strategy,
    name_strategies,
)
from trial_screening.domain import NoteEvaluation, Outcome, Run
from trial_screening.measurement.measuring import MINIMUM_CORRECT
from trial_screening.storage import SavedRun

UNPROCESSED_EXPLANATION = (
    "No cuentan como error en las otras columnas, y tampoco están entre las bien clasificadas."
)


def main() -> None:
    """Asks for an evaluation, and shows its patients and its measurement."""
    show_title(
        "Equipo científico",
        "La evidencia de cada paciente, los datos que hay que pedir y cuánto acierta el sistema.",
    )
    evaluations = [each for each in list_evaluations() if each.run_for_doctors]
    if not evaluations:
        show_nothing_yet("Todavía no hay evaluaciones. Las hace el operador.")
        return
    evaluation = st.selectbox("Evaluación", evaluations, format_func=describe_evaluation)
    saved = evaluation.run_for_doctors
    run = load_saved_run(saved)
    warn_of_unprocessed(run)
    # Measuring takes a moment, so it waits until somebody opens it.
    patients, measurement = st.tabs(["Pacientes", "Medición"], key="team_tabs", on_change="rerun")
    with patients:
        _show_patients(saved.run_id, run)
    if measurement.open:
        with measurement:
            _show_measurement(evaluation)


def _show_patients(run_id: int, run: Run) -> None:
    """Shows the patients with the chosen outcome, and the detail of the open one.

    It never marks an alert as seen: only its doctor does.
    """
    counts = {outcome: _count(run, outcome) for outcome in Outcome}
    # Without anyone to review, the list would open empty.
    default = Outcome.REVIEW if counts[Outcome.REVIEW] else None
    outcome = choose_outcome(f"outcome_{run_id}", counts, default)
    notes = [note for note in run.evaluations if outcome in (None, note.evaluation.outcome)]
    list_key = f"team_{run_id}"
    left, right = st.columns([2, 3], gap="large")
    with left.container(height=LIST_HEIGHT, border=False):
        choose_patient(list_key, notes, {note.patient_id: _write_caption(note) for note in notes})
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


def _write_caption(note: NoteEvaluation) -> str:
    """Returns the doctor of a patient and, if it can still decide, what to ask for."""
    if note.evaluation.outcome is not Outcome.REVIEW:
        return note.doctor_id
    return f"{note.doctor_id} · Falta: {name_missing(note)}"


# The measurement


def _show_measurement(evaluation: SavedEvaluation) -> None:
    """Shows what each strategy is, its figures with the official answers and the harder test."""
    before, after = read_measurement_text()
    st.markdown(before)
    _show_official_figures(evaluation)
    st.markdown(after)


def _show_official_figures(evaluation: SavedEvaluation) -> None:
    """Shows a row for each strategy, compared with the official answers. Only totals."""
    runs = {each: run for each in STRATEGY_NAMES if (run := evaluation.find_run(each))}
    # Those that read a recording are the assistant: the keyword rule has no model.
    origins = {
        (run.model, run.recording_file) for run in map(load_saved_run, runs.values()) if run.model
    }
    if len(origins) > 1:
        st.error(
            "Esta evaluación junta respuestas de modelos distintos, y no se pueden comparar. "
            "Pídele al operador una nueva."
        )
        return
    [(model, _)] = origins
    try:
        figures = _measure(tuple(runs.values()))
    except (CommandError, UnreadableFiguresError) as error:
        st.error(f"No se pudo medir. {explain_error(str(error))}")
        return
    st.markdown(
        f"Respondió el modelo {name_model(model)}. "
        f"Calculada con la evaluación n.º {evaluation.number} y las respuestas oficiales. "
        f"Meta: {MINIMUM_CORRECT} pacientes bien clasificados."
    )
    rows = [_write_row(each, measured) for each, measured in zip(runs, figures, strict=True)]
    st.markdown("\n".join((TABLE_HEADER, *rows)))
    notice = _describe_unprocessed(dict(zip(runs, figures, strict=True)))
    if notice:
        st.caption(notice)
    if evaluation.missing:
        st.caption(f"Esta evaluación quedó sin: {name_strategies(evaluation.missing)}.")


def _describe_unprocessed(figures: Mapping[Strategy, Figures]) -> str:
    """Says how many notes each strategy left unprocessed, or nothing if every note was processed.

    The table does not show them: they are in no discard and in no wrong candidate, but neither
    among the well classified.
    """
    unprocessed = [
        f"{STRATEGY_NAMES[strategy]}: {measured.unprocessed} "
        f"{'nota sin procesar' if measured.unprocessed == 1 else 'notas sin procesar'}"
        for strategy, measured in figures.items()
        if measured.unprocessed
    ]
    if not unprocessed:
        return ""
    return f"{'. '.join(unprocessed)}. {UNPROCESSED_EXPLANATION}"


# The runs themselves identify it, because a new database repeats their numbers.
@st.cache_data(show_spinner="Midiendo…")
def _measure(runs: tuple[SavedRun, ...]) -> tuple[Figures, ...]:
    """Returns the figures of these runs, in the same order. A failure is not remembered."""
    return read_figures(compare_with_official([run.run_id for run in runs]))


def _write_row(strategy: Strategy, figures: Figures) -> str:
    """Returns the figures of a strategy, in the order of the header."""
    cells = (
        STRATEGY_NAMES[strategy],
        f"**{figures.wrongly_discarded}**",
        str(figures.false_candidates),
        str(figures.unneeded_reviews),
        f"{figures.right_outcomes} de {figures.total}",
        describe_time_and_cost(strategy, OFFICIAL_COST),
    )
    return f"| {' | '.join(cells)} |"


main()
