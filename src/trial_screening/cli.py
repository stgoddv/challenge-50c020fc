"""The command line: receives an order, calls the flows and shows what they return. No rules."""

import argparse
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import NoReturn

from trial_screening.alerts import (
    AlertError,
    generate_alerts,
    mark_as_seen,
    record_response,
    require_own_patient,
    require_run_for_doctors,
)
from trial_screening.assistant import claude, ollama
from trial_screening.assistant.model import ModelError
from trial_screening.assistant.recording import (
    Recording,
    RecordingError,
    RecordingProblem,
    read_recording,
)
from trial_screening.domain import DoctorResponse, Evaluator, Run, Verification
from trial_screening.measurement.answers import Answers, read_csv_answers, read_own_answers
from trial_screening.measurement.comparison import write_comparison
from trial_screening.measurement.measuring import (
    MeasurementError,
    MeasurementProblem,
    measure_run,
    require_comparable,
    require_repetitions,
    require_same_conditions,
)
from trial_screening.measurement.personal_data import read_personal_data
from trial_screening.measurement.report import (
    TITLES,
    AnswerGroup,
    save_report,
    write_report,
)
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
    compute_version,
    count_personal_data,
    record_answers,
    run_screening,
)
from trial_screening.storage import SavedRun, StorageError, list_runs, load_alerts, load_run
from trial_screening.study.wording import DOCTOR_RESPONSE_NAMES, name_evaluator

# From the root of the project, where the command is run.
OFFICIAL_NOTES = Path("data/official/notas_clinicas.csv")
OFFICIAL_LABELS = Path("data/official/etiquetas.csv")
UNLABELED_ANSWERS = Path("data/expected/unlabeled-notes.csv")
DATABASE = Path("output/results.db")
RECORDINGS = Path("data/recorded")
# The answers of the local model, which is the main one. Those of Claude go in claude.json.
PUBLISHED_RECORDING = RECORDINGS / "ollama.json"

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

# Shown before the first question.
ASKING_OLLAMA = "Preguntando al modelo. La primera respuesta puede tardar minutos."
ASKING_CLAUDE = (
    "Preguntando a Claude. El texto de las notas, ya sin los datos personales que se ocultan, "
    "sale de este equipo hacia un servicio externo. Tarda entre 4 y 10 segundos por nota."
)
# What to do about a failure that whoever evaluates can solve.
OLLAMA_ADVICE = f"Ollama tiene que estar corriendo, con {ollama.MODEL} descargado."
CLAUDE_ADVICE = (
    "Claude Code tiene que estar instalado, y con la sesión de una suscripción iniciada "
    "(claude auth login)."
)
OTHER_WAYS = "Para preguntarle a un modelo: --model ollama o --model claude."
RECORDING_ADVICE: Mapping[RecordingProblem, str] = {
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
    RecordingProblem.NO_SECOND_ROUND: (
        "La grabación no trae la segunda ronda, o la trae incompleta o con otras preguntas. Para "
        "completarla en un archivo nuevo, con el mismo modelo que la respondió: "
        "--model ollama --recording ARCHIVO --verify second-round (o --model claude)."
    ),
    RecordingProblem.OTHER_MODEL: (
        "La grabación es de otro modelo. La segunda ronda se le pregunta al mismo que respondió "
        "la primera."
    ),
}

NOT_MARKED_AS_SEEN = (
    "El detalle está completo, pero no se pudo registrar que el aviso se vio. "
    "Se registra al abrirlo otra vez."
)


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
    except EXPECTED_ERRORS as error:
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
        commands.add_parser(
            "evaluate",
            help="evalúa un grupo de notas, y guarda la corrida y, si no es solo para comparar, "
            "sus avisos",
        )
    )
    _define_measure(
        commands.add_parser("measure", help="compara una corrida con las respuestas esperadas")
    )
    _define_compare(
        commands.add_parser("compare", help="pone varias corridas de las mismas notas en una tabla")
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
    patient.add_argument(
        "--doctor",
        metavar="MED-##",
        help="el médico del paciente, si es quien lo abre: su aviso queda como visto",
    )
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

    # Their defaults are in _evaluate. With one here, argparse would take an option given with that
    # same value as not given, and would accept it next to one that excludes it.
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
        help=f"qué grabación usar, en vez de {PUBLISHED_RECORDING.as_posix()}. Con --model ollama "
        "o claude, la que se completa con la segunda ronda",
    )
    evaluate.add_argument(
        "--verify",
        type=Verification,
        choices=list(Verification),
        help="cómo se confirma lo que dice el modelo: con el código (code, por defecto); "
        "además, con otra pregunta si el código no reconoce la frase (second-round); o sin "
        "confirmar, solo para comparar (none)",
    )


