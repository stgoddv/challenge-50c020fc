"""Runs the steps that evaluate a group of notes, and saves the results as a run."""

from collections.abc import Callable, Iterable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256
from pathlib import Path

from trial_screening import keyword_rule
from trial_screening.assistant import claude, ollama, second_round
from trial_screening.assistant.claims import read_claims
from trial_screening.assistant.facts import UnansweredError, read_exchange
from trial_screening.assistant.recording import (
    AskModel,
    Exchange,
    Recording,
    RecordingError,
    RecordingProblem,
    SecondExchange,
    SecondRound,
    ask_with_retries,
    find_exchange,
    load_recording,
    save_recording,
)
from trial_screening.assistant.verification import verify
from trial_screening.domain import (
    Criterion,
    Evaluation,
    Evaluator,
    Note,
    NoteEvaluation,
    NoteFacts,
    Run,
    Sex,
    UnprocessedNote,
    UnprocessedReason,
    Verification,
)
from trial_screening.eligibility import add_unless_discarding, evaluate, find_unverified
from trial_screening.notes.quotes import keep_literal_quotes
from trial_screening.notes.reading import NoteBatch, compute_fingerprint
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import (
    AuthorizedText,
    PossiblePersonalDataError,
    find_personal_data,
)
from trial_screening.privacy.text import Marker
from trial_screening.storage import save_run

type FactFinder = Callable[[AuthorizedText, Sex], NoteFacts]
# Receives how many notes are done, and how many there are.
type ReportProgress = Callable[[int, int], None]


@dataclass(frozen=True)
class PrivacyCount:
    """What hiding and reviewing found, in number of notes."""

    read: int
    set_apart: int
    with_hidden_data: int
    blocked: int


def record_answers(
    batch: NoteBatch,
    ask: AskModel,
    model: str,
    fingerprint: str,
    folder: Path,
    report_progress: ReportProgress | None = None,
    *,
    verification: Verification = Verification.CODE,
    first_round: Path | None = None,
) -> Path:
    """Asks the model about every note, and returns the new file with what was sent and answered.

    With the recording of a first round, it takes those answers and asks only the second one. If the
    recording already has it, there is nothing to ask and no new file.
    """
    texts = _authorize_texts(batch)
    recorded = first_round and _load_first_round(first_round, model, fingerprint, texts)
    if recorded and _has_second_round(recorded, batch, texts):
        return first_round
    exchanges: list[Exchange] = []
    second_exchanges: list[SecondExchange] = []
    for position, note in enumerate(batch.notes, start=1):
        text = texts.get(note.note_id)
        if text is not None:
            if recorded:
                exchange = find_exchange(recorded, note.note_id, text)
            else:
                exchange = ask_with_retries(ask, note.note_id, text)
            exchanges.append(exchange)
            if verification is Verification.SECOND_ROUND:
                second_exchanges += (
                    second_round.ask_again(ask, note.note_id, text, criterion)
                    for criterion in _choose_questions(exchange, text, note.sex)
                )
        if report_progress:
            report_progress(position, len(batch.notes))
    path = folder / f"{datetime.now(UTC):%Y%m%d-%H%M%S}.json"
    asked_again = None
    if verification is Verification.SECOND_ROUND:
        asked_again = SecondRound(second_round.compute_fingerprint(), tuple(second_exchanges))
    save_recording(path, Recording(model, fingerprint, tuple(exchanges), asked_again))
    return path


def run_screening(
    batch: NoteBatch,
    source: Path,
    evaluator: Evaluator,
    database: Path,
    recording_file: Path | None = None,
    verification: Verification = Verification.CODE,
) -> tuple[int, Run]:
    """Evaluates every note, saves the run and returns it with its number.

    The assistant reads the answers of the model from a recording, also right after asking. How they
    are verified matters only to it.
    """
    started_at, version = datetime.now(UTC), compute_version(Path(__file__).parent)
    recording = None
    if recording_file is not None:
        recording = load_recording(recording_file, _list_fingerprints())
        if verification is Verification.SECOND_ROUND and not second_round.is_current(recording):
            raise RecordingError(RecordingProblem.NO_SECOND_ROUND)
    results = [
        _process_note(note, _choose_finder(recording, note.note_id, verification))
        for note in batch.notes
    ]
    failed = tuple(result for result in results if isinstance(result, UnprocessedNote))
    run = Run(
        evaluator=evaluator,
        source_file=_describe_path(source),
        notes_fingerprint=compute_fingerprint({note.note_id: note.text for note in batch.notes}),
        started_at=started_at,
        version=version,
        evaluations=tuple(result for result in results if isinstance(result, NoteEvaluation)),
        unprocessed=batch.unprocessed + failed,
        model=recording and recording.model,
        recording_file=recording_file and _describe_path(recording_file),
        verification=verification if recording else None,
    )
    return save_run(database, run), run


def count_personal_data(batch: NoteBatch) -> PrivacyCount:
    """Hides and reviews every note, and stops there: no fact is obtained and nothing is saved."""
    redacted = [redact(note.text) for note in batch.notes]
    return PrivacyCount(
        read=len(batch.notes),
        set_apart=len(batch.unprocessed),
        with_hidden_data=sum(any(marker in each.text for marker in Marker) for each in redacted),
        blocked=sum(bool(find_personal_data(each.text, each.hidden_names)) for each in redacted),
    )


