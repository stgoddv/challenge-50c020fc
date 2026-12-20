"""The first page: who is going to use the app."""

import streamlit as st

from components import press_card, show_card
from trial_screening import cli
from trial_screening.storage import list_runs

USERS = (
    (
        "Operador",
        ":material/play_circle:",
        "Evalúa las notas con una grabación, con un modelo o con la regla simple.",
        "operator_page.py",
    ),
    (
        "Médico",
        ":material/stethoscope:",
        "Lee los avisos de sus pacientes, mira la evidencia y responde.",
        "doctor_page.py",
    ),
    (
        "Equipo científico",
        ":material/science:",
        "Revisa a cualquier paciente, pide los datos que faltan y mide los aciertos.",
        "team_page.py",
    ),
)

with st.container(key="welcome"):
    st.markdown("**Estudio EST-01 · Datos ficticios**")
    st.title("Posibles candidatos, con la evidencia de su nota", anchor=False)
    st.markdown(
        "Lee notas clínicas, revisa los criterios del estudio y avisa al médico. "
        "La decisión siempre es de una persona."
    )
st.subheader("¿Quién va a usar la aplicación?", anchor=False)
for column, (name, icon, description, page) in zip(st.columns(3), USERS, strict=True):
    with column, show_card(page, height="stretch"):
        arrow = ":primary[:material/arrow_forward:]"
        st.subheader(f":primary[{icon}] {name} {arrow}", anchor=False)
        st.markdown(description)
        if press_card(page, f"Entrar como {name}"):
            st.switch_page(page)
if not list_runs(cli.DATABASE):
    st.info("Todavía no hay resultados. Empieza por Operador.", icon=":material/info:")
st.caption("No hay contraseña: es una demostración, y cada persona dice quién es.")
