"""Checks what must hold in eligibility whatever the rules of each criterion say."""

import ast
import sys
from pathlib import Path

from trial_screening import eligibility
from trial_screening.domain import Criterion, NoReading, NoteFacts, Sex, UnknownReason

SOURCE = ast.parse(Path(eligibility.__file__).read_text(encoding="utf-8"))
ALLOWED_PROJECT_MODULES = ("trial_screening.domain", "trial_screening.study")
CLOCK_MODULES = {"time"}
CLOCK_CALLS = {"today", "now", "utcnow"}


def find_imported_modules() -> set[str]:
    modules = set()
    for node in ast.walk(SOURCE):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports would hide the module from this check"
            modules.add(node.module)
    return modules


def test_the_seven_criteria_are_always_evaluated_in_order():
    nothing = NoReading(UnknownReason.MISSING)
    facts = NoteFacts(Sex.FEMALE, nothing, nothing, nothing, nothing, nothing, nothing, nothing)

    evaluations = eligibility.evaluate_criteria(facts)

    assert [evaluation.criterion for evaluation in evaluations] == list(Criterion)


def test_every_criterion_has_a_value_that_discards():
    assert set(eligibility.DISCARDING_VALUES) == set(Criterion)


def test_eligibility_imports_only_the_domain_the_study_and_the_standard_library():
    for module in find_imported_modules():
        is_standard = module.split(".")[0] in sys.stdlib_module_names
        is_allowed = any(
            module == allowed or module.startswith(f"{allowed}.")
            for allowed in ALLOWED_PROJECT_MODULES
        )
        assert is_standard or is_allowed, module


def test_eligibility_never_asks_for_the_current_time():
    names = {node.attr for node in ast.walk(SOURCE) if isinstance(node, ast.Attribute)}

    assert not names & CLOCK_CALLS
    assert not find_imported_modules() & CLOCK_MODULES
