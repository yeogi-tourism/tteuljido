"""TTJ019 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 `METRIC_SNAPSHOT`으로
F-O1 점수를 계산해 사람이 눈으로 확인한다. `tour_api_smoke.py`·`llm_smoke.py`와 같은
패턴(자동 반영 없음, 사람이 읽고 판단).

    docker compose run --rm api python scripts/opportunity_score_smoke.py
    docker compose run --rm api python scripts/opportunity_score_smoke.py --top 20
    docker compose run --rm api python scripts/opportunity_score_smoke.py --region 51110

확인하는 것 네 가지:
1. **재현성(TTJ019 완료 기준)** — 전 지역 점수를 두 번 계산해 `(지역, score, status,
   reason, score_inputs)`가 완전히 같은지 diff. 다르면 비결정 요소가 섞였다는 뜻.
2. **경계값(`OPPORTUNITY_SCORE_THRESHOLD`)** — 59/60/61 percentile을 합성 입력으로
   넣어 `above_threshold`가 `>=`로 정확히 갈리는지(`test-plan.md` T-U-04 각주 — "임계치
   버그는 `>`와 `>=` 한 글자에서 나온다").
3. **`concentration_risk` 조건부 제외(scoring.py "결정 1")가 실데이터에서 실제로
   발동하는지** — `excluded`에 `concentration_risk`가 들어간 건수, 전국 표본 크기.
4. **분포** — status별 건수, 임계치 이상 지역 수, 상위 N개 미리보기.
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings  # noqa: E402
from app.opportunities import scoring  # noqa: E402
from app.opportunities.service import compute_all_scores, compute_score  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "


def _fingerprint(region, score: scoring.OpportunityScore) -> tuple:
    """재현성 diff용 — `computed_at` 같은 시각 필드가 없으므로 값 자체만 비교한다."""
    return (
        region.ldong_code,
        score.status,
        score.score,
        score.reason,
        json.dumps(score.score_inputs, sort_keys=True, default=str),
    )


def check_reproducibility(db) -> bool:
    print("\n=== 1) 재현성 — 전 지역 점수를 두 번 계산해 diff ===")
    first = compute_all_scores(db)
    second = compute_all_scores(db)
    fp1 = [_fingerprint(r, s) for r, s in first]
    fp2 = [_fingerprint(r, s) for r, s in second]
    if fp1 == fp2:
        print(f"{OK} {len(fp1)}개 지역 — 두 번의 계산 결과가 완전히 동일 (score, reason, score_inputs 포함)")
        return True
    mismatches = [a for a, b in zip(fp1, fp2) if a != b]
    print(f"{NO} 불일치 {len(mismatches)}건 발견 — 비결정 요소가 섞였다")
    for m in mismatches[:5]:
        print(f"  · {m[0]}: {m[1:4]}")
    return False


def check_threshold_boundary() -> bool:
    print("\n=== 2) 임계치 경계값 (59/60/61) ===")
    threshold = settings.OPPORTUNITY_SCORE_THRESHOLD
    ok = True
    for target_percentile, expect in [(59.0, False), (60.0, True), (61.0, True)]:
        # population 을 [0, target_percentile, 100] 처럼 짜서 percentile_rank(값) == target 이 되게 구성.
        # percentile_rank 는 동률 평균 순위를 쓰므로, 값 자신을 포함한 population 을 등간격으로 만든다.
        population = [x for x in range(0, 101)]
        metrics = {
            scoring.MT_VISITOR_CHANGE_RATE: scoring.MetricInput(
                value=float(target_percentile), status="ok", as_of="2026-08-27"
            ),
        }
        populations = {scoring.MT_VISITOR_CHANGE_RATE: [float(x) for x in population]}
        # 필수 3개 중 나머지 둘은 이 테스트에서 배제하려면 weight=0으로 두되, scoring.py 는
        # 필수 3개 결측을 무조건 차단하므로 여기서는 셋 다 채워 넣는다(demand/diversity=고정값).
        metrics[scoring.MT_DEMAND_SCORE] = scoring.MetricInput(value=50.0, status="ok", as_of="2026-08-27")
        metrics[scoring.MT_DIVERSITY_GAP] = scoring.MetricInput(value=0.0, status="ok", as_of="2026-08-27")
        populations[scoring.MT_DEMAND_SCORE] = [0.0, 50.0, 100.0]
        populations[scoring.MT_DIVERSITY_GAP] = [-0.5, 0.0, 0.5]
        weights_full = {
            scoring.MT_VISITOR_CHANGE_RATE: 1.0,
            scoring.MT_DEMAND_SCORE: 0.0,
            scoring.MT_DIVERSITY_GAP: 0.0,
            scoring.MT_CONCENTRATION_RISK: 0.0,
        }
        result = scoring.compute_opportunity_score(metrics, populations, weights_full, threshold)
        got = result.above_threshold
        mark = OK if got == expect else NO
        if got != expect:
            ok = False
        print(
            f"  {mark} percentile≈{target_percentile:.0f} → score={result.score} "
            f"aboveThreshold={got} (기대 {expect})"
        )
    return ok


def check_concentration_exclusion(db) -> None:
    print("\n=== 3) concentration_risk 조건부 제외 (scoring.py 결정 1) ===")
    from app.metrics.service import national_values

    n = len(national_values(db, scoring.MT_CONCENTRATION_RISK))
    print(f"  전국 concentration_risk 표본(ok) 개수: {n}")
    if n < 2:
        print(f"  {HM} 표본 {n}곳 — percentile_rank 는 항상 None, F-O1에서 항상 제외되고 가중치 재정규화됨(예상대로)")
    else:
        print(f"  {OK} 표본 {n}곳 — 계산 가능한 지역이 있을 수 있다(아래 3-2)에서 실제 포함 여부 확인)")

    results = compute_all_scores(db)
    ok_scores = [(r, s) for r, s in results if s.status == "ok"]
    excluded_count = sum(
        1 for _, s in ok_scores if scoring.MT_CONCENTRATION_RISK in s.score_inputs.get("excluded", {})
    )
    included_count = sum(
        1 for _, s in ok_scores if scoring.MT_CONCENTRATION_RISK in s.score_inputs.get("percentiles", {})
    )
    print(f"  score 산출된 지역 {len(ok_scores)}곳 중 concentration_risk 제외 {excluded_count}곳 / 포함 {included_count}곳")


def report_distribution(db) -> None:
    print("\n=== 4) 분포 ===")
    results = compute_all_scores(db)
    by_status: dict[str, int] = {}
    for _, s in results:
        by_status[s.status] = by_status.get(s.status, 0) + 1
    print(f"  총 지역 {len(results)}곳: " + ", ".join(f"{k}={v}" for k, v in sorted(by_status.items())))

    ok_scores = [(r, s) for r, s in results if s.status == "ok"]
    above = [x for x in ok_scores if x[1].above_threshold]
    print(f"  score 산출됨 {len(ok_scores)}곳 / 임계치({settings.OPPORTUNITY_SCORE_THRESHOLD}) 이상 {len(above)}곳")

    top_n = sorted(ok_scores, key=lambda x: x[1].score, reverse=True)[:_TOP_N]
    print(f"\n  상위 {len(top_n)}개:")
    for region, s in top_n:
        print(f"    {s.score:>6.2f}  {region.sigungu_name}({region.ldong_code})  {s.reason}")


_TOP_N = 10


def main() -> None:
    print(f"OPPORTUNITY_WEIGHT_VISITOR/DEMAND/DIVERSITY/CONCENTRATION = "
          f"{settings.OPPORTUNITY_WEIGHT_VISITOR}/{settings.OPPORTUNITY_WEIGHT_DEMAND}/"
          f"{settings.OPPORTUNITY_WEIGHT_DIVERSITY}/{settings.OPPORTUNITY_WEIGHT_CONCENTRATION}")
    print(f"OPPORTUNITY_SCORE_THRESHOLD = {settings.OPPORTUNITY_SCORE_THRESHOLD}")

    db = SessionLocal()
    try:
        repro_ok = check_reproducibility(db)
        boundary_ok = check_threshold_boundary()
        check_concentration_exclusion(db)
        report_distribution(db)

        if "--region" in sys.argv:
            idx = sys.argv.index("--region")
            code = sys.argv[idx + 1]
            region, score = compute_score(db, code)
            print(f"\n=== 단일 지역 조회 {region.sigungu_name}({region.ldong_code}) ===")
            print(f"  status={score.status} score={score.score} aboveThreshold={score.above_threshold}")
            print(f"  reason: {score.reason}")
            print(f"  score_inputs: {json.dumps(score.score_inputs, ensure_ascii=False, indent=2)}")
    finally:
        db.close()

    print()
    if repro_ok and boundary_ok:
        print(f"{OK} 전체 통과 — 재현성·경계값 정상")
        sys.exit(0)
    else:
        print(f"{NO} 실패 항목 있음 — 위 로그 확인")
        sys.exit(1)


if __name__ == "__main__":
    if "--top" in sys.argv:
        _TOP_N = int(sys.argv[sys.argv.index("--top") + 1])
    main()
