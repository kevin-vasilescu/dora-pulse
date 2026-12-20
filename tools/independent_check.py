"""Recompute the worked examples without importing the package.

Run: python tools/independent_check.py (exits non-zero on any mismatch).
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "small"
failures: list[str] = []


def check(name: str, got: object, want: object) -> None:
    ok = abs(got - want) < 1e-9 if isinstance(got, float) and isinstance(want, (int, float)) else got == want
    if not ok:
        failures.append(f"{name}: got {got!r}, want {want!r}")


def pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    v = sorted(values)
    pos = p * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def rows(name: str) -> list[dict[str, str]]:
    with (FIXTURE / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def compute(end: str, days: int, env: str = "production", service: str | None = None) -> dict[str, object]:
    end_d = datetime.fromisoformat(end).date()
    start_d = end_d - timedelta(days=days - 1)
    deps = [r for r in rows("deployments.csv")
            if r["environment"] == env and (service is None or r["service"] == service)
            and start_d <= ts(r["timestamp"]).date() <= end_d]
    by_id = {r["deploy_id"]: r for r in deps}
    blamed = {r["caused_by_deploy"] for r in rows("incidents.csv") if r["caused_by_deploy"]}
    ok = [r for r in deps if r["status"] == "success"]
    failed = [r for r in deps if r["status"] != "success" or r["deploy_id"] in blamed]
    leads = []
    for c in rows("changes.csv"):
        d = by_id.get(c["deploy_id"])
        if d and d["status"] == "success" and (service is None or c["service"] == service):
            leads.append((ts(d["timestamp"]) - ts(c["first_commit_at"])).total_seconds() / 3600)
    ttr, open_n = [], 0
    for i in rows("incidents.csv"):
        if service is not None and i["service"] != service:
            continue
        if start_d <= ts(i["started_at"]).date() <= end_d:
            if i["resolved_at"]:
                ttr.append((ts(i["resolved_at"]) - ts(i["started_at"])).total_seconds() / 3600)
            else:
                open_n += 1
    return {"deps": len(deps), "ok": len(ok), "per_day": len(ok) / days, "failed": len(failed),
            "cfr": len(failed) / len(deps) if deps else None, "lead": sorted(leads),
            "lead_median": pct(leads, 0.5), "lead_p90": pct(leads, 0.9), "ttr_median": pct(ttr, 0.5),
            "ttr_p90": pct(ttr, 0.9), "ttr_n": len(ttr), "open": open_n}


r = compute("2025-03-31", 30)
check("ex1 deps", r["deps"], 8)
check("ex1 ok", r["ok"], 6)
check("ex1 per_day", r["per_day"], 0.2)
check("ex1 failed", r["failed"], 3)
check("ex1 cfr", r["cfr"], 0.375)
check("ex1 lead", r["lead"], [23.0, 26.0, 30.0, 48.0, 50.0, 77.0])
check("ex1 lead median", r["lead_median"], 39.0)
check("ex1 lead mean", sum(r["lead"]) / 6, 254 / 6)  # type: ignore[arg-type]
check("ex1 lead p90", r["lead_p90"], 63.5)
check("ex1 ttr median", r["ttr_median"], 3.5)
check("ex1 ttr p90", r["ttr_p90"], 7.9)
check("ex1 open", r["open"], 1)
r = compute("2025-03-31", 7)
check("ex2 deps", r["deps"], 2)
check("ex2 per_day", r["per_day"], 2 / 7)
check("ex2 cfr", r["cfr"], 0.0)
check("ex2 lead median", r["lead_median"], 38.0)
check("ex2 lead p90", r["lead_p90"], 47.6)
check("ex2 ttr n", r["ttr_n"], 0)
check("ex2 open", r["open"], 1)
r = compute("2025-03-31", 30, service="web")
check("ex2 web deps", r["deps"], 3)
check("ex2 web cfr", r["cfr"], 1 / 3)
r = compute("2025-03-31", 30, service="api")
check("ex1 api per_day", r["per_day"], 4 / 30)
check("ex1 api lead median", r["lead_median"], 39.0)
check("ex1 api ttr median", r["ttr_median"], 6.25)
check("ex3 1..10 median", pct([float(x) for x in range(1, 11)], 0.5), 5.5)
check("ex3 1..10 p90", pct([float(x) for x in range(1, 11)], 0.9), 9.1)
check("ex3 [2,4] p90", pct([2.0, 4.0], 0.9), 3.8)
check("ex3 empty", pct([], 0.5), None)
if failures:
    print("\n".join(failures))
    sys.exit(1)
print("independent check: all examples match")
