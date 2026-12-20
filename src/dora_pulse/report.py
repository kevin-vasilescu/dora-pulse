"""Text, Markdown, JSON and CSV reports (deterministic)."""

from __future__ import annotations

import csv
import io
import json

from dora_pulse.analysis import Analysis, Metrics
from dora_pulse.bands import BAND_TABLE, LABELS, NA

FOOTER = (
    "These metrics describe a delivery system, not individual people, and must not be used to rank or "
    "evaluate engineers. Any metric used as a target gets gamed (Goodhart's law): use them to find "
    "bottlenecks and to compare a team with its own past. Band thresholds are illustrative defaults and "
    "are not an official classification."
)
DEFINITIONS = (
    "Window deployments are deployments in the configured environment (and services) whose UTC date is in the "
    "window. A failed-change deployment has status failed or rolled_back, or is named by the caused_by_deploy of "
    "any incident. Deployment frequency counts successful window deployments. Lead time is deployment time minus "
    "first commit for changes shipped in a successful window deployment. Time to restore is resolved_at minus "
    "started_at for resolved incidents that started in the window. Percentiles use linear interpolation."
)
LIMITS = (
    "A deployment-level failure definition cannot see failures nobody recorded. Lead time starts at the first "
    "commit. Incidents must be linked to deployments for the failure rate to reflect them. Medians hide tails, so "
    "also read P90. Small windows give unstable rates. The tool does not connect to any vendor API."
)


def hours(x: float | None) -> str:
    """Format hours with one decimal, or n/a."""
    return NA if x is None else f"{x:.1f}"


def percent(x: float | None) -> str:
    """Format a rate as a percentage with one decimal, or n/a."""
    return NA if x is None else f"{x * 100:.1f}%"


def band_name(band: str) -> str:
    """Capitalize a band name."""
    return band if band == NA else band.capitalize()


def headline(a: Analysis) -> str:
    """Build the one-paragraph headline."""
    m = a.summary
    word = "deployment" if m.successes == 1 else "deployments"
    text = (
        f"Window {a.start} to {a.end} ({a.cfg.window_days} days), {a.cfg.environment}. "
        f"{m.successes} successful {word} ({m.per_day:.2f} per day, {band_name(m.bands['frequency'])}). "
        f"Median lead time {hours(m.lead.median)} h ({band_name(m.bands['lead_time'])}). "
        f"Change failure rate {percent(m.cfr)} ({band_name(m.bands['change_failure_rate'])}). "
        f"Median time to restore {hours(m.ttr.median)} h ({band_name(m.bands['time_to_restore'])}). "
    )
    if m.weakest is None:
        return text + "Weakest metric: n/a."
    return text + f"Weakest metric: {LABELS[m.weakest]} ({band_name(m.bands[m.weakest])})."


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    widths = [max(len(r[i]) for r in [header, *rows]) for i in range(len(header))]
    fmt = lambda r: "  ".join(c.ljust(w) for c, w in zip(r, widths, strict=True)).rstrip()  # noqa: E731
    return [fmt(header), *[fmt(r) for r in rows]]


def metric_rows(m: Metrics) -> list[list[str]]:
    """Return metric table rows: metric, value, spread, band."""
    return [
        ["Deployment frequency", f"{m.per_day:.2f} per day ({m.per_week:.2f} per week)", f"{m.deploy_days} deploy days", band_name(m.bands["frequency"])],
        ["Lead time (median)", f"{hours(m.lead.median)} h", f"n={m.lead.n}, mean {hours(m.lead.mean)}, P90 {hours(m.lead.p90)}", band_name(m.bands["lead_time"])],
        ["Change failure rate", percent(m.cfr), f"{m.failed_changes} of {m.deployments}", band_name(m.bands["change_failure_rate"])],
        ["Time to restore (median)", f"{hours(m.ttr.median)} h", f"n={m.ttr.n}, mean {hours(m.ttr.mean)}, P90 {hours(m.ttr.p90)}", band_name(m.bands["time_to_restore"])],
    ]


