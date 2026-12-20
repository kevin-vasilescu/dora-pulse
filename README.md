# dora-pulse

Compute the four DORA delivery metrics from plain CSV exports of deployments, changes and incidents, with weekly trends, per-service breakdowns, bands and CI gates.

![CI](https://github.com/kevin-vasilescu/dora-pulse/actions/workflows/ci.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)

> **Responsible use.** These metrics describe a delivery system, not individual people, and must not be used to rank or evaluate engineers. Any metric used as a target gets gamed (Goodhart's law), so use them to find bottlenecks and to compare a team with its own past. Band thresholds are illustrative defaults (published bands change between DORA reports) and are not an official classification. The sample teams are fictional.

## Why this exists

DORA numbers are often computed in ad hoc spreadsheets with unstated definitions, so two teams cannot compare them and nobody can audit them. dora-pulse computes them from three CSV files with every definition written down in [docs/formulas.md](docs/formulas.md). It has zero runtime dependencies.

## Install

```bash
pip install git+https://github.com/kevin-vasilescu/dora-pulse.git
```

Python 3.11+.

## Quickstart

```bash
dorapulse sample --out ./tmp
dorapulse validate ./tmp/atlas
dorapulse analyze ./tmp/atlas
dorapulse bands
```

Real output of `validate`:

```text
OK atlas: 140 deployments, 385 changes, 16 incidents
```

Real headlines of `analyze` on the four fictional sample teams (default window, 30 days):

```text
atlas   39 successful deployments (1.30 per day, Elite). Median lead time 13.5 h (Elite). Change failure rate 9.5% (High). Median time to restore 0.7 h (Elite). Weakest: change failure rate (High).
harbor  2 successful deployments (0.07 per day, Medium). Median lead time 119.7 h (High). Change failure rate 33.3% (Low). Median time to restore 0.5 h (Elite). Weakest: change failure rate (Low).
ledger  9 successful deployments (0.30 per day, High). Median lead time 42.1 h (High). Change failure rate 36.4% (Low). Median time to restore 0.9 h (Elite). Weakest: change failure rate (Low).
nimbus  23 successful deployments (0.77 per day, High). Median lead time 22.5 h (Elite). Change failure rate 4.2% (Elite). Median time to restore 7.6 h (High). Weakest: deployment frequency (High).
```

`bands`:

```text
Metric                          Elite    High     Medium   Low
deployment frequency (per day)  >= 1.0   >= 1/7   >= 1/30  below 1/30
median lead time (hours)        < 24     < 168    < 720    720 or more
change failure rate             <= 0.05  <= 0.10  <= 0.15  above 0.15
median time to restore (hours)  < 1      < 24     < 168    168 or more
```

## Input files

A team directory holds `deployments.csv`, `changes.csv` and `incidents.csv` (the team name is the directory name). Changes and incidents are optional; their metrics become n/a.

| File | Columns |
| --- | --- |
| deployments.csv | `deploy_id,timestamp,service,environment,status` (status: success, failed, rolled_back) |
| changes.csv | `change_id,service,first_commit_at,merged_at,deploy_id` (blank deploy_id means not shipped) |
| incidents.csv | `incident_id,service,started_at,resolved_at,caused_by_deploy` (blank resolved_at means open) |

Timestamps are ISO 8601; offsets are converted to UTC and naive values are taken as UTC with a warning. Export from your tools with whatever reporting or API access they offer and map the columns; the tool does not connect to any vendor.

## Reading the metrics

- Deployment frequency counts successful production deployments per day in the window.
- Lead time is the time from a change's first commit to its successful deployment. Read the P90 as well as the median.
- Change failure rate is the share of deployments that failed, were rolled back, or were blamed by an incident.
- Time to restore is how long resolved incidents took. Open incidents are counted separately.

## CI gate

```yaml
- run: pip install git+https://github.com/kevin-vasilescu/dora-pulse.git
- run: dorapulse analyze ./metrics/my-team --fail-below low
```

`--fail-below LEVEL` exits 3 when the weakest metric's band ranks below LEVEL.

## Python API

```python
from pathlib import Path
from dora_pulse.analysis import analyze
from dora_pulse.loader import load_team
from dora_pulse.models import Config
from dora_pulse.report import headline

result = analyze(load_team(Path("metrics/my-team")), Config(window_days=30))
print(headline(result))
```

## CLI

| Command | Purpose |
| --- | --- |
| `analyze TEAM_DIR` | Options: `--deployments`, `--changes`, `--incidents`, `--window-days N`, `--as-of YYYY-MM-DD`, `--environment NAME`, `--service NAME` (repeatable), `--fail-below low`, `medium`, `high` or `elite`, `--format text`, `md`, `json` or `csv`, `--out PATH`, `--out-dir DIR --formats md,json,csv`, `--per-service` |
| `validate TEAM_DIR` | Problems with file names and line numbers |
| `sample --out DIR` | Write the four fictional teams |
| `bands` | Print the band table (`--format text`, `md` or `csv`) |

Exit codes: `0` success, `1` data or validation error, `2` usage error, `3` below `--fail-below`.

## Repository map

- `src/dora_pulse/` the package
- `tests/` pytest suite and the small fixture with hand-calculated expectations
- `tools/` `independent_check.py`, which recomputes the worked examples without importing the package
- `docs/` formulas and decisions

## Limitations

- Bands are illustrative.
- A deployment-level failure definition cannot see failures nobody recorded.
- Lead time starts at the first commit, which some teams define differently.
- Incidents must be linked to deployments by you for the failure rate to reflect them.
- Medians hide tails, so also read P90; small windows give unstable rates.
- Multi-environment or multi-region rollouts must be reduced to one row per release.
- Not implemented in this version: HTML reports, SVG charts, per-service HTML pages, a composite GitHub Action and demo pages (see [docs/decisions.md](docs/decisions.md)).

## Privacy

No network access, no telemetry, and no personal data is needed, so do not include author names in exports.

## Roadmap

HTML and SVG reports, a composite GitHub Action, vendor exporters, comparison of two windows, rework rate.

## License

MIT, see [LICENSE](LICENSE).
