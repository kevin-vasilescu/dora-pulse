"""Shared helpers."""

from __future__ import annotations

from pathlib import Path

SMALL = Path(__file__).parent / "fixtures" / "small"
HEADLINE = (
    "Window 2025-03-02 to 2025-03-31 (30 days), production. 6 successful deployments (0.20 per day, High). "
    "Median lead time 39.0 h (High). Change failure rate 37.5% (Low). Median time to restore 3.5 h (High). "
    "Weakest metric: change failure rate (Low)."
)

HEADER_D = "deploy_id,timestamp,service,environment,status\n"
HEADER_C = "change_id,service,first_commit_at,merged_at,deploy_id\n"
HEADER_I = "incident_id,service,started_at,resolved_at,caused_by_deploy\n"


def team(tmp: Path, deployments: str, changes: str | None = None, incidents: str | None = None) -> Path:
    """Write a team directory under ``tmp`` and return it."""
    d = tmp / "t"
    d.mkdir(exist_ok=True)
    (d / "deployments.csv").write_text(deployments, encoding="utf-8", newline="")
    if changes is not None:
        (d / "changes.csv").write_text(changes, encoding="utf-8", newline="")
    if incidents is not None:
        (d / "incidents.csv").write_text(incidents, encoding="utf-8", newline="")
    return d
