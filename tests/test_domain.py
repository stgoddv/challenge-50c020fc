"""Checks that the shared types reject what no reader of the results could rely on."""

from datetime import date
from decimal import Decimal

import pytest

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    DateRange,
    MissingPart,
    NoReading,
    NotApplicableReason,
    NumberRange,
    ParticipationStatus,
    Quote,
    Reading,
    Readings,
    StudyParticipation,
    UnknownReason,
    Value,
)

EIGHT = Decimal(8)
NINE = Decimal(9)
QUOTE = (Quote("HbA1c 8,4 %", "HbA1c 8,4 %."),)
SOME_DAY = DateRange(date(2026, 1, 1), None)
MENTION = (Reading(EIGHT, QUOTE, can_exclude=True),)


@pytest.mark.parametrize(
    ("invalid", "arguments"),
    [
        pytest.param(NumberRange, (None, None), id="number without limits"),
        pytest.param(NumberRange, (NINE, EIGHT), id="number range upside down"),
        pytest.param(NumberRange, (EIGHT, EIGHT, False, True), id="number range with no number"),
        pytest.param(
            NumberRange, (EIGHT, EIGHT, True, False), id="number range with no number, other end"
        ),
        pytest.param(DateRange, (None, None), id="date without limits"),
        pytest.param(DateRange, (date(2026, 2, 1), date(2026, 1, 1)), id="date range upside down"),
        pytest.param(NoReading, (UnknownReason.INCOMPLETE, None, QUOTE), id="no part named"),
        pytest.param(
            NoReading, (UnknownReason.MISSING, MissingPart.EXACT_DATE), id="part of nothing"
        ),
        pytest.param(NoReading, (UnknownReason.DOUBTFUL,), id="doubt without its phrase"),
        pytest.param(NoReading, (UnknownReason.UNVERIFIED, None, QUOTE), id="unverified phrase"),
        pytest.param(
            StudyParticipation, (ParticipationStatus.CURRENT, SOME_DAY), id="current study ended"
        ),
        pytest.param(StudyParticipation, (ParticipationStatus.ENDED,), id="ended, no end date"),
        pytest.param(Readings, ((),), id="no mentions"),
        pytest.param(Readings, (MENTION, 1), id="reported mention does not exist"),
        pytest.param(CriterionEvaluation, (Criterion.HBA1C, Value.MET), id="answer without quote"),
        pytest.param(
            CriterionEvaluation, (Criterion.HBA1C, Value.UNKNOWN), id="unknown, no reason"
        ),
        pytest.param(
            CriterionEvaluation,
            (Criterion.HBA1C, Value.MET, QUOTE, UnknownReason.MISSING),
            id="answer with an unknown reason",
        ),
        pytest.param(
            CriterionEvaluation,
            (Criterion.HBA1C, Value.MET, QUOTE, None, MissingPart.EXACT_VALUE),
            id="answer with a missing part",
        ),
        pytest.param(
            CriterionEvaluation,
            (Criterion.HBA1C, Value.UNKNOWN, (), UnknownReason.DOUBTFUL),
            id="doubtful criterion without its phrase",
        ),
        pytest.param(
            CriterionEvaluation,
            (Criterion.PREGNANCY, Value.NOT_APPLICABLE),
            id="not applicable, no reason",
        ),
        pytest.param(
            CriterionEvaluation,
            (Criterion.AGE, Value.NOT_APPLICABLE, (), None, None, NotApplicableReason.MALE),
            id="only pregnancy can be not applicable",
        ),
    ],
)
def test_invalid_data_is_rejected(invalid, arguments):
    with pytest.raises(ValueError):
        invalid(*arguments)
