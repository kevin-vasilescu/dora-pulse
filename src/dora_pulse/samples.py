"""Deterministic generator for the four fictional sample teams."""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta
from pathlib import Path

END = datetime(2025, 3, 31, 23, 59, 59)
PARAMS: dict[str, dict[str, object]] = {
    "atlas": {"seed": 11, "services": ["gateway", "orders", "search"], "days": 90, "n": 140,
              "pfail": 0.07, "lead": 18.0, "inc": 0.15, "dur": 2.0, "open": False, "weekly": 0},
    "harbor": {"seed": 23, "services": ["portal", "billing"], "days": 90, "n": 0,
               "pfail": 0.10, "lead": 150.0, "inc": 0.10, "dur": 3.0, "open": False, "weekly": 8},
    "ledger": {"seed": 37, "services": ["accounts", "ledger-core", "payments"], "days": 90, "n": 40,
               "pfail": 0.35, "lead": 60.0, "inc": 0.20, "dur": 3.0, "open": False, "weekly": 0},
    "nimbus": {"seed": 46, "services": ["auth", "compute", "storage", "network"], "days": 90, "n": 80,
               "pfail": 0.02, "lead": 40.0, "inc": 0.3, "dur": 9.0, "open": True, "weekly": 0},
}
TEAMS = tuple(PARAMS)


def _iso(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate(team: str) -> dict[str, str]:
    """Generate the three CSV texts of a sample team (deterministic).

    Args:
        team: One of atlas, harbor, ledger, nimbus.

    Returns:
        A mapping from file name to CSV text.
    """
    cfg = PARAMS[team]
    rnd = random.Random(int(str(cfg["seed"])))
    services: list[str] = list(cfg["services"])  # type: ignore[call-overload]
    days, count = int(str(cfg["days"])), int(str(cfg["n"]))
    pfail, lead_scale = float(str(cfg["pfail"])), float(str(cfg["lead"]))
    start = END - timedelta(days=days)
    span = days * 86400
    if int(str(cfg["weekly"])):
        step = int(str(cfg["weekly"]))
        stamps = [start + timedelta(days=3 + step * k, hours=9 + int(rnd.random() * 6))
                  for k in range((days - 3) // step + 1)]
    else:
        stamps = sorted(start + timedelta(seconds=int(rnd.random() * span)) for _ in range(count))
    deploys = []
    for k, ts in enumerate(stamps):
        svc = services[int(rnd.random() * len(services)) % len(services)] if not cfg["weekly"] else services[k % len(services)]
        r = rnd.random()
        status = "failed" if r < pfail * 0.7 else "rolled_back" if r < pfail else "success"
        deploys.append([f"d{k + 1:03d}", ts, svc, status])
    if not any(d[3] != "success" for d in deploys):
        deploys[len(deploys) // 3][3] = "failed"
    changes: list[list[str]] = []
    shipped_in_failed = False
    for did, ts, svc, status in deploys:
        if status == "success":
            n = 1 + int(rnd.random() * 5)
        else:
            n = 1 if (not shipped_in_failed or rnd.random() < 0.5) else 0
            shipped_in_failed = True
        for _ in range(n):
            hrs = lead_scale * -math.log(1 - rnd.random() * 0.999) + 1.0
            first = ts - timedelta(seconds=round(hrs * 3600))
            merged = first + timedelta(seconds=round(hrs * 3600 * 0.6))
            changes.append([f"c{len(changes) + 1:04d}", svc, _iso(first), _iso(merged), did])
    for _ in range(3):
        first = END - timedelta(seconds=int(rnd.random() * 2 * 86400) + 3600)
        svc = services[int(rnd.random() * len(services)) % len(services)]
        merged = _iso(min(first + timedelta(hours=4), END)) if rnd.random() < 0.5 else ""
        changes.append([f"c{len(changes) + 1:04d}", svc, _iso(first), merged, ""])
    incidents: list[list[str]] = []
    for k, (did, ts, svc, status) in enumerate(deploys):
        if status != "success" and rnd.random() < 0.8 or status == "success" and rnd.random() < float(str(cfg["inc"])) * 0.4:
            began = ts + timedelta(minutes=5 + int(rnd.random() * 40))
            dur = float(str(cfg["dur"])) * -math.log(1 - rnd.random() * 0.999) + 0.3
            if began > END - timedelta(hours=1):
                continue
            ended = min(began + timedelta(seconds=round(dur * 3600)), END)
            cause = did if k % 7 else ""
            incidents.append([f"i{len(incidents) + 1:03d}", svc, _iso(began), _iso(ended), cause])
    if not any(i[4] for i in incidents):
        did, ts, svc, _ = deploys[len(deploys) // 3]
        began = ts + timedelta(minutes=20)
        incidents.append([f"i{len(incidents) + 1:03d}", svc, _iso(began), _iso(began + timedelta(hours=2)), did])
    if cfg["open"]:
        began = END - timedelta(days=3, hours=5)
        incidents.append([f"i{len(incidents) + 1:03d}", services[0], _iso(began), "", ""])
    return {
        "deployments.csv": _csv(["deploy_id", "timestamp", "service", "environment", "status"],
                                [[d, _iso(t), s, "production", st] for d, t, s, st in deploys]),
        "changes.csv": _csv(["change_id", "service", "first_commit_at", "merged_at", "deploy_id"], changes),
        "incidents.csv": _csv(["incident_id", "service", "started_at", "resolved_at", "caused_by_deploy"], incidents),
    }


def _csv(header: list[str], rows: list[list[str]]) -> str:
    return "\n".join(",".join(r) for r in [header, *rows]) + "\n"


def write_samples(out: Path) -> list[Path]:
    """Write all sample teams under ``out`` and return the written paths."""
    written: list[Path] = []
    for team in TEAMS:
        for name, text in generate(team).items():
            path = out / team / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            written.append(path)
    return written
