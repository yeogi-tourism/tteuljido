"""TTJ029 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 `PLACE_CHUNK`
594청크(춘천·곡성)로 F-R4 하이브리드 검색(`app/rag/search.py::hybrid_search`)을
직접 호출해 확인한다. `hard_filter_smoke.py`(TTJ028)와 같은 패턴 — 자동 반영
없음, 사람이 읽고 판단.

    apps/api/.venv/bin/python scripts/hybrid_search_smoke.py

확인하는 것:
1. **RRF가 실제로 두 채널을 섞는지** — 질의 1("반려동물과 함께 걷기 좋은 곳",
   조사가 붙어 FTS `simple` 토큰과 불일치)은 키워드 채널이 0건이어도 벡터
   채널만으로 결과가 비지 않는지. 질의 2("카페 체험", 조사 없는 명사구)는
   키워드·벡터 두 채널이 실제로 겹치는(교집합이 있는) 문서가 있는지 — "한쪽만
   나오는" 상황이 아님을 증명.
2. **관계 가산점이 실제로 순위를 바꾸는지** — 가산점 적용 전(RRF만) 순위와 적용
   후(최종) 순위를 나란히 출력해, `PLACE_RELATION` 중심/연관인 문서가 최종
   순위에서 실제로 앞당겨지는 사례를 찾는다.
3. **매칭 근거가 동봉되는지** — 각 결과의 `match_reasons`를 출력해 사람이
   읽을 수 있는 근거 문구가 실제로 채워지는지 확인.
4. **질의 없음(query=None) 폴백** — 예외 없이 결정적 순서로 결과를 주는지.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.rag.schema import EvidenceRequest  # noqa: E402
from app.rag.search import hybrid_search  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "

CHUNCHEON = "51110"


def _print_matches(matches, limit=10) -> None:
    for i, m in enumerate(matches[:limit], 1):
        print(
            f"  {i:>2}. {m.chunk.content[:28]:28s} "
            f"kw={m.keyword_rank} vec={m.vector_rank} "
            f"rrf={m.rrf_score:.5f} bonus={m.relation_bonus:.4f} "
            f"final={m.final_score:.5f} — {', '.join(m.match_reasons)}"
        )


def main() -> None:
    db = SessionLocal()
    try:
        print("=== 1. 질의 1 — 조사 붙은 자연어 (\"반려동물과 함께 걷기 좋은 곳\") ===")
        req1 = EvidenceRequest(regionCode=CHUNCHEON, query="반려동물과 함께 걷기 좋은 곳")
        m1 = hybrid_search(db, req1)
        kw_hits = sum(1 for m in m1 if m.keyword_rank is not None)
        vec_hits = sum(1 for m in m1 if m.vector_rank is not None)
        print(f"결과 {len(m1)}건 — 키워드 채널 기여 {kw_hits}건, 벡터 채널 기여 {vec_hits}건")
        print(
            f"{OK if len(m1) > 0 and kw_hits == 0 and vec_hits > 0 else HM} "
            f"예상대로 키워드 0건(조사 불일치)이어도 벡터만으로 결과가 채워짐: "
            f"{len(m1) > 0 and kw_hits == 0 and vec_hits > 0}"
        )
        _print_matches(m1, 5)
        print()

        print("=== 2. 질의 2 — 조사 없는 명사구 (\"카페 체험\") ===")
        req2 = EvidenceRequest(regionCode=CHUNCHEON, query="카페 체험")
        m2 = hybrid_search(db, req2)
        kw_hits2 = sum(1 for m in m2 if m.keyword_rank is not None)
        vec_hits2 = sum(1 for m in m2 if m.vector_rank is not None)
        both_hits2 = sum(1 for m in m2 if m.keyword_rank is not None and m.vector_rank is not None)
        print(f"결과 {len(m2)}건 — 키워드 {kw_hits2}건, 벡터 {vec_hits2}건, 두 채널 모두 기여 {both_hits2}건")
        print(
            f"{OK if kw_hits2 > 0 and vec_hits2 > 0 else HM} "
            f"두 채널 다 0건 아님(실제로 섞임): kw={kw_hits2 > 0}, vec={vec_hits2 > 0}"
        )
        _print_matches(m2, 10)
        print()

        print("=== 3. 관계 가산점이 순위를 바꾸는 사례 ===")
        # RRF만으로 순위를 다시 매겨 비교 대상을 만든다 (final_score 대신 rrf_score로 정렬)
        rrf_only_order = sorted(m2, key=lambda m: (-m.rrf_score, str(m.chunk.id)))
        rrf_only_rank = {m.chunk.id: i + 1 for i, m in enumerate(rrf_only_order)}
        final_rank = {m.chunk.id: i + 1 for i, m in enumerate(m2)}

        changed = [
            (m, rrf_only_rank[m.chunk.id], final_rank[m.chunk.id])
            for m in m2
            if m.relation_bonus > 0 and rrf_only_rank[m.chunk.id] != final_rank[m.chunk.id]
        ]
        if changed:
            print(f"{OK} 가산점으로 순위가 바뀐 사례 {len(changed)}건 (상위 3개):")
            for m, before, after in changed[:3]:
                print(
                    f"  - {m.chunk.content[:30]!r} — RRF만일 때 {before}위 → "
                    f"가산점 적용 후 {after}위 (bonus={m.relation_bonus:.4f}, {m.match_reasons[-1]})"
                )
        else:
            print(
                f"{HM} 질의 2에서는 가산점으로 순위가 바뀐 사례 없음 — "
                "질의 3(더 넓은 결과셋)에서 재확인"
            )

        # 더 넓은 결과셋으로 재시도 — 관계 매칭률이 낮아(9%/31%) 좁은 질의는 가산점 대상이 안 걸릴 수 있음
        req3 = EvidenceRequest(regionCode=CHUNCHEON, query="산책")
        m3 = hybrid_search(db, req3, top_k=60)
        rrf_only_order3 = sorted(m3, key=lambda m: (-m.rrf_score, str(m.chunk.id)))
        rrf_only_rank3 = {m.chunk.id: i + 1 for i, m in enumerate(rrf_only_order3)}
        final_rank3 = {m.chunk.id: i + 1 for i, m in enumerate(m3)}
        changed3 = [
            (m, rrf_only_rank3[m.chunk.id], final_rank3[m.chunk.id])
            for m in m3
            if m.relation_bonus > 0 and rrf_only_rank3[m.chunk.id] != final_rank3[m.chunk.id]
        ]
        print(f"\n질의 3(\"산책\", top_k=60) 결과 {len(m3)}건 — 가산점으로 순위 바뀐 사례 {len(changed3)}건")
        for m, before, after in changed3[:5]:
            print(
                f"  - {m.chunk.content[:30]!r} — RRF만 {before}위 → 최종 {after}위 "
                f"(bonus={m.relation_bonus:.4f}, {m.match_reasons[-1]})"
            )
        print(
            f"{OK if changed or changed3 else NO} 관계 가산점이 실제로 순위를 바꾼 사례 "
            f"{'확인됨' if changed or changed3 else '확인 안 됨 — 문제'}"
        )
        print()

        print("=== 4. 매칭 근거 동봉 확인 (질의 2 상위 3건) ===")
        all_have_reasons = all(len(m.match_reasons) > 0 for m in m2[:3])
        print(f"{OK if all_have_reasons else NO} 상위 3건 전부 match_reasons 비어있지 않음: {all_have_reasons}")
        for m in m2[:3]:
            print(f"  - final_score={m.final_score:.5f} reasons={m.match_reasons}")
        print()

        print("=== 5. 질의 없음(query=None) 폴백 ===")
        req_none = EvidenceRequest(regionCode=CHUNCHEON)
        m_none1 = hybrid_search(db, req_none)
        m_none2 = hybrid_search(db, req_none)
        same_order = [m.chunk.id for m in m_none1] == [m.chunk.id for m in m_none2]
        all_rrf_zero = all(m.rrf_score == 0.0 for m in m_none1)
        print(
            f"{OK if same_order and all_rrf_zero else NO} query=None — 결과 {len(m_none1)}건, "
            f"두 번 호출 동일 순서: {same_order}, rrf_score 전부 0.0: {all_rrf_zero}"
        )
        print()

        print("=== 6. 존재하지 않는 지역코드 (예외 없이 빈 결과) ===")
        req_missing = EvidenceRequest(regionCode="99999", query="산책")
        m_missing = hybrid_search(db, req_missing)
        print(f"{OK if m_missing == [] else NO} regionCode=99999 → {len(m_missing)}건")

    finally:
        db.close()


if __name__ == "__main__":
    main()
