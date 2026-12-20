"""Percentiles and summary statistics."""

from __future__ import annotations

from dataclasses import dataclass


def percentile(values: list[float], p: float) -> float | None:
    """Return the p-th percentile (0 to 1) using linear interpolation.

    Args:
        values: Numbers in any order.
        p: Fraction between 0 and 1.

    Returns:
        The interpolated value, or None for empty input.
    """
    if not values:
        return None
    data = sorted(values)
    pos = p * (len(data) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(data) - 1)
    return data[lo] + (data[hi] - data[lo]) * (pos - lo)


@dataclass(frozen=True)
class Stats:
    """Summary statistics of a list of hours."""

    n: int
    median: float | None
    mean: float | None
    p90: float | None
    minimum: float | None
    maximum: float | None


def summarize(values: list[float]) -> Stats:
    """Summarize values; every field except n is None when empty."""
    if not values:
        return Stats(0, None, None, None, None, None)
    return Stats(
        len(values),
        percentile(values, 0.5),
        sum(values) / len(values),
        percentile(values, 0.9),
        min(values),
        max(values),
    )