def service_rows(a: Analysis) -> list[list[str]]:
    """Return per-service rows."""
    return [
        [s, str(m.deployments), str(m.successes), f"{m.per_day:.2f}", hours(m.lead.median), percent(m.cfr), hours(m.ttr.median), str(m.open_incidents)]
        for s, m in a.services.items()
    ]


SERVICE_HEADER = ["Service", "Deployments", "Successes", "Per day", "Lead median h", "CFR", "TTR median h", "Open incidents"]
WEEK_HEADER = ["Week start", "Deployments", "Successes", "Failed changes"]


def _weekly_rows(a: Analysis) -> list[list[str]]:
    return [[str(w["week_start"]), str(w["deployments"]), str(w["successes"]), str(w["failed_changes"])] for w in a.weekly]


def _counters(m: Metrics) -> list[str]:
    return [
        f"unshipped: {m.unshipped}",
        f"in_failed_deployment: {m.in_failed}",
        f"open_incidents: {m.open_incidents}",
        f"excluded negative lead times: {m.negative}",
    ]


def render_text(a: Analysis) -> str:
    """Render the plain-text report."""
    out = [headline(a), "", "METRICS", *_table(["Metric", "Value", "Detail", "Band"], metric_rows(a.summary)), ""]
    out += ["PER SERVICE", *_table(SERVICE_HEADER, service_rows(a)), ""]
    out += ["WEEKLY TREND", *_table(WEEK_HEADER, _weekly_rows(a)), "", "COUNTERS", *_counters(a.summary)]
    if a.warnings:
        out += ["", "WARNINGS", *[f"- {w}" for w in a.warnings]]
    return "\n".join(out) + "\n"


def _md(header: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header), *["| " + " | ".join(r) + " |" for r in rows], ""]


def render_markdown(a: Analysis) -> str:
    """Render the Markdown report."""
    s = a.cfg.services
    out = [
        f"# DORA report: {a.team}", "",
        f"- Window: {a.start} to {a.end} ({a.cfg.window_days} days)",
        f"- Environment: {a.cfg.environment}",
        f"- Services: {', '.join(s) if s else 'all'}",
        f"- Window deployments: {a.summary.deployments}", "",
        f"**{headline(a)}**", "", "## Metrics", "",
        *_md(["Metric", "Value", "Detail", "Band"], metric_rows(a.summary)),
        "## Per service", "", *_md(SERVICE_HEADER, service_rows(a)),
        "## Weekly trend", "", *_md(WEEK_HEADER, _weekly_rows(a)),
        "## Counters", "", *[f"- {c}" for c in _counters(a.summary)], "",
    ]
    if a.warnings:
        out += ["## Warnings", "", *[f"- {w}" for w in a.warnings], ""]
    out += ["## Definitions", "", DEFINITIONS, "", "## Assumptions and limitations", "", LIMITS, "", "## Responsible use", "", FOOTER, ""]
    return "\n".join(out)


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 4)


def metrics_dict(m: Metrics) -> dict[str, object]:
    """Return a JSON-ready dictionary for one scope."""
    def stats(s: object) -> dict[str, object]:
        return {k: _r(v) if isinstance(v, float) else v for k, v in vars(s).items()}

    return {
        "deployments": m.deployments, "successes": m.successes, "per_day": _r(m.per_day), "per_week": _r(m.per_week),
        "deploy_days": m.deploy_days, "failed_changes": m.failed_changes, "change_failure_rate": _r(m.cfr),
        "lead_time_hours": stats(m.lead), "time_to_restore_hours": stats(m.ttr), "bands": m.bands,
        "weakest": m.weakest,
        "counters": {"unshipped": m.unshipped, "in_failed_deployment": m.in_failed,
                     "open_incidents": m.open_incidents, "excluded_negative_lead_times": m.negative},
    }


