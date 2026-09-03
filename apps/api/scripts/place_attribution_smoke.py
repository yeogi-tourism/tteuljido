"""TTJ033 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 데이터로
장소별 출처 표시(`app/rag/attribution.py`)를 직접 호출해 확인한다.
`place_verification_smoke.py`(TTJ032)·`evidence_smoke.py`(TTJ031)와 같은 패턴 —
자동 반영 없음, 사람이 읽고 판단.

    apps/api/.venv/bin/python scripts/place_attribution_smoke.py

확인하는 것:
1. `ok`/`corrected` 항목의 출처가 **근거 패키지의 그 장소 근거와 정확히 일치**하는가
2. 🚨 `replaced` 항목의 출처가 **대체 장소의 근거**이고 원래 장소 근거가 아닌가
   (판단 2 — 이걸 놓치면 이 작업 전체가 의미 없다)
   2-b. 원래 장소의 근거를 **우리가 알고 있는 상태**에서 교차 확인한다
        (근거 패키지 밖 실재 장소를 쓰면 두 근거를 둘 다 손에 쥘 수 있다)
3. `removed` 항목은 출처 표시 대상에서 빠지는가
4. **완료 기준** — 표시되는 모든 장소에 출처가 1건 이상인가
5. 「확인 필요」가 모든 장소에 최소 1건 붙는가 (TTJ032 가 남긴 경고 ①)
6. 「추천 이유」가 규칙 기반 값으로만 조립되는가 — 요청 테마·중심·순위·충족도
7. 출처를 못 붙인 항목이 조용히 사라지지 않고 `unattributed` 로 남는가 (판단 4)
8. TTJ013 병합 회귀로 생긴 동명 중복이 `duplicateNames` 로 드러나는가 (판단 5),
   그리고 집계 `sourceApis` 는 그 중복으로 부풀지 않는가
9. 재현성 — 같은 입력 2회 → `log_payload` 완전 일치
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.rag.attribution import attribute_places  # noqa: E402
from app.rag.evidence import build_evidence_package  # noqa: E402
from app.rag.schema import (  # noqa: E402
    EvidencePackage,
    EvidenceRequest,
    GeneratedPlaceRef,
)
from app.rag.verification import verify_generated_places  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"

CHUNCHEON = "51110"


def _flag(cond: bool) -> str:
    return OK if cond else NO


def _ref(place, slot: str) -> GeneratedPlaceRef:
    return GeneratedPlaceRef(
        contentId=place.contentId, name=place.name, slotKey=slot, category=place.category
    )


def _dump(attribution) -> None:
    for a in attribution.places:
        print(
            f"  [{a.index}] slot={a.slotKey!s:>8} {a.selection:15s} "
            f"{a.contentId:>9} {a.name[:16]:16s} sources={len(a.sources)} "
            f"reasons={len(a.reasons)} 조회일={a.fetchedAt:%Y-%m-%d}"
        )
        for r in a.reasons:
            print(f"        · {r}")
        if a.selectionNote:
            print(f"        ⚑ {a.selectionNote}")
    if attribution.unattributed:
        for u in attribution.unattributed:
            print(f"  [!] index={u.index} {u.contentId} {u.name} → {u.reason}")
    print(f"  counts={attribution.counts()} sourceApis={attribution.sourceApis}")


def main() -> None:
    db = SessionLocal()
    try:
        request = EvidenceRequest(
            regionCode=CHUNCHEON, query="산책 카페", themes=["웰니스", "반려동물"], limit=20
        )
        package = build_evidence_package(db, request)
        if not isinstance(package, EvidencePackage):
            print(f"{NO} 근거 패키지를 못 만들었다: {package}")
            return
        print(f"근거 패키지: {len(package.places)}곳 / totalCandidates={package.totalCandidates}")

        real, real2 = package.places[0], package.places[1]

        # ------------------------------------------------------------ 1·2·3
        print("\n=== 1·2·3. ok / corrected / replaced / removed ===")
        refs = [
            _ref(real, "1-오전"),
            GeneratedPlaceRef(  # contentId 틀림 + 명칭 일치 → corrected
                contentId="9999999", name=real2.name, slotKey="1-오후", category=real2.category
            ),
            GeneratedPlaceRef(  # 지어낸 장소 + 유형 있음 → replaced
                contentId="8888888",
                name="춘천 하늘정원 스카이워크",
                slotKey="2-오전",
                category="관광지",
            ),
            GeneratedPlaceRef(  # 지어낸 장소 + 유형 없음 → removed (대체 불가)
                contentId="7777777", name="춘천 구름다리 전망대", slotKey="2-오후"
            ),
        ]
        result = verify_generated_places(db, refs, request=request, package=package)
        print(f"  검증 counts={result.counts()} vacated={result.vacatedSlots}")
        attribution = attribute_places(result, package, request=request)
        _dump(attribution)

        a_ok = attribution.places[0]
        a_corr = attribution.places[1]
        print(
            f"{_flag(a_ok.selection == 'ai_selected' and a_ok.contentId == real.contentId)}"
            f" 1) ok → selection=ai_selected ({a_ok.selection})"
        )
        print(
            f"{_flag(a_ok.evidenceIds == [e.evidenceId for e in real.evidences])}"
            f" 1-b) ok 의 출처가 근거 패키지의 그 장소 근거와 정확히 일치"
        )
        print(
            f"{_flag(a_corr.selection == 'ai_corrected' and a_corr.evidenceIds == [e.evidenceId for e in real2.evidences])}"
            f" 2) corrected → 보정된 실제 장소의 근거를 쓴다 (selectionNote 로 보정 사실 표기)"
        )

        replaced = [p for p in attribution.places if p.selection == "system_replaced"]
        v_replaced = [v for v in result.kept if v.status == "replaced"]
        print(
            f"{_flag(len(replaced) == 1 and len(v_replaced) == 1)}"
            f" 3) 지어낸 장소가 대체되어 표시 대상에 남음 ({len(replaced)}건)"
        )
        if replaced and v_replaced:
            rep, ver = replaced[0], v_replaced[0]
            print(
                f"{_flag(rep.evidenceIds == [e.evidenceId for e in ver.replacement.evidences])}"
                f" 🚨 3-b) replaced 의 출처가 **대체 장소**({ver.replacement.name})의 근거다"
            )
            print(
                f"{_flag(rep.name == ver.replacement.name and rep.name != ver.inputName)}"
                f" 3-c) 표시 이름이 AI 가 말한 '{ver.inputName}' 이 아니라 실제 대체 장소다"
            )
            print(
                f"{_flag(ver.inputName in (rep.selectionNote or ''))}"
                f" 3-d) 교체 사실과 원래 이름이 selectionNote 에 남는다"
            )

        removed_slots = set(result.vacatedSlots)
        shown_slots = {p.slotKey for p in attribution.places}
        print(
            f"{_flag(bool(removed_slots) and not (removed_slots & shown_slots))}"
            f" 4) removed 슬롯({sorted(removed_slots)})은 출처 표시 대상에서 빠진다"
        )
        print(
            f"{_flag(len(attribution.places) + len(attribution.unattributed) == len(result.kept))}"
            f" 4-b) kept {len(result.kept)}건 = 표시 {len(attribution.places)} + 미부착 {len(attribution.unattributed)}"
        )

        # ----------------------------------------------------------------- 2-b
        print("\n=== 2-b. replaced 교차 확인 — 원래 장소의 근거를 손에 쥔 채로 ===")
        small_req = EvidenceRequest(regionCode=CHUNCHEON, query="산책 카페", limit=5)
        small = build_evidence_package(db, small_req)
        in_small = {p.contentId for p in small.places}
        outsider = next(p for p in package.places if p.contentId not in in_small)
        r2 = verify_generated_places(
            db, [_ref(outsider, "3-오전")], request=small_req, package=small
        )
        a2 = attribute_places(r2, small, request=small_req)
        v2 = r2.verdicts[0]
        print(
            f"  원래 장소: {outsider.contentId} {outsider.name} "
            f"(PLACE 에 실재하지만 작은 패키지 밖 → why={v2.removalReason}, status={v2.status})"
        )
        if a2.places:
            shown = a2.places[0]
            outsider_ids = {e.evidenceId for e in outsider.evidences}
            print(f"  표시된 장소: {shown.contentId} {shown.name} / 출처 {shown.evidenceIds}")
            print(f"  원래 장소 근거: {sorted(outsider_ids)}")
            print(
                f"{_flag(shown.contentId != outsider.contentId)}"
                f" 표시 contentId 가 원래 장소가 아니다"
            )
            print(
                f"{_flag(not (set(shown.evidenceIds) & outsider_ids))}"
                f" 🚨 표시 출처가 원래 장소 근거와 **한 건도 겹치지 않는다**"
            )
            print(
                f"{_flag(shown.selection == 'system_replaced')}"
                f" selection=system_replaced 로 «AI 추천 아님»이 드러난다"
            )
        else:
            print(f"{NO} 대체가 일어나지 않아 이 시나리오를 확인하지 못했다 (unattributed={a2.unattributed})")

        # ------------------------------------------------------------------ 4·5
        print("\n=== 4·5. 완료 기준 — 모든 추천 장소에 출처 1개 이상 / 확인 필요 ===")
        all_shown = [*attribution.places, *a2.places]
        print(
            f"{_flag(all(len(p.sources) >= 1 for p in all_shown))}"
            f" 표시된 {len(all_shown)}곳 전부 출처 ≥ 1 "
            f"(최소 {min((len(p.sources) for p in all_shown), default=0)}건)"
        )
        print(
            f"{_flag(all(p.evidenceIds and all(p.evidenceIds) for p in all_shown))}"
            f" 모든 출처가 되짚을 수 있는 evidenceId 를 갖는다"
        )
        print(
            f"{_flag(all(p.fetchedAt == max(s.fetchedAt for s in p.sources) for p in all_shown))}"
            f" 「조회일」이 출처 중 가장 최근 시각이다"
        )
        print(
            f"{_flag(all(len(p.checkNeeded) >= 1 for p in all_shown))}"
            f" 「확인 필요」가 모든 장소에 최소 1건 "
            f"(예: {all_shown[0].checkNeeded[-1] if all_shown else '-'})"
        )

        # -------------------------------------------------------------------- 6
        print("\n=== 6. 추천 이유가 규칙 기반 값으로만 조립되는가 ===")
        with_theme = [
            p for p in attribution.places
            if any(r.startswith("요청 테마") for r in p.reasons)
        ]
        print(
            f"{_flag(bool(with_theme))}"
            f" 요청 테마({request.themes}) 충족 장소가 이유에 그 사실을 적는다: {len(with_theme)}곳"
        )
        print(
            f"{_flag(all(any('데이터 충족도' in r for r in p.reasons) for p in all_shown))}"
            f" 모든 장소가 최소 1개의 이유를 갖는다 (바닥: 데이터 충족도)"
        )
        print(
            f"{_flag(all(not any('집중' in r for r in p.reasons) for p in all_shown))}"
            f" 지역 단위 값(집중 위험도)은 이유에 넣지 않는다 — 후보 전원 동률이라 근거가 안 된다"
        )
        # 이유를 만드는 5개 신호가 전부 «살아 있는 분기»인지 (죽은 코드가 아닌지) 확인
        wide = build_evidence_package(
            db, EvidenceRequest(regionCode=CHUNCHEON, limit=100, tokenBudget=200000)
        )
        signals = {
            "테마 태그": any(p.themes for p in wide.places),
            "중심 관광지(A4)": any(p.isCentralPlace for p in wide.places),
            "분산 후보(F-O3)": any(p.isDispersionCandidate for p in wide.places),
            "리랭킹 순위": bool(wide.places),
            "데이터 충족도": all(p.dataCompleteness is not None for p in wide.places),
        }
        print(
            f"{_flag(all(signals.values()))}"
            f" 이유를 만드는 5개 신호가 전부 실데이터에서 발생한다: {signals}"
        )

        sample = attribution.places[0]
        print(f"  테마 조건 ☑☐: {[(t.theme, t.confirmed) for t in sample.themeChecks]}")
        unconf = [t for t in sample.themeChecks if not t.confirmed]
        print(
            f"{_flag(all(t.note for t in unconf))}"
            f" 미충족 테마는 «아니다»가 아니라 «미확인»으로 사유가 붙는다"
        )

        # -------------------------------------------------------------------- 7
        print("\n=== 7. 출처를 못 붙인 항목 (판단 4 방어 분기) ===")
        r3 = verify_generated_places(db, [_ref(outsider, "4-오전")], request=request)
        a3 = attribute_places(r3, small, request=small_req)
        print(
            f"  package 없이 검증(F-R7 원문 모드) → status={r3.verdicts[0].status}, "
            f"작은 패키지로 출처 조립 시도"
        )
        print(
            f"{_flag(not a3.places and len(a3.unattributed) == 1 and a3.unattributed[0].reason == 'not_in_package')}"
            f" 근거 없는 장소는 표시 목록에 못 들어오고 사유와 함께 남는다 "
            f"(unattributed={[u.reason for u in a3.unattributed]})"
        )

        # -------------------------------------------------------------------- 8
        print("\n=== 8. TTJ013 병합 회귀로 생긴 동명 중복 (판단 5) ===")
        wide_req = EvidenceRequest(regionCode=CHUNCHEON, limit=100, tokenBudget=200000)
        page1 = build_evidence_package(db, wide_req)
        page2 = build_evidence_package(
            db,
            EvidenceRequest(
                regionCode=CHUNCHEON, limit=100, tokenBudget=200000,
                excludePlaceIds=[p.contentId for p in page1.places],
            ),
        )
        merged_pkg = EvidencePackage(
            places=[*page1.places, *page2.places],
            evidenceIds=[*page1.evidenceIds, *page2.evidenceIds],
            totalCandidates=page1.totalCandidates,
        )
        by_id = {p.contentId: p for p in merged_pkg.places}
        dup_ids = [i for i in ("128782", "2787559", "2774564", "3353336") if i in by_id]
        print(f"  병합 회귀로 살아 있는 중복 행 중 패키지에 든 것: {dup_ids}")
        if len(dup_ids) >= 2:
            r4 = verify_generated_places(
                db,
                [_ref(by_id[i], f"d-{i}") for i in dup_ids],
                request=wide_req,
                package=merged_pkg,
            )
            a4 = attribute_places(r4, merged_pkg, request=wide_req)
            names = [p.name for p in a4.places]
            print(f"  표시된 이름: {names}")
            print(f"  duplicateNames={a4.duplicateNames}")
            print(
                f"{_flag(bool(a4.duplicateNames))}"
                f" 이름은 같은데 contentId 가 다른 장소를 임의로 합치지 않고 드러낸다"
            )
            print(
                f"{_flag(len(a4.sourceApis) == len(set(a4.sourceApis)))}"
                f" 집계 sourceApis 는 중복 행이 있어도 부풀지 않는다: {a4.sourceApis}"
            )
        else:
            print(f"  (중복 쌍이 한 패키지에 들지 않아 이 시나리오는 확인 못 함)")

        # -------------------------------------------------------------------- 9
        print("\n=== 9. 재현성 ===")
        x = attribute_places(result, package, request=request)
        y = attribute_places(result, package, request=request)
        print(f"{_flag(x.log_payload() == y.log_payload())} 같은 입력 2회 → log_payload 완전 일치")
        print(
            f"{_flag([p.reasons for p in x.places] == [p.reasons for p in y.places])}"
            f" 추천 이유 문장까지 완전히 같다 (LLM 텍스트가 섞이지 않는다는 뜻)"
        )

        print("\n=== log_payload 미리보기 (LLM_RUN_LOG 용, TTJ064) ===")
        payload = x.log_payload()
        print(f"  counts={payload['counts']} sourceApis={payload['sourceApis']}")
        print(f"  places[0]={payload['places'][0]}")
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    main()
