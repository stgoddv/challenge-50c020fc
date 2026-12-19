"""The command line: receives an order, calls a flow and shows what it returns. It has no rules."""

import argparse
import sys
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import NoReturn

from trial_screening.alerts import AlertError, generate_alerts, record_response
from trial_screening.assistant.ollama import ModelError, ask_ollama, describe_model
from trial_screening.assistant.recording import Recording, RecordingError, read_recording
from trial_screening.domain import DoctorResponse, Evaluator, Run
from trial_screening.measurement.answers import Answers, read_csv_answers, read_own_answers
from trial_screening.measurement.measuring import (
    MeasurementError,
    measure_run,
    require_comparable,
    require_repetitions,
)
from trial_screening.measurement.personal_data import read_personal_data
from trial_screening.measurement.report import AnswerGroup, save_report, write_report
from trial_screening.notes.reading import (
    NoteBatch,
    NoteFileError,
    NoteSelection,
    read_official_notes,
    read_own_notes,
)
from trial_screening.queries import (
    UNPROCESSED_WARNING,
    QueryError,
    show_alerts,
    show_missing_data,
    show_patient,
)
from trial_screening.screening import (
    PrivacyCount,
    count_personal_data,
    record_answers,
    run_screening,
)
from trial_screening.storage import SavedRun, StorageError, list_runs, load_alerts, load_run
from trial_screening.study.wording import DOCTOR_RESPONSE_NAMES, EVALUATOR_NAMES

# From the root of the project, where the command is run.
OFFICIAL_NOTES = Path("data/official/notas_clinicas.csv")
OFFICIAL_LABELS = Path("data/official/etiquetas.csv")
UNLABELED_ANSWERS = Path("data/expected/unlabeled-notes.csv")
DATABASE = Path("output/results.db")
RECORDINGS = Path("data/recorded")

FAILED = 1
INVALID_ARGUMENTS = 2
# What a shell expects from a command stopped with Ctrl+C.
INTERRUPTED = 130

EXPECTED_ERRORS = (
    NoteFileError,
    ModelError,
    RecordingError,
    StorageError,
    MeasurementError,
    AlertError,
    QueryError,
)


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
    except EXPECTED_ERRORS as error:
        return _report_failure(str(error))
    except Exception:
        # The message is dropped because it may repeat a note.
        return _report_failure("internal_error")
    except KeyboardInterrupt:
        return _report_failure("interrupted", INTERRUPTED)


def _build_parser() -> ArgumentParser:
    """Defines the command. Nothing has a default, so that an oversight is an error."""
    parser = ArgumentParser(prog="trial-screening")
    commands = parser.add_subparsers(required=True)
    _define_evaluate(
        commands.add_parser("evaluate", help="evalúa un grupo de notas y guarda la corrida")
    )
    _define_measure(
        commands.add_parser("measure", help="compara una corrida con las respuestas esperadas")
    )
    _define_use_of_run(commands, "generate-alerts", _generate_alerts, "crea los avisos que faltan")
    list_alerts = _define_use_of_run(
        commands, "list-alerts", _list_alerts, "muestra los avisos de un médico y su estado"
    )
    list_alerts.add_argument("--doctor", required=True, metavar="MED-##")
    respond = _define_use_of_run(
        commands, "respond-alert", _respond_alert, "registra qué hizo el médico con un aviso"
    )
    respond.add_argument("--patient", required=True, metavar="PAC-###")
    respond.add_argument(
        "--response",
        type=DoctorResponse,
        choices=list(DoctorResponse),
        required=True,
        help="lo vio, aceptó evaluar o descartó",
    )
    patient = _define_use_of_run(
        commands,
        "show-patient",
        _show_patient,
        "muestra en qué se basa el resultado de un paciente",
    )
    patient.add_argument("--patient", required=True, metavar="PAC-###")
    _define_use_of_run(
        commands, "list-missing", _list_missing, "muestra los datos que no se pudieron verificar"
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

    action = evaluate.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "--evaluator",
        type=Evaluator,
        choices=list(Evaluator),
        help="quién obtiene los datos de las notas",
    )
    action.add_argument(
        "--count-only",
        action="store_true",
        help="solo oculta y revisa los datos personales, y muestra conteos",
    )
    evaluate.add_argument(
        "--recording",
        type=Path,
        metavar="ARCHIVO",
        help="con el asistente, usa las respuestas grabadas en vez de preguntar al modelo",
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
        "--repeat",
        type=int,
        nargs="+",
        default=[],
        metavar="N",
        help="otras corridas del asistente, para ver en cuántas notas cambia el resultado",
    )
    measure.add_argument(
        "--personal-data",
        type=Path,
        metavar="ARCHIVO",
        help="los datos personales que listó una persona, uno por línea: NOTA-###,dato",
    )
    measure.add_argument(
        "--report",
        type=Path,
        metavar="ARCHIVO",
        help="guarda el reporte en un archivo nuevo, en vez de mostrarlo",
    )


def _define_use_of_run(
    commands: argparse._SubParsersAction,
    name: str,
    use: Callable[[argparse.Namespace, Run], int],
    description: str,
) -> argparse.ArgumentParser:
    """Adds a command that works on a saved run."""
    command = commands.add_parser(name, help=description)
    command.set_defaults(run_flow=partial(_use_saved_run, use))
    # Not required here, because without it the command shows which runs there are.
    command.add_argument("--run", type=int, metavar="N", help="la corrida que se usa")
    return command


