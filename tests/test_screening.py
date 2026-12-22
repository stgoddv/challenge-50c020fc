"""Checks the whole flow with the keyword rule: what it saves, what it sets apart and what it hides.

With the official file only counts are compared, so that a failure does not show a note.
"""

import re
import sqlite3
import tomllib
from collections import Counter
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from eligibility_cases import CANDIDATE
from trial_screening.domain import (
    Criterion,
    Evaluator,
    InsulinUse,
    Note,
    Outcome,
    Quote,
    Reading,
    Readings,
    Sex,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
)
from trial_screening.notes.reading import (
    NoteBatch,
    NoteSelection,
    compute_fingerprint,
    read_official_notes,
    read_own_notes,
)
from trial_screening.privacy.text import Marker
from trial_screening.screening import (
    PrivacyCount,
    compute_version,
    count_personal_data,
    run_screening,
)
from trial_screening.storage import StorageError, load_run

DATA = Path(__file__).parent.parent / "data"
DEMANDING_PATH = DATA / "trap-cases" / "demanding-notes.toml"
# The first group of the demanding notes: the pairs that the keyword rule was checked against.
ADJUSTMENT_IDS = frozenset(f"CASO-{number:03d}" for number in range(1, 15))
PERSONAL_DATA = "Rosa Soto"
MINIMUM_PART_LENGTH = 3

OUTCOMES = {
    "candidato": Outcome.CANDIDATE,
    "no_candidato": Outcome.NOT_CANDIDATE,
    "revisar": Outcome.REVIEW,
}
VALUES = {
    "cumple": Value.MET,
    "no_cumple": Value.NOT_MET,
    "sin_info": Value.UNKNOWN,
    "no_aplica": Value.NOT_APPLICABLE,
}
CRITERIA = {
    "edad": Criterion.AGE,
    "diagnostico": Criterion.DIAGNOSIS,
    "hba1c": Criterion.HBA1C,
    "embarazo": Criterion.PREGNANCY,
    "renal": Criterion.RENAL,
    "insulina": Criterion.INSULIN,
    "otro_estudio": Criterion.OTHER_STUDY,
}


@pytest.fixture
def database(tmp_path):
    return tmp_path / "results.db"


@pytest.fixture
def screen(database):
    """Evaluates a group of notes with the keyword rule, and returns the run as it was saved."""

    def screen_batch(batch, source=DEMANDING_PATH):
        run_id, run = run_screening(batch, source, Evaluator.KEYWORD_RULE, database)
        assert load_run(database, run_id) == run
        return run

    return screen_batch


@pytest.fixture
def replace_rule(monkeypatch):
    """Puts another function in the place of the keyword rule."""
    return lambda find_facts: monkeypatch.setattr(
        "trial_screening.keyword_rule.find_facts", find_facts
    )


def read_unlabeled():
    official = DATA / "official"
    return read_official_notes(
        official / "notas_clinicas.csv", official / "etiquetas.csv", NoteSelection.UNLABELED
    )


def read_adjustment():
    batch = read_own_notes(DEMANDING_PATH)
    return replace(
        batch, notes=tuple(each for each in batch.notes if each.note_id in ADJUSTMENT_IDS)
    )


def invent_note(text, row_number=1):
    """A note with invented codes, all of them different."""
    return Note(
        row_number,
        f"NOTA-10{row_number}",
        f"PAC-80{row_number}",
        Sex.FEMALE,
        f"MED-4{row_number}",
        text,
    )


def batch_of(*texts):
    """A group of invented notes, numbered from 1."""
    return NoteBatch(tuple(invent_note(text, row) for row, text in enumerate(texts, start=1)), ())


def dump(database):
    """Returns everything the database holds, as text."""
    with closing(sqlite3.connect(database)) as connection:
        return "\n".join(connection.iterdump())


def get_answers(evaluation):
    """Returns the outcome and the seven values, with the names of the expected answers."""
    values = {each.criterion: each.value for each in evaluation.criteria}
    return {
        "resultado": evaluation.outcome,
        **{name: values[criterion] for name, criterion in CRITERIA.items()},
    }


def find_evaluation(run, note_id):
    return next(each.evaluation for each in run.evaluations if each.note_id == note_id)


def get_criterion(evaluation, criterion):
    return next(each for each in evaluation.criteria if each.criterion is criterion)


# The two groups of notes to develop with


def test_the_unlabeled_notes_are_evaluated_without_losing_any(screen):
    run = screen(read_unlabeled())
    outcomes = Counter(each.evaluation.outcome for each in run.evaluations)
    assert (len(run.evaluations), len(run.unprocessed)) == (30, 0)
    assert outcomes == {Outcome.CANDIDATE: 10, Outcome.NOT_CANDIDATE: 14, Outcome.REVIEW: 6}


