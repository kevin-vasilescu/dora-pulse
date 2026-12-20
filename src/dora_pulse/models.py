"""Data types shared across the package."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

TOLERANCE = 1e-9


class DataError(Exception):
    """Raised when input files are invalid; carries every problem found."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Config:
    """Analysis configuration."""

    window_days: int = 30
    as_of: date | None = None
    environment: str = "production"
    services: tuple[str, ...] = ()


@dataclass(frozen=True)
class Deployment:
    """One deployment row."""

    deploy_id: str
    timestamp: datetime
    service: str
    environment: str
    status: str


@dataclass(frozen=True)
class Change:
    """One change row."""

    change_id: str
    service: str
    first_commit_at: datetime
    merged_at: datetime | None
    deploy_id: str | None


@dataclass(frozen=True)
class Incident:
    """One incident row."""

    incident_id: str
    service: str
    started_at: datetime
    resolved_at: datetime | None
    caused_by_deploy: str | None


@dataclass
class Dataset:
    """A loaded team."""

    team: str
    deployments: list[Deployment]
    changes: list[Change]
    incidents: list[Incident]
    has_changes: bool
    has_incidents: bool
    warnings: list[str] = field(default_factory=list)
