"""The command line: receives an order, calls a flow and shows what it returns. It has no rules."""

import argparse
import sys
from collections.abc import Mapping, Sequence
from enum import StrEnum
from pathlib import Path
from typing import NoReturn

from trial_screening.assistant import claude, ollama
from trial_screening.assistant.ollama import ModelError
from trial_screening.assistant.recording import RecordingError, RecordingProblem
from trial_screening.domain import Evaluator, Run
from trial_screening.measurement.answers import Answers, read_csv_answers, read_own_answers
from trial_screening.measurement.measuring import (
    MeasurementError,
    measure_run,
    require_comparable,
)
from trial_screening.measurement.report import AnswerGroup, save_report, write_report
from trial_screening.notes.reading import (
    NoteBatch,
    NoteFileError,
    NoteSelection,
    read_official_notes,
    read_own_notes,
)
from trial_screening.screening import (
    PrivacyCount,
    count_personal_data,
    record_answers,
    run_screening,
)
from trial_screening.storage import SavedRun, StorageError, list_runs, load_run
from trial_screening.study.wording import EVALUATOR_NAMES

# From the root of the project, where the command is run.
OFFICIAL_NOTES = Path("data/official/notas_clinicas.csv")
OFFICIAL_LABELS = Path("data/official/etiquetas.csv")
UNLABELED_ANSWERS = Path("data/expected/unlabeled-notes.csv")
DATABASE = Path("output/results.db")
RECORDINGS = Path("data/recorded")
# The one of the main model. The one of Claude is next to it, as claude.json.
PUBLISHED_RECORDING = RECORDINGS / "ollama.json"

FAILED = 1
INVALID_ARGUMENTS = 2
# What a shell expects from a command stopped with Ctrl+C.
INTERRUPTED = 130

ASKING_OLLAMA = "Preguntando al modelo. La primera respuesta puede tardar minutos."
ASKING_CLAUDE = (
    "Preguntando a Claude. El texto de las notas, ya sin los datos personales que se ocultan, "
    "sale de este equipo hacia un servicio externo."
)
OTHER_WAYS = "Para preguntarle a un modelo: --model ollama o --model claude."
# What to do about a failure that whoever runs the command can solve, by its code.
ADVICE: Mapping[str, str] = {
    "model_not_ready": (
        f"Con --model ollama: Ollama tiene que estar corriendo, con {ollama.MODEL} descargado.\n"
        "Con --model claude: Claude Code tiene que estar instalado, y con la sesión de una "
        "suscripción iniciada (claude auth login)."
    ),
    RecordingProblem.UNREADABLE: (
        "La grabación no existe o no se puede leer. Sin --recording se usa "
        f"{PUBLISHED_RECORDING.as_posix()}.\n{OTHER_WAYS}"
    ),
    RecordingProblem.OUTDATED: (
        f"La grabación se hizo con otras instrucciones o con otro texto.\n{OTHER_WAYS}"
    ),
    RecordingProblem.INCOMPLETE: (
        "La grabación no trae todas las notas pedidas. Otra se indica con --recording.\n"
        f"{OTHER_WAYS}"
    ),
}


class ModelSource(StrEnum):
    """Where the answers of the model come from."""

    RECORDING = "recording"
    OLLAMA = "ollama"
    CLAUDE = "claude"


class ArgumentParser(argparse.ArgumentParser):
    """A parser that never repeats what it received, because it may be personal data."""

    def error(self, message: str) -> NoReturn:
        """Stops with a fixed code and how to use the command, without the original message."""
        self.exit(INVALID_ARGUMENTS, f"Error: invalid_arguments\n{self.format_usage()}")


def main(arguments: Sequence[str] | None = None) -> int:
    """Runs the command and returns its exit code."""
    for output in (sys.stdout, sys.stderr):
        # On Windows, a sign of a note outside the local table would stop a report halfway.
        output.reconfigure(encoding="utf-8")
    options = _build_parser().parse_args(arguments)
    try:
        return options.run_flow(options)
    except (NoteFileError, ModelError, RecordingError, StorageError, MeasurementError) as error:
        return _report_failure(str(error))
    except Exception:
        # The message is dropped because it may repeat a note.
        return _report_failure("internal_error")
    except KeyboardInterrupt:
        return _report_failure("interrupted", INTERRUPTED)


