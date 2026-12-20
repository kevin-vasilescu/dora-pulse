"""Worked Examples 1 to 4, expectations hand-calculated in comments."""

from __future__ import annotations

from datetime import date

import pytest

from dora_pulse.analysis import analyze
from dora_pulse.bands import failure_rate_band, frequency_band, lead_time_band, restore_band
from dora_pulse.loader import load_team
from dora_pulse.models import Config
from dora_pulse.percentile import percentile
from dora_pulse.report import headline
from tests.conftest import HEADLINE, SMALL

AS_OF = date(2025, 3, 31)


def run(**kw):  # type: ignore[no-untyped-def]
    return analyze(load_team(SMALL), Config(as_of=AS_OF, **kw))


def test_example1_summary() -> None:
    a = run()
    m = a.summary
    assert (str(a.start), str(a.end)) == ("2025-03-02", "2025-03-31")
    assert (m.deployments, m.successes, m.deploy_days, m.failed_changes) == (8, 6, 6, 3)  # d1..d8; d3,d6,d5
    assert m.per_day == pytest.approx(0.2) and m.per_week == pytest.approx(1.4)  # 6/30; x7
    assert m.cfr == pytest.approx(0.375)  # 3/8
    assert m.lead.n == 6 and m.lead.median == pytest.approx(39.0)  # sorted 23,26,30,48,50,77: (30+48)/2
    assert m.lead.mean == pytest.approx(254 / 6) and m.lead.p90 == pytest.approx(63.5)  # 50 + 0.5*27
    assert (m.lead.minimum, m.lead.maximum) == (23.0, 77.0)
    assert (m.ttr.n, m.ttr.median, m.ttr.mean) == (3, 3.5, 4.5)  # 1.0, 3.5, 9.0
    assert m.ttr.p90 == pytest.approx(7.9)  # 3.5 + 0.8*5.5
    assert (m.unshipped, m.in_failed, m.negative, m.open_incidents) == (1, 1, 0, 1)
    assert m.bands == {"frequency": "high", "lead_time": "high", "change_failure_rate": "low", "time_to_restore": "high"}
    assert m.weakest == "change_failure_rate"
    assert headline(a) == HEADLINE


def test_example1_weekly_and_services() -> None:
    a = run()
    got = [(w["week_start"], w["deployments"], w["successes"], w["failed_changes"]) for w in a.weekly]
    assert got == [("2025-02-24", 0, 0, 0), ("2025-03-03", 2, 2, 0), ("2025-03-10", 2, 1, 1),
                   ("2025-03-17", 1, 1, 1), ("2025-03-24", 3, 2, 1), ("2025-03-31", 0, 0, 0)]
    assert [sum(int(w[k]) for w in a.weekly) for k in ("deployments", "successes", "failed_changes")] == [8, 6, 3]
    api, web = a.services["api"], a.services["web"]
    assert list(a.services) == ["api", "web"]
    assert (api.deployments, api.successes, api.failed_changes) == (5, 4, 2)
    assert api.per_day == pytest.approx(4 / 30) and api.bands["frequency"] == "medium"
    assert api.cfr == pytest.approx(0.4) and api.lead.median == 39.0 and api.ttr.median == pytest.approx(6.25)
    assert (web.deployments, web.successes, web.failed_changes, web.open_incidents) == (3, 2, 1, 1)
    assert web.cfr == pytest.approx(1 / 3) and web.lead.median == 36.5 and web.ttr.median == 1.0


def test_example2_options() -> None:
    m = run(window_days=7).summary
    assert (m.deployments, m.successes, m.failed_changes) == (2, 2, 0)  # d7, d8
    assert m.per_day == pytest.approx(2 / 7) and m.cfr == 0.0
    assert m.lead.median == pytest.approx(38.0) and m.lead.p90 == pytest.approx(47.6)  # 26 + 0.9*24
    assert (m.ttr.n, m.ttr.median, m.open_incidents) == (0, None, 1)
    assert m.bands["time_to_restore"] == "n/a" and m.weakest == "frequency"
    staging = run(environment="staging").summary
    assert (staging.deployments, staging.successes, staging.lead.n) == (1, 1, 0)
    web = run(services=("web",)).summary
    assert web.deployments == 3 and web.cfr == pytest.approx(1 / 3) and web.lead.n == 2


def test_window_boundary(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from tests.conftest import HEADER_D, team

    rows = ("a,2025-03-01T23:59:59Z,s,production,success\nb,2025-03-02T00:00:00Z,s,production,success\n"
            "c,2025-03-02T01:30:00+02:00,s,production,success\nz,2025-03-31T00:00:00Z,s,production,success\n")
    ds = load_team(team(tmp_path, HEADER_D + rows))
    m = analyze(ds, Config(as_of=AS_OF)).summary
    assert m.deployments == 2  # b and z; a and c (23:30Z on 03-01) are outside


def test_percentiles() -> None:
    values = [float(x) for x in range(1, 11)]
    assert percentile(values, 0.5) == 5.5 and percentile(values, 0.9) == pytest.approx(9.1)
    assert [percentile([5.0], p) for p in (0.0, 0.5, 0.9, 1.0)] == [5.0] * 4
    assert percentile([2.0, 4.0], 0.5) == 3.0 and percentile([2.0, 4.0], 0.9) == pytest.approx(3.8)
    assert percentile([], 0.5) is None


@pytest.mark.parametrize(("fn", "value", "band"), [
    (frequency_band, 1.0, "elite"), (frequency_band, 0.999999, "high"), (frequency_band, 1 / 7, "high"),
    (frequency_band, 0.14, "medium"), (frequency_band, 1 / 30, "medium"), (frequency_band, 0.03, "low"),
    (lead_time_band, 23.9, "elite"), (lead_time_band, 24, "high"), (lead_time_band, 167.9, "high"),
    (lead_time_band, 168, "medium"), (lead_time_band, 719.9, "medium"), (lead_time_band, 720, "low"),
    (failure_rate_band, 0.05, "elite"), (failure_rate_band, 0.0501, "high"), (failure_rate_band, 0.10, "high"),
    (failure_rate_band, 0.15, "medium"), (failure_rate_band, 0.1501, "low"),
    (restore_band, 0.99, "elite"), (restore_band, 1, "high"), (restore_band, 23.9, "high"),
    (restore_band, 24, "medium"), (restore_band, 168, "low"),
    (frequency_band, None, "n/a"),
])
def test_bands(fn, value, band) -> None:  # type: ignore[no-untyped-def]
    assert fn(value) == band
