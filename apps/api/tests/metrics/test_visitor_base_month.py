"""증감률 기준월은 전년 동월과 충분히 겹치는 가장 최근 달이다 (이슈 #122)."""

from app.metrics.derive_metrics import pick_visitor_base_month

JUL_AUG_BOTH_YEARS = {
    (2025, 7): set(range(1, 32)),
    (2025, 8): set(range(1, 32)),
    (2026, 7): set(range(1, 32)),
    (2026, 8): set(range(1, 32)),
}


def test_partial_latest_month_without_prior_year_is_skipped() -> None:
    days = {**JUL_AUG_BOTH_YEARS, (2026, 9): {1, 2, 3}}
    assert pick_visitor_base_month(days, 7) == (2026, 8)


def test_latest_month_is_used_once_prior_year_exists() -> None:
    days = {**JUL_AUG_BOTH_YEARS, (2025, 9): set(range(1, 31)), (2026, 9): set(range(1, 11))}
    assert pick_visitor_base_month(days, 7) == (2026, 9)


def test_too_few_shared_days_falls_back_to_previous_month() -> None:
    days = {**JUL_AUG_BOTH_YEARS, (2025, 9): set(range(1, 31)), (2026, 9): {1, 2, 3}}
    assert pick_visitor_base_month(days, 7) == (2026, 8)


def test_only_overlapping_days_count() -> None:
    days = {(2025, 9): set(range(20, 31)), (2026, 9): set(range(1, 11))}
    assert pick_visitor_base_month(days, 1) is None


def test_no_month_with_prior_year_returns_none() -> None:
    assert pick_visitor_base_month({(2026, 8): set(range(1, 32))}, 7) is None
    assert pick_visitor_base_month({}, 7) is None
