"""Promises of the fictional sample teams."""

from __future__ import annotations

from pathlib import Path

import pytest

from dora_pulse.analysis import analyze
from dora_pulse.loader import load_team
from dora_pulse.models import Config
from dora_pulse.samples import TEAMS, write_samples


@pytest.fixture(scope="module")
def results(tmp_path_factory: pytest.TempPathFactory) -> dict[str, tuple[object, object]]:
    root: Path = tmp_path_factory.mktemp("samples")
    write_samples(root)
    out = {}
    for t in TEAMS:
        ds = load_team(root / t)
        out[t] = (ds, analyze(ds, Config()))
    return out  # type: ignore[return-value]


def test_every_team_promise(results) -> None:  # type: ignore[no-untyped-def]
    combos = set()
    for ds, a in results.values():
        m = a.summary
        assert len(a.services) >= 2
        assert any(c.deploy_id is None for c in ds.changes)
        assert any(c.deploy_id for c in ds.changes if next(d for d in ds.deployments if d.deploy_id == c.deploy_id).status != "success")
        assert any(i.caused_by_deploy for i in ds.incidents)
        combos.add((m.weakest, m.bands[m.weakest]))
    assert len(combos) >= 3


def test_team_specific_promises(results) -> None:  # type: ignore[no-untyped-def]
    atlas, harbor = results["atlas"][1].summary, results["harbor"][1].summary
    ledger, nimbus = results["ledger"][1].summary, results["nimbus"][1].summary
    assert atlas.bands["frequency"] in ("elite", "high") and atlas.lead.median < 48
    assert harbor.bands["frequency"] == "medium" and harbor.lead.median > 72
    assert ledger.bands["change_failure_rate"] == "low"
    assert nimbus.open_incidents >= 1 and nimbus.ttr.median > 4


def test_generator_is_deterministic(tmp_path: Path) -> None:
    write_samples(tmp_path / "a")
    write_samples(tmp_path / "b")
    for p in (tmp_path / "a").rglob("*.csv"):
        assert p.read_bytes() == (tmp_path / "b" / p.relative_to(tmp_path / "a")).read_bytes()
