"""Checks the percentiles by hand, and the intervals against figures calculated apart."""

import pytest

from trial_screening.measurement.estimates import compute_percentile, compute_rate_interval


@pytest.mark.parametrize(
    ("values", "percent", "expected"),
    [
        pytest.param([7], 95, 7, id="a single value"),
        pytest.param([30, 10, 20], 50, 20, id="the middle one"),
        pytest.param([40, 10, 30, 20], 50, 20, id="the lower of the two in the middle"),
        pytest.param([40, 10, 30, 20], 95, 40, id="few values: the highest"),
        pytest.param(range(1, 21), 95, 19, id="19 of 20 are not above"),
        pytest.param(range(1, 31), 95, 29, id="28 of 30 are not enough"),
    ],
)
def test_a_percentile_is_the_lowest_value_that_covers_that_part(values, percent, expected):
    assert compute_percentile(values, percent) == expected


@pytest.mark.parametrize(
    ("successes", "total", "low", "high"),
    [(27, 30, 0.744, 0.965), (9, 10, 0.596, 0.982), (1, 3, 0.061, 0.792)],
)
def test_the_interval_is_the_one_of_wilson(successes, total, low, high):
    assert compute_rate_interval(successes, total) == pytest.approx((low, high), abs=0.0005)


@pytest.mark.parametrize(
    ("successes", "total", "low", "high"),
    [(0, 10, 0, 0.259), (0, 6, 0, 0.393), (30, 30, 0.905, 1), (0, 59, 0, 0.0495)],
)
def test_without_any_failure_or_success_the_limit_is_exact(successes, total, low, high):
    """The last one is why a trial needs 59 candidates to say "less than 5 %"."""
    assert compute_rate_interval(successes, total) == pytest.approx((low, high), abs=0.0005)
