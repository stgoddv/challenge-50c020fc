"""The pieces that more than one page shows."""

from collections.abc import Iterable, Mapping

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from run_rows import (
    CriterionRow,
    describe_discard,
    describe_missing,
    describe_unprocessed,
    list_criteria,
)
from strategies import SavedEvaluation, group_runs
from trial_screening import cli
from trial_screening.domain import NoteEvaluation, Outcome, Run
from trial_screening.storage import SavedRun, list_runs, load_run
from trial_screening.study.wording import OUTCOME_NAMES

OUTCOME_COLORS = {
    Outcome.CANDIDATE: "green",
    Outcome.REVIEW: "orange",
    Outcome.NOT_CANDIDATE: "gray",
}
OPERATOR_PAGE = "operator_page.py"
# What a page remembers when the user goes to another one.
EVALUATION_NUMBER = "evaluation_number"
# The list where a patient was opened, and which one.
OPEN_PATIENT = "open_patient"
# Set when a patient is opened, until a run of the script ends without a rerun in the middle.
DETAIL_TO_SHOW = "detail_to_show"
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


def show_nothing_yet(message: str) -> None:
    """Says that there is nothing to see yet, and leads to where the notes are evaluated."""
    st.info(message)
    if st.button("Ir a evaluar las notas", type="primary", icon=":material/arrow_forward:"):
        st.switch_page(OPERATOR_PAGE)


def list_evaluations() -> tuple[SavedEvaluation, ...]:
    """Returns the saved evaluations, the newest first."""
    return group_runs(list_runs(cli.DATABASE))[::-1]


# With the date in what identifies it, a new database never shows what the old one had.
@st.cache_data(show_spinner=False)
def load_saved_run(saved: SavedRun) -> Run:
    """Returns a run, which never changes. Reading it takes longer the more runs there are."""
    return load_run(cli.DATABASE, saved.run_id)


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


def show_card(key: str, height: str = "content", is_chosen: bool = False) -> DeltaGenerator:
    """Returns a card that is pressed as a whole. It needs a press_card inside."""
    # The style looks for this key, to color the chosen one.
    prefix = "card_chosen" if is_chosen else "card"
    return st.container(border=True, height=height, gap="xsmall", key=f"{prefix}_{key}")


def press_card(key: str, label: str) -> bool:
    """Tells whether a card was pressed. The style stretches this button over all of it."""
    return st.button(label, key=f"press_{key}")


def choose_patient(
    list_key: str,
    notes: Iterable[NoteEvaluation],
    captions: Mapping[str, str],
    statuses: Mapping[str, str] | None = None,
) -> None:
    """Shows a card for each patient, which opens the detail. The status goes on the right."""
    opened = _get_open_id(list_key)
    for note in notes:
        patient_id = note.patient_id
        key = f"{list_key}_{patient_id}"
        with show_card(key, is_chosen=patient_id == opened):
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.markdown(f"**{patient_id}**", width="content")
                show_outcome(note)
                if statuses:
                    st.space("stretch")
                    # Only our own texts: nothing of a note or of a person goes in a status.
                    st.markdown(statuses[patient_id], width="content", unsafe_allow_html=True)
            if patient_id in captions:
                st.caption(captions[patient_id])
            if press_card(key, f"Abrir {patient_id}") and patient_id != opened:
                st.session_state[OPEN_PATIENT] = (list_key, patient_id)
                st.session_state[DETAIL_TO_SHOW] = True
                st.rerun()


def choose_outcome(
    key: str, counts: Mapping[Outcome, int], default: Outcome | None
) -> Outcome | None:
    """Shows a button for each outcome with its patients, and returns the chosen one."""
    return st.pills(
        "Resultado",
        list(counts),
        default=default,
        format_func=lambda each: f"{OUTCOME_NAMES[each].capitalize()}: {counts[each]}",
        key=key,
    )


def get_open_note(list_key: str, notes: Iterable[NoteEvaluation]) -> NoteEvaluation | None:
    """Returns the patient that was opened in this list, and not in the one of another user."""
    opened = _get_open_id(list_key)
    return next((note for note in notes if note.patient_id == opened), None)


def bring_into_view() -> None:
    """Moves the page to the detail that was just opened, if it is out of sight."""
    if st.session_state.get(DETAIL_TO_SHOW):
        st.html(SHOW_DETAIL, unsafe_allow_javascript=True)


def forget_detail_to_show() -> None:
    """Ends the move to the detail, once a run of the script finished and showed it."""
    st.session_state.pop(DETAIL_TO_SHOW, None)


def _get_open_id(list_key: str) -> str | None:
    """Returns the code of the patient that is open in a list."""
    opened_list, patient_id = st.session_state.get(OPEN_PATIENT, (None, None))
    return patient_id if opened_list == list_key else None


def show_outcome(note: NoteEvaluation) -> None:
    """Shows the classification of a patient, in words and with its color."""
    outcome = note.evaluation.outcome
    st.badge(OUTCOME_NAMES[outcome].capitalize(), color=OUTCOME_COLORS[outcome])


def show_note_title(note: NoteEvaluation) -> None:
    """Shows the patient, the outcome, why they are out if they are, and what to ask for."""
    with st.container(horizontal=True, vertical_alignment="center", key="detail_title"):
        st.subheader(note.patient_id, anchor=False, width="content")
        show_outcome(note)
    discard = describe_discard(note)
    if discard:
        st.markdown(f"**Motivo del descarte:** {discard}")
    missing = describe_missing(note)
    if missing:
        st.markdown(f"**Falta por pedir:** {missing}")


def warn_of_unprocessed(run: Run) -> None:
    """Says which notes were not evaluated, and why. Their patients are in no list."""
    if run.unprocessed:
        st.warning(f"Notas que no se pudieron procesar: {describe_unprocessed(run)}.")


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
