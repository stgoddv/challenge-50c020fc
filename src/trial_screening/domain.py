"""What exists in the problem: notes, criteria, what a note says about each, and the result."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum


class Criterion(StrEnum):
    """The seven conditions of the study."""

    AGE = "age"
    DIAGNOSIS = "diagnosis"
    HBA1C = "hba1c"
    PREGNANCY = "pregnancy"
    RENAL = "renal"
    INSULIN = "insulin"
    OTHER_STUDY = "other_study"


class Value(StrEnum):
    """Whether the condition of a criterion occurs. For an exclusion, MET means it excludes."""

    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class Outcome(StrEnum):
    """The classification of a patient."""

    CANDIDATE = "candidate"
    NOT_CANDIDATE = "not_candidate"
    REVIEW = "review"


class UnknownReason(StrEnum):
    """Why a criterion has no answer."""

    MISSING = "missing"
    DOUBTFUL = "doubtful"
    INCOMPLETE = "incomplete"
    UNVERIFIED = "unverified"


class MissingPart(StrEnum):
    """What an incomplete criterion needs to get an answer."""

    EXACT_DATE = "exact_date"
    DIABETES_TYPE = "diabetes_type"
    DIAGNOSIS_DATE = "diagnosis_date"
    STUDY_DATE = "study_date"


class NotApplicableReason(StrEnum):
    """Why pregnancy does not apply."""

    MALE = "male"
    OVER_AGE_LIMIT = "over_age_limit"


class Sex(StrEnum):
    """Sex recorded with the note, not read from its text."""

    MALE = "male"
    FEMALE = "female"
    INTERSEX = "intersex"
    NOT_REPORTED = "not_reported"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Note:
    """A clinical note, with its text exactly as written. The text is left out of the repr."""

    row_number: int
    note_id: str
    patient_id: str
    sex: Sex
    doctor_id: str
    text: str = field(repr=False)


class UnprocessedReason(StrEnum):
    """Why a note was not evaluated. It says nothing about the patient."""

    MALFORMED_ROW = "malformed_row"
    POSSIBLE_PERSONAL_DATA = "possible_personal_data"
    NO_MODEL_ANSWER = "no_model_answer"
    INVALID_MODEL_ANSWER = "invalid_model_answer"
    INTERNAL_ERROR = "internal_error"


@dataclass(frozen=True)
class UnprocessedNote:
    """A row that was not evaluated. The id is present only when it is well formed."""

    row_number: int
    note_id: str | None
    reason: UnprocessedReason


@dataclass(frozen=True)
class Quote:
    """A fragment copied from the note, and its sentence unless it holds hidden personal data."""

    fragment: str
    full_sentence: str | None


@dataclass(frozen=True)
class DateRange:
    """Every day the text allows, both ends included. "March 2020" goes from the 1st to the 31st."""

    earliest: date
    latest: date

    def __post_init__(self) -> None:
        """Rejects a range with the ends swapped."""
        if self.earliest > self.latest:
            raise ValueError("a date range cannot end before it starts")


@dataclass(frozen=True)
class NoReading:
    """The note gives no usable answer, and why."""

    reason: UnknownReason
    missing_part: MissingPart | None = None
    quotes: tuple[Quote, ...] = ()

    def __post_init__(self) -> None:
        """Rejects a reason that could not be explained to the reader."""
        check_unknown(self.reason, self.missing_part, self.quotes)


class DiabetesType(StrEnum):
    """The kind of diabetes the note names."""

    TYPE_1 = "type_1"
    TYPE_2 = "type_2"
    UNSPECIFIED = "unspecified"


@dataclass(frozen=True)
class Diagnosis:
    """The type of diabetes and when it was diagnosed, which are checked separately."""

    type: DiabetesType
    date: DateRange | NoReading


class RenalStatement(StrEnum):
    """The words of the renal criterion, stated or denied, instead of a filtration rate."""

    SEVERE_FAILURE = "severe_failure"
    NO_SEVERE_FAILURE = "no_severe_failure"


class InsulinUse(StrEnum):
    """Whether the note says that the patient uses insulin."""

    USES = "uses"
    DOES_NOT_USE = "does_not_use"


class PregnancyStatus(StrEnum):
    """Whether the note says that the patient is pregnant."""

    PREGNANT = "pregnant"
    NOT_PREGNANT = "not_pregnant"


class ParticipationStatus(StrEnum):
    """Whether the note says that the patient takes part in another study, or that they did."""

    CURRENT = "current"
    NONE = "none"
    PAST = "past"


@dataclass(frozen=True)
class StudyParticipation:
    """Participation in another study. Only a past one has a date."""

    status: ParticipationStatus
    date: DateRange | NoReading | None = None

    def __post_init__(self) -> None:
        """Rejects a date for a participation that is not past, and a past one without it."""
        if (self.date is not None) != (self.status is ParticipationStatus.PAST):
            raise ValueError("a past participation, and only that one, says when or why not")


@dataclass(frozen=True)
class Reading[Content]:
    """One mention of a criterion in the note, with the quotes it was read from."""

    content: Content
    quotes: tuple[Quote, ...]


@dataclass(frozen=True)
class Readings[Content]:
    """The mentions of one criterion that bring its fact. The reader sees the one in "reported"."""

    mentions: tuple[Reading[Content], ...]
    reported: int = 0

    def __post_init__(self) -> None:
        """Rejects a position that points to no mention."""
        if self.reported not in range(len(self.mentions)):
            raise ValueError("the reported mention does not exist")


@dataclass(frozen=True)
class NoteFacts:
    """What is known about a patient before applying the criteria."""

    sex: Sex
    age: Readings[Decimal] | NoReading
    diagnosis: Readings[Diagnosis] | NoReading
    hba1c: Readings[Decimal] | NoReading
    pregnancy: Readings[PregnancyStatus] | NoReading
    renal: Readings[Decimal | RenalStatement] | NoReading
    insulin: Readings[InsulinUse] | NoReading
    other_study: Readings[StudyParticipation] | NoReading


@dataclass(frozen=True)
class CriterionEvaluation:
    """The value of one criterion, with the quotes that support it or the reason it has none."""

    criterion: Criterion
    value: Value
    quotes: tuple[Quote, ...] = ()
    unknown_reason: UnknownReason | None = None
    missing_part: MissingPart | None = None
    not_applicable_reason: NotApplicableReason | None = None

    def __post_init__(self) -> None:
        """Rejects an evaluation that breaks what every reader relies on."""
        if self.value in (Value.MET, Value.NOT_MET) and not self.quotes:
            raise ValueError(f"{self.criterion}: an answer needs a quote")
        if (self.value is Value.UNKNOWN) != (self.unknown_reason is not None):
            raise ValueError(f"{self.criterion}: only an unknown value has an unknown reason")
        if (self.value is Value.NOT_APPLICABLE) != (self.not_applicable_reason is not None):
            raise ValueError(f"{self.criterion}: only a value that does not apply says why")
        if self.value is Value.NOT_APPLICABLE and self.criterion is not Criterion.PREGNANCY:
            raise ValueError(f"{self.criterion}: only pregnancy can be not applicable")
        if self.unknown_reason:
            check_unknown(self.unknown_reason, self.missing_part, self.quotes)
        elif self.missing_part:
            raise ValueError(f"{self.criterion}: only an unknown value can miss a part")


@dataclass(frozen=True)
class Evaluation:
    """The result of a note: its seven criteria, the outcome and the disease code if verified."""

    criteria: tuple[CriterionEvaluation, ...]
    outcome: Outcome
    icd10_code: str | None

    def __post_init__(self) -> None:
        """Rejects a result without its seven criteria, or with them in another order."""
        if tuple(each.criterion for each in self.criteria) != tuple(Criterion):
            raise ValueError("an evaluation has the seven criteria, in order")


class Evaluator(StrEnum):
    """What obtained the facts of the notes."""

    ASSISTANT = "assistant"
    KEYWORD_RULE = "keyword_rule"


class Verification(StrEnum):
    """How a fact that the model gave is confirmed before it is used."""

    # Only to compare: it accepts what the model says, so no doctor is alerted.
    NONE = "none"
    CODE = "code"
    SECOND_ROUND = "second-round"


@dataclass(frozen=True)
class NoteEvaluation:
    """The result of a note, with the codes of its patient and doctor."""

    note_id: str
    patient_id: str
    doctor_id: str
    evaluation: Evaluation


@dataclass(frozen=True)
class Run:
    """One execution over a group of notes, with a single version of the code."""

    evaluator: Evaluator
    source_file: str
    notes_fingerprint: str
    started_at: datetime
    version: str
    evaluations: tuple[NoteEvaluation, ...]
    unprocessed: tuple[UnprocessedNote, ...]
    model: str | None = None
    recording_file: str | None = None
    verification: Verification | None = None

    def __post_init__(self) -> None:
        """Rejects a run that does not say where its answers come from, or how they are checked."""
        uses_model = self.evaluator is Evaluator.ASSISTANT
        origin = (self.model, self.recording_file, self.verification)
        if any(uses_model != (each is not None) for each in origin):
            raise ValueError("a run of the assistant, and only that one, has a model and a file")

    @property
    def is_for_doctors(self) -> bool:
        """Whether its results may reach a doctor. The others are only to compare."""
        return self.verification not in (None, Verification.NONE)


class DoctorResponse(StrEnum):
    """What the doctor did with an alert. Accepting or dismissing implies having seen it."""

    SEEN = "seen"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"


@dataclass(frozen=True)
class AlertResponse:
    """A response of the doctor, and when it was registered."""

    response: DoctorResponse
    created_at: datetime


@dataclass(frozen=True)
class Alert:
    """The text for the doctor about a patient, and every response to it, the oldest first."""

    patient_id: str
    body: str
    created_at: datetime
    responses: tuple[AlertResponse, ...] = ()

    @property
    def current_response(self) -> AlertResponse | None:
        """The last decision or, without any, the last time it was seen."""
        decisions = [each for each in self.responses if each.response is not DoctorResponse.SEEN]
        return next(reversed(decisions or self.responses), None)


def check_unknown(
    reason: UnknownReason, missing_part: MissingPart | None, quotes: tuple[Quote, ...]
) -> None:
    """Raises when a reason does not carry exactly what its reader will be told."""
    if (reason is UnknownReason.INCOMPLETE) != (missing_part is not None):
        raise ValueError("an incomplete answer, and only that one, says which part is missing")
    has_phrase_to_show = reason in (UnknownReason.INCOMPLETE, UnknownReason.DOUBTFUL)
    if has_phrase_to_show != bool(quotes):
        raise ValueError("a doubtful or incomplete answer, and only those, shows its phrase")
