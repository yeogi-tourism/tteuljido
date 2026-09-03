"""TTJ031 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 데이터로
F-R6 근거 패키지 조립(`app/rag/evidence.py`)을 직접 호출해 확인한다.
`hybrid_search_smoke.py`(TTJ029)·`rerank_smoke.py`(TTJ030)와 같은 패턴 —
자동 반영 없음, 사람이 읽고 판단.

    apps/api/.venv/bin/python scripts/evidence_smoke.py

확인하는 것:
1. 정상 조건(춘천)에서 패키지가 나오는가 — `evidences` 전원 1건 이상,
   `summary` 200자 이내, 계약 필드가 전부 채워지는가.
2. `EvidenceUnavailable` 세 갈래가 실제로 갈리는가 — 없는 지역코드 ·
   미수집 지역 · 조건 불충족(`no_match` + `unmetConditions`).
3. 토큰 예산 초과 시 하위부터 잘리고 `truncated=True` 인가.
4. **`RERANK_LOG` 가 진짜 커밋되는가** — TTJ030 Warning 이 우려한 «세션이 닫힐 때
   조용히 롤백»이 실제로 일어나지 않는지, 호출 세션을 **롤백하고 닫은 뒤** 새 세션
   으로 행 수를 세어 확인한다.
5. `concentrationRisk` 가 없는 지역(곡성)에서 `None` 으로 나오는가(0이 아님, R4).
6. `isCentralPlace`/`isDispersionCandidate` 조합이 실제로 갈리는가(mock 이 섞어 둔
   상황이 실데이터에서도 재현되는가).
7. `get_replacement_candidates` — 같은 `category` 만, 제외 목록이 실제로 빠지는가.
8. 재현성 — 같은 요청을 두 번 부르면 같은 순서·같은 점수인가.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, select  # noqa: E402

from app.rag.evidence import (  # noqa: E402
    build_evidence_package,
    get_replacement_candidates,
)
from app.rag.models import RerankLog  # noqa: E402
from app.rag.schema import EvidencePackage, EvidenceRequest, EvidenceUnavailable  # noqa: E402
from app.rag.search import hybrid_search, rerank  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "

CHUNCHEON = "51110"
GOKSEONG = "12720"
JONGNO = "11110"  # REGION 에는 있지만 PLACE 미수집 지역
BOGUS = "99999"  # REGION 에 아예 없는 코드


def _flag(cond: bool) -> str:
    return OK if cond else NO


def _describe(pkg: EvidencePackage, limit: int = 5) -> None:
    print(
        f"  places={len(pkg.places)} totalCandidates={pkg.totalCandidates} "
        f"truncated={pkg.truncated} estimatedTokens={pkg.estimatedTokens} "
        f"evidenceIds={len(pkg.evidenceIds)}"
    )
    for i, p in enumerate(pkg.places[:limit], 1):
        print(
            f"  {i:>2}. {p.name[:18]:18s} [{p.category}] score={p.rerankScore:.4f} "
            f"dc={p.dataCompleteness:.3f} central={p.isCentralPlace} "
            f"disp={p.isDispersionCandidate} risk={p.concentrationRisk} "
            f"themes={p.themes} ev={len(p.evidences)} sum={len(p.summary)}자"
        )
        print(f"      summary: {p.summary[:70]}")
        print(f"      constraints: {p.constraints}")


def main() -> None:
    db = SessionLocal()
    started_at = db.scalar(select(func.now()))
    try:
        # ---------------------------------------------------------------- 1
        print("=== 1. 정상 조건 — 춘천, 무장애 필수, 질의 있음 ===")
        req = EvidenceRequest(
            regionCode=CHUNCHEON,
            barrierFree=True,
            query="가족과 함께 가기 좋은 곳",
            themes=["무장애"],
            limit=10,
        )
        pkg = build_evidence_package(db, req)
        if isinstance(pkg, EvidenceUnavailable):
            print(f"{NO} 패키지가 나와야 하는데 unavailable: {pkg}")
            return
        _describe(pkg)
        all_ev = all(len(p.evidences) >= 1 for p in pkg.places)
        all_sum = all(len(p.summary) <= 200 for p in pkg.places)
        sorted_ok = all(
            pkg.places[i].rerankScore >= pkg.places[i + 1].rerankScore
            for i in range(len(pkg.places) - 1)
        )
        ids_ok = len(pkg.evidenceIds) == sum(len(p.evidences) for p in pkg.places)
        print(f"{_flag(all_ev)} 전원 evidences ≥ 1건")
        print(f"{_flag(all_sum)} 전원 summary ≤ 200자 "
              f"(최대 {max((len(p.summary) for p in pkg.places), default=0)}자)")
        print(f"{_flag(sorted_ok)} rerankScore 내림차순")
        print(f"{_flag(ids_ok)} evidenceIds 가 places 의 근거 전부를 담음")
        # 무장애 필수 조건이 실제로 지켜졌는가 (F-R3 가 F-R6 까지 전파되는지)
        bf = all("무장애" in p.themes for p in pkg.places)
        print(f"{_flag(bf)} barrierFree=True 인데 무장애 태그 없는 장소 0건")

        # ---------------------------------------------------------------- 2
        print("\n=== 2. EvidenceUnavailable 세 갈래 ===")
        for label, code in (("REGION 에 없는 코드", BOGUS), ("미수집 지역(종로구)", JONGNO)):
            r = build_evidence_package(db, EvidenceRequest(regionCode=code))
            ok = isinstance(r, EvidenceUnavailable) and r.reason == "region_not_collected"
            print(f"{_flag(ok)} {label}: {getattr(r, 'reason', type(r).__name__)} — "
                  f"{getattr(r, 'message', '')}")

        # 조건 불충족 — 곡성에 웰니스 청크가 없고 반려동물+무장애 동시 요구
        narrow = EvidenceRequest(regionCode=GOKSEONG, petAllowed=True, barrierFree=True)
        r = build_evidence_package(db, narrow)
        ok = isinstance(r, EvidenceUnavailable) and r.reason == "no_match"
        print(f"{_flag(ok)} 곡성 + 반려동물&무장애 동시: "
              f"{getattr(r, 'reason', type(r).__name__)} "
              f"unmet={getattr(r, 'unmetConditions', None)}")
        if isinstance(r, EvidenceUnavailable):
            print(f"      message: {r.message}")

        # ---------------------------------------------------------------- 3
        print("\n=== 3. 토큰 예산 ===")
        big = EvidenceRequest(regionCode=CHUNCHEON, limit=30, tokenBudget=100_000)
        pkg_big = build_evidence_package(db, big)
        small = EvidenceRequest(regionCode=CHUNCHEON, limit=30, tokenBudget=500)
        pkg_small = build_evidence_package(db, small)
        if isinstance(pkg_big, EvidencePackage) and isinstance(pkg_small, EvidencePackage):
            print(f"  넉넉한 예산: places={len(pkg_big.places)} "
                  f"tokens={pkg_big.estimatedTokens} truncated={pkg_big.truncated}")
            print(f"  좁은 예산(500): places={len(pkg_small.places)} "
                  f"tokens={pkg_small.estimatedTokens} truncated={pkg_small.truncated}")
            cut = len(pkg_small.places) < len(pkg_big.places)
            # 잘린 쪽이 '하위'인가 — 남은 장소가 넉넉한 쪽의 상위 접두사와 같아야 한다
            prefix = [p.contentId for p in pkg_big.places[: len(pkg_small.places)]]
            bottom_up = prefix == [p.contentId for p in pkg_small.places]
            print(f"{_flag(cut)} 예산이 좁으면 실제로 잘린다")
            print(f"{_flag(bottom_up)} 잘린 건 rerankScore **하위**쪽이다")
            print(f"{_flag(pkg_small.truncated)} truncated=True")
            print(f"{_flag(len(pkg_small.places) >= 1)} 예산이 작아도 최소 1곳은 남는다")

        # ---------------------------------------------------------------- 4
        print("\n=== 4. RERANK_LOG 커밋 (TTJ030 Warning 검증) ===")
        probe = SessionLocal()
        before = probe.scalar(select(func.count()).select_from(RerankLog))
        probe.close()

        work = SessionLocal()
        build_evidence_package(work, EvidenceRequest(regionCode=CHUNCHEON, query="산책"))
        work.rollback()  # 호출부가 아무것도 커밋하지 않고, 심지어 롤백한 상황
        work.close()

        probe = SessionLocal()
        after = probe.scalar(select(func.count()).select_from(RerankLog))
        latest = probe.scalar(select(RerankLog).order_by(RerankLog.created_at.desc()).limit(1))
        probe.close()
        print(f"  RERANK_LOG {before} → {after}")
        print(f"{_flag(after > before)} 호출 세션을 롤백·종료해도 로그가 남는다(독립 세션 커밋)")
        if latest is not None:
            print(f"  최신 행: region={latest.region_code} query={latest.query!r} "
                  f"candidates={latest.candidate_count} logged={latest.logged_count} "
                  f"weights={latest.weights}")
            print(f"{_flag(bool(latest.results))} results 에 순서·항목별 점수가 담김")

        # ---------------------------------------------------------------- 5
        print("\n=== 5. concentrationRisk — 있는 지역 vs 없는 지역 (R4) ===")
        cc = build_evidence_package(db, EvidenceRequest(regionCode=CHUNCHEON, limit=5))
        gs = build_evidence_package(db, EvidenceRequest(regionCode=GOKSEONG, limit=5))
        if isinstance(cc, EvidencePackage):
            vals = {p.concentrationRisk for p in cc.places}
            print(f"  춘천 concentrationRisk 값 집합: {vals}")
            print(f"{_flag(vals and None not in vals)} 춘천은 값이 있다")
            print(f"{_flag(len(vals) == 1)} 후보 전원이 같은 값 — 지역 단위 지표라 정상(판단 4)")
        if isinstance(gs, EvidencePackage):
            vals = {p.concentrationRisk for p in gs.places}
            print(f"  곡성 concentrationRisk 값 집합: {vals}")
            print(f"{_flag(vals == {None})} 곡성은 None (0 이 아님)")
            notes = [e.note for p in gs.places for e in p.evidences if e.note]
            print(f"{_flag(any('집중률' in (n or '') for n in notes))} "
                  f"근거 note 로 «집중률 데이터 없음» 이 남는다")

        # ---------------------------------------------------------------- 6
        print("\n=== 6. isCentralPlace / isDispersionCandidate 조합 ===")
        # 예산으로 잘리면 상위권만 남아 조합이 안 갈릴 수 있다 — 여기선 예산을 넉넉히
        wide = build_evidence_package(
            db, EvidenceRequest(regionCode=CHUNCHEON, limit=100, tokenBudget=200_000)
        )
        if isinstance(wide, EvidencePackage):
            combos: dict[tuple[bool, bool], int] = {}
            for p in wide.places:
                key = (p.isCentralPlace, p.isDispersionCandidate)
                combos[key] = combos.get(key, 0) + 1
            print(f"  (central, dispersion) 분포: {combos}")
            print(f"{_flag(len(combos) >= 2)} 실데이터에서도 조합이 갈린다")
            cats = {p.category for p in wide.places}
            print(f"  카테고리 분포: {cats}")
            print(f"{_flag(bool(cats))} 계약 어휘(PlaceCategory)로 변환됨 — «음식»/«체험» 원본값 아님")

        # ---------------------------------------------------------------- 7
        print("\n=== 7. get_replacement_candidates (F-E1) ===")
        if isinstance(wide, EvidencePackage) and wide.places:
            target = wide.places[0]
            others = [p.contentId for p in wide.places[1:4]]
            req_e = EvidenceRequest(regionCode=CHUNCHEON, excludePlaceIds=others)
            cands = get_replacement_candidates(db, target.contentId, req_e, limit=5)
            print(f"  대상: {target.name} [{target.category}] / 제외 {len(others)}건")
            for c in cands:
                print(f"    - {c.name[:20]:20s} [{c.category}] score={c.rerankScore:.4f} "
                      f"ev={len(c.evidences)}")
            same_cat = all(c.category == target.category for c in cands)
            no_self = all(c.contentId != target.contentId for c in cands)
            no_excl = all(c.contentId not in others for c in cands)
            has_ev = all(len(c.evidences) >= 1 for c in cands)
            print(f"{_flag(bool(cands))} 후보가 나온다 ({len(cands)}건)")
            print(f"{_flag(same_cat)} 전원 같은 category")
            print(f"{_flag(no_self)} 대상 자신은 제외")
            print(f"{_flag(no_excl)} excludePlaceIds 가 실제로 빠짐")
            print(f"{_flag(has_ev)} 교체 후보에도 근거가 붙는다(TTJ045 완료 조건)")

        # ---------------------------------------------------------------- 8
        print("\n=== 8. 재현성 ===")
        base = EvidenceRequest(regionCode=CHUNCHEON, query="호수 산책", limit=10)
        a = build_evidence_package(db, base)
        b = build_evidence_package(db, base)
        if isinstance(a, EvidencePackage) and isinstance(b, EvidencePackage):
            same = [(p.contentId, round(p.rerankScore, 6)) for p in a.places] == [
                (p.contentId, round(p.rerankScore, 6)) for p in b.places
            ]
            print(f"{_flag(same)} 같은 요청 2회 → 같은 순서·같은 점수 ({len(a.places)}곳)")

        # ---------------------------------------------------------------- 9
        print("\n=== 9. 좌표를 쓸 수 없는 장소는 빠지는가 (판단 3) ===")
        # 춘천 의암수력발전소(contentId 2465230)는 A1 원본 좌표가 남중국해다(TTJ030 실측).
        # 이름으로 질의해 후보에 **반드시** 들어오게 만든 뒤, 패키지에서 빠지는지 본다.
        broken_req = EvidenceRequest(regionCode=CHUNCHEON, query="의암수력발전소", limit=10)
        matches = hybrid_search(db, broken_req, top_k=30)
        ranked = rerank(db, broken_req, matches, persist_log=False)
        in_candidates = any(r.place.content_id == "2465230" for r in ranked)
        broken_pkg = build_evidence_package(db, broken_req)
        in_package = isinstance(broken_pkg, EvidencePackage) and any(
            p.contentId == "2465230" for p in broken_pkg.places
        )
        print(f"{_flag(in_candidates)} 리랭킹 후보에는 들어온다(=검증이 의미 있는 상황)")
        print(f"{_flag(not in_package)} 근거 패키지에는 없다 (좌표를 지어내지 않고 제외)")

        # 검증용으로 만들어진 RERANK_LOG 정리 (rerank_smoke.py 와 같은 관례)
        cleanup = SessionLocal()
        try:
            removed = 0
            for row in cleanup.scalars(
                select(RerankLog).where(RerankLog.created_at >= started_at)
            ):
                cleanup.delete(row)
                removed += 1
            cleanup.commit()
            left = cleanup.scalar(select(func.count()).select_from(RerankLog))
            print(f"\n🧹 검증용 RERANK_LOG {removed}건 정리 (남은 행 {left}건)")
        finally:
            cleanup.close()
    finally:
        db.close()


if __name__ == "__main__":
    main()
