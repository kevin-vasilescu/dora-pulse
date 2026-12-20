"""CSV loading and validation with file names and line numbers."""

from __future__ import annotations

import csv
import io
import re
from datetime import UTC, datetime
from pathlib import Path

from dora_pulse.models import Change, Dataset, DataError, Deployment, Incident

NAME = re.compile(r"[A-Za-z0-9_.-]+")
STATUSES = ("success", "failed", "rolled_back")
DEPLOY_COLS = ["deploy_id", "timestamp", "service", "environment", "status"]
CHANGE_COLS = ["change_id", "service", "first_commit_at", "merged_at", "deploy_id"]
INCIDENT_COLS = ["incident_id", "service", "started_at", "resolved_at", "caused_by_deploy"]


class _Ctx:
    """Collects problems and warnings for one file."""

    def __init__(self, name: str, errors: list[str], warnings: list[str]) -> None:
        self.name, self.errors, self.warnings = name, errors, warnings
        self.naive: list[int] = []

    def err(self, line: int, msg: str) -> None:
        self.errors.append(f"{self.name}:{line}: {msg}")

    def ts(self, line: int, field: str, raw: str, required: bool) -> datetime | None:
        raw = raw.strip()
        if not raw:
            if required:
                self.err(line, f"{field} is required")
            return None
        try:
            value = datetime.fromisoformat(raw)
        except ValueError:
            self.err(line, f"cannot parse {field} '{raw}' as an ISO 8601 timestamp")
            return None
        if value.tzinfo is None:
            self.naive.append(line)
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    def finish(self) -> None:
        if self.naive:
            self.warnings.append(
                f"{self.name}: {len(self.naive)} naive timestamp(s) taken as UTC (first at line {self.naive[0]})"
            )


def _rows(path: Path, cols: list[str], ctx: _Ctx) -> list[tuple[int, dict[str, str]]]:
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except OSError as exc:
        ctx.err(1, f"cannot read file: {exc.strerror}")
        return []
    except UnicodeDecodeError:
        ctx.err(1, "file is not valid UTF-8")
        return []
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if header is None:
        ctx.err(1, "file is empty")
        return []
    header = [h.strip() for h in header]
    missing = [c for c in cols if c not in header]
    if missing:
        ctx.err(1, f"missing column(s): {', '.join(missing)}")
        return []
    out: list[tuple[int, dict[str, str]]] = []
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        padded = row + [""] * (len(header) - len(row))
        out.append((reader.line_num, dict(zip(header, padded, strict=False))))
    return out


def _name(ctx: _Ctx, line: int, field: str, value: str) -> str:
    value = value.strip()
    if not NAME.fullmatch(value):
        ctx.err(line, f"invalid {field} '{value}': use letters, digits, '_', '.' or '-'")
    return value


def _load_deployments(path: Path, errors: list[str], warnings: list[str]) -> list[Deployment]:
    ctx = _Ctx(path.name, errors, warnings)
    rows = _rows(path, DEPLOY_COLS, ctx)
    out: list[Deployment] = []
    seen: set[str] = set()
    for line, r in rows:
        did = r["deploy_id"].strip()
        if not did:
            ctx.err(line, "deploy_id is empty")
        elif did in seen:
            ctx.err(line, f"duplicate deploy_id '{did}'")
        seen.add(did)
        ts = ctx.ts(line, "timestamp", r["timestamp"], True)
        svc = _name(ctx, line, "service", r["service"])
        env = _name(ctx, line, "environment", r["environment"])
        status = r["status"].strip().lower()
        if status not in STATUSES:
            ctx.err(line, f"invalid status '{r['status'].strip()}': use success, failed or rolled_back")
        if ts is not None and did:
            out.append(Deployment(did, ts, svc, env, status))
    if not rows and not errors:
        ctx.err(1, "no deployments found")
    ctx.finish()
    return out


