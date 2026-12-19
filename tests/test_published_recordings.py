"""Checks that a published recording can still be repeated, with every note that it has.

It may have the notes reserved to measure. So it never looks at what the model answered, and a
failure says only how many notes do not match, without any code or text.
"""

from pathlib import Path

import pytest

from trial_screening import cli
from trial_screening.assistant import claude, ollama
from trial_screening.assistant.recording import load_recording
from trial_screening.notes.reading import NoteSelection, read_official_notes
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText

PROJECT = Path(__file__).parent.parent


def would_be_sent(exchange, texts):
    """Tells whether the text that was sent is the one that would be sent today."""
    if exchange.sent_text is None:
        # A person withdrew it, so there is nothing to compare.
        return True
    try:
        return AuthorizedText(redact(texts[exchange.note_id])).text == exchange.sent_text
    except Exception:
        # In a failure, pytest would show the arguments of the function that raised it: the note.
        return False


@pytest.mark.parametrize(("name", "client"), [("ollama", ollama), ("claude", claude)])
def test_every_note_of_a_published_recording_can_be_repeated(name, client):
    path = PROJECT / cli.RECORDINGS / f"{name}.json"
    if not path.exists():
        pytest.skip("not published yet")
    exchanges = load_recording(path, {client.compute_fingerprint()}).exchanges
    notes, labels = PROJECT / cli.OFFICIAL_NOTES, PROJECT / cli.OFFICIAL_LABELS
    batch = read_official_notes(notes, labels, NoteSelection.ALL)
    texts = {note.note_id: note.text for note in batch.notes}
    not_repeatable = sum(not would_be_sent(exchange, texts) for exchange in exchanges)
    assert not_repeatable == 0
