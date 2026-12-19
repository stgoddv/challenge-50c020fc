"""Checks how notes are read and selected. The notes are invented, except in the last tests."""

import csv
import hashlib
import io
import traceback
from pathlib import Path

import pytest

from trial_screening.domain import Note, Sex, UnprocessedNote, UnprocessedReason
from trial_screening.notes.reading import (
    SEX_BY_CODE,
    NoteFileError,
    NoteFileProblem,
    NoteSelection,
    compute_fingerprint,
    read_official_notes,
    read_own_notes,
)
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import find_personal_data

OFFICIAL_DATA = Path(__file__).parent.parent / "data" / "official"
COLUMNS = (
    "nota_id",
    "paciente_id",
    "tipo_identificador",
    "sexo_biologico_codigo",
    "medico_id",
    "texto",
)
FIRST = ("NOTA-101", "PAC-901", "7", "2", "MED-01", "Paciente mujer de 58 años.")
SECOND = ("NOTA-102", "PAC-902", "7", "1", "MED-02", "Paciente hombre de 61 años.")
LABELED = ("NOTA-103", "PAC-903", "7", "1", "MED-03", "Paciente hombre de 70 años.")
LABELS = "nota_id,resultado\nNOTA-103,candidato\n"
PERSONAL_DATA = "Rosa Soto"


def to_csv(*rows, columns=COLUMNS):
    """Writes the rows as a CSV file would hold them."""
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerows([columns, *rows])
    return output.getvalue()


@pytest.fixture
def read(tmp_path):
    """Reads invented official notes from their CSV content."""

    def read_content(notes, labels=LABELS, selection=NoteSelection.ALL):
        notes_path, labels_path = tmp_path / "notes.csv", tmp_path / "labels.csv"
        notes_path.write_bytes(notes.encode())
        labels_path.write_bytes(labels.encode())
        return read_official_notes(notes_path, labels_path, selection)

    return read_content


@pytest.fixture
def read_own(tmp_path):
    """Reads invented notes of our own from their TOML content."""

    def read_content(content):
        path = tmp_path / "own.toml"
        path.write_bytes(content.encode())
        return read_own_notes(path)

    return read_content


def change(row, **values):
    """Copies a row with some of its columns replaced."""
    return tuple(values.get(column, value) for column, value in zip(COLUMNS, row, strict=True))


def ids(batch):
    return [note.note_id for note in batch.notes]


def test_each_column_goes_to_its_field(read):
    batch = read(to_csv(FIRST, LABELED))
    assert batch.notes[0] == Note(1, "NOTA-101", "PAC-901", Sex.FEMALE, "MED-01", FIRST[-1])
    assert batch.unprocessed == ()


@pytest.mark.parametrize(
    "text",
    [
        "Niño con muñeca: «VFG 72 mL/min», ¿sí?",
        'Dice "estoy bien", y nada más.',
        "Primera línea.\nSegunda línea.\r\nTercera.",
        "  Con espacios  alrededor. ",
        "Con tabulación\ty espacio duro\u00a0aquí.",
    ],
)
def test_r3_the_text_is_read_exactly_as_written(read, text):
    assert read(to_csv(change(LABELED, texto=text))).notes[0].text == text


def test_a_file_saved_with_a_byte_order_mark_is_read(read):
    assert ids(read("\ufeff" + to_csv(LABELED), "\ufeff" + LABELS)) == ["NOTA-103"]


@pytest.mark.parametrize(
    ("changes", "known_id"),
    [
        pytest.param({"nota_id": "NOTA-1"}, None, id="note id"),
        pytest.param({"nota_id": "CASO-101"}, None, id="id of our own notes"),
        pytest.param({"paciente_id": "901"}, "NOTA-101", id="patient id"),
        pytest.param({"medico_id": ""}, "NOTA-101", id="doctor id"),
        pytest.param({"sexo_biologico_codigo": "4"}, "NOTA-101", id="sex outside the list"),
        pytest.param({"texto": " \n "}, "NOTA-101", id="empty text"),
        pytest.param({"texto": "Ine\u0301s"}, "NOTA-101", id="accent stored apart"),
    ],
)
def test_d6_an_invalid_row_is_set_apart_and_the_others_continue(read, changes, known_id):
    batch = read(to_csv(change(FIRST, **changes), SECOND, LABELED))
    assert ids(batch) == ["NOTA-102", "NOTA-103"]
    assert batch.unprocessed == (UnprocessedNote(1, known_id, UnprocessedReason.MALFORMED_ROW),)


