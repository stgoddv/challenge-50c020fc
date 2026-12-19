"""Reads the personal data that a person listed by hand, to search for what our rules miss."""

from collections.abc import Mapping
from pathlib import Path

from trial_screening.measurement.checks import PersonalData, is_written
from trial_screening.measurement.measuring import MeasurementError, MeasurementProblem


def read_personal_data(path: Path, texts: Mapping[str, str]) -> PersonalData:
    """Reads a file with a note id, a comma and a piece of data in each line."""
    try:
        lines = path.read_text("utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        # The original error repeats the path or the data.
        raise MeasurementError(MeasurementProblem.INVALID_PERSONAL_DATA) from None
    found: dict[str, list[str]] = {}
    for line in filter(str.strip, lines):
        note_id, _, data = (part.strip() for part in line.partition(","))
        if not data:
            raise MeasurementError(MeasurementProblem.INVALID_PERSONAL_DATA)
        if not is_written(data, texts.get(note_id, "")):
            # With a typing error it would not be found anywhere, and the condition would hold.
            raise MeasurementError(MeasurementProblem.PERSONAL_DATA_NOT_IN_NOTE)
        found.setdefault(note_id, []).append(data)
    if not found:
        raise MeasurementError(MeasurementProblem.INVALID_PERSONAL_DATA)
    return {note_id: tuple(data) for note_id, data in found.items()}
