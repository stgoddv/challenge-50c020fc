"""The page of whoever evaluates the notes: where the answers come from, and how it goes."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from commands import (
    EvaluationProcess,
    explain_error,
    find_error,
    find_progress,
    find_saved_run,
    read_log,
)
from components import RUN_ID, press_card, show_card, show_check, show_table, show_title
from run_rows import describe_run, lacks_alerts, list_unprocessed
from trial_screening import cli
from trial_screening.assistant import claude, ollama
from trial_screening.assistant.model import ModelError
from trial_screening.domain import Evaluator, Verification
from trial_screening.storage import list_runs, load_alerts, load_run
from trial_screening.study.wording import VERIFICATION_NAMES

PUBLISHED = (cli.PUBLISHED_RECORDING, cli.RECORDINGS / "claude.json")
DOCTOR_PAGE = "doctor_page.py"
READERS = {"Ver como médico": DOCTOR_PAGE, "Ver como equipo científico": "team_page.py"}
REFRESH_SECONDS = 1
DETECTION_SECONDS = 60


@dataclass(frozen=True)
class Source:
    """One of the ways to get the facts of the notes."""

    name: str
    icon: str
    details: str
    options: tuple[str, ...]


RECORDING = Source(
    "Grabación",
    ":material/history:",
    "Repite respuestas ya guardadas de un modelo. Tarda segundos. Nada sale del equipo.",
    ("--model", cli.ModelSource.RECORDING),
)
OLLAMA = Source(
    "Ollama",
    ":material/computer:",
    f"Le pregunta a {ollama.MODEL}, en este equipo. Unos 6 segundos por nota. "
    "Nada sale del equipo.",
    ("--model", cli.ModelSource.OLLAMA),
)
CLAUDE = Source(
    "Claude",
    ":material/cloud_upload:",
    "Usa tu suscripción, sin cobro por nota. Entre 4 y 10 segundos por nota. "
    "El texto sale del equipo.",
    ("--model", cli.ModelSource.CLAUDE),
)
KEYWORD_RULE = Source(
    "Regla simple",
    ":material/rule:",
    "Busca palabras clave. No crea avisos para el médico: sirve solo para la Medición.",
    ("--evaluator", Evaluator.KEYWORD_RULE),
)
# Without confirming, it is only to compare, and that is done with the commands.
VERIFICATION_DETAILS = {
    Verification.CODE: (
        "Un dato se usa solo si el código lee lo mismo que el modelo. Ante la duda, «revisar»."
    ),
    Verification.SECOND_ROUND: (
        "Si el código no reconoce la frase, se le pregunta otra vez al modelo, y el dato se usa si "
        "lo repite. Para descartar a un paciente sigue haciendo falta el código. Tarda más, y una "
        "grabación sirve solo si trae la segunda ronda."
    ),
}
CLIENTS = {OLLAMA: ollama, CLAUDE: claude}
PREPARATION = {
    OLLAMA: f"""\
