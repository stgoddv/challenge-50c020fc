"""What exists in the problem: criteria, what a note says about each one, and the result."""

from dataclasses import dataclass
from datetime import date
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

    CURRENT_VALUE = "current_value"
    EXACT_VALUE = "exact_value"
    EXACT_DATE = "exact_date"
    DIABETES_TYPE = "diabetes_type"
    DIAGNOSIS_DATE = "diagnosis_date"
    STUDY_END_DATE = "study_end_date"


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
class Quote:
    """A fragment copied from the note, and its sentence unless it holds hidden personal data."""

    fragment: str
    full_sentence: str | None


@dataclass(frozen=True)
class NumberRange:
    """Every number the text allows. "8.4" is a single point; "over 60" has no upper limit."""

    lower: Decimal | None
    upper: Decimal | None
    lower_included: bool = True
    upper_included: bool = True

    def __post_init__(self) -> None:
        """Rejects a range without limits or with no number inside."""
        if self.lower is None and self.upper is None:
            raise ValueError("a number range needs at least one limit")
        if self.lower is None or self.upper is None:
            return
        is_single_point = self.lower == self.upper
        if self.lower > self.upper or (
            is_single_point and not (self.lower_included and self.upper_included)
        ):
            raise ValueError("a number range cannot be empty")


@dataclass(frozen=True)
class DateRange:
    """Every day the text allows, both ends included. "March 2020" goes from the 1st to the 31st."""

    earliest: date | None
    latest: date | None

    def __post_init__(self) -> None:
        """Rejects a range without limits or with the ends swapped."""
        if self.earliest is None and self.latest is None:
            raise ValueError("a date range needs at least one limit")
        if self.earliest and self.latest and self.earliest > self.latest:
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
    PREDIABETES = "prediabetes"
    GESTATIONAL = "gestational"


@dataclass(frozen=True)
class Diagnosis:
    """The type of diabetes and when it was diagnosed, which are checked separately."""

    type: DiabetesType
    date: DateRange | NoReading


class RenalStatement(StrEnum):
    """What the note says about the kidneys in words instead of a filtration rate."""

    SEVERE_FAILURE = "severe_failure"
    NO_SEVERE_FAILURE = "no_severe_failure"
    NORMAL_FUNCTION = "normal_function"
    DIALYSIS = "dialysis"


class InsulinUse(StrEnum):
    """The situation the note describes about insulin."""

    USES = "uses"
    DOES_NOT_USE = "does_not_use"
    STOPPED = "stopped"
    PLANNED = "planned"
    NOT_IN_MEDICATION_LIST = "not_in_medication_list"


class PregnancyStatus(StrEnum):
    """The situation the note describes about pregnancy."""

    PREGNANT = "pregnant"
    NOT_PREGNANT = "not_pregnant"
    PREVIOUS_ONLY = "previous_only"


class ParticipationStatus(StrEnum):
    """The situation the note describes about another clinical study."""

    CURRENT = "current"
    NONE = "none"
    ENDED = "ended"
    INVITED = "invited"


@dataclass(frozen=True)
class StudyParticipation:
    """Participation in another study. Only one that ended can have an end date."""

    status: ParticipationStatus
    end_date: DateRange | NoReading | None = None

    def __post_init__(self) -> None:
        """Rejects an end date for a study that has not ended, and an ended one without it."""
        if (self.end_date is not None) != (self.status is ParticipationStatus.ENDED):
            raise ValueError(
                "a study that ended, and only that one, says when or why it is unknown"
            )


@dataclass(frozen=True)
class Reading[Content]:
    """One mention of a criterion in the note, already verified.

    can_exclude is False when the mention may belong to someone else or its date may belong to
    another event: it can support the patient but never discard them.
    """

    content: Content
    quotes: tuple[Quote, ...]
    can_exclude: bool


@dataclass(frozen=True)
class Readings[Content]:
    """The mentions that count for one criterion.

    Verification already left out what does not count: a plan next to a current use, a value that
    the note marks as previous, and a mention that repeats another with less detail.

    reported is the position of the mention the model gave.
    """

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
    age: Readings[NumberRange] | NoReading
    diagnosis: Readings[Diagnosis] | NoReading
    hba1c: Readings[NumberRange] | NoReading
    pregnancy: Readings[PregnancyStatus] | NoReading
    renal: Readings[NumberRange | RenalStatement] | NoReading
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


def check_unknown(
    reason: UnknownReason, missing_part: MissingPart | None, quotes: tuple[Quote, ...]
) -> None:
    """Raises when a reason does not carry exactly what its reader will be told."""
    if (reason is UnknownReason.INCOMPLETE) != (missing_part is not None):
        raise ValueError("an incomplete answer, and only that one, says which part is missing")
    has_phrase_to_show = reason in (UnknownReason.INCOMPLETE, UnknownReason.DOUBTFUL)
    if has_phrase_to_show != bool(quotes):
        raise ValueError("a doubtful or incomplete answer, and only those, shows its phrase")
