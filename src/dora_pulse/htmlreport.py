"""Self-contained HTML pages (inline CSS, no scripts, no external requests)."""

from __future__ import annotations

from html import escape

from dora_pulse.analysis import Analysis, Metrics
from dora_pulse.charts import bands_chart, histogram, lead_chart, weekly_chart
from dora_pulse.report import (
    DEFINITIONS, FOOTER, LIMITS, SERVICE_HEADER, WEEK_HEADER, headline, hours, metric_rows, percent,
    service_rows,
)

PALETTE = {
    "light": {"bg": "#ffffff", "text": "#111111", "muted": "#3d3d3d", "link": "#0a3d73", "bar": "#1f5fa8", "fail": "#b3261e"},
    "dark": {"bg": "#121212", "text": "#f2f2f2", "muted": "#d0d0d0", "link": "#a8c8ff", "bar": "#6ea8fe", "fail": "#ff8a80"},
}
BADGES = {"elite": "#0b4f2e", "high": "#0a3d73", "medium": "#6b3f00", "low": "#8a1111", "n/a": "#4a4a4a"}
CSS = """
:root{--bg:#ffffff;--text:#111111;--muted:#3d3d3d;--link:#0a3d73;--bar:#1f5fa8;--fail:#b3261e;--zebra:#f0f0f0;--line:#767676}
@media (prefers-color-scheme:dark){:root{--bg:#121212;--text:#f2f2f2;--muted:#d0d0d0;--link:#a8c8ff;--bar:#6ea8fe;--fail:#ff8a80;--zebra:#1e1e1e;--line:#8c8c8c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header.bar{position:sticky;top:0;background:var(--bg);border-bottom:2px solid var(--line);padding:.6rem 1rem;font-weight:600;z-index:1}
header.bar a{color:var(--link)}main{max-width:62rem;margin:0 auto;padding:1rem}
h1{font-size:1.6rem;margin:.5rem 0}h2{font-size:1.2rem;margin-top:2rem;border-bottom:1px solid var(--line)}
.callout{border-left:6px solid var(--line);padding:.75rem 1rem;background:var(--zebra);margin:1rem 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(13rem,1fr));gap:1rem}
.card{border:1px solid var(--line);border-radius:8px;padding:.8rem}.card .name{color:var(--muted)}.card .value{font-size:1.6rem;font-weight:700}
.badge{display:inline-block;color:#ffffff;border-radius:999px;padding:0 .7rem;font-size:.85rem;font-weight:700;letter-spacing:.04em}
.b-elite{background:#0b4f2e}.b-high{background:#0a3d73}.b-medium{background:#6b3f00}.b-low{background:#8a1111}.b-na{background:#4a4a4a}
table{border-collapse:collapse;width:100%;margin:.5rem 0}th,td{text-align:left;padding:.35rem .6rem;border-bottom:1px solid var(--line)}
tbody tr:nth-child(even){background:var(--zebra)}.scroll{overflow-x:auto}
svg{max-width:100%;height:auto}svg text{font:12px system-ui,sans-serif}svg .t{fill:var(--text)}svg .bar{fill:var(--bar)}svg .fail{fill:var(--fail)}
svg .axis{stroke:var(--line);stroke-width:1}svg .on{fill:#ffffff}
svg .s-elite{fill:#0b4f2e}svg .s-high{fill:#0a3d73}svg .s-medium{fill:#6b3f00}svg .s-low{fill:#8a1111}svg .s-na{fill:#4a4a4a}
footer{margin:2rem 0;color:var(--muted)}
@media print{@page{size:A4;margin:15mm}header.bar{position:static}body{font-size:11pt}.callout{break-inside:avoid}}
"""


def _badge(band: str) -> str:
    cls = "b-" + band.replace("/", "")
    return f'<span class="badge {cls}">{escape(band.upper())}</span>'


