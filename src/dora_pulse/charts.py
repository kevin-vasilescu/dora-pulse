"""Inline and standalone SVG charts with text equivalents."""

from __future__ import annotations

from html import escape

from dora_pulse.analysis import Analysis
from dora_pulse.bands import LABELS, METRICS

XMLNS = "http://www.w3.org/2000/svg"
BINS = [("0-24 h", 0.0, 24.0), ("24-72 h", 24.0, 72.0), ("72-168 h", 72.0, 168.0),
        ("168-336 h", 168.0, 336.0), ("336+ h", 336.0, float("inf"))]
LIGHT = {"bg": "#ffffff", "text": "#111111", "bar": "#1f5fa8", "fail": "#b3261e", "axis": "#595959",
         "elite": "#0b4f2e", "high": "#0a3d73", "medium": "#6b3f00", "low": "#8a1111", "n/a": "#4a4a4a"}
STYLE = (
    "svg text{font:12px system-ui,sans-serif}.bg{fill:%(bg)s}.t{fill:%(text)s}.bar{fill:%(bar)s}"
    ".fail{fill:%(fail)s}.axis{stroke:%(axis)s;stroke-width:1}.on{fill:#ffffff}"
    ".s-elite{fill:%(elite)s}.s-high{fill:%(high)s}.s-medium{fill:%(medium)s}.s-low{fill:%(low)s}.s-na{fill:%(n/a)s}"
) % LIGHT


def histogram(hours: list[float]) -> list[tuple[str, int]]:
    """Count lead times per fixed bin."""
    return [(label, sum(1 for h in hours if lo <= h < hi)) for label, lo, hi in BINS]


def _wrap(title: str, desc: str, body: str, width: int, height: int, standalone: bool) -> str:
    ns = f' xmlns="{XMLNS}"' if standalone else ""
    style = f"<style>{STYLE}</style>" if standalone else ""
    bg = f'<rect class="bg" width="{width}" height="{height}"/>' if standalone else ""
    return (f'<svg{ns} viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d">'
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>{style}{bg}{body}</svg>')


def weekly_chart(a: Analysis, standalone: bool = False) -> str:
    """Weekly deployments with failed changes overlaid."""
    rows = a.weekly
    top = max([int(r["deployments"]) for r in rows] + [1])  # type: ignore[call-overload]
    width, height, base = 640, 240, 190
    slot = 600 / len(rows)
    parts = [f'<line class="axis" x1="30" y1="{base}" x2="630" y2="{base}"/>']
    for i, r in enumerate(rows):
        x = 30 + i * slot
        dep, bad = int(r["deployments"]), int(r["failed_changes"])  # type: ignore[call-overload]
        h1, h2 = 150 * dep / top, 150 * bad / top
        parts.append(f'<rect class="bar" x="{x + slot * 0.15:.1f}" y="{base - h1:.1f}" width="{slot * 0.7:.1f}" height="{h1:.1f}"/>')
        parts.append(f'<rect class="fail" x="{x + slot * 0.3:.1f}" y="{base - h2:.1f}" width="{slot * 0.4:.1f}" height="{h2:.1f}"/>')
        parts.append(f'<text class="t" x="{x + slot / 2:.1f}" y="{base - h1 - 4:.1f}" text-anchor="middle">{dep}/{bad}</text>')
        parts.append(f'<text class="t" x="{x + slot / 2:.1f}" y="{base + 16}" text-anchor="middle">{escape(str(r["week_start"])[5:])}</text>')
    parts.append(f'<text class="t" x="30" y="18">Deployments (blue) and failed changes (red) per week; labels show deployments/failed</text>')
    return _wrap("Weekly deployments and failed changes", f"{len(rows)} weeks, Monday start", "".join(parts), width, height, standalone)


def lead_chart(a: Analysis, standalone: bool = False) -> str:
    """Lead-time histogram."""
    counts = histogram([h for *_, h in a.lead_rows])
    top = max([c for _, c in counts] + [1])
    parts = ['<line class="axis" x1="30" y1="190" x2="630" y2="190"/>']
    slot = 600 / len(counts)
    for i, (label, n) in enumerate(counts):
        h = 150 * n / top
        x = 30 + i * slot
        parts.append(f'<rect class="bar" x="{x + slot * 0.15:.1f}" y="{190 - h:.1f}" width="{slot * 0.7:.1f}" height="{h:.1f}"/>')
        parts.append(f'<text class="t" x="{x + slot / 2:.1f}" y="{186 - h:.1f}" text-anchor="middle">{n}</text>')
        parts.append(f'<text class="t" x="{x + slot / 2:.1f}" y="206" text-anchor="middle">{escape(label)}</text>')
    parts.append('<text class="t" x="30" y="18">Changes per lead-time bin (hours from first commit to deployment)</text>')
    return _wrap("Lead time histogram", "Five bins from 0-24 hours to 336 hours or more", "".join(parts), 640, 240, standalone)


def bands_chart(a: Analysis, standalone: bool = False) -> str:
    """The four bands as a labelled strip."""
    b = a.summary.bands
    parts = []
    for i, m in enumerate(METRICS):
        x = 10 + i * 155
        cls = "s-" + b[m].replace("/", "")
        parts.append(f'<rect class="{cls}" x="{x}" y="30" width="145" height="70" rx="6"/>')
        parts.append(f'<text class="on" x="{x + 72}" y="58" text-anchor="middle">{escape(LABELS[m])}</text>')
        parts.append(f'<text class="on" x="{x + 72}" y="82" text-anchor="middle">{escape(b[m].upper())}</text>')
    return _wrap("Bands by metric", "Four metrics with their illustrative band", "".join(parts), 640, 110, standalone)


CHARTS = {"weekly": weekly_chart, "lead-time": lead_chart, "bands": bands_chart}
