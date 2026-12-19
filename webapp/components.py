"""The pieces that more than one page shows."""

from collections.abc import Iterable, Mapping, Sequence
from time import monotonic

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from run_rows import CriterionRow, describe_causes, describe_run, list_criteria
from trial_screening.domain import NoteEvaluation, Outcome
from trial_screening.storage import SavedRun
from trial_screening.study.wording import OUTCOME_NAMES

OUTCOME_COLORS = {
    Outcome.CANDIDATE: "green",
    Outcome.REVIEW: "orange",
    Outcome.NOT_CANDIDATE: "gray",
}
OPERATOR_PAGE = "operator_page.py"
# What a page remembers when the user goes to another one.
RUN_ID = "run_id"
# The list where a patient was opened, which one, and when.
OPEN_PATIENT = "open_patient"
# Nobody reads an alert this fast: it is the second click of a double one.
MINIMUM_READING_SECONDS = 1
LIST_HEIGHT = 720
# In a narrow window the detail is below the list, and nobody would see it open. 60 is the bar.
SHOW_DETAIL = """<script>{
  const title = document.querySelector(".st-key-detail_title");
  const place = title.getBoundingClientRect();
  if (place.top < 60 || place.bottom > window.innerHeight / 2) title.scrollIntoView();
}</script>"""


def show_title(title: str, description: str) -> None:
    """Shows the title of a page, and what it is for."""
    st.title(f":primary[{title}]", anchor=False)
    st.markdown(description)


def show_table(rows: Sequence[Mapping[str, str]]) -> None:
    """Shows rows with the same columns."""
    st.table(rows, border="horizontal", hide_index=True)


def show_nothing_yet(message: str) -> None:
    """Says that there is nothing to see yet, and leads to where the notes are evaluated."""
    st.info(message)
    if st.button("Ir a evaluar las notas", type="primary", icon=":material/arrow_forward:"):
        st.switch_page(OPERATOR_PAGE)


def choose_run(runs: Sequence[SavedRun]) -> int | None:
    """Asks for a run. None is chosen beforehand, so that nobody reads another one by mistake."""
    names = {run.run_id: describe_run(run) for run in reversed(runs)}
    return choose_remembered("Evaluación", names, RUN_ID, "Elige una evaluación")


def choose_remembered(
    label: str, names: Mapping[int | str, str], key: str, placeholder: str
) -> int | str | None:
    """Asks for one of these options, and remembers it in the other pages."""
    widget_key = f"{key}_choice"
    if st.session_state.get(key) in names:
        st.session_state.setdefault(widget_key, st.session_state[key])
    chosen = st.selectbox(
        label, names, index=None, format_func=names.get, key=widget_key, placeholder=placeholder
    )
    st.session_state[key] = chosen
    return chosen


def show_card(key: str, height: str = "content") -> DeltaGenerator:
    """Returns a card that is pressed as a whole. It needs a press_card inside."""
    return st.container(border=True, height=height, gap="xsmall", key=f"card_{key}")


def press_card(key: str, label: str) -> bool:
    """Tells whether a card was pressed. The style stretches this button over all of it."""
    return st.button(label, key=f"press_{key}")


def show_check(key: str) -> None:
    """Marks a card as the chosen one. The style also looks for it, to color the card."""
    with st.container(key=f"check_{key}", width="content"):
        st.markdown(":primary[:material/check_circle:]")


def choose_patient(
    list_key: str, notes: Iterable[NoteEvaluation], statuses: Mapping[str, str]
) -> None:
    """Shows a card for each patient, which opens the detail."""
    opened = _get_open_id(list_key)
    for note in notes:
        patient_id = note.patient_id
        key = f"{list_key}_{patient_id}"
        with show_card(key):
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.markdown(f"**{patient_id}**", width="content")
                show_outcome(note)
                if patient_id == opened:
                    show_check(key)
            if patient_id in statuses:
                st.caption(statuses[patient_id])
            if press_card(key, f"Abrir {patient_id}") and patient_id != opened:
                st.session_state[OPEN_PATIENT] = (list_key, patient_id, monotonic())
                st.rerun()


def get_open_note(list_key: str, notes: Iterable[NoteEvaluation]) -> NoteEvaluation | None:
    """Returns the patient that was opened in this list, and not in the one of another user."""
    opened = _get_open_id(list_key)
    return next((note for note in notes if note.patient_id == opened), None)


def bring_into_view() -> None:
    """Moves the page to the detail that was just opened, if it is out of sight."""
    if is_just_opened():
        st.html(SHOW_DETAIL, unsafe_allow_javascript=True)


def is_just_opened() -> bool:
    """Tells whether the detail has been in view for too little time to answer it."""
    _, _, opened_at = st.session_state[OPEN_PATIENT]
    return monotonic() - opened_at < MINIMUM_READING_SECONDS


def _get_open_id(list_key: str) -> str | None:
    """Returns the code of the patient that is open in a list."""
    opened_list, patient_id, _ = st.session_state.get(OPEN_PATIENT, (None, None, None))
    return patient_id if opened_list == list_key else None


def show_outcome(note: NoteEvaluation) -> None:
    """Shows the classification of a patient, in words and with its color."""
    outcome = note.evaluation.outcome
    st.badge(OUTCOME_NAMES[outcome].capitalize(), color=OUTCOME_COLORS[outcome])


def show_note_title(note: NoteEvaluation) -> None:
    """Shows the patient, the outcome and what caused it."""
    with st.container(horizontal=True, vertical_alignment="center", key="detail_title"):
        st.subheader(note.patient_id, anchor=False, width="content")
        show_outcome(note)
    causes = describe_causes(note)
    if causes:
        st.markdown(f"Causa: {causes}")


def show_criteria(note: NoteEvaluation) -> None:
    """Shows the seven criteria, each with its value and the phrase of the note."""
    st.subheader("Los 7 criterios", anchor=False)
    st.caption("En una exclusión, «cumple» quiere decir que el paciente queda fuera.")
    for row in list_criteria(note):
        with st.container(gap="xxsmall"):
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.markdown(f"**{row.name}**", width="content")
                st.badge(row.value, color=_choose_color(row))
            st.markdown(row.explanation)
            for place, phrase in enumerate(row.phrases):
                with st.container(key=f"quote_{row.criterion}_{place}"):
                    # As plain text: Markdown would change a quote that has to be literal.
                    st.text(f"«{phrase}»")


def _choose_color(row: CriterionRow) -> str:
    """Returns the color of a criterion by what it means for the patient, not by its value."""
    if row.is_discarding:
        return "red"
    return "orange" if row.is_unknown else "green"