def test_the_rule_misses_only_the_insulin_that_the_patient_does_not_use_today(screen):
    """Compares the whole set of differences, so any change in what the rule reads is noticed."""
    run = screen(read_adjustment())
    notes = tomllib.loads(DEMANDING_PATH.read_text(encoding="utf-8"))["note"]
    cases = [each for each in notes if each["nota_id"] in ADJUSTMENT_IDS]
    differences = {
        (case["nota_id"], name)
        for case in cases
        for name, answer in get_answers(find_evaluation(run, case["nota_id"])).items()
        if answer is not (OUTCOMES | VALUES)[case["expected"][name]]
    }
    assert len(run.evaluations) == 14
    assert differences == {
        ("CASO-004", "insulina"),
        ("CASO-004", "resultado"),
        ("CASO-011", "insulina"),
        ("CASO-011", "resultado"),
    }


def test_ca4_a_note_without_hba1c_is_left_to_review(screen):
    evaluation = find_evaluation(screen(read_adjustment()), "CASO-006")
    hba1c = get_criterion(evaluation, Criterion.HBA1C)
    assert (hba1c.value, hba1c.unknown_reason) == (Value.UNKNOWN, UnknownReason.MISSING)
    assert evaluation.outcome is Outcome.REVIEW


def test_ca5_a_use_of_insulin_discards_with_its_phrase(screen):
    evaluation = find_evaluation(screen(read_adjustment()), "CASO-013")
    insulin = get_criterion(evaluation, Criterion.INSULIN)
    assert insulin.value is Value.MET
    assert insulin.quotes == (Quote("insulina", "Usa insulina NPH antes de dormir."),)
    assert evaluation.outcome is Outcome.NOT_CANDIDATE


@pytest.mark.parametrize("read", [read_unlabeled, read_adjustment])
def test_ca2_every_saved_quote_is_in_its_note_and_has_no_marker(screen, read):
    batch = read()
    text_by_id = {note.note_id: note.text for note in batch.notes}
    quotes = [
        (each.note_id, text)
        for each in screen(batch).evaluations
        for criterion in each.evaluation.criteria
        for quote in criterion.quotes
        for text in (quote.fragment, quote.full_sentence)
        if text is not None
    ]
    wrong = [
        note_id
        for note_id, text in quotes
        if text not in text_by_id[note_id] or any(marker in text for marker in Marker)
    ]
    assert quotes
    assert wrong == []


def find_contact_words(text):
    """Returns the names, numbers and e-mails of the contact block, without labels or short parts.

    The 9 of a phone written with spaces is also in any saved text.
    """
    block = re.search(r"Datos de contacto:(.*)", text, re.DOTALL)
    if block is None:
        return set()
    words = {word.strip(".,;:()") for word in block[1].split()}
    labels = {"Teléfono", "Fono", "Celular", "Correo", "RUT", "Nombre"}
    data = {word for word in words if re.search(r"[A-ZÁÉÍÓÚÑ\d@]", word)}
    return {word for word in data - labels if len(word) >= MINIMUM_PART_LENGTH}


def test_ca3_the_contact_data_of_the_unlabeled_notes_is_not_saved(screen, database):
    batch = read_unlabeled()
    words_by_note = [words for note in batch.notes if (words := find_contact_words(note.text))]
    screen(batch)
    saved = dump(database)
    leaks = sum(word in saved for words in words_by_note for word in words)
    assert min(map(len, words_by_note)) >= 2
    assert (len(words_by_note), leaks) == (5, 0)


def test_ca3_the_names_of_the_adjustment_notes_are_not_saved(screen, database):
    batch = read_adjustment()
    assert sum(PERSONAL_DATA in note.text for note in batch.notes) == 2
    screen(batch)
    saved = dump(database)
    assert "Rosa" not in saved
    assert "Soto" not in saved


# One result for each note


def test_d6_each_row_ends_evaluated_or_unprocessed_and_never_both(screen):
    set_apart = UnprocessedNote(3, None, UnprocessedReason.MALFORMED_ROW)
    good, blocked = batch_of("Usa insulina.", "Glicemia +56 mg/dL.").notes
    run = screen(NoteBatch((good, blocked), (set_apart,)))
    assert [(each.note_id, each.patient_id, each.doctor_id) for each in run.evaluations] == [
        ("NOTA-101", "PAC-801", "MED-41")
    ]
    assert run.unprocessed == (
        set_apart,
        UnprocessedNote(2, "NOTA-102", UnprocessedReason.POSSIBLE_PERSONAL_DATA),
    )