def compute_version(package: Path) -> str:
    """Returns a fingerprint that changes with any file of the package, except the compiled ones."""
    files = {
        path.relative_to(package).as_posix(): path
        for path in package.rglob("*")
        if path.is_file() and path.suffix != ".pyc"
    }
    contents = [f"{name} {sha256(files[name].read_bytes()).hexdigest()}" for name in sorted(files)]
    return sha256("\n".join(contents).encode()).hexdigest()


def find_facts(
    recording: Recording,
    note_id: str,
    verification: Verification,
    text: AuthorizedText,
    sex: Sex,
) -> NoteFacts:
    """Returns the facts of a note that are accepted from the answers of the model."""
    first = read_exchange(find_exchange(recording, note_id, text))
    if verification is Verification.NONE:
        return read_claims(first, text, sex)
    facts = verify(first, text, sex)
    if verification is Verification.CODE:
        return facts
    unverified = find_unverified(facts)
    repeated = second_round.find_repeated(recording, note_id, text, first, unverified)
    return add_unless_discarding(facts, repeated)


def _list_fingerprints() -> set[str]:
    """Returns the fingerprint of what each model is asked today."""
    return {ollama.compute_fingerprint(), claude.compute_fingerprint()}


def _authorize_texts(batch: NoteBatch) -> dict[str, AuthorizedText]:
    """Returns the text of each note that can be sent, by note id."""
    texts = {}
    for note in batch.notes:
        # What fails here fails again when it is evaluated, and there the reason is kept.
        with suppress(Exception):
            texts[note.note_id] = AuthorizedText(redact(note.text))
    return texts


def _load_first_round(
    path: Path, model: str, fingerprint: str, texts: Mapping[str, AuthorizedText]
) -> Recording:
    """Reads the answers that a second round completes: of the same model, and about every text."""
    recording = load_recording(path, _list_fingerprints())
    if (recording.model, recording.fingerprint) != (model, fingerprint):
        raise RecordingError(RecordingProblem.OTHER_MODEL)
    for note_id, text in texts.items():
        find_exchange(recording, note_id, text)
    return recording


def _has_second_round(
    recording: Recording, batch: NoteBatch, texts: Mapping[str, AuthorizedText]
) -> bool:
    """Tells whether a recording already has every question that would be asked again today."""
    if not second_round.is_current(recording):
        return False
    asked = {(each.note_id, each.criterion) for each in recording.second_round.exchanges}
    return all(
        (note.note_id, criterion) in asked
        for note in batch.notes
        if note.note_id in texts
        for criterion in _choose_questions(
            find_exchange(recording, note.note_id, texts[note.note_id]),
            texts[note.note_id],
            note.sex,
        )
    )


def _choose_questions(exchange: Exchange, text: AuthorizedText, sex: Sex) -> Iterable[Criterion]:
    """Returns the criteria to ask again about a note, the same ones that evaluating looks for."""
    try:
        first = read_exchange(exchange)
        unverified = find_unverified(verify(first, text, sex))
        return second_round.choose_criteria(first, text, unverified)
    except Exception:
        # It fails again when it is evaluated, and there the reason is kept.
        return ()


def _choose_finder(
    recording: Recording | None, note_id: str, verification: Verification
) -> FactFinder:
    """Returns what obtains the facts of a note. Only the assistant has a recording."""
    if recording is None:
        return keyword_rule.find_facts
    return partial(find_facts, recording, note_id, verification)


def _describe_path(file: Path) -> str:
    """Returns the path inside the current folder, or only the name if it is outside."""
    path, project = file.resolve(), Path.cwd().resolve()
    # A whole path would show the user name of the computer.
    return path.relative_to(project).as_posix() if path.is_relative_to(project) else path.name


def _process_note(note: Note, find_facts: FactFinder) -> NoteEvaluation | UnprocessedNote:
    """Returns the evaluation of a note, or why it has none. Its faults never stop the others."""
    try:
        evaluation = _evaluate_note(note, find_facts)
    except PossiblePersonalDataError:
        reason = UnprocessedReason.POSSIBLE_PERSONAL_DATA
        return UnprocessedNote(note.row_number, note.note_id, reason)
    except UnansweredError as error:
        return UnprocessedNote(note.row_number, note.note_id, error.reason)
    except RecordingError:
        # It is the wrong file, not a fault of the note: leaving it out would change the figures.
        raise
    except Exception:
        # The message is dropped because it may repeat the note.
        return UnprocessedNote(note.row_number, note.note_id, UnprocessedReason.INTERNAL_ERROR)
    return NoteEvaluation(note.note_id, note.patient_id, note.doctor_id, evaluation)


def _evaluate_note(note: Note, find_facts: FactFinder) -> Evaluation:
    """Takes a note through every step, from hiding its personal data to its outcome."""
    redacted = redact(note.text)
    facts = find_facts(AuthorizedText(redacted), note.sex)
    evaluation = evaluate(keep_literal_quotes(facts, note.text))
    _review_quotes(evaluation, redacted.hidden_names)
    return evaluation


def _review_quotes(evaluation: Evaluation, hidden_names: frozenset[str]) -> None:
    """Raises PossiblePersonalDataError if a quote to be saved may have personal data."""
    for criterion in evaluation.criteria:
        for quote in criterion.quotes:
            for text in (quote.fragment, quote.full_sentence or ""):
                kinds = find_personal_data(text, hidden_names)
                if kinds:
                    raise PossiblePersonalDataError(kinds)
