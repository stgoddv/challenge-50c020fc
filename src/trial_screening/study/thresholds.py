"""Limits of the criteria. The assistant must not import them: the model only extracts."""

from decimal import Decimal

from trial_screening.study.reference_date import REFERENCE_DATE

MINIMUM_AGE = Decimal(40)
MAXIMUM_AGE = Decimal(75)
MAXIMUM_AGE_FOR_PREGNANCY = Decimal(50)

MINIMUM_HBA1C = Decimal("7.5")
MAXIMUM_HBA1C = Decimal("10.0")

# Below this filtration rate, in mL/min, renal failure is severe.
MINIMUM_FILTRATION_RATE = Decimal(30)

ONE_YEAR_BEFORE_REFERENCE = REFERENCE_DATE.replace(year=REFERENCE_DATE.year - 1)
SIX_MONTHS_BEFORE_REFERENCE = REFERENCE_DATE.replace(month=REFERENCE_DATE.month - 6)

TYPE_2_DIABETES_ICD10 = "E11"