def render_json(a: Analysis) -> str:
    """Render the JSON report with sorted keys."""
    doc = {
        "team": a.team, "headline": headline(a),
        "window": {"start": a.start.isoformat(), "end": a.end.isoformat(), "days": a.cfg.window_days},
        "filters": {"environment": a.cfg.environment, "services": list(a.cfg.services)},
        "summary": metrics_dict(a.summary),
        "services": {k: metrics_dict(v) for k, v in a.services.items()},
        "weekly": a.weekly, "warnings": a.warnings,
        "definitions": DEFINITIONS, "limitations": LIMITS, "responsible_use": FOOTER,
    }
    return json.dumps(doc, indent=2, sort_keys=True) + "\n"


def _csv(header: list[str], rows: list[list[object]]) -> str:
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(header)
    wr.writerows(rows)
    return buf.getvalue()


def render_csv(a: Analysis) -> str:
    """Render the weekly trend as CSV."""
    return _csv(["week_start", "deployments", "successes", "failed_changes"],
                [[w["week_start"], w["deployments"], w["successes"], w["failed_changes"]] for w in a.weekly])


def _f(x: float | None) -> str:
    return "" if x is None else f"{x:.4f}"


def tables(a: Analysis) -> dict[str, str]:
    """Return the per-table CSV texts keyed by file name."""
    m = a.summary
    summary = [
        ["frequency_per_day", _f(m.per_day), m.bands["frequency"]],
        ["lead_time_median_hours", _f(m.lead.median), m.bands["lead_time"]],
        ["lead_time_p90_hours", _f(m.lead.p90), ""],
        ["change_failure_rate", _f(m.cfr), m.bands["change_failure_rate"]],
        ["time_to_restore_median_hours", _f(m.ttr.median), m.bands["time_to_restore"]],
        ["time_to_restore_p90_hours", _f(m.ttr.p90), ""],
    ]
    services = [
        [s, v.deployments, v.successes, _f(v.per_day), v.failed_changes, _f(v.cfr), v.lead.n, _f(v.lead.median),
         v.ttr.n, _f(v.ttr.median), v.open_incidents] for s, v in a.services.items()
    ]
    return {
        "summary.csv": _csv(["metric", "value", "band"], summary),
        "weekly.csv": render_csv(a),
        "services.csv": _csv(["service", "deployments", "successes", "per_day", "failed_changes", "cfr",
                              "lead_n", "lead_median_h", "ttr_n", "ttr_median_h", "open_incidents"], services),
        "lead_times.csv": _csv(["change_id", "service", "deploy_id", "hours"], [[c, s, d, _f(h)] for c, s, d, h in a.lead_rows]),
        "incidents.csv": _csv(["incident_id", "service", "started_at", "hours_to_restore"], [[i, s, t, _f(h)] for i, s, t, h in a.incident_rows]),
    }


def service_markdown(a: Analysis, service: str) -> str:
    """Render a per-service Markdown page."""
    m = a.services[service]
    out = [f"# {a.team} / {service}", "", f"Window {a.start} to {a.end} ({a.cfg.window_days} days), {a.cfg.environment}.", "",
           *_md(["Metric", "Value", "Detail", "Band"], metric_rows(m)), "## Counters", "", *[f"- {c}" for c in _counters(m)], "",
           "## Responsible use", "", FOOTER, ""]
    return "\n".join(out)


def bands_text() -> str:
    """Render the band table as text."""
    return "\n".join(_table(["Metric", "Elite", "High", "Medium", "Low"], [list(r) for r in BAND_TABLE])) + "\n"


def bands_markdown() -> str:
    """Render the band table as Markdown."""
    return "\n".join(_md(["Metric", "Elite", "High", "Medium", "Low"], [list(r) for r in BAND_TABLE]))


def bands_csv() -> str:
    """Render the band table as CSV."""
    return _csv(["metric", "elite", "high", "medium", "low"], [list(r) for r in BAND_TABLE])
