"""Examples 5 and 6: errors and warnings with file names and line numbers."""

from __future__ import annotations

from pathlib import Path

import pytest

from dora_pulse.loader import load_team
from dora_pulse.models import DataError
from tests.conftest import HEADER_C, HEADER_D, HEADER_I, SMALL, team

D1 = "d1,2025-03-03T10:00:00Z,api,production,success\n"


def problems(tmp: Path, d: str, c: str | None = None, i: str | None = None) -> list[str]:
    with pytest.raises(DataError) as exc:
        load_team(team(tmp, d, c, i))
    return exc.value.problems


@pytest.mark.parametrize(("d", "c", "i", "expected"), [
    ("deploy_id,timestamp\n", None, None, "deployments.csv:1: missing column(s): service, environment, status"),
    ("", None, None, "deployments.csv:1: file is empty"),
    (HEADER_D, None, None, "deployments.csv:1: no deployments found"),
    (HEADER_D + D1 + D1, None, None, "deployments.csv:3: duplicate deploy_id 'd1'"),
    (HEADER_D + "d1,2025-03-03T10:00:00Z,api,production,done\n", None, None, "deployments.csv:2: invalid status 'done'"),
    (HEADER_D + "d1,yesterday,api,production,success\n", None, None, "deployments.csv:2: cannot parse timestamp 'yesterday'"),
    (HEADER_D + "d1,2025-03-03T10:00:00Z,a pi,production,success\n", None, None, "deployments.csv:2: invalid service 'a pi'"),
    (HEADER_D + "d1,2025-03-03T10:00:00Z,api,prod uction,success\n", None, None, "deployments.csv:2: invalid environment 'prod uction'"),
    (HEADER_D + D1, HEADER_C + "c1,api,2025-03-02T10:00:00Z,2025-03-01T10:00:00Z,d1\n", None,
     "changes.csv:2: merged_at is before first_commit_at"),
    (HEADER_D + D1, HEADER_C + "c1,api,2025-03-01T10:00:00Z,,d1\nc1,api,2025-03-01T10:00:00Z,,d1\n", None,
     "changes.csv:3: duplicate change_id 'c1'"),
    (HEADER_D + D1, HEADER_C + "c1,api,2025-03-01T10:00:00Z,,dX\n", None, "changes.csv:2: unknown deploy_id 'dX'"),
    (HEADER_D + D1, None, HEADER_I + "i1,api,2025-03-02T10:00:00Z,2025-03-01T10:00:00Z,\n",
     "incidents.csv:2: resolved_at is before started_at"),
    (HEADER_D + D1, None, HEADER_I + "i1,api,2025-03-02T10:00:00Z,,\ni1,api,2025-03-02T10:00:00Z,,\n",
     "incidents.csv:3: duplicate incident_id 'i1'"),
])
def test_errors(tmp_path: Path, d: str, c: str | None, i: str | None, expected: str) -> None:
    assert any(p.startswith(expected) for p in problems(tmp_path, d, c, i))


def test_warnings(tmp_path: Path) -> None:
    ds = load_team(team(tmp_path, HEADER_D + "d1,2025-03-03T10:00:00,api,production,success\n"))
    text = " | ".join(ds.warnings)
    assert "naive timestamp" in text and "no changes file" in text and "no incidents file" in text
    c = HEADER_C + "c1,web,2025-03-01T10:00:00Z,,d1\n"
    i = HEADER_I + "i1,api,2025-03-04T10:00:00Z,,nope\n"
    ds = load_team(team(tmp_path, HEADER_D + D1, c, i))
    text = " | ".join(ds.warnings)
    assert "differs from deployment service" in text and "'nope' is unknown" in text
    assert ds.incidents[0].caused_by_deploy is None


def test_bom_and_crlf_equal_small(tmp_path: Path) -> None:
    out = tmp_path / "t"
    out.mkdir()
    for name in ("deployments.csv", "changes.csv", "incidents.csv"):
        raw = (SMALL / name).read_text(encoding="utf-8").replace("\n", "\r\n")
        (out / name).write_bytes(b"\xef\xbb\xbf" + raw.encode("utf-8"))
    a, b = load_team(out), load_team(SMALL)
    assert (a.deployments, a.changes, a.incidents) == (b.deployments, b.changes, b.incidents)


def test_missing_deployments_file(tmp_path: Path) -> None:
    with pytest.raises(DataError, match="not found"):
        load_team(tmp_path)
