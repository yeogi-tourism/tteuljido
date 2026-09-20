"""월간 지표는 "다음 달 치가 나올 때"(다음 달 말일 + 25일)까지 최신이다."""

from datetime import date, timedelta

import pytest

from app.metrics.service import compute_freshness, monthly_next_due


@pytest.mark.parametrize(
    "as_of, expected",
    [
        (date(2026, 7, 1), date(2026, 9, 25)),
        (date(2026, 8, 1), date(2026, 10, 25)),
        (date(2026, 9, 1), date(2026, 11, 25)),
        (date(2026, 11, 1), date(2027, 1, 25)),   # 연말을 넘겨도 맞다
        (date(2026, 12, 1), date(2027, 2, 25)),   # 다음 달 = 1월, 그 말일 = 1/31 + 25일
    ],
)
def test_monthly_next_due(as_of: date, expected: date) -> None:
    assert monthly_next_due(as_of) == expected


def test_latest_month_stays_fresh_until_next_month_is_due() -> None:
    aug = date(2026, 8, 1)
    assert compute_freshness(aug, today=date(2026, 9, 20), metric_type="demand_score").freshness == "fresh"
    assert compute_freshness(aug, today=date(2026, 10, 25), metric_type="demand_score").freshness == "fresh"
    assert compute_freshness(aug, today=date(2026, 10, 26), metric_type="demand_score").freshness == "stale"


def test_missing_a_month_is_flagged_after_due() -> None:
    jul = date(2026, 7, 1)
    assert compute_freshness(jul, today=date(2026, 9, 25), metric_type="diversity_gap").freshness == "fresh"
    assert compute_freshness(jul, today=date(2026, 9, 26), metric_type="diversity_gap").freshness == "stale"


def test_monthly_has_no_aging_band() -> None:
    aug = date(2026, 8, 1)
    labels = {
        compute_freshness(aug, today=aug + timedelta(days=d), metric_type="visitor_change_rate").freshness
        for d in range(0, 120)
    }
    assert labels == {"fresh", "stale"}


def test_non_monthly_metric_keeps_daily_thresholds() -> None:
    today = date(2026, 9, 20)
    assert compute_freshness(date(2026, 8, 1), today=today, metric_type="visitor_count").freshness == "stale"  # 50일 > 45일
    assert compute_freshness(date(2026, 9, 17), today=today, metric_type="concentration_risk").freshness == "fresh"
    assert compute_freshness(date(2026, 8, 1), today=today).freshness == "stale"  # metric_type 생략도 일 단위 기준
