"""Scope, metrics, weekly trend and per-service breakdown."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from dora_pulse import bands as bnd
from dora_pulse.models import Change, Config, DataError, Dataset, Deployment, Incident
from dora_pulse.percentile import Stats, summarize


@dataclass
class Metrics:
    """The four metrics, counters and bands for one scope."""

    deployments: int
    successes: int
    per_day: float
    per_week: float
    deploy_days: int
    failed_changes: int
    cfr: float | None
    lead: Stats
    ttr: Stats
    open_incidents: int
    unshipped: int
    in_failed: int
    negative: int
    bands: dict[str, str]
    weakest: str | None


@dataclass
class Analysis:
    """The full result of one analysis."""

    team: str
    start: date
    end: date
    cfg: Config
    summary: Metrics
    services: dict[str, Metrics]
    weekly: list[dict[str, object]]
    lead_rows: list[tuple[str, str, str, float]]
    incident_rows: list[tuple[str, str, str, float | None]]
    warnings: list[str] = field(default_factory=list)


def default_as_of(ds: Dataset) -> date:
    """Return the latest UTC date in any timestamp column."""
    stamps = [d.timestamp for d in ds.deployments]
    for c in ds.changes:
        stamps += [c.first_commit_at] + ([c.merged_at] if c.merged_at else [])
    for i in ds.incidents:
        stamps += [i.started_at] + ([i.resolved_at] if i.resolved_at else [])
    return max(s.date() for s in stamps)


def _metrics(
    deps: list[Deployment],
    changes: list[Change],
    incidents: list[Incident],
    window_by_id: dict[str, Deployment],
    blamed: set[str],
    cfg: Config,
    start: date,
    end: date,
) -> Metrics:
    ok = [d for d in deps if d.status == "success"]
    failed = [d for d in deps if d.status != "success" or d.deploy_id in blamed]
    per_day = len(ok) / cfg.window_days
    leads: list[float] = []
    unshipped = in_failed = negative = 0
    for c in changes:
        if c.deploy_id is None:
            unshipped += 1
            continue
        dep = window_by_id.get(c.deploy_id)
        if dep is None:
            continue
        if dep.status != "success":
            in_failed += 1
            continue
        hours = (dep.timestamp - c.first_commit_at).total_seconds() / 3600
        if hours < 0:
            negative += 1
        else:
            leads.append(hours)
    restores: list[float] = []
    open_count = 0
    for i in incidents:
        if not start <= i.started_at.date() <= end:
            continue
        if i.resolved_at is None:
            open_count += 1
        else:
            restores.append((i.resolved_at - i.started_at).total_seconds() / 3600)
    lead, ttr = summarize(leads), summarize(restores)
    cfr = len(failed) / len(deps) if deps else None
    bands = {
        "frequency": bnd.frequency_band(per_day),
        "lead_time": bnd.lead_time_band(lead.median),
        "change_failure_rate": bnd.failure_rate_band(cfr),
        "time_to_restore": bnd.restore_band(ttr.median),
    }
    return Metrics(
        len(deps), len(ok), per_day, per_day * 7, len({d.timestamp.date() for d in ok}), len(failed), cfr,
        lead, ttr, open_count, unshipped, in_failed, negative, bands, bnd.weakest(bands),
    )


def analyze(ds: Dataset, cfg: Config) -> Analysis:
    """Analyze a dataset.

    Args:
        ds: A validated dataset.
        cfg: The configuration.

    Returns:
        The analysis result.

    Raises:
        DataError: If the service filter matches nothing.
    """
    if cfg.services:
        known = {d.service for d in ds.deployments} | {c.service for c in ds.changes} | {i.service for i in ds.incidents}
        if not known & set(cfg.services):
            raise DataError([f"service filter matches nothing: {', '.join(cfg.services)}"])
    end = cfg.as_of or default_as_of(ds)
    start = end - timedelta(days=cfg.window_days - 1)

    def in_scope(service: str) -> bool:
        return not cfg.services or service in cfg.services

    wdeps = [
        d for d in ds.deployments
        if d.environment == cfg.environment and in_scope(d.service) and start <= d.timestamp.date() <= end
    ]
    wdeps.sort(key=lambda d: (d.timestamp, d.deploy_id))
    by_id = {d.deploy_id: d for d in wdeps}
    blamed = {i.caused_by_deploy for i in ds.incidents if i.caused_by_deploy}
    changes = [c for c in ds.changes if in_scope(c.service)]
    incidents = [i for i in ds.incidents if in_scope(i.service)]
    args = (by_id, blamed, cfg, start, end)
    summary = _metrics(wdeps, changes, incidents, *args)
    names = sorted({d.service for d in wdeps} | {c.service for c in changes} | {i.service for i in incidents})
    services = {
        s: _metrics(
            [d for d in wdeps if d.service == s],
            [c for c in changes if c.service == s],
            [i for i in incidents if i.service == s],
            *args,
        )
        for s in names
    }
    weekly: list[dict[str, object]] = []
    week = start - timedelta(days=start.weekday())
    while week <= end:
        in_week = [d for d in wdeps if week <= d.timestamp.date() < week + timedelta(days=7)]
        weekly.append({
            "week_start": week.isoformat(),
            "deployments": len(in_week),
            "successes": sum(1 for d in in_week if d.status == "success"),
            "failed_changes": sum(1 for d in in_week if d.status != "success" or d.deploy_id in blamed),
        })
        week += timedelta(days=7)
    lead_rows = []
    for c in sorted(changes, key=lambda c: c.change_id):
        dep = by_id.get(c.deploy_id or "")
        if dep is not None and dep.status == "success":
            hours = (dep.timestamp - c.first_commit_at).total_seconds() / 3600
            if hours >= 0:
                lead_rows.append((c.change_id, c.service, dep.deploy_id, hours))
    inc_rows = [
        (i.incident_id, i.service, i.started_at.isoformat().replace("+00:00", "Z"),
         None if i.resolved_at is None else (i.resolved_at - i.started_at).total_seconds() / 3600)
        for i in sorted(incidents, key=lambda i: i.incident_id)
        if start <= i.started_at.date() <= end
    ]
    warnings = list(ds.warnings)
    if summary.negative:
        warnings.append(f"{summary.negative} change(s) with negative lead time were excluded")
    if summary.deployments < 5:
        warnings.append(f"only {summary.deployments} window deployment(s): rates are unstable")
    return Analysis(ds.team, start, end, cfg, summary, services, weekly, lead_rows, inc_rows, warnings)