def _build_parser() -> ArgumentParser:
    """Defines the command. The notes have no default, so that an oversight does not mix them."""
    parser = ArgumentParser(prog="trial-screening")
    commands = parser.add_subparsers(required=True)
    _define_evaluate(
        commands.add_parser("evaluate", help="evalúa un grupo de notas y guarda la corrida")
    )
    _define_measure(
        commands.add_parser("measure", help="compara una corrida con las respuestas esperadas")
    )
    return parser


def _define_evaluate(evaluate: argparse.ArgumentParser) -> None:
    """Adds the options that choose the notes and what to do with them."""
    evaluate.set_defaults(run_flow=_evaluate, reject_arguments=evaluate.error)

    notes = evaluate.add_mutually_exclusive_group(required=True)
    notes.add_argument(
        "--notes",
        type=NoteSelection,
        choices=list(NoteSelection),
        help="qué notas oficiales procesar, según si tienen respuesta",
    )
    notes.add_argument(
        "--own-notes", type=Path, metavar="ARCHIVO", help="un archivo TOML de notas propias"
    )

    # Their defaults are not here: argparse would not notice one that is given with another option.
    action = evaluate.add_mutually_exclusive_group()
    action.add_argument(
        "--evaluator",
        type=Evaluator,
        choices=list(Evaluator),
        help="quién obtiene los datos de las notas. Por defecto, assistant",
    )
    action.add_argument(
        "--count-only",
        action="store_true",
        help="solo oculta y revisa los datos personales, y muestra conteos",
    )
    evaluate.add_argument(
        "--model",
        type=ModelSource,
        choices=list(ModelSource),
        help="de dónde salen las respuestas del asistente: una grabación, que es lo que se usa por "
        "defecto; el modelo local; o Claude, con tu suscripción",
    )
    evaluate.add_argument(
        "--recording",
        type=Path,
        metavar="ARCHIVO",
        help=f"qué grabación usar, en vez de {PUBLISHED_RECORDING.as_posix()}",
    )


def _define_measure(measure: argparse.ArgumentParser) -> None:
    """Adds the options that choose the runs and where the report goes."""
    measure.set_defaults(run_flow=_measure)
    # Not required here, because without it the command shows which runs there are.
    measure.add_argument("--run", type=int, metavar="N", help="la corrida que se mide")
    measure.add_argument(
        "--compare-with",
        type=int,
        metavar="N",
        help="una corrida de la regla simple, para mostrarla al lado",
    )
    measure.add_argument(
        "--report",
        type=Path,
        metavar="ARCHIVO",
        help="guarda el reporte en un archivo nuevo, en vez de mostrarlo",
    )


def _evaluate(options: argparse.Namespace) -> int:
    """Reads the chosen notes, and evaluates them or only counts their personal data."""
    evaluator = options.evaluator or Evaluator.ASSISTANT
    model = options.model or ModelSource.RECORDING
    if (options.model or options.recording) and (
        options.count_only or evaluator is not Evaluator.ASSISTANT
    ):
        options.reject_arguments("only the assistant uses a model")
    if options.recording and model is not ModelSource.RECORDING:
        options.reject_arguments("a model that is asked does not use a recording")
    if options.own_notes is None:
        source = OFFICIAL_NOTES
        batch = read_official_notes(source, OFFICIAL_LABELS, options.notes)
    else:
        source = options.own_notes
        batch = read_own_notes(source)

    if options.count_only:
        _show_count(count_personal_data(batch))
        return 0
    recording = None
    if evaluator is Evaluator.ASSISTANT:
        if model is ModelSource.RECORDING:
            recording = options.recording or PUBLISHED_RECORDING
        else:
            recording = _ask_model(batch, model)
    _show_run(*run_screening(batch, source, evaluator, DATABASE, recording))
    return 0


def _ask_model(batch: NoteBatch, source: ModelSource) -> Path:
    """Asks a model about the notes, and returns the file with its answers."""
    if source is ModelSource.CLAUDE:
        client, ask, notice = claude, claude.ask_claude, ASKING_CLAUDE
    else:
        client, ask, notice = ollama, ollama.ask_ollama, ASKING_OLLAMA
    model = client.describe_model()
    print(notice, flush=True)
    recording = record_answers(batch, ask, model, client.compute_fingerprint(), RECORDINGS)
    # Shown before evaluating: if that fails, the answers can be used again.
    print(f"Grabación: {recording.as_posix()}", flush=True)
    return recording


