"""Checks how the expected answers are read. They are invented, except in the last tests."""

import csv
import io
import traceback
from collections import Counter
from pathlib import Path

import pytest

from trial_screening.domain import Criterion, Outcome, Value
from trial_screening.eligibility import decide
from trial_screening.measurement.answers import (
    ExpectedAnswer,
    read_csv_answers,
    read_own_answers,
)
from trial_screening.notes.reading import (
    NoteFileError,
    NoteFileProblem,
    NoteSelection,
    read_official_notes,
)

DATA = Path(__file__).parent.parent / "data"
OFFICIAL_LABELS = DATA / "official" / "etiquetas.csv"
UNLABELED_ANSWERS = DATA / "expected" / "unlabeled-notes.csv"
ADJUSTMENT_NOTES = DATA / "trap-cases" / "adjustment-notes.toml"

PERSONAL_DATA = "Rosa Soto"
CANDIDATE_WORDS = {
    "resultado": "candidato",
    "edad": "cumple",
    "diagnostico": "cumple",
    "hba1c": "cumple",
    "embarazo": "no_aplica",
    "renal": "no_cumple",
    "insulina": "no_cumple",
    "otro_estudio": "no_cumple",
}
CANDIDATE_VALUES = {
    Criterion.AGE: Value.MET,
    Criterion.DIAGNOSIS: Value.MET,
    Criterion.HBA1C: Value.MET,
    Criterion.PREGNANCY: Value.NOT_APPLICABLE,
    Criterion.RENAL: Value.NOT_MET,
    Criterion.INSULIN: Value.NOT_MET,
    Criterion.OTHER_STUDY: Value.NOT_MET,
}


def to_csv(*rows):
    """Writes the rows as a CSV file, with the columns in the order of the first one."""
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def to_toml(*rows):
    """Writes the rows as notes of our own."""
    lines = []
    for number, row in enumerate(rows, start=801):
        lines += ["[[note]]", f'nota_id = "{row["nota_id"]}"', f'paciente_id = "PAC-{number}"']
        lines += ["[note.expected]"]
        lines += [f'{name} = "{word}"' for name, word in row.items() if name != "nota_id"]
    return "\n".join(lines)


READERS = {"csv": (read_csv_answers, to_csv), "toml": (read_own_answers, to_toml)}


@pytest.fixture(params=READERS)
def read(request, tmp_path):
    """Writes the rows in each of the two formats, and reads them back."""
    read_answers, to_text = READERS[request.param]

    def read_rows(*rows):
        path = tmp_path / f"answers.{request.param}"
        path.write_bytes(to_text(*rows).encode())
        return read_answers(path)

    return read_rows


@pytest.fixture
def read_text(tmp_path):
    """Reads a content that no writer would produce."""

    def read_content(read_answers, content):
        path = tmp_path / "answers"
        path.write_bytes(content.encode())
        return read_answers(path)

    return read_content


def words(note_id="NOTA-101", **changes):
    """The official words of a candidate, with some of them replaced."""
    return {"nota_id": note_id, **CANDIDATE_WORDS, **changes}


def without(row, column):
    return {name: word for name, word in row.items() if name != column}


def test_the_official_words_become_our_values(read):
    expected = ExpectedAnswer(Outcome.CANDIDATE, CANDIDATE_VALUES)
    assert read(words()) == {"NOTA-101": expected}


@pytest.mark.parametrize(
    ("column", "word", "criterion", "value"),
    [
        ("edad", "no_cumple", Criterion.AGE, Value.NOT_MET),
        ("diagnostico", "sin_info", Criterion.DIAGNOSIS, Value.UNKNOWN),
        ("hba1c", "no_cumple", Criterion.HBA1C, Value.NOT_MET),
        ("embarazo", "cumple", Criterion.PREGNANCY, Value.MET),
        ("renal", "sin_info", Criterion.RENAL, Value.UNKNOWN),
        ("insulina", "cumple", Criterion.INSULIN, Value.MET),
        ("otro_estudio", "cumple", Criterion.OTHER_STUDY, Value.MET),
    ],
)
def test_each_column_reaches_its_criterion_in_any_order(read, column, word, criterion, value):
    in_another_order = dict(reversed(words(**{column: word}).items()))
    answer = read(in_another_order)["NOTA-101"]
    assert answer.values == {**CANDIDATE_VALUES, criterion: value}


@pytest.mark.parametrize(
    ("word", "outcome"),
    [
        ("candidato", Outcome.CANDIDATE),
        ("no_candidato", Outcome.NOT_CANDIDATE),
        ("revisar", Outcome.REVIEW),
    ],
)
def test_the_outcome_is_the_written_one_even_if_the_values_say_another(read, word, outcome):
    assert read(words(resultado=word))["NOTA-101"].outcome is outcome


def test_each_note_keeps_its_own_answer(read):
    answers = read(words("NOTA-101"), words("NOTA-102", resultado="revisar", hba1c="sin_info"))
    assert list(answers) == ["NOTA-101", "NOTA-102"]
    assert answers["NOTA-101"].outcome is Outcome.CANDIDATE
    assert answers["NOTA-102"].outcome is Outcome.REVIEW


