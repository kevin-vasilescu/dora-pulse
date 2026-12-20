"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from dora_pulse import __version__
from dora_pulse.analysis import Analysis, analyze
from dora_pulse.bands import LEVELS, rank
from dora_pulse.charts import CHARTS
from dora_pulse.htmlreport import render_html, render_service_html
from dora_pulse.loader import load_team
from dora_pulse.models import Config, DataError
from dora_pulse.report import (
    bands_csv, bands_markdown, bands_text, headline, render_csv, render_json, render_markdown,
    render_text, service_markdown, tables,
)
from dora_pulse.samples import write_samples

RENDERERS = {"text": render_text, "md": render_markdown, "json": render_json, "csv": render_csv, "html": render_html}
EXT = {"text": "txt", "md": "md", "json": "json", "csv": "csv", "html": "html"}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dorapulse", description="Compute the four DORA metrics from CSV exports.")
    p.add_argument("--version", action="version", version=f"dorapulse {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("analyze", help="analyze a team directory")
    a.add_argument("team_dir")
    a.add_argument("--deployments")
    a.add_argument("--changes")
    a.add_argument("--incidents")
    a.add_argument("--window-days", type=int, default=30)
    a.add_argument("--as-of", type=date.fromisoformat, metavar="YYYY-MM-DD")
    a.add_argument("--environment", default="production")
    a.add_argument("--service", action="append", default=[])
    a.add_argument("--fail-below", choices=list(LEVELS))
    a.add_argument("--format", choices=sorted(RENDERERS), default="text")
    a.add_argument("--out")
    a.add_argument("--out-dir")
    a.add_argument("--formats", default="md,json,csv")
    a.add_argument("--per-service", action="store_true")
    a.add_argument("--svg", action="store_true")
    b = sub.add_parser("bands", help="print the band table")
    b.add_argument("--format", choices=["text", "md", "csv"], default="text")
    v = sub.add_parser("validate", help="validate a team directory")
    v.add_argument("team_dir")
    s = sub.add_parser("sample", help="write the fictional sample teams")
    s.add_argument("--out", required=True)
    return p


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _paths(ns: argparse.Namespace) -> tuple[Path, Path | None, Path | None, Path | None]:
    opt = lambda v: Path(v) if v else None  # noqa: E731
    return Path(ns.team_dir), opt(ns.deployments), opt(ns.changes), opt(ns.incidents)


def _analyze(ns: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if not 1 <= ns.window_days <= 365:
        parser.error("--window-days must be between 1 and 365")
    if ns.out and ns.out_dir:
        parser.error("--out and --out-dir cannot be used together")
    formats = [f.strip() for f in ns.formats.split(",") if f.strip()]
    bad = [f for f in formats if f not in RENDERERS]
    if bad:
        parser.error(f"unsupported format '{bad[0]}' (use text, md, json, csv or html)")
    ds = load_team(*_paths(ns))
    cfg = Config(ns.window_days, ns.as_of, ns.environment, tuple(ns.service))
    try:
        result = analyze(ds, cfg)
    except DataError as exc:
        parser.error(str(exc))
    _emit(ns, result, formats)
    weakest = result.summary.weakest
    if ns.fail_below and weakest and rank(result.summary.bands[weakest]) < rank(ns.fail_below):
        return 3
    return 0


def _emit(ns: argparse.Namespace, a: Analysis, formats: list[str]) -> None:
    if ns.out_dir:
        base = Path(ns.out_dir) / a.team
        for fmt in formats:
            text = render_html(a, ns.per_service) if fmt == "html" else RENDERERS[fmt](a)
            _write(base / f"report.{EXT[fmt]}", text)
        for name, text in tables(a).items():
            _write(base / "tables" / name, text)
        if ns.per_service:
            for svc in a.services:
                _write(base / "services" / f"{svc}.md", service_markdown(a, svc))
                _write(base / "services" / f"{svc}.html", render_service_html(a, svc))
        if ns.svg:
            for name, chart in CHARTS.items():
                _write(base / "charts" / f"{name}.svg", chart(a, True) + "\n")
        print(headline(a))
        return
    text = RENDERERS[ns.format](a)
    if ns.out:
        _write(Path(ns.out), text)
        print(headline(a))
    else:
        sys.stdout.write(text)


def _run(ns: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if ns.command == "analyze":
        return _analyze(ns, parser)
    if ns.command == "bands":
        sys.stdout.write({"text": bands_text, "md": bands_markdown, "csv": bands_csv}[ns.format]())
        return 0
    if ns.command == "sample":
        files = write_samples(Path(ns.out))
        print(f"Wrote {len(files)} files to {ns.out}")
        return 0
    ds = load_team(Path(ns.team_dir))
    print(f"OK {ds.team}: {len(ds.deployments)} deployments, {len(ds.changes)} changes, {len(ds.incidents)} incidents")
    for w in ds.warnings:
        print(f"warning: {w}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the exit code (0 ok, 1 data, 2 usage, 3 gate)."""
    parser = _parser()
    try:
        return _run(parser.parse_args(argv), parser)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 0
    except DataError as exc:
        for problem in exc.problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