HIDDEN_CHARACTERS = {
    "zero width space": "\u200b",
    "soft hyphen": "\u00ad",
    "direction mark": "\u200e",
    "byte order mark": "\ufeff",
    "escape": "\x1b",
    "backspace": "\b",
    "grapheme joiner": "\u034f",
    "variation selector": "\ufe0f",
    "hangul filler": "\u3164",
    "empty braille": "\u2800",
}


@pytest.mark.parametrize("character", HIDDEN_CHARACTERS.values(), ids=HIDDEN_CHARACTERS)
def test_r6_a_note_with_a_character_that_nobody_sees_is_set_apart(read, read_own, character):
    """The phone would be sent: neither hiding nor the review sees it."""
    text = f"Llama al 912{character}345{character}678, no usa insulina."
    hidden = redact(text)
    assert find_personal_data(hidden.text, hidden.hidden_names) == ()
    assert "678" in hidden.text

    reason = UnprocessedReason.MALFORMED_ROW
    batch = read(to_csv(change(FIRST, texto=text), LABELED))
    assert ids(batch) == ["NOTA-103"]
    assert batch.unprocessed == (UnprocessedNote(1, "NOTA-101", reason),)

    escaped = text.replace(character, f"\\u{ord(character):04x}")
    batch = read_own(OWN_NOTE.replace("Paciente mujer de 58 años.", escaped))
    assert batch.notes == ()
    assert batch.unprocessed == (UnprocessedNote(1, "CASO-001", reason),)


@pytest.mark.parametrize("column", ["nota_id", "paciente_id", "sexo_biologico_codigo", "medico_id"])
def test_a_code_with_a_character_that_nobody_sees_is_set_apart(read, column):
    code = FIRST[COLUMNS.index(column)]
    batch = read(to_csv(change(FIRST, **{column: f"{code}\u200b"}), LABELED))
    assert ids(batch) == ["NOTA-103"]
    assert len(batch.unprocessed) == 1


@pytest.mark.parametrize("row", [FIRST[:-1], (*FIRST, "extra")], ids=["short", "long"])
def test_a_row_with_the_wrong_number_of_values_is_set_apart(read, row):
    batch = read(to_csv(row, LABELED))
    assert batch.unprocessed == (UnprocessedNote(1, "NOTA-101", UnprocessedReason.MALFORMED_ROW),)


@pytest.mark.parametrize(
    ("notes", "labels", "problem"),
    [
        pytest.param("", LABELS, NoteFileProblem.INVALID_FORMAT, id="empty file"),
        pytest.param(
            to_csv(LABELED) + 'NOTA-104,PAC-904,7,1,MED-01,"sin cerrar\n',
            LABELS,
            NoteFileProblem.INVALID_FORMAT,
            id="unclosed quote",
        ),
        pytest.param(
            to_csv(LABELED[:-1], columns=COLUMNS[:-1]),
            LABELS,
            NoteFileProblem.MISSING_COLUMN,
            id="no text column",
        ),
        pytest.param(
            to_csv(LABELED, change(FIRST, nota_id="NOTA-103")),
            LABELS,
            NoteFileProblem.REPEATED_NOTE,
            id="repeated note",
        ),
        pytest.param(
            to_csv(LABELED, change(FIRST, paciente_id="PAC-903")),
            LABELS,
            NoteFileProblem.REPEATED_PATIENT,
            id="repeated patient",
        ),
        pytest.param(
            to_csv(LABELED),
            "codigo\nNOTA-103\n",
            NoteFileProblem.MISSING_COLUMN,
            id="labels without note id",
        ),
        pytest.param(
            to_csv(FIRST, LABELED),
            "resultado,nota_id\ncandidato,NOTA-103\ncandidato\n",
            NoteFileProblem.INVALID_FORMAT,
            id="label with a missing value",
        ),
        pytest.param(to_csv(FIRST), "nota_id\n", NoteFileProblem.NO_LABELS, id="no labels"),
        pytest.param(
            to_csv(FIRST), LABELS, NoteFileProblem.LABEL_WITHOUT_NOTE, id="label without note"
        ),
    ],
)
def test_a_file_that_cannot_be_trusted_stops_the_reading(read, notes, labels, problem):
    with pytest.raises(NoteFileError) as error:
        read(notes, labels, NoteSelection.UNLABELED)
    assert error.value.problem is problem