def test_d6_an_error_in_a_note_does_not_stop_the_others(screen, replace_rule):
    def fail_in_one(text, sex):
        if "insulina" in text.text:
            raise RuntimeError(f"cannot read {PERSONAL_DATA}")
        return CANDIDATE

    replace_rule(fail_in_one)
    texts = [quote.full_sentence for quote in collect_quotes(CANDIDATE)]
    readable = " ".join(text for text in texts if "insulina" not in text)
    run = screen(batch_of("Usa insulina.", readable))
    assert [each.note_id for each in run.evaluations] == ["NOTA-102"]
    assert run.unprocessed == (UnprocessedNote(1, "NOTA-101", UnprocessedReason.INTERNAL_ERROR),)


def collect_quotes(facts):
    """Returns the quotes of the base candidate, one for each criterion."""
    return [getattr(facts, criterion).mentions[0].quotes[0] for criterion in Criterion]


def test_r3_a_quote_that_is_not_in_the_note_leaves_its_criterion_unverified(screen, replace_rule):
    replace_rule(lambda text, sex: CANDIDATE)
    evaluation = screen(batch_of("HbA1c 8,4 %.")).evaluations[0].evaluation
    assert get_criterion(evaluation, Criterion.HBA1C).value is Value.MET
    assert get_criterion(evaluation, Criterion.INSULIN).unknown_reason is UnknownReason.UNVERIFIED
    assert evaluation.icd10_code is None


@pytest.mark.parametrize(
    "quote",
    [
        Quote(f"{PERSONAL_DATA} usa insulina", None),
        Quote("insulina", f"La paciente {PERSONAL_DATA} usa insulina."),
    ],
    ids=["fragment", "sentence"],
)
def test_d48_a_quote_with_personal_data_leaves_the_note_unprocessed(
    screen, replace_rule, database, quote
):
    def quote_the_original(text, sex):
        insulin = Readings((Reading(InsulinUse.USES, (quote,)),))
        return replace(CANDIDATE, insulin=insulin)

    replace_rule(quote_the_original)
    run = screen(batch_of(f"La paciente {PERSONAL_DATA} usa insulina."))
    assert run.evaluations == ()
    assert run.unprocessed == (
        UnprocessedNote(1, "NOTA-101", UnprocessedReason.POSSIBLE_PERSONAL_DATA),
    )
    assert "Rosa" not in dump(database)


def test_a_run_that_cannot_be_saved_is_an_error(tmp_path):
    with pytest.raises(StorageError):
        run_screening(batch_of("Usa insulina."), Path("x"), Evaluator.KEYWORD_RULE, tmp_path)


# What identifies a run


@pytest.mark.parametrize(
    ("source", "saved"),
    [
        ("data/own.toml", "data/own.toml"),
        ("project/data/own.toml", "data/own.toml"),
        ("elsewhere/own.toml", "own.toml"),
    ],
)
def test_d23_the_source_never_shows_a_folder_outside_the_project(
    screen, tmp_path, monkeypatch, source, saved
):
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)
    path = Path(source) if source == saved else tmp_path / source
    assert screen(batch_of("Usa insulina."), path).source_file == saved


def test_d68_the_version_changes_with_any_file_of_the_package(tmp_path):
    (tmp_path / "rules.py").write_text("a", encoding="utf-8")
    original = compute_version(tmp_path)
    compiled = tmp_path / "__pycache__"
    compiled.mkdir()
    (compiled / "rules.cpython-312.pyc").write_bytes(b"compiled")
    assert compute_version(tmp_path) == original

    (tmp_path / "rules.py").write_text("b", encoding="utf-8")
    changed = compute_version(tmp_path)
    (tmp_path / "instructions.txt").write_text("", encoding="utf-8")
    assert len({original, changed, compute_version(tmp_path)}) == 3


def test_a_run_keeps_the_fingerprint_of_the_notes_it_read(screen):
    one, other = batch_of("Usa insulina."), batch_of("Sin insulina.")
    fingerprint = screen(one).notes_fingerprint
    assert fingerprint == compute_fingerprint({note.note_id: note.text for note in one.notes})
    assert screen(other).notes_fingerprint != fingerprint


# The count of personal data


def test_the_count_of_the_unlabeled_notes():
    assert count_personal_data(read_unlabeled()) == PrivacyCount(
        read=30, set_apart=0, with_hidden_data=5, blocked=0
    )


def test_the_count_tells_what_was_hidden_from_what_is_blocked():
    notes = batch_of(
        "Usa insulina.",
        f"La paciente {PERSONAL_DATA} usa insulina.",
        "Escribir a rosa@example.com.",
        "Glicemia +56 mg/dL.",
    ).notes
    set_apart = UnprocessedNote(5, None, UnprocessedReason.MALFORMED_ROW)
    assert count_personal_data(NoteBatch(notes, (set_apart,))) == PrivacyCount(
        read=4, set_apart=1, with_hidden_data=2, blocked=1
    )


def test_the_count_does_not_obtain_the_facts(replace_rule):
    def fail(text, sex):
        raise AssertionError("the count must stop before this step")

    replace_rule(fail)
    assert count_personal_data(batch_of("Usa insulina.")).read == 1
