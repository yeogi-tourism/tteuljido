"""TTJ021 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 `PLACE_HUB`·
`PLACE_RELATION`·`METRIC_SNAPSHOT`으로 F-O3 방문 분산 기회를 계산해 사람이 눈으로
확인한다. `opportunity_score_smoke.py`·`theme_candidate_smoke.py`와 같은 패턴
(자동 반영 없음, 사람이 읽고 판단).

    docker compose run --rm api python scripts/dispersion_opportunity_smoke.py
    docker compose run --rm api python scripts/dispersion_opportunity_smoke.py --region 51110

확인하는 것 세 가지:
1. **재현성** — 춘천·곡성 두 지역을 두 번씩 계산해 결과가 완전히 같은지 diff.
2. **게이팅** — 곡성(concentration_risk no_data)이 `gated=True`로 걸러지는지,
   춘천(concentration_risk 1.5657 ≥ 1.3)이 통과하는지.
3. **완료 기준("분산 제안에 중심·연관 관계 표시")** — 춘천 결과의 중심·연관·rank를
   실제로 출력해 사람이 읽고 판단한다.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings  # noqa: E402
from app.opportunities.service import get_dispersion_opportunities  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "

TARGET_REGIONS = ["51110", "12720"]  # 춘천 · 곡성


def _fingerprint(result) -> tuple:
    return (
        result.region.ldong_code,
        result.concentration_risk,
        result.gated,
        result.gated_reason,
        result.hub_basis,
        tuple(
            (
                h.center_tats_cd,
                h.hub_rank,
                h.excluded_related_count,
                tuple((c.tats_cd, c.rank, c.place_id) for c in h.candidates),
            )
            for h in result.hubs
        ),
        tuple((e.center_tats_cd, e.reason) for e in result.excluded_hubs),
    )


def check_reproducibility(db) -> bool:
    print("\n=== 1) 재현성 — 춘천·곡성 두 번씩 계산해 diff ===")
    ok = True
    for code in TARGET_REGIONS:
        first = get_dispersion_opportunities(db, code)
        second = get_dispersion_opportunities(db, code)
        if _fingerprint(first) == _fingerprint(second):
            print(f"  {OK} {code} {first.region.sigungu_name} — 두 번의 계산 결과가 완전히 동일")
        else:
            print(f"  {NO} {code} {first.region.sigungu_name} — 불일치 발견, 비결정 요소가 섞였다")
            ok = False
    return ok


def check_gating(db) -> bool:
    print(f"\n=== 2) 게이팅 (CONCENTRATION_RISK_THRESHOLD={settings.CONCENTRATION_RISK_THRESHOLD}) ===")
    ok = True
    for code, expect_gated in [("51110", False), ("12720", True)]:
        result = get_dispersion_opportunities(db, code)
        mark = OK if result.gated == expect_gated else NO
        if result.gated != expect_gated:
            ok = False
        print(
            f"  {mark} {code} {result.region.sigungu_name} — "
            f"concentration_risk={result.concentration_risk} gated={result.gated} "
            f"(기대 gated={expect_gated})"
        )
        if result.gated:
            print(f"      사유: {result.gated_reason}")
    return ok


def report_detail(db, code: str) -> None:
    result = get_dispersion_opportunities(db, code)
    print(f"\n=== 상세: {code} {result.region.sigungu_name} ===")
    print(f"  concentration_risk={result.concentration_risk} (as_of={result.concentration_as_of})")
    if result.gated:
        print(f"  {HM} gated: {result.gated_reason}")
        return
    print(f"  hub_basis: {result.hub_basis}")
    print(f"  중심 {len(result.hubs)}곳 (분산 후보 있음) · 제외된 중심 {len(result.excluded_hubs)}곳")
    for hub in result.hubs:
        rank_label = f"hub_rank={hub.hub_rank}" if hub.is_ranked_hub else "PLACE_HUB 없음(폴백)"
        print(
            f"\n  ● {hub.center_name} [{rank_label}] "
            f"제외(이미 알려진 중심) {hub.excluded_related_count}건"
        )
        for c in hub.candidates:
            cross = f" ← {c.region_label}" if c.cross_region else ""
            matched = "PLACE 매칭" if c.place_id else "미매칭(원본명)"
            print(f"      rank {c.rank:>2}  {c.name}  [{c.relation_type}]{cross}  ({matched})")
    for e in result.excluded_hubs[:5]:
        print(f"  · 제외된 중심: {e.center_name} — {e.reason}")


def main() -> None:
    db = SessionLocal()
    try:
        repro_ok = check_reproducibility(db)
        gating_ok = check_gating(db)

        region_arg = None
        if "--region" in sys.argv:
            region_arg = sys.argv[sys.argv.index("--region") + 1]
        for code in ([region_arg] if region_arg else TARGET_REGIONS):
            report_detail(db, code)
    finally:
        db.close()

    print()
    if repro_ok and gating_ok:
        print(f"{OK} 전체 통과 — 재현성·게이팅 정상")
        sys.exit(0)
    else:
        print(f"{NO} 실패 항목 있음 — 위 로그 확인")
        sys.exit(1)


if __name__ == "__main__":
    main()
