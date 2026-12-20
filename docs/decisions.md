# Decisions

## Scope of v0.1.0
- Context: the full brief asks for 150+ files, HTML and SVG reports, a composite action, demo pages and more.
- Decision: ship the P0 core: loading and validation, four metrics with bands, weekly trend, per-service table, CLI (analyze, validate, sample, bands), text, Markdown, JSON and CSV reports, tests, CI, README, LICENSE.
- Consequence: HTML, SVG, per-service HTML pages, golden tests, Hypothesis tests, CodeQL, docs/demo and manifest tooling are not implemented. `--format html` and `--svg` are rejected as usage errors.

## Example 2 P90
- Context: the brief states P90 47.2 for lead times 26 and 50 in the 7-day window.
- Decision: position 0.9 x (2 - 1) = 0.9, so 26 + 0.9 x 24 = 47.6. The brief's own formula gives 47.6, and tools/independent_check.py agrees. The code and tests use 47.6.

## Sample teams are generated, not committed
- Decision: `dorapulse sample` generates the four fictional teams deterministically from `random.Random(seed).random()` in `dora_pulse.samples`, instead of committing CSV files.
- Consequence: the sample CSVs are not tracked files; tests check the promises on the generated data.

## One-decimal display
- Decision: hours are formatted with Python's `format`, so a value of exactly 6.25 prints as 6.2 (round-half-even on the binary value).

## Environment filter
- Decision: the environment is validated only on deployments; changes and incidents follow only the service filter.

## CI matrix
- Decision: Python 3.14 is omitted from the matrix because it was not checked; 3.11 to 3.13 on Linux plus Windows and macOS on 3.12 are run.
