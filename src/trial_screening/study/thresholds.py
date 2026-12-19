"""Limits of the criteria. The assistant must not import them: the model only extracts."""

from datetime import date
from decimal import Decimal

MINIMUM_AGE = Decimal(40)
MAXIMUM_AGE = Decimal(75)
MAXIMUM_AGE_FOR_PREGNANCY = Decimal(50)

MINIMUM_HBA1C = Decimal("7.5")
MAXIMUM_HBA1C = Decimal("10.0")

# Below this filtration rate, in mL/min, renal failure is severe.
MINIMUM_FILTRATION_RATE = Decimal(30)

ONE_YEAR_BEFORE_REFERENCE = date(2025, 12, 16)
SIX_MONTHS_BEFORE_REFERENCE = date(2026, 6, 16)

TYPE_2_DIABETES_ICD10 = "E11"
