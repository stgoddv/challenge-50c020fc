"""Shows what the project does, step by step, with recorded answers of the model.

It needs only Python: nothing to install, no model and no network.
"""

import os
import sys
from pathlib import Path

# An older one would stop in the middle of the package, with a syntax error that explains nothing.
if sys.version_info < (3, 12):  # noqa: UP036
    sys.exit(f"Se necesita Python 3.12 o superior, y este es {sys.version.split()[0]}.")

PROJECT = Path(__file__).resolve().parent
# The commands look for their files from the root of the project.
os.chdir(PROJECT)
sys.path.insert(0, str(PROJECT / "src"))

from trial_screening import cli  # noqa: E402

DATABASE = Path("output/demo.db")
REPORT = Path("output/demo-report.md")
# The database is new each time, so these are always the numbers of the runs.
RUN, KEYWORD_RULE_RUN = "1", "2"
STRATEGY_RUNS = ("3", "4", "5", "6")
NEW_NOTES = "data/trap-cases/second-reserved-notes.toml"
NEW_NOTES_RECORDING = "data/recorded/new-notes/ollama.json"
# The note of this patient does not say whether she uses insulin, so a doctor has to review it.
DOCTOR, PATIENT = "MED-06", "PAC-340"

INTRODUCTION = f"""\
Asistente del estudio EST-01, con notas clínicas ficticias. Las respuestas del modelo ya están
grabadas. Cada vez que corre, esta demostración crea de nuevo dos archivos: {DATABASE.as_posix()} y
{REPORT.as_posix()}. Los mismos comandos, por separado, usan {cli.DATABASE.as_posix()}."""
ASK_THE_MODEL = "uv run trial-screening evaluate --notes all --model ollama"
NO_RECORDING = f"""\
Falta la grabación publicada del modelo ({cli.PUBLISHED_RECORDING.as_posix()}), y sin ella no hay
respuestas que repetir. Viene con el proyecto. Si no se puede recuperar, también se puede, con uv:

- evaluar con la regla simple, que no usa un modelo:
  uv run trial-screening evaluate --notes all --evaluator keyword_rule
- preguntarle al modelo local, con Ollama (el README dice qué instalar):
  {ASK_THE_MODEL}"""
STOPPED = f"""
La demostración se detuvo. No tiene opciones: solo repite la grabación publicada. Para preguntarle
al modelo local, con uv y Ollama:
  {ASK_THE_MODEL}"""


def main() -> None:
    """Runs the commands in the order in which they are used."""
    # On Windows, a file with the output would have the accents in another encoding.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if not cli.PUBLISHED_RECORDING.exists():
        sys.exit(NO_RECORDING)
    for previous in (DATABASE, REPORT):
        remove_file(previous)
    cli.DATABASE = DATABASE

    print(INTRODUCTION)
    show_step(
        "1. Evalúa las 60 notas: oculta los datos personales, toma los datos que leyó el modelo,\n"
        "   comprueba cada uno contra la nota, clasifica al paciente y guarda un aviso por cada\n"
        "   posible candidato y por cada paciente por revisar.",
        *("evaluate", "--notes", "all"),
    )
    show_step(
        "2. Muestra los avisos de un médico, que es quien decide.",
        *("list-alerts", "--run", RUN, "--doctor", DOCTOR),
    )
    show_step(
        "3. El médico abre a uno de sus pacientes, y ve en qué se basa el resultado: los 7\n"
        "   criterios, con la frase de la nota. Su aviso queda como «visto».",
        *("show-patient", "--run", RUN, "--patient", PATIENT, "--doctor", DOCTOR),
    )
    show_step(
        "4. Evalúa las mismas notas con una regla simple de palabras clave, para comparar.",
        *("evaluate", "--notes", "all", "--evaluator", "keyword_rule"),
    )
    show_step(
        "5. Compara los dos con las 30 respuestas oficiales, que no se usaron para construir el\n"
        "   sistema. Repite la segunda medición: la primera, y qué se puede concluir, están en\n"
        "   reports/README.md. La lista de datos personales que pide CA3 no se publica, así que\n"
        "   aquí esa condición queda pendiente.",
        *("measure", "--official", "--run", RUN, "--compare-with", KEYWORD_RULE_RUN),
        *("--report", REPORT.as_posix()),
    )
    show_results()
    show_strategies()


def remove_file(path: Path) -> None:
    """Removes what the last time left, or stops with a message."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        # The original error shows the whole path, with the user name of the computer.
        sys.exit(
            f"No se puede reemplazar {path.as_posix()}. Si está abierto en otro programa, "
            "ciérralo y corre la demostración otra vez."
        )


def show_step(explanation: str, *command: str) -> None:
    """Explains a command, shows it and runs it. If it fails, nothing else runs."""
    print(f"\n{explanation}")
    run_command(*command)


def run_command(*command: str) -> None:
    """Shows a command and runs it. If it fails, stops the demo."""
    print(f"\n$ trial-screening {' '.join(command)}\n", flush=True)
    exit_code = cli.main(command)
    if exit_code:
        print(STOPPED, file=sys.stderr)
        sys.exit(exit_code)


def show_results() -> None:
    """Shows the main figures and the conditions, because the whole report is long."""
    _, results, conditions, *_ = REPORT.read_text("utf-8").split("\n## ")
    print(f"\n{results.strip()}\n\n{conditions.strip()}")
    print(f"\nEl reporte completo está en {REPORT.as_posix()}.")


def show_strategies() -> None:
    """Compares the ways to confirm a fact, with new notes where they give different results."""
    evaluate = ("evaluate", "--own-notes", NEW_NOTES)
    show_step(
        "6. Compara las tres formas de confirmar lo que dice el modelo, y la regla simple, en 12\n"
        "   notas nuestras con frases nuevas. Qué estrategia conviene está en reports/README.md.",
        *(*evaluate, "--recording", NEW_NOTES_RECORDING, "--verify", "none"),
    )
    for verification in ("code", "second-round"):
        run_command(*evaluate, "--recording", NEW_NOTES_RECORDING, "--verify", verification)
    run_command(*evaluate, "--evaluator", "keyword_rule")
    run_command("compare", "--runs", *STRATEGY_RUNS)


if __name__ == "__main__":
    main()