def _measure(options: argparse.Namespace) -> int:
    """Compares one or two saved runs with the expected answers, and shows or saves the report."""
    saved_runs = list_runs(DATABASE)
    if options.run is None:
        return _report_run_problem("run_required", saved_runs, INVALID_ARGUMENTS)
    chosen_ids = [each for each in (options.run, options.compare_with) if each is not None]
    if not {saved.run_id for saved in saved_runs}.issuperset(chosen_ids):
        return _report_run_problem("run_not_found", saved_runs, FAILED)

    runs = [load_run(DATABASE, run_id) for run_id in chosen_ids]
    for other in runs[1:]:
        require_comparable(runs[0], other)
    group, answers, texts = _read_expected(runs[0])
    measurements = [
        measure_run(run_id, run, answers, texts)
        for run_id, run in zip(chosen_ids, runs, strict=True)
    ]
    report = write_report(group, *measurements)

    if options.report is None:
        print(report, end="")
    else:
        save_report(options.report, report)
        # The whole path would show the user name of the computer.
        print(options.report.name)
    return 0


def _read_expected(run: Run) -> tuple[AnswerGroup, Answers, Mapping[str, str]]:
    """Reads the answers for the file of a run, and the text of the notes it should have read."""
    source = Path(run.source_file)
    if source == OFFICIAL_NOTES:
        group, answers = AnswerGroup.UNLABELED, read_csv_answers(UNLABELED_ANSWERS)
        # The run may have read only a part of this file. Our own files are always read whole.
        run_ids = {note.note_id for note in (*run.evaluations, *run.unprocessed)}
        batch = read_official_notes(source, OFFICIAL_LABELS, NoteSelection.ALL)
        notes = [note for note in batch.notes if note.note_id in run_ids]
    else:
        group, answers = AnswerGroup.OWN, read_own_answers(source)
        notes = read_own_notes(source).notes
    return group, answers, {note.note_id: note.text for note in notes}


def _show_run(run_id: int, run: Run) -> None:
    """Shows how many notes were evaluated and which were not, but no result of a patient."""
    evaluated, unprocessed = len(run.evaluations), len(run.unprocessed)
    print(
        f"Corrida {run_id}, {EVALUATOR_NAMES[run.evaluator]}: "
        f"{evaluated} {'nota evaluada' if evaluated == 1 else 'notas evaluadas'} y "
        f"{unprocessed} {'no procesada' if unprocessed == 1 else 'no procesadas'}."
    )
    for note in run.unprocessed:
        known_id = f", {note.note_id}" if note.note_id else ""
        print(f"  fila {note.row_number}{known_id}: {note.reason}")


def _show_count(count: PrivacyCount) -> None:
    """Shows what hiding and reviewing found, only in numbers."""
    print(f"Notas leídas: {count.read}")
    print(f"Filas apartadas: {count.set_apart}")
    print(f"Notas con algún dato oculto: {count.with_hidden_data}")
    print(f"Notas bloqueadas por la revisión: {count.blocked}")
    print("No se evaluó ni se envió nada.")


def _report_run_problem(code: str, saved_runs: Sequence[SavedRun], exit_code: int) -> int:
    """Shows the code of a failure and the runs to choose from, and returns the exit code."""
    _report_failure(code)
    if not saved_runs:
        print("No hay corridas guardadas. Se crean con «evaluate».", file=sys.stderr)
        return exit_code
    print("Corridas disponibles, con su fecha en hora UTC:", file=sys.stderr)
    for saved in saved_runs:
        print(
            f"  {saved.run_id}  {EVALUATOR_NAMES[saved.evaluator]}  "
            f"{saved.note_count} {'nota' if saved.note_count == 1 else 'notas'}  "
            f"{saved.started_at:%Y-%m-%d %H:%M}  {saved.source_file}",
            file=sys.stderr,
        )
    return exit_code


def _report_failure(code: str, exit_code: int = FAILED) -> int:
    """Shows the code of a failure, without its details, and returns the exit code."""
    print(f"Error: {code}", file=sys.stderr)
    if code in ADVICE:
        print(ADVICE[code], file=sys.stderr)
    return exit_code