@pytest.mark.parametrize("missing", ["notes", "labels"])
def test_a_missing_file_stops_the_reading_without_showing_its_path(tmp_path, missing):
    paths = {"notes": tmp_path / "notes.csv", "labels": tmp_path / "labels.csv"}
    paths["notes"].write_text(to_csv(LABELED), encoding="utf-8")
    paths["labels"].write_text(LABELS, encoding="utf-8")
    paths[missing].unlink()
    with pytest.raises(NoteFileError) as error:
        read_official_notes(paths["notes"], paths["labels"], NoteSelection.UNLABELED)
    assert error.value.problem is NoteFileProblem.UNREADABLE
    assert tmp_path.name not in "".join(traceback.format_exception(error.value))


@pytest.mark.parametrize(
    ("selection", "expected"),
    [
        (NoteSelection.UNLABELED, ["NOTA-101", "NOTA-102"]),
        (NoteSelection.LABELED, ["NOTA-103"]),
        (NoteSelection.ALL, ["NOTA-101", "NOTA-102", "NOTA-103"]),
    ],
)
def test_d18_only_the_selected_notes_are_returned(read, selection, expected):
    assert ids(read(to_csv(FIRST, SECOND, LABELED), selection=selection)) == expected


@pytest.mark.parametrize("selection", [None, "", "unlabelled"])
def test_d18_an_invalid_selection_is_an_error(read, selection):
    with pytest.raises(ValueError):
        read(to_csv(FIRST, LABELED), selection=selection)


def test_d18_a_selection_written_as_text_is_not_taken_for_another(read):
    assert ids(read(to_csv(FIRST, LABELED), selection="labeled")) == ["NOTA-103"]


def test_a_labeled_row_set_apart_does_not_appear_among_the_unlabeled(read):
    notes = to_csv(FIRST, change(LABELED, texto=""))
    assert read(notes, selection=NoteSelection.UNLABELED).unprocessed == ()


def test_a_row_without_a_valid_id_is_reported_in_every_selection(read):
    notes = to_csv(change(FIRST, nota_id="?"), LABELED)
    for selection in NoteSelection:
        assert [row.row_number for row in read(notes, selection=selection).unprocessed] == [1]


def test_the_official_answers_do_not_change_what_is_read(read):
    notes = to_csv(FIRST, LABELED)
    other_answers = "resultado,nota_id,edad\nno_candidato,NOTA-103,cualquiera\n"
    for selection in NoteSelection:
        original = read(notes, selection=selection)
        assert read(notes, other_answers, selection) == original


OWN_NOTE = """
[[note]]
nota_id = "CASO-001"
paciente_id = "PAC-801"
sexo_biologico_codigo = "2"
medico_id = "MED-01"
texto = "Paciente mujer de 58 años."
pair = "limit"

[note.expected]
resultado = "candidato"
"""


def test_d121_our_own_notes_are_read_without_their_answer(read_own):
    expected = Note(1, "CASO-001", "PAC-801", Sex.FEMALE, "MED-01", "Paciente mujer de 58 años.")
    assert read_own(OWN_NOTE).notes == (expected,)
    assert read_own(OWN_NOTE.replace('"candidato"', '"otro"')).notes == (expected,)


@pytest.mark.parametrize(
    ("original", "replacement", "known_id"),
    [
        pytest.param("CASO-001", "NOTA-001", None, id="official id"),
        pytest.param('"2"', "2", "CASO-001", id="sex code as a number"),
        pytest.param("texto =", "text =", "CASO-001", id="no text"),
    ],
)
def test_d20_an_invalid_note_of_our_own_is_set_apart(read_own, original, replacement, known_id):
    batch = read_own(OWN_NOTE.replace(original, replacement))
    assert batch.notes == ()
    assert batch.unprocessed == (UnprocessedNote(1, known_id, UnprocessedReason.MALFORMED_ROW),)


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        pytest.param("[[note]", NoteFileProblem.INVALID_FORMAT, id="not TOML"),
        pytest.param("[[case]]", NoteFileProblem.INVALID_FORMAT, id="no notes"),
        pytest.param('note = ["Rosa"]', NoteFileProblem.INVALID_FORMAT, id="notes without fields"),
        pytest.param(
            OWN_NOTE + OWN_NOTE.replace("PAC-801", "PAC-802"),
            NoteFileProblem.REPEATED_NOTE,
            id="repeated note",
        ),
        pytest.param(
            OWN_NOTE + OWN_NOTE.replace("CASO-001", "CASO-002"),
            NoteFileProblem.REPEATED_PATIENT,
            id="repeated patient",
        ),
    ],
)
def test_d21_our_own_file_stops_if_it_cannot_be_trusted(read_own, content, problem):
    with pytest.raises(NoteFileError) as error:
        read_own(content)
    assert error.value.problem is problem


