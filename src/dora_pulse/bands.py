"""Illustrative band thresholds."""

from __future__ import annotations

from dora_pulse.models import TOLERANCE

LEVELS = ("low", "medium", "high", "elite")
METRICS = ("frequency", "lead_time", "change_failure_rate", "time_to_restore")
LABELS = {
    "frequency": "deployment frequency",
    "lead_time": "lead time",
    "change_failure_rate": "change failure rate",
    "time_to_restore": "time to restore",
}
NA = "n/a"


def rank(band: str) -> int:
    """Return 0 (low) to 3 (elite) for a band name."""
    return LEVELS.index(band)


def frequency_band(per_day: float | None) -> str:
    """Band deployment frequency (successful deployments per day)."""
    if per_day is None:
        return NA
    if per_day >= 1.0 - TOLERANCE:
        return "elite"
    if per_day >= 1 / 7 - TOLERANCE:
        return "high"
    if per_day >= 1 / 30 - TOLERANCE:
        return "medium"
    return "low"


def _below(value: float | None, elite: float, high: float, medium: float) -> str:
    if value is None:
        return NA
    if value < elite - TOLERANCE:
        return "elite"
    if value < high - TOLERANCE:
        return "high"
    if value < medium - TOLERANCE:
        return "medium"
    return "low"


def lead_time_band(median_hours: float | None) -> str:
    """Band the median lead time in hours."""
    return _below(median_hours, 24, 168, 720)


def failure_rate_band(rate: float | None) -> str:
    """Band the change failure rate."""
    if rate is None:
        return NA
    if rate <= 0.05 + TOLERANCE:
        return "elite"
    if rate <= 0.10 + TOLERANCE:
        return "high"
    if rate <= 0.15 + TOLERANCE:
        return "medium"
    return "low"


def restore_band(median_hours: float | None) -> str:
    """Band the median time to restore in hours."""
    return _below(median_hours, 1, 24, 168)


def weakest(bands: dict[str, str]) -> str | None:
    """Return the weakest metric key, ties broken by metric order; None if all n/a."""
    known = [(rank(bands[m]), i, m) for i, m in enumerate(METRICS) if bands[m] != NA]
    return min(known)[2] if known else None


BAND_TABLE: list[tuple[str, str, str, str, str]] = [
    ("deployment frequency (per day)", ">= 1.0", ">= 1/7", ">= 1/30", "below 1/30"),
    ("median lead time (hours)", "< 24", "< 168", "< 720", "720 or more"),
    ("change failure rate", "<= 0.05", "<= 0.10", "<= 0.15", "above 0.15"),
    ("median time to restore (hours)", "< 1", "< 24", "< 168", "168 or more"),
]