def _table(header: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in header)
    body = "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _cards(m: Metrics) -> str:
    items = [
        ("Deployment frequency", f"{m.per_day:.2f} per day", m.bands["frequency"]),
        ("Median lead time", f"{hours(m.lead.median)} h", m.bands["lead_time"]),
        ("Change failure rate", percent(m.cfr), m.bands["change_failure_rate"]),
        ("Median time to restore", f"{hours(m.ttr.median)} h", m.bands["time_to_restore"]),
    ]
    return '<div class="cards">' + "".join(
        f'<div class="card"><div class="name">{escape(n)}</div><div class="value">{escape(v)}</div>{_badge(b)}</div>'
        for n, v, b in items) + "</div>"


def _counters(m: Metrics) -> str:
    return "<ul>" + "".join(f"<li>{escape(t)}</li>" for t in (
        f"unshipped: {m.unshipped}", f"in_failed_deployment: {m.in_failed}",
        f"open_incidents: {m.open_incidents}", f"excluded negative lead times: {m.negative}")) + "</ul>"


def _page(title: str, bar: str, body: str) -> str:
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)}</title>'
            f"<style>{CSS}</style></head><body><header class=\"bar\">{bar}</header><main>{body}</main></body></html>\n")


def render_html(a: Analysis, service_links: bool = False) -> str:
    """Render the team report page."""
    hist = histogram([h for *_, h in a.lead_rows])
    links = ""
    if service_links:
        links = "<p>" + " ".join(f'<a href="services/{escape(s)}.html">{escape(s)}</a>' for s in a.services) + "</p>"
    body = "".join([
        f"<h1>DORA report: {escape(a.team)}</h1>",
        f'<p>Window {a.start} to {a.end} ({a.cfg.window_days} days), environment {escape(a.cfg.environment)}.</p>',
        f'<div class="callout">{escape(headline(a))}</div>', _cards(a.summary),
        "<h2>Bands</h2>", bands_chart(a), _table(["Metric", "Value", "Detail", "Band"], metric_rows(a.summary)),
        "<h2>Weekly trend</h2>", weekly_chart(a), _table(WEEK_HEADER, [[str(w["week_start"]), str(w["deployments"]), str(w["successes"]), str(w["failed_changes"])] for w in a.weekly]),
        "<h2>Lead time distribution</h2>", lead_chart(a), _table(["Bin", "Changes"], [[l, str(n)] for l, n in hist]),
        "<h2>Per service</h2>", links, _table(SERVICE_HEADER, service_rows(a)),
        "<h2>Counters</h2>", _counters(a.summary),
    ])
    if a.warnings:
        body += "<h2>Warnings</h2><ul>" + "".join(f"<li>{escape(w)}</li>" for w in a.warnings) + "</ul>"
    body += (f"<h2>Definitions</h2><p>{escape(DEFINITIONS)}</p><h2>Assumptions and limitations</h2><p>{escape(LIMITS)}</p>"
             f"<footer><strong>Responsible use.</strong> {escape(FOOTER)}</footer>")
    return _page(f"DORA report: {a.team}", f"dora-pulse / {escape(a.team)}", body)


def render_service_html(a: Analysis, service: str) -> str:
    """Render a per-service page."""
    m = a.services[service]
    body = "".join([
        f"<h1>{escape(a.team)} / {escape(service)}</h1>",
        f"<p>Window {a.start} to {a.end} ({a.cfg.window_days} days), environment {escape(a.cfg.environment)}.</p>",
        _cards(m), "<h2>Metrics</h2>", _table(["Metric", "Value", "Detail", "Band"], metric_rows(m)),
        "<h2>Counters</h2>", _counters(m), f"<footer><strong>Responsible use.</strong> {escape(FOOTER)}</footer>",
    ])
    return _page(f"{a.team} / {service}", f'<a href="../report.html">dora-pulse / {escape(a.team)}</a> / {escape(service)}', body)
