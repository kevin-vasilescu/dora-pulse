"""Stdlib-only invariants: row order, time shifts and renaming do not change numbers."""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

from dora_pulse.analysis import analyze
from dora_pulse.loader import load_team
from dora_pulse.models import Config
from dora_pulse.samples import write_samples


def numbers(tmp: Path, name: str, **kw) -> list[object]:  # type: ignore[no-untyped-def]
    a = analyze(load_team(tmp / name), Config(**kw))
    m = a.summary
    return [m.deployments, m.successes, m.failed_changes, m.lead.n, m.lead.median, m.ttr.n, m.ttr.median, m.cfr,
            [(w["deployments"], w["successes"], w["failed_changes"]) for w in a.weekly]]


def test_row_permutation_and_totals(tmp_path: Path) -> None:
    write_samples(tmp_path / "s")
    src, dst = tmp_path / "s" / "ledger", tmp_path / "p" / "ledger"
    dst.mkdir(parents=True)
    rnd = random.Random(5)
    for f in src.glob("*.csv"):
        head, *rows = f.read_text(encoding="utf-8").splitlines()
        rnd.shuffle(rows)
        (dst / f.name).write_text("\n".join([head, *rows]) + "\n", encoding="utf-8")
    assert numbers(tmp_path / "s", "ledger") == numbers(tmp_path / "p", "ledger")
    a = analyze(load_team(src), Config())
    assert sum(m.deployments for m in a.services.values()) == a.summary.deployments
    assert sum(m.lead.n for m in a.services.values()) == a.summary.lead.n
    assert sum(int(w["deployments"]) for w in a.weekly) == a.summary.deployments  # type: ignore[call-overload]
    assert a.summary.successes <= a.summary.deployments and 0 <= (a.summary.cfr or 0) <= 1


def test_whole_day_shift_and_widening(tmp_path: Path) -> None:
    write_samples(tmp_path / "s")
    shifted = tmp_path / "shift" / "nimbus"
    shifted.mkdir(parents=True)
    for f in (tmp_path / "s" / "nimbus").glob("*.csv"):
        lines = f.read_text(encoding="utf-8").splitlines()
        out = [lines[0]]
        for line in lines[1:]:
            cells = line.split(",")
            for k, c in enumerate(cells):
                if c.startswith("2025-"):
                    d = date.fromisoformat(c[:10]) + timedelta(days=14)
                    cells[k] = d.isoformat() + c[10:]
            out.append(",".join(cells))
        (shifted / f.name).write_text("\n".join(out) + "\n", encoding="utf-8")
    base = analyze(load_team(tmp_path / "s" / "nimbus"), Config(as_of=date(2025, 3, 31)))
    moved = analyze(load_team(shifted), Config(as_of=date(2025, 4, 14)))
    assert base.summary.bands == moved.summary.bands and base.summary.lead == moved.summary.lead
    wide = analyze(load_team(tmp_path / "s" / "nimbus"), Config(as_of=date(2025, 3, 31), window_days=60))
    assert wide.summary.deployments >= base.summary.deployments and wide.summary.successes >= base.summary.successes
