"""TTJ032 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 데이터로
F-R7 생성 장소 존재 검증(`app/rag/verification.py`)을 직접 호출해 확인한다.
`evidence_smoke.py`(TTJ031)·`rerank_smoke.py`(TTJ030)와 같은 패턴 —
자동 반영 없음, 사람이 읽고 판단.

    apps/api/.venv/bin/python scripts/place_verification_smoke.py

확인하는 것:
1. `contentId` 가 정확히 맞는 장소 → `ok` (F-R7 1단계)
2. `contentId` 가 틀렸/없지만 명칭이 맞는 장소 → `corrected` + `contentId` 보정 (2단계)
3. 완전히 지어낸 장소 → `removed(not_found)`, 결과에 **사유와 함께 남는가** (3단계)
4. 병합(`merged_from_ids`)된 옛 `contentId` → 실재 장소로 인식되는가 (판단 2)
   4-b. 그 분기를 **격리**해서도 확인한다(트랜잭션 롤백으로 임시 병합 이력 주입)
5. 제거된 슬롯이 **같은 유형 차순위 후보**로 대체되는가 (4단계, 판단 5·6)
6. 근거 패키지 밖 장소 → `removed(out_of_evidence)` (판단 4)
7. 동명 장소가 여럿일 때 — 병합 쌍이면 대표 선택, 아니면 `ambiguous_name` (판단 3)
8. 다른 지역의 동명 장소로 조용히 보정되지 않는가 (판단 3)
9. 재현성 — 같은 입력을 두 번 넣으면 완전히 같은 결과인가
10. **완료 기준** — `result.contentIds` 전부가 `PLACE` 에 실재하는가
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, select  # noqa: E402

from app.places.models import Place  # noqa: E402
from app.rag.evidence import build_evidence_package  # noqa: E402
from app.rag.schema import (  # noqa: E402
    EvidencePackage,
    EvidenceRequest,
    GeneratedPlaceRef,
    PlaceVerificationResult,
)
from app.rag.verification import resolve_place, verify_generated_places  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "

CHUNCHEON = "51110"
GOKSEONG = "12720"

# TTJ013 이 병합한 두 쌍 (실측, 2026-09-03). 대표 ← 흡수된 옛 content_id
MERGED_PAIRS = [("128782", "2787559"), ("2774564", "3353336")]


def _flag(cond: bool) -> str:
    return OK if cond else NO


def _dump(result: PlaceVerificationResult) -> None:
    for v in result.verdicts:
        print(
            f"  [{v.index}] slot={v.slotKey!s:>8} {v.status:9s} "
            f"in=({v.inputContentId!s:>9}, {v.inputName[:14]}) "
            f"-> out=({v.contentId!s:>9}, {str(v.name)[:14]}) "
            f"by={v.matchedBy} why={v.removalReason} fail={v.replacementFailure}"
        )
        if v.note:
            print(f"        note: {v.note}")
    print(f"  counts={result.counts()} vacated={result.vacatedSlots}")


def main() -> None:
    db = SessionLocal()
    try:
        request = EvidenceRequest(regionCode=CHUNCHEON, query="산책 카페", limit=20)
        package = build_evidence_package(db, request)
        if not isinstance(package, EvidencePackage):
            print(f"{NO} 근거 패키지를 못 만들었다: {package}")
            return
        print(f"근거 패키지: {len(package.places)}곳 / totalCandidates={package.totalCandidates}")
        for p in package.places[:5]:
            print(f"  - {p.contentId:>9} {p.name[:20]:20s} [{p.category}]")

        real = package.places[0]
        real2 = package.places[1]

        # ------------------------------------------------------------- 1·2·3
        print("\n=== 1·2·3. ok / corrected / removed(not_found) ===")
        refs = [
            GeneratedPlaceRef(
                contentId=real.contentId, name=real.name, slotKey="1-오전", category=real.category
            ),
            GeneratedPlaceRef(
                contentId="9999999", name=real2.name, slotKey="1-오후", category=real2.category
            ),
            GeneratedPlaceRef(
                contentId=None, name=real2.name, slotKey="1-저녁", category=real2.category
            ),
            GeneratedPlaceRef(
                contentId="8888888",
                name="춘천 하늘정원 스카이워크",  # 존재하지 않는 장소
                slotKey="2-오전",
                category="관광지",
            ),
        ]
        result = verify_generated_places(db, refs, request=request, package=package)
        _dump(result)
        print(f"{_flag(result.verdicts[0].status == 'ok')} 1) contentId 정확 일치 → ok")
        print(
            f"{_flag(result.verdicts[1].status == 'corrected' and result.verdicts[1].contentId == real2.contentId)}"
            f" 2) contentId 틀림 + 명칭 일치 → corrected, contentId 보정"
        )
        print(
            f"{_flag(result.verdicts[2].status == 'corrected' and result.verdicts[2].contentId == real2.contentId)}"
            f" 2-b) contentId 없음 + 명칭 일치 → corrected"
        )
        v4 = result.verdicts[3]
        print(
            f"{_flag(v4.status in ('removed', 'replaced') and v4.removalReason == 'not_found')}"
            f" 3) 지어낸 장소 → 제거(사유 not_found), 결과에 남음 (status={v4.status})"
        )

        # --------------------------------------------------------------- 5
        print("\n=== 5. 제거된 슬롯 대체 (F-R7 4단계) ===")
        print(
            f"{_flag(v4.status == 'replaced' and v4.replacement is not None)}"
            f" 지어낸 장소가 같은 유형('관광지') 차순위 후보로 대체됨: "
            f"{v4.replacement.name if v4.replacement else None} ({v4.contentId})"
        )
        # 주의: 입력 refs 는 «곰배령»을 1-오후·1-저녁 두 슬롯에 일부러 넣었다(F-P3 는
        # 서로 다른 슬롯의 같은 장소를 금지하지 않는다). 그래서 kept 전체의 중복이
        # 아니라 **대체로 새로 들어온 장소**가 기존 장소와 겹치는지를 본다 (판단 6).
        original_ids = {x.contentId for x in result.kept if x.status != "replaced"}
        new_ids = [x.contentId for x in result.kept if x.status == "replaced"]
        print(
            f"{_flag(len(new_ids) == len(set(new_ids)) and not (set(new_ids) & original_ids))}"
            f" 대체 후보가 다른 슬롯 장소·다른 대체와 겹치지 않음: 대체={new_ids} 기존={sorted(original_ids)}"
        )
        print(
            f"{_flag(v4.replacement is None or v4.replacement.category == ' 관광지'.strip())}"
            f" 대체 후보 유형이 원래 유형과 같음: {v4.replacement.category if v4.replacement else None}"
        )

        # 5-b. 유형을 모르면 대체하지 않는다 (판단 5)
        r5b = verify_generated_places(
            db,
            [GeneratedPlaceRef(contentId="8888888", name="없는곳", slotKey="9-오전")],
            request=request,
            package=package,
        )
        v5b = r5b.verdicts[0]
        print(
            f"{_flag(v5b.status == 'removed' and v5b.replacementFailure == 'category_unknown')}"
            f" 5-b) 유형 모름 → 대체하지 않고 슬롯 삭제 (fail={v5b.replacementFailure})"
        )

        # 5-c. replace=False
        r5c = verify_generated_places(
            db,
            [GeneratedPlaceRef(contentId="8888888", name="없는곳", category="관광지")],
            request=request,
            package=package,
            replace=False,
        )
        print(
            f"{_flag(r5c.verdicts[0].replacementFailure == 'disabled')}"
            f" 5-c) replace=False → 대체 안 함 (fail={r5c.verdicts[0].replacementFailure})"
        )

        # --------------------------------------------------------------- 4
        print("\n=== 4. 병합된 옛 contentId (TTJ013, 판단 2) ===")
        for canonical_id, old_id in MERGED_PAIRS:
            place, method, failure = resolve_place(db, content_id=old_id)
            alive = db.scalar(select(func.count()).select_from(Place).where(Place.content_id == old_id))
            print(
                f"  옛 {old_id} → {place.content_id if place else None} "
                f"(by={method}, fail={failure}) / 그 옛 행이 place 에 살아있음={bool(alive)}"
            )
            print(f"{_flag(place is not None)} 병합된 옛 contentId 를 «없는 장소»로 판정하지 않음")

        print("\n--- 4-b. 병합 분기 격리 검증 (임시 주입 후 롤백) ---")
        target = db.scalar(select(Place).where(Place.content_id == real.contentId))
        original = list(target.merged_from_ids or [])
        target.merged_from_ids = [*original, "7777777"]
        db.flush()
        place, method, _ = resolve_place(db, content_id="7777777")
        print(
            f"{_flag(place is not None and place.content_id == real.contentId and method == 'merged_content_id')}"
            f" 존재하지 않는 옛 ID 7777777 → {place.content_id if place else None} (by={method})"
        )
        db.rollback()
        after = db.scalar(select(Place).where(Place.content_id == real.contentId))
        print(
            f"{_flag(list(after.merged_from_ids or []) == original)}"
            f" 롤백 후 merged_from_ids 원상복구: {after.merged_from_ids}"
        )

        # --------------------------------------------------------------- 6
        print("\n=== 6. 근거 패키지 밖의 실재 장소 (판단 4) ===")
        in_package = {p.contentId for p in package.places}
        outsider = db.scalar(
            select(Place).where(Place.content_id.not_in(in_package)).order_by(Place.content_id)
        )
        ref_out = GeneratedPlaceRef(
            contentId=outsider.content_id, name=outsider.name, slotKey="3-오전", category="관광지"
        )
        r_with = verify_generated_places(db, [ref_out], request=request, package=package)
        r_without = verify_generated_places(db, [ref_out], request=request)
        print(
            f"  대상: {outsider.content_id} {outsider.name} (PLACE 에는 실재, 패키지 밖)"
        )
        print(
            f"{_flag(r_with.verdicts[0].removalReason == 'out_of_evidence')}"
            f" package 를 주면 제거 (why={r_with.verdicts[0].removalReason}, status={r_with.verdicts[0].status})"
        )
        print(
            f"{_flag(r_without.verdicts[0].status in ('ok', 'corrected'))}"
            f" package 없이 부르면 F-R7 원문대로 통과 (status={r_without.verdicts[0].status})"
        )

        # --------------------------------------------------------------- 7
        print("\n=== 7. 동명 장소 (판단 3) ===")
        for canonical_id, old_id in MERGED_PAIRS:
            canonical = db.scalar(select(Place).where(Place.content_id == canonical_id))
            same_name = db.scalar(
                select(func.count())
                .select_from(Place)
                .where(Place.name_normalized == canonical.name_normalized)
            )
            place, method, failure = resolve_place(
                db, content_id=None, name=canonical.name, region_id=canonical.region_id
            )
            print(
                f"  '{canonical.name}' 동명 {same_name}행 → {place.content_id if place else None} "
                f"(by={method}, fail={failure})"
            )
            print(
                f"{_flag(place is not None and place.content_id == canonical_id)}"
                f" 병합 쌍이면 대표를 고른다 (ambiguous_name 으로 거부하지 않는다)"
            )

        # --------------------------------------------------------------- 8
        print("\n=== 8. 다른 지역의 동명 장소로 보정되지 않는가 (판단 3) ===")
        gokseong_req = EvidenceRequest(regionCode=GOKSEONG, limit=10)
        r8 = verify_generated_places(
            db,
            [GeneratedPlaceRef(contentId=None, name=real.name, category=real.category)],
            request=gokseong_req,
        )
        print(
            f"  곡성 요청에 춘천 장소명 '{real.name}' → status={r8.verdicts[0].status} "
            f"why={r8.verdicts[0].removalReason} contentId={r8.verdicts[0].contentId}"
        )
        print(
            f"{_flag(r8.verdicts[0].contentId != real.contentId)}"
            f" 다른 지역의 동명 장소로 조용히 통과하지 않음"
        )

        # --------------------------------------------------------------- 9
        print("\n=== 9. 재현성 ===")
        a = verify_generated_places(db, refs, request=request, package=package)
        b = verify_generated_places(db, refs, request=request, package=package)
        same = a.log_payload() == b.log_payload()
        print(f"{_flag(same)} 같은 입력 2회 → log_payload 완전 일치")

        # -------------------------------------------------------------- 10
        print("\n=== 10. 완료 기준 — 존재하지 않는 장소가 최종 일정에 없는가 ===")
        kept_ids = set(a.contentIds)  # 같은 장소가 여러 슬롯에 있을 수 있으므로 집합으로 센다
        found = db.scalar(
            select(func.count()).select_from(Place).where(Place.content_id.in_(kept_ids))
        )
        print(
            f"  최종 일정 {len(a.contentIds)}건(고유 {len(kept_ids)}곳) 중 PLACE 에 실재 {found}곳"
        )
        print(f"{_flag(found == len(kept_ids))} 남은 장소가 전부 PLACE 에 실재한다")
        print(
            f"{_flag(all(v.contentId is None for v in a.removed))}"
            f" 제거된 항목은 contentId 가 비어 저장 대상이 되지 않는다"
        )

        print("\n=== log_payload 미리보기 (LLM_RUN_LOG 용, TTJ064) ===")
        payload = a.log_payload()
        print(f"  counts={payload['counts']} vacatedSlots={payload['vacatedSlots']}")
        print(f"  verdicts[3]={payload['verdicts'][3]}")
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    main()
