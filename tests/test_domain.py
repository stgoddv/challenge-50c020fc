"""Checks that the shared types reject what no reader of the results could rely on."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from trial_screening.domain import (
    Alert,
    AlertResponse,
    Criterion,
    CriterionEvaluation,
    DateRange,
    DoctorResponse,
    Evaluation,
    Evaluator,
    MissingPart,
    NoReading,
    NotApplicableReason,
    Outcome,
    ParticipationStatus,
    Quote,
    Reading,
    Readings,
    Run,
    StudyParticipation,
    UnknownReason,
    Value,
    Verification,
)

QUOTE = (Quote("HbA1c 8,4 %", "HbA1c 8,4 %."),)
MENTION = (Reading(Decimal("8.4"), QUOTE),)
NEW_YEAR = date(2026, 1, 1)
SOME_DAY = DateRange(NEW_YEAR, NEW_YEAR)


@pytest.mark.parametrize(
    ("invalid", "arguments"),
    [
        pytest.param(DateRange, (date(2026, 2, 1), NEW_YEAR), id="date range upside down"),
        pytest.param(NoReading, (UnknownReason.INCOMPLETE, None, QUOTE), id="no part named"),
        pytest.param(
            NoReading, (UnknownReason.MISSING, MissingPart.EXACT_DATE), id="part of nothing"
        ),
        pytest.param(
            NoReading,
            (UnknownReason.DOUBTFUL, MissingPart.EXACT_DATE, QUOTE),
            id="part of a doubt",
        ),
        pytest.param(
            NoReading,
            (UnknownReason.INCOMPLETE, MissingPart.EXACT_DATE),
            id="incomplete without its phrase",
        ),
        pytest.param(NoReading, (UnknownReason.DOUBTFUL,), id="doubt without its phrase"),
        pytest.param(NoReading, (UnknownReason.UNVERIFIED, None, QUOTE), id="unverified phrase"),
        pytest.param(NoReading, (UnknownReason.MISSING, None, QUOTE), id="phrase of nothing"),
        pytest.param(
            StudyParticipation, (ParticipationStatus.CURRENT, SOME_DAY), id="current, with a date"
        ),
        pytest.param(
            StudyParticipation, (ParticipationStatus.NONE, SOME_DAY), id="no study, with a date"
        ),
        pytest.param(StudyParticipation, (ParticipationStatus.PAST,), id="past, without a date"),
        pytest.param(Readings, ((),), id="no mentions"),
        pytest.param(Readings, (MENTION, 1), id="reported mention does not exist"),
        pytest.param(Readings, (MENTION, -1), id="reported mention counted from the end"),
        pytest.param(CriterionEvaluation, (Criterion.HBA1C, Value.MET), id="met without quote"),
        pytest.param(
            CriterionEvaluation, (Criterion.HBA1C, Value.NOT_MET), id="not met without quote"
        ),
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
            (Criterion.DIAGNOSIS, Value.MET, QUOTE, None, MissingPart.EXACT_DATE),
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
            (Criterion.PREGNANCY, Value.MET, QUOTE, None, None, NotApplicableReason.MALE),
            id="answer with a reason not to apply",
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


BY_CODE = {"verification": Verification.CODE}


@pytest.mark.parametrize(
    ("evaluator", "origin"),
    [
        pytest.param(Evaluator.ASSISTANT, {}, id="assistant, from nowhere"),
        pytest.param(Evaluator.ASSISTANT, {"model": "m", **BY_CODE}, id="assistant, no recording"),
        pytest.param(
            Evaluator.ASSISTANT, {"recording_file": "a.json", **BY_CODE}, id="assistant, no model"
        ),
        pytest.param(
            Evaluator.ASSISTANT,
            {"model": "m", "recording_file": "a.json"},
            id="assistant, not told how it was verified",
        ),
        pytest.param(Evaluator.KEYWORD_RULE, BY_CODE, id="keyword rule, verified"),
        pytest.param(Evaluator.KEYWORD_RULE, {"model": "m"}, id="keyword rule with a model"),
        pytest.param(
            Evaluator.KEYWORD_RULE, {"recording_file": "a.json"}, id="keyword rule, recorded"
        ),
    ],
)
def test_only_a_run_of_the_assistant_has_a_model_and_a_recording(evaluator, origin):
    started_at = datetime(2026, 12, 19, tzinfo=UTC)
    with pytest.raises(ValueError, match="run of the assistant"):
        Run(evaluator, "notas.csv", "5c1e", started_at, "3f7a", (), (), **origin)


@pytest.mark.parametrize("ends", [(None, NEW_YEAR), (NEW_YEAR, None)])
def test_a_date_range_needs_both_ends(ends):
    with pytest.raises(TypeError):
        DateRange(*ends)


@pytest.mark.parametrize(
    "criteria",
    [
        pytest.param(tuple(Criterion)[:6], id="six criteria"),
        pytest.param(tuple(Criterion)[::-1], id="another order"),
        pytest.param((*Criterion, Criterion.AGE), id="one repeated"),
    ],
)
def test_an_evaluation_has_the_seven_criteria_in_order(criteria):
    """A result without one of them could be saved and read as complete."""
    values = tuple(
        CriterionEvaluation(criterion, Value.UNKNOWN, unknown_reason=UnknownReason.MISSING)
        for criterion in criteria
    )
    with pytest.raises(ValueError, match="seven criteria"):
        Evaluation(values, Outcome.REVIEW, None)


SEEN, ACCEPTED, DISMISSED = DoctorResponse


@pytest.mark.parametrize(
    ("responses", "current"),
    [
        pytest.param((), None, id="nobody answered"),
        pytest.param((SEEN,), 0, id="seen"),
        pytest.param((ACCEPTED,), 0, id="s13 accepting implies having seen it"),
        pytest.param((SEEN, ACCEPTED, DISMISSED), 2, id="the last decision"),
        pytest.param((DISMISSED, ACCEPTED), 1, id="the doctor may change their mind"),
        pytest.param((SEEN, DISMISSED, SEEN), 1, id="seen again does not undo a decision"),
    ],
)
def test_d78_the_current_response_is_the_last_decision(responses, current):
    saved = tuple(
        AlertResponse(response, datetime(2026, 12, day, tzinfo=UTC))
        for day, response in enumerate(responses, start=17)
    )
    alert = Alert("PAC-901", "Texto.", datetime(2026, 12, 16, tzinfo=UTC), saved)
    assert alert.current_response == (None if current is None else saved[current])
