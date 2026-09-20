"""자동 배치(`app.jobs.collect`) 구성 — 실행 순서·주기와 월간 수집 대상 월."""

from datetime import date

from app.jobs.collect import JOBS, _demand_months


def _names() -> list[str]:
    return [name for name, _ in JOBS]


def test_cards_are_recomputed_right_after_metrics_are_derived() -> None:
    names = _names()
    assert names.index("opportunity_cards") == names.index("derive_metrics") + 1


def test_embedding_runs_last_so_it_never_blocks_other_jobs() -> None:
    assert _names()[-1] == "embed_chunks"


def test_monthly_sources_are_retried_weekly() -> None:
    # 공개 전에 돈 실행이 "성공(0건)"으로 기록돼 한 달을 통째로 놓치지 않게 주 1회로 재시도한다
    freq = dict(JOBS)
    assert freq["collect_demand"] == "weekly"
    assert freq["collect_places"] == "weekly"
    assert freq["opportunity_cards"] == "daily"
    assert "monthly" not in freq.values()


def test_chunks_are_built_before_they_are_embedded() -> None:
    names = _names()
    assert names.index("collect_chunks") < names.index("embed_chunks")


def test_demand_months_are_previous_month_and_the_one_before() -> None:
    assert _demand_months(date(2026, 9, 20)) == ["202608", "202607"]
    assert _demand_months(date(2026, 10, 1)) == ["202609", "202608"]
    assert _demand_months(date(2026, 1, 15)) == ["202512", "202511"]  # 연초에도 맞다