def _evaluate(options: argparse.Namespace) -> int:
    """Reads the chosen notes, and evaluates them or only counts their personal data."""
    if options.recording and options.evaluator is not Evaluator.ASSISTANT:
        options.reject_arguments("only the assistant uses a recording")
    if options.own_notes is None:
        source = OFFICIAL_NOTES
        batch = read_official_notes(source, OFFICIAL_LABELS, options.notes)
    else:
        source = options.own_notes
        batch = read_own_notes(source)

    if options.count_only:
        _show_count(count_personal_data(batch))
        return 0
    recording = options.recording
    if options.evaluator is Evaluator.ASSISTANT and recording is None:
        recording = _ask_model(batch)
    _show_run(*run_screening(batch, source, options.evaluator, DATABASE, recording))
    return 0


def _ask_model(batch: NoteBatch) -> Path:
    """Asks the model about the notes, and returns the file with its answers."""
    model = describe_model()
    print("Preguntando al modelo. La primera respuesta puede tardar minutos.", flush=True)
    recording = record_answers(batch, ask_ollama, model, RECORDINGS)
    # Shown before evaluating: if that fails, the answers can be used again.
    print(f"Grabación: {recording.as_posix()}", flush=True)
    return recording


def _measure(options: argparse.Namespace) -> int:
    """Compares one or two saved runs with the expected answers, and shows or saves the report."""
    saved_runs = list_runs(DATABASE)
    if options.run is None:
        return _report_run_problem("run_required", saved_runs, INVALID_ARGUMENTS)
    chosen_ids = [each for each in (options.run, options.compare_with) if each is not None]
    if not {saved.run_id for saved in saved_runs}.issuperset([*chosen_ids, *options.repeat]):
        return _report_run_problem("run_not_found", saved_runs, FAILED)

    runs = [load_run(DATABASE, run_id) for run_id in chosen_ids]
    for other in runs[1:]:
        require_comparable(runs[0], other)
    recordings = [_read_recording(run) for run in runs]
    repetitions = {run_id: load_run(DATABASE, run_id) for run_id in options.repeat}
    if repetitions:
        others = [(run, _read_recording(run)) for run in repetitions.values()]
        require_repetitions((runs[0], recordings[0]), others)
    group, answers, texts = _read_expected(runs[0])
    personal_data = options.personal_data and read_personal_data(options.personal_data, texts)
    measurements = [
        measure_run(
            run_id, run, answers, texts, recording, personal_data, load_alerts(DATABASE, run_id)
        )
        for run_id, run, recording in zip(chosen_ids, runs, recordings, strict=True)
    ]
    report = write_report(group, *measurements, repetitions=repetitions)

    if options.report is None:
        print(report, end="")
    else:
        save_report(options.report, report)
        # The whole path would show the user name of the computer.
        print(options.report.name)
    return 0


def _read_recording(run: Run) -> Recording | None:
    """Returns what a run sent to the model and what it answered, if it used one."""
    return read_recording(Path(run.recording_file)) if run.recording_file else None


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


def _use_saved_run(
    use: Callable[[argparse.Namespace, Run], int], options: argparse.Namespace
) -> int:
    """Loads the chosen run and passes it on, or shows which ones there are."""
    saved_runs = list_runs(DATABASE)
    if options.run is None:
        return _report_run_problem("run_required", saved_runs, INVALID_ARGUMENTS)
    if options.run not in {saved.run_id for saved in saved_runs}:
        return _report_run_problem("run_not_found", saved_runs, FAILED)
    return use(options, load_run(DATABASE, options.run))


def _generate_alerts(options: argparse.Namespace, run: Run) -> int:
    """Saves the alerts that the run lacks, and shows only how many."""
    new, previous = generate_alerts(DATABASE, options.run, run)
    print(f"Corrida {options.run}. Avisos nuevos: {new}. Ya estaban: {previous}.")
    return 0


def _list_alerts(options: argparse.Namespace, run: Run) -> int:
    """Shows the alerts of a doctor. It does not mark them as seen."""
    alerts = load_alerts(DATABASE, options.run)
    return _show_view(run, partial(show_alerts, options.run, run, options.doctor, alerts))


def _respond_alert(options: argparse.Namespace, run: Run) -> int:
    """Registers the response of the doctor to the alert of a patient."""
    record_response(DATABASE, options.run, options.patient, options.response)
    response = DOCTOR_RESPONSE_NAMES[options.response]
    print(f"Corrida {options.run}, {options.patient}. Se registró: {response}.")
    return 0


def _show_patient(options: argparse.Namespace, run: Run) -> int:
    """Shows the detail of a patient."""
    return _show_view(run, partial(show_patient, options.run, run, options.patient))


def _show_view(run: Run, write_view: Callable[[], str]) -> int:
    """Shows a view of a doctor or a patient. They may be missing for a note not processed."""
    try:
        print(write_view(), end="")
    except QueryError as error:
        exit_code = _report_failure(str(error))
        if run.unprocessed:
            print(UNPROCESSED_WARNING, file=sys.stderr)
        return exit_code
    return 0


def _list_missing(options: argparse.Namespace, run: Run) -> int:
    """Shows the data that could not be verified, and the notes that were not processed."""
    print(show_missing_data(options.run, run), end="")
    return 0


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
    return exit_code
