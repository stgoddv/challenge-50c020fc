"""Runs the commands that take time, in another process. What they print is what is shown."""

import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from threading import Lock
from time import monotonic

from figures import UnreadableFiguresError
from trial_screening.alerts import AlertProblem
from trial_screening.assistant.model import ModelError
from trial_screening.assistant.recording import RecordingProblem
from trial_screening.measurement.measuring import MeasurementProblem
from trial_screening.notes.reading import NoteFileProblem, NoteSelection
from trial_screening.storage import StorageError

NOTE_SELECTION = NoteSelection.ALL
LOG = Path("output/webapp-evaluation.log")
EVALUATION = (sys.executable, str(Path(__file__).with_name("evaluate_strategies.py")))
COMPARISON = (sys.executable, "-m", "trial_screening", "compare", "--official", "--runs")
PROGRESS = re.compile(r"Nota (\d+) de (\d+)")
SAVED_RUN = re.compile(r"^Corrida (\d+), ", re.MULTILINE)
RECORDING = re.compile(r"^Grabación: (.+)$", re.MULTILINE)
ERROR_CODE = re.compile(r"^Error: (\w+)", re.MULTILINE)
# The advice of the commands names their options, which nobody sees here.
ERROR_EXPLANATIONS = {
    **dict.fromkeys(NoteFileProblem, "El archivo de las notas no se puede usar como está."),
    str(ModelError()): "El modelo no está disponible. Revisa cómo prepararlo.",
    str(StorageError()): "No se pudieron leer o guardar los resultados en este equipo.",
    RecordingProblem.NOT_WRITTEN: "No se pudo guardar la grabación en este equipo.",
    RecordingProblem.UNREADABLE: "El archivo de la grabación no está, o no se puede leer.",
    RecordingProblem.OUTDATED: (
        "La grabación se hizo con otras instrucciones o con otro texto. "
        "Elige otra, o pregúntale a un modelo."
    ),
    RecordingProblem.INCOMPLETE: (
        "A la grabación le faltan notas. Elige otra, o pregúntale a un modelo."
    ),
    RecordingProblem.NO_SECOND_ROUND: (
        "La grabación no trae la segunda lectura. Elige otra, o pregúntale a un modelo."
    ),
    **dict.fromkeys(
        (MeasurementProblem.NO_ANSWERS_FOR_RUN, MeasurementProblem.OFFICIAL_NOTES_REQUIRED),
        "Esta evaluación no trae las 30 notas que tienen respuesta oficial.",
    ),
    MeasurementProblem.NOTES_CHANGED: (
        "Las notas cambiaron después de esta evaluación. Hay que evaluarlas otra vez."
    ),
    str(UnreadableFiguresError()): "Las cifras de la medición no se pueden leer.",
    AlertProblem.ALERT_NOT_FOUND: "Ese aviso ya no existe.",
}


class CommandError(Exception):
    """A command failed. It carries the code that the command printed."""


class EvaluationProcess:
    """The evaluation that is running, or the last one. Every tab shares it."""

    def __init__(self) -> None:
        """Starts without any evaluation."""
        self._lock = Lock()
        self._process: subprocess.Popen | None = None
        self._started = 0.0
        self.source = ""
        self.is_cancelled = False

    @property
    def is_running(self) -> bool:
        """Tells whether the process has not ended."""
        return self._process is not None and self._process.poll() is None

    @property
    def exit_code(self) -> int | None:
        """Returns how it ended, or None if there is none or it still runs."""
        return None if self._process is None else self._process.poll()

    @property
    def seconds(self) -> int:
        """Returns the time since it started."""
        return int(monotonic() - self._started)

    def start(self, source: str, options: Sequence[str]) -> None:
        """Starts an evaluation, unless another tab did it first."""
        with self._lock:
            if self.is_running:
                return
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("wb") as log:
                self._process = subprocess.Popen(
                    [*EVALUATION, *options],
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            self._started = monotonic()
            self.source, self.is_cancelled = source, False

    def cancel(self) -> None:
        """Stops the process. What it had already saved stays."""
        with self._lock:
            if self.is_running:
                self._process.terminate()
                self._process.wait()
                self.is_cancelled = True


def read_log() -> str:
    """Returns what the evaluation has printed so far."""
    # A letter with an accent may be only half written.
    return LOG.read_text(encoding="utf-8", errors="ignore") if LOG.is_file() else ""


def find_progress(output: str) -> tuple[int, int] | None:
    """Returns how many notes are done and how many there are, if the command has said it."""
    found = PROGRESS.findall(output)
    if not found:
        return None
    done, total = found[-1]
    return int(done), int(total)


def find_saved_runs(output: str) -> set[int]:
    """Returns the numbers of the runs that the evaluation has saved."""
    return {int(number) for number in SAVED_RUN.findall(output)}


def find_recording(output: str) -> str | None:
    """Returns the file with the answers of the model, if it was asked and they were saved."""
    found = RECORDING.search(output)
    return found[1] if found else None


def explain_error(code: str) -> str:
    """Returns what a failure means, with its code for whoever gives support."""
    explanation = ERROR_EXPLANATIONS.get(code, "Ocurrió un error que no se esperaba.")
    return f"{explanation} (Código: {code})"


def find_error(output: str) -> str:
    """Returns the code of the failure that a command printed."""
    found = ERROR_CODE.search(output)
    return found[1] if found else "unknown"


def compare_with_official(run_ids: Sequence[int]) -> str:
    """Returns the table of these runs against the official answers. It has only totals."""
    finished = subprocess.run(
        [*COMPARISON, *map(str, run_ids)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
    )
    if finished.returncode:
        raise CommandError(find_error(finished.stderr))
    return finished.stdout
