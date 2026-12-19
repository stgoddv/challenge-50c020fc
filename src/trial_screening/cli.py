"""The command line: receives an order, calls a flow and shows what it returns. It has no rules."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from trial_screening.domain import Evaluator, Run
from trial_screening.notes.reading import (
    NoteFileError,
    NoteSelection,
    read_official_notes,
    read_own_notes,
)
from trial_screening.screening import PrivacyCount, count_personal_data, run_screening
from trial_screening.storage import StorageError

# From the root of the project, where the command is run.
OFFICIAL_NOTES = Path("data/official/notas_clinicas.csv")
OFFICIAL_LABELS = Path("data/official/etiquetas.csv")
DATABASE = Path("output/results.db")

# What a shell expects from a command stopped with Ctrl+C.
INTERRUPTED = 130

EVALUATOR_NAMES = {Evaluator.KEYWORD_RULE: "la regla simple"}


class ArgumentParser(argparse.ArgumentParser):
    """A parser that never repeats what it received, because it may be personal data."""

    def error(self, message: str) -> NoReturn:
        """Stops with a fixed code and how to use the command, without the original message."""
        self.exit(2, f"Error: invalid_arguments\n{self.format_usage()}")


def main(arguments: Sequence[str] | None = None) -> int:
    """Runs the command and returns its exit code."""
    options = _build_parser().parse_args(arguments)
    try:
        _evaluate(options)
    except (NoteFileError, StorageError) as error:
        return _report_failure(str(error))
    except Exception:
        # The message is dropped because it may repeat a note.
        return _report_failure("internal_error")
    except KeyboardInterrupt:
        return _report_failure("interrupted", INTERRUPTED)
    return 0


def _build_parser() -> ArgumentParser:
    """Defines the command. Nothing has a default, so that an oversight is an error."""
    parser = ArgumentParser(prog="trial-screening")
    commands = parser.add_subparsers(required=True)
    evaluate = commands.add_parser("evaluate", help="evalúa un grupo de notas y guarda la corrida")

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
    return parser


def _evaluate(options: argparse.Namespace) -> None:
    """Reads the chosen notes, and evaluates them or only counts their personal data."""
    if options.own_notes is None:
        source = OFFICIAL_NOTES
        batch = read_official_notes(source, OFFICIAL_LABELS, options.notes)
    else:
        source = options.own_notes
        batch = read_own_notes(source)

    if options.count_only:
        _show_count(count_personal_data(batch))
    else:
        _show_run(*run_screening(batch, source, options.evaluator, DATABASE))


def _show_run(run_id: int, run: Run) -> None:
    """Shows how many notes were evaluated and which were not, but no result of a patient."""
    evaluated, unprocessed = len(run.evaluations), len(run.unprocessed)
    print(
        f"Corrida {run_id}, con {EVALUATOR_NAMES[run.evaluator]}: "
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


def _report_failure(code: str, exit_code: int = 1) -> int:
    """Shows the code of a failure, without its details, and returns the exit code."""
    print(f"Error: {code}", file=sys.stderr)
    return exit_code