@pytest.mark.parametrize("column", ["nota_id", "paciente_id", "sexo_biologico_codigo", "medico_id"])
def test_d69_a_row_set_apart_does_not_show_its_values(read, column):
    batch = read(to_csv(change(FIRST, **{column: PERSONAL_DATA}), LABELED))
    assert len(batch.unprocessed) == 1
    assert PERSONAL_DATA not in repr(batch)


def test_d69_a_note_does_not_show_its_text(read):
    batch = read(to_csv(change(LABELED, texto=f"Paciente {PERSONAL_DATA}.")))
    assert PERSONAL_DATA not in repr(batch)


@pytest.mark.parametrize(
    "content",
    [
        to_csv(LABELED).encode() + f'NOTA-104,"{PERSONAL_DATA}'.encode(),
        to_csv(LABELED).encode() + f"{PERSONAL_DATA} Mu\u00f1oz".encode("latin-1"),
        to_csv(LABELED, change(FIRST, paciente_id=PERSONAL_DATA, nota_id="NOTA-103")).encode(),
    ],
    ids=["unclosed quote", "other encoding", "repeated"],
)
def test_d69_a_reading_error_does_not_show_the_content(tmp_path, content):
    notes_path, labels_path = tmp_path / "notes.csv", tmp_path / "labels.csv"
    notes_path.write_bytes(content)
    labels_path.write_text(LABELS, encoding="utf-8")
    with pytest.raises(NoteFileError) as error:
        read_official_notes(notes_path, labels_path, NoteSelection.ALL)
    assert PERSONAL_DATA not in "".join(traceback.format_exception(error.value))


def test_the_fingerprint_changes_with_any_code_or_text_but_not_with_their_order():
    texts = {"CASO-001": "Usa insulina.", "CASO-002": "Sin insulina."}
    others = [
        {**texts, "CASO-002": "Sin  insulina."},
        {"CASO-001": texts["CASO-002"], "CASO-002": texts["CASO-001"]},
        {"CASO-001": texts["CASO-001"]},
        {"CASO-001": texts["CASO-001"], "CASO-003": texts["CASO-002"]},
    ]
    fingerprint = compute_fingerprint(texts)
    assert compute_fingerprint(dict(reversed(texts.items()))) == fingerprint
    assert len({fingerprint, *map(compute_fingerprint, others)}) == 5


# With the official files, only counts and hashes are compared: a failure must not show a note.


def test_the_sex_codes_are_the_official_ones():
    path = OFFICIAL_DATA / "codigos_n231" / "sexo_biologico_v1.0.0.csv"
    with path.open(encoding="utf-8-sig", newline="") as file:
        official = {row["Código"]: row["Valor"] for row in csv.DictReader(file, delimiter=";")}
    names = {
        "Hombre": Sex.MALE,
        "Mujer": Sex.FEMALE,
        "Intersexual": Sex.INTERSEX,
        "No informado": Sex.NOT_REPORTED,
        "Desconocido": Sex.UNKNOWN,
    }
    assert {code: names[value] for code, value in official.items()} == SEX_BY_CODE


@pytest.mark.parametrize(
    ("selection", "count"),
    [(NoteSelection.ALL, 60), (NoteSelection.LABELED, 30), (NoteSelection.UNLABELED, 30)],
)
def test_rf1_the_official_notes_are_read_without_errors(selection, count):
    notes_path, labels_path = OFFICIAL_DATA / "notas_clinicas.csv", OFFICIAL_DATA / "etiquetas.csv"
    batch = read_official_notes(notes_path, labels_path, selection)
    note_count, unprocessed_count = len(batch.notes), len(batch.unprocessed)
    assert (note_count, unprocessed_count) == (count, 0)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (
            "notas_clinicas.csv",
            "66820543a730d5d15b6eb99ee32b05ff32adb398699219b7e0dbfca2db15c25c",
        ),
        (
            "etiquetas.csv",
            "0a1d52e7dd3af0be781fa5aebb1b2a81a23cdfbed7c6cbc9190658176af4b9c2",
        ),
    ],
)
def test_the_official_files_have_not_changed(name, expected):
    digest = hashlib.sha256((OFFICIAL_DATA / name).read_bytes()).hexdigest()
    assert digest == expected