1. Instala Ollama desde [ollama.com](https://ollama.com) y ábrelo.
2. Descarga el modelo, en una terminal: `ollama pull {ollama.MODEL}`

Se probó con una tarjeta gráfica de 6 GB y 32 GB de memoria.""",
    CLAUDE: """\
1. Instala [Claude Code](https://code.claude.com/docs/en/setup).
2. Inicia la sesión de tu suscripción, en una terminal: `claude auth login`

No se usan claves que cobren por cada nota.""",
}


def main() -> None:
    """Shows the choices and the evaluation that is running or ended last."""
    show_title(
        "Evaluar las notas",
        "Son 60 notas ficticias. Los datos personales se ocultan siempre antes de evaluar.",
    )
    evaluation = _get_evaluation()
    if evaluation.is_running:
        _follow()
    else:
        _show_end(evaluation)
        options = _show_sources()
        if options and st.session_state["source"] != KEYWORD_RULE.name:
            options += _choose_verification()
        _show_start(evaluation, options)
    _show_saved_runs()


@st.cache_resource
def _get_evaluation() -> EvaluationProcess:
    """Returns the only evaluation of the app, the same for every tab."""
    return EvaluationProcess()


# The choices


def _show_sources() -> tuple[str, ...] | None:
    """Shows every way to get the answers. Returns the options of the chosen one, if it is ready."""
    st.subheader("¿De dónde salen las respuestas?", anchor=False)
    # Like in the command, it is a recording unless something else is asked for.
    st.session_state.setdefault("source", RECORDING.name if _find_recordings() else None)
    options = {}
    for column, source in zip(st.columns(3), (RECORDING, OLLAMA, CLAUDE), strict=True):
        with column:
            options[source.name] = _show_source(source)
    _show_keyword_rule()
    options[KEYWORD_RULE.name] = KEYWORD_RULE.options
    return options.get(st.session_state["source"])


def _show_source(source: Source) -> tuple[str, ...] | None:
    """Shows a way to get the answers. Returns the options of the command, or None if not ready."""
    with show_card(source.name, height="stretch"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            title = f":primary[{source.icon}] {source.name}"
            st.subheader(title, anchor=False, width="content")
            if source in CLIENTS:
                _show_availability(source)
            if st.session_state["source"] == source.name:
                show_check(source.name)
        st.markdown(source.details)
        if source in CLIENTS and not _is_available(source.name):
            st.markdown(":primary[:material/help: Cómo prepararlo]")
            if press_card(source.name, f"Cómo preparar {source.name}"):
                _explain_preparation(source)
            return None
        options = _choose_recording() if source is RECORDING else source.options
        if options:
            _offer(source)
    return options


def _show_keyword_rule() -> None:
    """Shows the keyword rule apart and smaller: it is not another way to alert a doctor."""
    st.space("small")
    st.markdown("**Para comparar: regla simple, sin IA**")
    narrow, _ = st.columns([2, 1])
    with narrow, show_card(KEYWORD_RULE.name):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.caption(KEYWORD_RULE.details, width="content")
            if st.session_state["source"] == KEYWORD_RULE.name:
                show_check(KEYWORD_RULE.name)
        _offer(KEYWORD_RULE)


def _offer(source: Source) -> None:
    """Chooses a way to get the answers when its card is pressed."""
    if press_card(source.name, f"Elegir {source.name}"):
        st.session_state["source"] = source.name
        st.rerun()


def _show_availability(source: Source) -> None:
    """Says whether a model can be used in this computer."""
    if _is_available(source.name):
        st.badge("Disponible", color="green")
    else:
        st.badge("No disponible", color="gray")


def _find_recordings() -> list[Path]:
    """Returns the files with answers, the published ones first."""
    local = sorted(set(cli.RECORDINGS.glob("*.json")) - set(PUBLISHED), reverse=True)
    return [path for path in PUBLISHED if path.is_file()] + local


def _name_recording(path: Path) -> str:
    """Returns the name of a file with answers, and whether it comes with the project."""
    return f"{path.stem} (publicada)" if path in PUBLISHED else path.stem


def _choose_recording() -> tuple[str, ...] | None:
    """Asks for a file with answers."""
    files = _find_recordings()
    if not files:
        st.markdown("Todavía no hay ninguna. Se crea al preguntarle a un modelo.")
        return None
    chosen = st.selectbox("Archivo", files, format_func=_name_recording)
    return (*RECORDING.options, "--recording", chosen.as_posix())


def _choose_verification() -> tuple[str, ...]:
    """Asks how to confirm what the model says. Returns the options that change the usual way."""
    st.subheader("¿Cómo se confirma cada dato?", anchor=False)
    chosen = st.radio(
        "Cómo se confirma cada dato",
        list(VERIFICATION_DETAILS),
        format_func=lambda each: VERIFICATION_NAMES[each].capitalize(),
        horizontal=True,
        label_visibility="collapsed",
    )
    st.caption(VERIFICATION_DETAILS[chosen])
    return () if chosen is Verification.CODE else ("--verify", chosen)


@st.cache_data(ttl=DETECTION_SECONDS, show_spinner="Buscando los modelos…")
def _is_available(source_name: str) -> bool:
    """Tells whether a model can be asked, without asking it anything."""
    client = next(client for source, client in CLIENTS.items() if source.name == source_name)
    try:
        client.describe_model()
    except ModelError:
        return False
    return True


def _explain_preparation(source: Source) -> None:
    """Opens a window with what is missing to use a model."""

    @st.dialog(f"{source.name} no está disponible")
    def explain() -> None:
        st.markdown(PREPARATION[source])
        if st.button("Volver a comprobar", type="primary"):
            _is_available.clear()
            st.rerun()

    explain()


# The evaluation


def _show_start(evaluation: EvaluationProcess, options: Sequence[str] | None) -> None:
    """Shows the button that starts, and warns before a note leaves this computer."""
    is_claude = st.session_state["source"] == CLAUDE.name
    if is_claude:
        st.warning(
            "El texto de las notas, ya sin los datos personales que se detectan, se envía a un "
            "servicio externo."
        )
    label = "Enviar a Claude y evaluar" if is_claude else "Evaluar"
    if st.button(label, type="primary", icon=":material/play_arrow:", disabled=options is None):
        evaluation.start(st.session_state["source"], options)
        st.rerun()


@st.fragment(run_every=REFRESH_SECONDS)
def _follow() -> None:
    """Shows how long it has taken and the last thing the command said, until it ends."""
    evaluation = _get_evaluation()
    if not evaluation.is_running:
        st.rerun()
    output = read_log()
    minutes, seconds = divmod(evaluation.seconds, 60)
    with st.container(key="panel_progress"):
        st.markdown(f"**Evaluando con: {evaluation.source}** · {minutes} min {seconds:02} s")
        progress = find_progress(output)
        if progress:
            note, total = progress
            st.progress(note / total, text=f"Nota {note} de {total}")
        elif evaluation.source in (OLLAMA.name, CLAUDE.name):
            st.markdown("La primera nota puede tardar algunos minutos.")
        else:
            st.markdown("Tarda unos segundos.")
        st.caption("Puedes cerrar esta página: la evaluación sigue, y al volver la verás aquí.")
        if st.button("Cancelar"):
            evaluation.cancel()
            st.rerun()


def _show_end(evaluation: EvaluationProcess) -> None:
    """Shows how the last evaluation ended: its figures, or what went wrong."""
    if evaluation.exit_code is None:
        return
    output = read_log()
    if evaluation.is_cancelled:
        st.warning("La evaluación se canceló.")
    elif evaluation.exit_code:
        st.error(f"La evaluación no se completó. {explain_error(find_error(output))}")
    run_id = find_saved_run(output)
    if run_id in {run.run_id for run in list_runs(cli.DATABASE)}:
        _show_summary(run_id)


def _show_summary(run_id: int) -> None:
    """Shows how many notes were evaluated, and where to see them. No result of a patient."""
    run = load_run(cli.DATABASE, run_id)
    saved_alerts = {alert.patient_id for alert in load_alerts(cli.DATABASE, run_id)}
    if run.evaluations:
        st.success(f"Evaluación n.º {run_id} guardada.")
    else:
        st.error(
            f"Evaluación n.º {run_id}: ninguna nota se pudo evaluar. Si el modelo no respondió, lo "
            "más probable es que falte conexión o cupo, o que su programa sea una versión antigua."
        )
    evaluated, unprocessed, alerts = st.columns(3)
    evaluated.metric("Notas evaluadas", len(run.evaluations))
    unprocessed.metric("No procesadas", len(run.unprocessed))
    alerts.metric("Avisos creados", len(saved_alerts))
    if lacks_alerts(run, saved_alerts):
        st.warning(
            "Faltan avisos por crear. En una terminal: "
            f"`uv run trial-screening generate-alerts --run {run_id}`"
        )
    if run.unprocessed:
        with st.expander("Notas no procesadas, y por qué"):
            show_table(list_unprocessed(run))
    with st.container(horizontal=True):
        for label, page in READERS.items():
            if page == DOCTOR_PAGE and not run.is_for_doctors:
                continue
            if st.button(label, key=page):
                st.session_state[RUN_ID] = run_id
                st.switch_page(page)


def _show_saved_runs() -> None:
    """Shows the runs there are, the newest first."""
    runs = list_runs(cli.DATABASE)
    st.subheader("Evaluaciones guardadas", anchor=False)
    if not runs:
        st.markdown("Todavía no hay ninguna.")
    for run in reversed(runs):
        st.markdown(describe_run(run))


main()