def _load_changes(path: Path, deploys: dict[str, Deployment], errors: list[str], warnings: list[str]) -> list[Change]:
    ctx = _Ctx(path.name, errors, warnings)
    out: list[Change] = []
    seen: set[str] = set()
    for line, r in _rows(path, CHANGE_COLS, ctx):
        cid = r["change_id"].strip()
        if not cid:
            ctx.err(line, "change_id is empty")
        elif cid in seen:
            ctx.err(line, f"duplicate change_id '{cid}'")
        seen.add(cid)
        svc = _name(ctx, line, "service", r["service"])
        first = ctx.ts(line, "first_commit_at", r["first_commit_at"], True)
        merged = ctx.ts(line, "merged_at", r["merged_at"], False)
        if first and merged and merged < first:
            ctx.err(line, "merged_at is before first_commit_at")
        dep = r["deploy_id"].strip() or None
        if dep is not None and dep not in deploys:
            ctx.err(line, f"unknown deploy_id '{dep}'")
        elif dep is not None and deploys[dep].service != svc:
            warnings.append(f"{path.name}:{line}: change service '{svc}' differs from deployment service (used anyway)")
        if first is not None and cid:
            out.append(Change(cid, svc, first, merged, dep))
    ctx.finish()
    return out


def _load_incidents(path: Path, deploys: dict[str, Deployment], errors: list[str], warnings: list[str]) -> list[Incident]:
    ctx = _Ctx(path.name, errors, warnings)
    out: list[Incident] = []
    seen: set[str] = set()
    for line, r in _rows(path, INCIDENT_COLS, ctx):
        iid = r["incident_id"].strip()
        if not iid:
            ctx.err(line, "incident_id is empty")
        elif iid in seen:
            ctx.err(line, f"duplicate incident_id '{iid}'")
        seen.add(iid)
        svc = _name(ctx, line, "service", r["service"])
        start = ctx.ts(line, "started_at", r["started_at"], True)
        end = ctx.ts(line, "resolved_at", r["resolved_at"], False)
        if start and end and end < start:
            ctx.err(line, "resolved_at is before started_at")
        cause = r["caused_by_deploy"].strip() or None
        if cause is not None and cause not in deploys:
            warnings.append(f"{path.name}:{line}: caused_by_deploy '{cause}' is unknown and was ignored")
            cause = None
        if start is not None and iid:
            out.append(Incident(iid, svc, start, end, cause))
    ctx.finish()
    return out


def load_team(
    team_dir: Path,
    deployments: Path | None = None,
    changes: Path | None = None,
    incidents: Path | None = None,
) -> Dataset:
    """Load and validate a team's CSV files.

    Args:
        team_dir: Directory holding deployments.csv, changes.csv and incidents.csv.
        deployments: Optional explicit path for the deployments file.
        changes: Optional explicit path for the changes file.
        incidents: Optional explicit path for the incidents file.

    Returns:
        The validated dataset.

    Raises:
        DataError: With every problem found, each carrying file name and line number.
    """
    d_path = deployments or team_dir / "deployments.csv"
    c_path = changes or team_dir / "changes.csv"
    i_path = incidents or team_dir / "incidents.csv"
    if not d_path.is_file():
        raise DataError([f"{d_path.name}: file not found"])
    errors: list[str] = []
    warnings: list[str] = []
    deps = _load_deployments(d_path, errors, warnings)
    by_id = {d.deploy_id: d for d in deps}
    chg: list[Change] = []
    inc: list[Incident] = []
    has_c, has_i = c_path.is_file(), i_path.is_file()
    if has_c:
        chg = _load_changes(c_path, by_id, errors, warnings)
    else:
        warnings.append("no changes file: lead time is n/a")
    if has_i:
        inc = _load_incidents(i_path, by_id, errors, warnings)
    else:
        warnings.append("no incidents file: time to restore is n/a")
    if errors:
        raise DataError(errors)
    return Dataset(team_dir.name or "team", deps, chg, inc, has_c, has_i, warnings)
