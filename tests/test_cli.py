"""CLI exit codes and outputs."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from dora_pulse.cli import main
from tests.conftest import HEADER_D, HEADLINE, SMALL, team

BASE = ["analyze", str(SMALL), "--as-of", "2025-03-31"]


def test_headline_and_gates(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(BASE) == 0
    assert capsys.readouterr().out.startswith(HEADLINE)
    assert main([*BASE, "--fail-below", "medium"]) == 3
    assert main([*BASE, "--fail-below", "low"]) == 0


def test_usage_errors() -> None:
    assert main([*BASE, "--service", "nope"]) == 2
    assert main([*BASE, "--out", "x", "--out-dir", "y"]) == 2
    assert main([*BASE, "--window-days", "366"]) == 2
    assert main([*BASE, "--window-days", "0"]) == 2
    assert main([*BASE, "--format", "html"]) == 2
    assert main([]) == 2


def test_window_7(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([*BASE, "--window-days", "7"]) == 0
    out = capsys.readouterr().out
    assert "2 successful deployments (0.29 per day, High)" in out and "Weakest metric: deployment frequency (High)" in out


def test_validate_and_bands(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", str(SMALL)]) == 0
    bad = team(tmp_path, HEADER_D + "d1,x,api,production,success\n")
    assert main(["validate", str(bad)]) == 1
    assert "deployments.csv:2" in capsys.readouterr().err
    assert main(["bands"]) == 0
    assert "deployment frequency" in capsys.readouterr().out
    assert main(["bands", "--format", "csv"]) == 0


def test_out_dir_and_determinism(tmp_path: Path) -> None:
    args = [*BASE, "--formats", "md,json,csv", "--per-service"]
    assert main([*args, "--out-dir", str(tmp_path / "a")]) == 0
    assert main([*args, "--out-dir", str(tmp_path / "b")]) == 0
    files = sorted(p.relative_to(tmp_path / "a") for p in (tmp_path / "a").rglob("*") if p.is_file())
    assert len(files) == 3 + 5 + 2
    for f in files:
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()
        assert b"\r" not in (tmp_path / "a" / f).read_bytes()


def test_subprocess_smoke() -> None:
    src = str(Path(__file__).resolve().parent.parent / "src")
    env = {**os.environ, "PYTHONPATH": src}
    r = subprocess.run([sys.executable, "-m", "dora_pulse", "--version"], capture_output=True, text=True, check=False, env=env)
    assert r.returncode == 0 and r.stdout.startswith("dorapulse")