def _define_measure(measure: argparse.ArgumentParser) -> None:
    """Adds the options that choose the runs and where the report goes."""
    measure.set_defaults(run_flow=_measure)
    # Not required here, because without it the command shows which runs there are.
    measure.add_argument("--run", type=int, metavar="N", help="la corrida que se mide")
    _define_answers_and_report(measure)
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
        help="los datos personales de las notas, listados aparte, uno por línea: NOTA-###,dato",
    )


def _define_compare(compare: argparse.ArgumentParser) -> None:
    """Adds the options that choose the runs and where the table goes."""
    compare.set_defaults(run_flow=_compare)
    compare.add_argument(
        "--runs", type=int, nargs="+", default=[], metavar="N", help="las corridas, en orden"
    )
    _define_answers_and_report(compare)


def _define_answers_and_report(command: argparse.ArgumentParser) -> None:
    """Adds which answers to compare with, and the file of the report."""
    command.add_argument(
        "--official",
        action="store_true",
        help="compara con las respuestas oficiales, en vez de las nuestras. Es para la medición "
        "final, con el código congelado",
    )
    command.add_argument(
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
    evaluator = options.evaluator or Evaluator.ASSISTANT
    model = options.model or ModelSource.RECORDING
    verification = options.verify or Verification.CODE
    if (options.model or options.recording or options.verify) and (
        options.count_only or evaluator is not Evaluator.ASSISTANT
    ):
        options.reject_arguments("only the assistant uses a model")
    is_asked = model is not ModelSource.RECORDING
    if options.recording and is_asked and verification is not Verification.SECOND_ROUND:
        options.reject_arguments("a model that is asked only completes a second round")
    if options.own_notes is None:
        source = OFFICIAL_NOTES
        batch = read_official_notes(source, OFFICIAL_LABELS, options.notes)
    else:
        source = options.own_notes
        batch = read_own_notes(source)

    if options.count_only:
        _show_count(count_personal_data(batch))
        return 0
    try:
        recording = None
        if evaluator is Evaluator.ASSISTANT:
            recording = _find_recording(batch, model, options.recording, verification)
        run_id, run = run_screening(batch, source, evaluator, DATABASE, recording, verification)
    except ModelError as error:
        advice = CLAUDE_ADVICE if model is ModelSource.CLAUDE else OLLAMA_ADVICE
        return _report_failure(str(error), advice=advice)
    except RecordingError as error:
        return _report_failure(str(error), advice=RECORDING_ADVICE.get(error.problem))
    # Shown before the alerts: if they fail, the number of the run is needed to create them.
    _show_run(run_id, run)
    return _alert_doctors(run_id, run) if run.is_for_doctors else 0


def _alert_doctors(run_id: int, run: Run) -> int:
    """Saves the alerts of a run just evaluated. If it cannot, says how to create them later."""
    try:
        new, _ = generate_alerts(DATABASE, run_id, run)
    except StorageError as error:
        advice = (
            f"La corrida {run_id} quedó guardada, pero sin avisos. "
            f"Se crean con: generate-alerts --run {run_id}"
        )
        return _report_failure(str(error), advice=advice)
    print(f"Avisos guardados: {new}.")
    return 0


def _find_recording(
    batch: NoteBatch, model: ModelSource, chosen: Path | None, verification: Verification
) -> Path:
    """Returns the file with the answers about the notes, after asking for them if needed."""
    if model is ModelSource.RECORDING:
        return chosen or PUBLISHED_RECORDING
    return _ask_model(batch, model, chosen, verification)


def _ask_model(
    batch: NoteBatch, source: ModelSource, first_round: Path | None, verification: Verification
) -> Path:
    """Asks a model about the notes, and returns the file with its answers."""
    if source is ModelSource.CLAUDE:
        client, ask, notice = claude, claude.ask_claude, ASKING_CLAUDE
    else:
        client, ask, notice = ollama, ollama.ask_ollama, ASKING_OLLAMA
    model = client.describe_model()
    print(notice, flush=True)
    recording = record_answers(
        batch,
        ask,
        model,
        client.compute_fingerprint(),
        RECORDINGS,
        _show_progress,
        verification=verification,
        first_round=first_round,
    )
    # Shown before evaluating: if that fails, the answers can be used again.
    print(f"Grabación: {recording.as_posix()}", flush=True)
    return recording


def _show_progress(position: int, total: int) -> None:
    """Shows that a note is done, without saying which one."""
    # Other programs read this line while the model is asked: its form and the flush are for them.
    # If one closes the output, the answers not yet recorded must not be lost.
    with suppress(OSError):
        print(f"Nota {position} de {total}", flush=True)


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
    group, answers, texts, file_note_count = _read_expected(runs[0], options.official)
    personal_data = options.personal_data and read_personal_data(options.personal_data, texts)
    measurements = [
        measure_run(
            run_id, run, answers, texts, recording, personal_data, load_alerts(DATABASE, run_id)
        )
        for run_id, run, recording in zip(chosen_ids, runs, recordings, strict=True)
    ]
    report = write_report(
        group,
        *measurements,
        repetitions=repetitions,
        file_note_count=file_note_count,
        measuring_version=compute_version(Path(__file__).parent),
    )
    _deliver_report(options.report, report, f"{len(answers)} {TITLES[group]}")
    return 0


def _compare(options: argparse.Namespace) -> int:
    """Puts several saved runs in one table, and shows or saves it."""
    saved_runs = list_runs(DATABASE)
    if not options.runs:
        return _report_run_problem("run_required", saved_runs, INVALID_ARGUMENTS)
    # The same one twice says nothing new.
    run_ids = tuple(dict.fromkeys(options.runs))
    if not {saved.run_id for saved in saved_runs}.issuperset(run_ids):
        return _report_run_problem("run_not_found", saved_runs, FAILED)

    runs = [load_run(DATABASE, run_id) for run_id in run_ids]
    require_same_conditions(runs)
    group, answers, texts, _ = _read_expected(runs[0], options.official)
    measurements = [
        measure_run(run_id, run, answers, texts, _read_recording(run))
        for run_id, run in zip(run_ids, runs, strict=True)
    ]
    report = write_comparison(
        group,
        measurements,
        sent_out={each.run_id for each in measurements if each.run.model == claude.MODEL},
        measuring_version=compute_version(Path(__file__).parent),
    )
    _deliver_report(options.report, report, f"{len(answers)} {TITLES[group]}")
    return 0


def _deliver_report(path: Path | None, report: str, answers: str) -> None:
    """Shows a report or, with a path, saves it and says with which answers it was made."""
    if path is None:
        print(report, end="")
        return
    save_report(path, report)
    # The whole path would show the user name of the computer. The answers are named because the
    # reports of two groups are alike.
    print(f"{path.name}: {answers}")


def _read_recording(run: Run) -> Recording | None:
    """Returns what a run sent to the model and what it answered, if it used one."""
    return read_recording(Path(run.recording_file)) if run.recording_file else None


def _read_expected(
    run: Run, is_official: bool
) -> tuple[AnswerGroup, Answers, Mapping[str, str], int]:
    """Reads the answers for the file of a run, and the text of the notes it should have read.

    It also counts the notes of the file, because the run may have read only a part of it.
    """
    source = Path(run.source_file)
    if is_official and source != OFFICIAL_NOTES:
        raise MeasurementError(MeasurementProblem.OFFICIAL_NOTES_REQUIRED)
    if source == OFFICIAL_NOTES:
        if is_official:
            group, answers = AnswerGroup.OFFICIAL, read_csv_answers(OFFICIAL_LABELS)
        else:
            group, answers = AnswerGroup.UNLABELED, read_csv_answers(UNLABELED_ANSWERS)
        # Our own files are always read whole.
        run_ids = {note.note_id for note in (*run.evaluations, *run.unprocessed)}
        batch = read_official_notes(source, OFFICIAL_LABELS, NoteSelection.ALL)
        notes = [note for note in batch.notes if note.note_id in run_ids]
    else:
        group, answers = AnswerGroup.OWN, read_own_answers(source)
        batch = read_own_notes(source)
        notes = batch.notes
    file_note_count = len(batch.notes) + len(batch.unprocessed)
    return group, answers, {note.note_id: note.text for note in notes}, file_note_count


def _use_saved_run(
    use: Callable[[argparse.Namespace, Run], int], options: argparse.Namespace
) -> int:
    """Loads the chosen run and passes it on, or shows which ones there are."""
    saved_runs = list_runs(DATABASE)
    if options.run is None:
        return _report_run_problem("run_required", saved_runs, INVALID_ARGUMENTS)
    if options.run not in {saved.run_id for saved in saved_runs}:
        return _report_run_problem("run_not_found", saved_runs, FAILED)
    run = load_run(DATABASE, options.run)
    try:
        return use(options, run)
    except QueryError as error:
        exit_code = _report_failure(str(error))
        if run.unprocessed:
            # The doctor or the patient may be in one of those notes.
            print(UNPROCESSED_WARNING, file=sys.stderr)
        return exit_code


def _generate_alerts(options: argparse.Namespace, run: Run) -> int:
    """Saves the alerts that the run lacks, and shows only how many."""
    new, previous = generate_alerts(DATABASE, options.run, run)
    print(f"Corrida {options.run}. Avisos nuevos: {new}. Ya estaban: {previous}.")
    return 0


def _list_alerts(options: argparse.Namespace, run: Run) -> int:
    """Shows the alerts of a doctor. It does not mark them as seen."""
    require_run_for_doctors(run)
    alerts = load_alerts(DATABASE, options.run)
    print(show_alerts(options.run, run, options.doctor, alerts), end="")
    return 0


def _respond_alert(options: argparse.Namespace, run: Run) -> int:
    """Registers the response of the doctor to the alert of a patient."""
    record_response(DATABASE, options.run, options.patient, options.response)
    response = DOCTOR_RESPONSE_NAMES[options.response]
    print(f"Corrida {options.run}, {options.patient}. Se registró: {response}.")
    return 0


def _show_patient(options: argparse.Namespace, run: Run) -> int:
    """Shows the detail of a patient. If it is their doctor who opens it, marks the alert."""
    detail = show_patient(options.run, run, options.patient)
    if options.doctor is None:
        print(detail, end="")
        return 0
    require_run_for_doctors(run)
    require_own_patient(run, doctor_id=options.doctor, patient_id=options.patient)
    # It has to be on the screen before it counts as seen.
    print(detail, end="", flush=True)
    try:
        mark_as_seen(
            DATABASE, options.run, run, doctor_id=options.doctor, patient_id=options.patient
        )
    except StorageError as error:
        return _report_failure(str(error), advice=NOT_MARKED_AS_SEEN)
    return 0


def _list_missing(options: argparse.Namespace, run: Run) -> int:
    """Shows the data that could not be verified, and the notes that were not processed."""
    print(show_missing_data(options.run, run), end="")
    return 0


def _show_run(run_id: int, run: Run) -> None:
    """Shows how many notes were evaluated and which were not, but no result of a patient."""
    evaluated, unprocessed = len(run.evaluations), len(run.unprocessed)
    print(
        f"Corrida {run_id}, {name_evaluator(run.evaluator, run.verification)}: "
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
            f"  {saved.run_id}  {name_evaluator(saved.evaluator, saved.verification)}  "
            f"{saved.note_count} {'nota' if saved.note_count == 1 else 'notas'}  "
            f"{saved.started_at:%Y-%m-%d %H:%M}  {saved.source_file}",
            file=sys.stderr,
        )
    return exit_code


def _report_failure(code: str, exit_code: int = FAILED, advice: str | None = None) -> int:
    """Shows the code of a failure, and what to do about it. Returns the exit code."""
    # In a single file, the errors would otherwise go before what was already shown.
    with suppress(OSError):
        sys.stdout.flush()
    print(f"Error: {code}", file=sys.stderr)
    if advice:
        print(advice, file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
