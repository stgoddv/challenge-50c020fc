"""Summarizes many values in a few, and says how much a count can be trusted."""

from collections.abc import Iterable
from math import sqrt
from statistics import NormalDist

CONFIDENCE = 0.95


def compute_percentile(values: Iterable[int], percent: int) -> int:
    """Returns the lowest value that is not below that part of them. It is always one of them."""
    ordered = sorted(values)
    # The place is rounded up, in whole numbers: 95 % of 30 values needs 29 of them.
    place = -(-percent * len(ordered) // 100)
    return ordered[place - 1]


def compute_rate_interval(successes: int, total: int) -> tuple[float, float]:
    """Returns the real rates that are compatible with a count, from the lowest to the highest.

    It is the interval of Wilson or, when the count is nothing or everything, the exact limit.
    """
    if successes in (0, total):
        limit = (1 - CONFIDENCE) ** (1 / total)
        return (limit, 1.0) if successes else (0.0, 1 - limit)
    z = NormalDist().inv_cdf((1 + CONFIDENCE) / 2)
    rate, shrinkage = successes / total, z**2 / total
    center = rate + shrinkage / 2
    margin = z * sqrt((rate * (1 - rate) + shrinkage / 4) / total)
    return (center - margin) / (1 + shrinkage), (center + margin) / (1 + shrinkage)
