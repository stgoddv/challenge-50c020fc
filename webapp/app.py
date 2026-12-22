"""Opens the web app: a visual layer over the same flows as the commands. It has no rules."""

from pathlib import Path

import streamlit as st

from commands import explain_error
from components import forget_detail_to_show
from trial_screening import cli

LOCAL_ADDRESS = "127.0.0.1"
CONTENT_WIDTH = 1120
STYLE = Path(__file__).with_name("style.css")
# A file of ours: Streamlit would ask another computer for one of its icons.
ICON = Path(__file__).parent / "static/icon.svg"
# The names that the style uses, and the option of the theme that each one takes.
STYLE_COLORS = {
    "primary": "theme.primaryColor",
    "soft": "theme.violetBackgroundColor",
    "line": "theme.borderColor",
    "quiet": "theme.secondaryBackgroundColor",
}


def main() -> None:
    """Shows the bar with the users, and the page of the chosen one."""
    st.set_page_config(page_title="Estudio EST-01", page_icon=ICON, layout="wide")
    _apply_style()
    page = st.navigation(
        [
            st.Page("home_page.py", title="Inicio", default=True),
            st.Page("operator_page.py", title="Operador", url_path="operador"),
            st.Page("doctor_page.py", title="Médico", url_path="medico"),
            st.Page("team_page.py", title="Equipo científico", url_path="equipo"),
        ],
        position="top",
    )
    with (
        st.container(horizontal_alignment="center"),
        st.container(width=CONTENT_WIDTH),
    ):
        _check_start()
        try:
            page.run()
        except cli.EXPECTED_ERRORS as error:
            st.error(explain_error(str(error)))
        except Exception:
            # The message is dropped because it may repeat a path or a saved value.
            st.error(explain_error("internal_error"))
        # A rerun leaves before this line, so the move to the detail lasts until the page is shown.
        forget_detail_to_show()


def _apply_style() -> None:
    """Adds our few rules of style, with the colors of the theme."""
    colors = "".join(f"--{name}: {st.get_option(key)};" for name, key in STYLE_COLORS.items())
    names = f":root {{{colors}--content-width: {CONTENT_WIDTH}px}}"
    st.html(f"<style>{names} {STYLE.read_text(encoding='utf-8')}</style>")


def _check_start() -> None:
    """Stops if other computers could open the app, or if it does not find the project."""
    if st.get_option("server.address") != LOCAL_ADDRESS:
        # There is no login, so everyone in the network would see the results.
        st.error(f"La aplicación solo se puede abrir en este equipo ({LOCAL_ADDRESS}).")
        st.stop()
    if not cli.OFFICIAL_NOTES.is_file():
        st.error("No se encuentran las notas. Abre la aplicación desde la carpeta del proyecto.")
        st.stop()


main()
