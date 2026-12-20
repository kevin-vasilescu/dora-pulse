# Formulas

All dates are UTC. The window is the dates d with as_of - window_days < d <= as_of. Worked numbers come from `tests/fixtures/small` with `--as-of 2025-03-31` and are re-derived by `tools/independent_check.py`.

## Window deployments
Deployments in the configured environment (and services) with a date in the window. Example: d1 to d8 = 8 (d0 is before the window, d9 is staging).

## Failed-change deployment
Status failed or rolled_back, or named by `caused_by_deploy` of any incident. Example: d3, d6 and d5 (named by incident i1) = 3.

## Deployment frequency
Successful window deployments / window_days; per week = per day x 7. Example: 6 / 30 = 0.2 per day, 1.4 per week.

## Lead time
For each change shipped in a successful window deployment: deployment time minus first commit, in hours. Example: 48, 30, 23, 77, 26, 50 hours; median 39.0, mean 254/6, P90 63.5.

## Change failure rate
Failed-change deployments / window deployments. Example: 3 / 8 = 0.375.

## Time to restore
Resolved incidents that started in the window: resolved_at minus started_at, in hours. Example: 3.5, 1.0, 9.0; median 3.5, P90 7.9. Open incidents are counted separately.

## Percentile
Sort ascending, position = p x (n - 1), linear interpolation. Example: [26, 50] at P90 gives 26 + 0.9 x 24 = 47.6.

## Weekly trend
Monday-start weeks from the week of the first window date through the week of as_of, by deployment date, zeros filled.

## Bands
Illustrative defaults; see `dorapulse bands`. Weakest metric = lowest band, ties by the order frequency, lead time, change failure rate, time to restore.