@pytest.mark.parametrize(
    "row",
    [
        pytest.param(without(words(), "resultado"), id="no outcome"),
        pytest.param(without(words(), "renal"), id="no criterion"),
        pytest.param(words(edad="Cumple"), id="capital letter"),
        pytest.param(words(edad=""), id="empty value"),
        pytest.param(words(resultado=""), id="empty outcome"),
        pytest.param(words(resultado="cumple"), id="value as outcome"),
        pytest.param(words(edad="candidato"), id="outcome as value"),
        pytest.param(words(renal="no_aplica"), id="not applicable outside pregnancy"),
        pytest.param(words(note_id=""), id="empty note id"),
        pytest.param(words(note_id=PERSONAL_DATA), id="personal data as note id"),
        pytest.param(words(insulina=PERSONAL_DATA), id="personal data"),
    ],
)
def test_an_answer_that_cannot_be_trusted_stops_the_reading(read, row):
    with pytest.raises(NoteFileError) as error:
        read(row)
    assert error.value.problem is NoteFileProblem.INVALID_ANSWER
    assert str(error.value) == "invalid_answer"
    assert PERSONAL_DATA not in "".join(traceback.format_exception(error.value))


def test_a_repeated_note_stops_the_reading(read):
    with pytest.raises(NoteFileError) as error:
        read(words(), words(resultado="revisar"))
    assert error.value.problem is NoteFileProblem.REPEATED_NOTE


@pytest.mark.parametrize("extra", [",cumple", None], ids=["one more", "one less"])
def test_a_row_with_the_wrong_number_of_values_stops_the_reading(read_text, extra):
    content = to_csv(words()).rstrip("\n")
    content = content + extra if extra else content.rpartition(",")[0]
    with pytest.raises(NoteFileError) as error:
        read_text(read_csv_answers, content)
    assert error.value.problem is NoteFileProblem.INVALID_ANSWER


@pytest.mark.parametrize(
    "content",
    [
        pytest.param('[[note]]\nnota_id = "CASO-001"', id="no answer"),
        pytest.param('[[note]]\nnota_id = "CASO-001"\nexpected = "candidato"', id="one word"),
        pytest.param(to_toml(words()).replace('edad = "cumple"', "edad = [1]"), id="a list"),
        pytest.param(to_toml(words()).replace('"NOTA-101"', "[1]"), id="note id as a list"),
        pytest.param(to_toml(words()).replace("nota_id", "nota"), id="no note id"),
    ],
)
def test_a_case_of_our_own_without_a_whole_answer_stops_the_reading(read_text, content):
    with pytest.raises(NoteFileError) as error:
        read_text(read_own_answers, content)
    assert error.value.problem is NoteFileProblem.INVALID_ANSWER


# The answers we wrote. A failure shows note ids and counts, never the text of a note.


def count_outcomes(answers):
    return Counter(answer.outcome for answer in answers.values())


def test_the_unlabeled_answers_are_those_of_the_unlabeled_notes():
    official = DATA / "official"
    batch = read_official_notes(
        official / "notas_clinicas.csv", official / "etiquetas.csv", NoteSelection.UNLABELED
    )
    note_ids = [note.note_id for note in batch.notes]
    answers = read_csv_answers(UNLABELED_ANSWERS)
    assert len(answers) == 30
    assert list(answers) == note_ids


def test_the_unlabeled_answers_have_the_expected_outcomes():
    assert count_outcomes(read_csv_answers(UNLABELED_ANSWERS)) == {
        Outcome.CANDIDATE: 10,
        Outcome.NOT_CANDIDATE: 14,
        Outcome.REVIEW: 6,
    }


def count_without_showing(path):
    """Returns how many answers have each outcome, or why they cannot be read.

    Nobody sees the official answers before measuring, and pytest shows the values of a failure.
    """
    try:
        counts = count_outcomes(read_csv_answers(path))
    except NoteFileError as error:
        return str(error)
    except Exception as error:
        return type(error).__name__
    return [counts[outcome] for outcome in Outcome]


def test_ca1_the_official_answers_are_30_with_the_published_outcomes():
    assert count_without_showing(OFFICIAL_LABELS) == [10, 14, 6]


def test_d123_a_problem_with_the_official_answers_would_show_only_its_code(tmp_path):
    path = tmp_path / "answers.csv"
    path.write_text(to_csv(words(edad=PERSONAL_DATA)), encoding="utf-8")
    assert count_without_showing(path) == "invalid_answer"


@pytest.mark.parametrize(
    ("read_answers", "path", "count"),
    [(read_csv_answers, UNLABELED_ANSWERS, 30), (read_own_answers, ADJUSTMENT_NOTES, 14)],
    ids=["unlabeled", "adjustment"],
)
def test_r4_our_answers_follow_from_their_seven_values(read_answers, path, count):
    answers = read_answers(path)
    assert len(answers) == count
    assert [
        note_id for note_id, answer in answers.items() if decide(answer.values) != answer.outcome
    ] == []
