"""TTJ028 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 `PLACE_CHUNK`
594청크(춘천·곡성)로 F-R3 필수(hard) 필터(`app/rag/search.py::apply_hard_filters`)를
직접 호출해 확인한다. `theme_candidate_smoke.py`(TTJ020)와 같은 패턴 — 자동 반영
없음, 사람이 읽고 판단.

    apps/api/.venv/bin/python scripts/hard_filter_smoke.py

확인하는 것:
1. **지역 필터** — `regionCode=51110`(춘천) 결과가 전부 춘천 청크인지, 존재하지
   않는 지역코드는 빈 결과인지(예외 없이).
2. **반려동물/무장애 필터** — 필터를 걸었을 때 나온 모든 청크의 `place_id`가
   실제로 그 테마의 `verified=true` 태그를 갖는지 **DB에 직접 재질의해서** 재확인
   (애플리케이션 필터링 후 우연히 통과한 게 아니라 SQL 자체가 걸렀는지).
3. **위반 사례가 실제로 걸러지는지** — 반려동물/무장애 필터를 걸지 않았을 때는
   나오지만 걸었을 때는 사라지는 청크가 실제로 존재하는지(그래야 "필터가 뭔가를
   실제로 배제했다"고 말할 수 있다 — 애초에 위반 후보가 없어서 우연히 0건인
   게 아님을 구분).
4. **lang 필터** — 지금 DB의 `lang` 분포가 정말 `{"ko"}` 하나뿐인지.
5. **EXISTS 상관 서브쿼리가 실제로 SQL WHERE로 컴파일되는지** — 생성된 SQL을
   출력해 눈으로 확인(애플리케이션 레벨 우회가 아님을 문자 그대로 보여준다).
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import distinct, select  # noqa: E402

from app.places.models import Place, PlaceTheme  # noqa: E402
from app.rag.models import PlaceChunk  # noqa: E402
from app.rag.schema import EvidenceRequest  # noqa: E402
from app.rag.search import (  # noqa: E402
    THEME_BARRIER_FREE,
    THEME_PET_ALLOWED,
    apply_hard_filters,
    filter_chunks,
)
from app.regions.models import Region  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "

CHUNCHEON = "51110"
GOKSEONG = "12720"


def _place_ids(chunks: list[PlaceChunk]) -> set:
    return {c.place_id for c in chunks}


def _has_verified_theme(db, place_id, theme_name: str) -> bool:
    row = db.scalar(
        select(PlaceTheme.id).where(
            PlaceTheme.place_id == place_id,
            PlaceTheme.theme == theme_name,
            PlaceTheme.verified.is_(True),
        )
    )
    return row is not None


def main() -> None:
    db = SessionLocal()
    try:
        total = db.scalar(select(PlaceChunk.id).limit(1))
        if total is None:
            print(f"{NO} PLACE_CHUNK 가 비어 있다 — TTJ026·027 부터 다시 확인할 것")
            return

        print("=== 0. 생성 SQL (EXISTS 확인) ===")
        req0 = EvidenceRequest(regionCode=CHUNCHEON, barrierFree=True)
        stmt0 = apply_hard_filters(db, req0)
        print(str(stmt0.compile(compile_kwargs={"literal_binds": False})))
        print()

        print("=== 1. 지역 필터 ===")
        chunks_51110 = filter_chunks(db, EvidenceRequest(regionCode=CHUNCHEON))
        chunks_12720 = filter_chunks(db, EvidenceRequest(regionCode=GOKSEONG))
        wrong_region = [
            c for c in chunks_51110
            if db.get(Region, c.region_id).ldong_code != CHUNCHEON
        ]
        print(f"{OK if wrong_region == [] else NO} regionCode={CHUNCHEON} → {len(chunks_51110)}건, "
              f"타 지역 섞임 {len(wrong_region)}건")
        print(f"{OK if len(chunks_12720) > 0 else HM} regionCode={GOKSEONG} → {len(chunks_12720)}건")

        chunks_missing = filter_chunks(db, EvidenceRequest(regionCode="99999"))
        print(f"{OK if chunks_missing == [] else NO} regionCode=99999(존재 안 함) → "
              f"{len(chunks_missing)}건 (예외 없이 빈 결과)")
        print()

        print("=== 2. lang 필터 ===")
        langs = set(db.scalars(select(distinct(PlaceChunk.lang))).all())
        print(f"{OK if langs == {'ko'} else HM} DB 전체 lang 분포: {langs} "
              f"({'예상대로 ko 뿐' if langs == {'ko'} else '예상과 다름 — 문서 재확인 필요'})")
        print()

        print("=== 3. 반려동물 필터 ===")
        no_pet_filter = filter_chunks(db, EvidenceRequest(regionCode=CHUNCHEON))
        pet_filter = filter_chunks(db, EvidenceRequest(regionCode=CHUNCHEON, petAllowed=True))
        pet_place_ids = _place_ids(pet_filter)
        violations = [
            db.get(Place, pid).name for pid in pet_place_ids
            if not _has_verified_theme(db, pid, THEME_PET_ALLOWED)
        ]
        excluded_places = _place_ids(no_pet_filter) - pet_place_ids
        real_violation_excluded = any(
            not _has_verified_theme(db, pid, THEME_PET_ALLOWED) for pid in excluded_places
        )
        print(f"{OK if violations == [] else NO} petAllowed=True 결과 {len(pet_filter)}건 "
              f"({len(pet_place_ids)}개 장소) — 검증 안 된 장소 위반 {len(violations)}건: {violations}")
        print(f"{OK if real_violation_excluded else HM} 필터 없이는 나왔다가 petAllowed=True에서 "
              f"빠진 장소 {len(excluded_places)}개 중 실제 미검증 장소가 포함됨: {real_violation_excluded} "
              f"({'필터가 실제로 뭔가를 배제했다' if real_violation_excluded else '배제 대상이 애초에 없었을 수 있음'})")
        print()

        print("=== 4. 무장애 필터 ===")
        no_bf_filter = filter_chunks(db, EvidenceRequest(regionCode=CHUNCHEON))
        bf_filter = filter_chunks(db, EvidenceRequest(regionCode=CHUNCHEON, barrierFree=True))
        bf_place_ids = _place_ids(bf_filter)
        violations_bf = [
            db.get(Place, pid).name for pid in bf_place_ids
            if not _has_verified_theme(db, pid, THEME_BARRIER_FREE)
        ]
        excluded_bf = _place_ids(no_bf_filter) - bf_place_ids
        real_violation_excluded_bf = any(
            not _has_verified_theme(db, pid, THEME_BARRIER_FREE) for pid in excluded_bf
        )
        print(f"{OK if violations_bf == [] else NO} barrierFree=True 결과 {len(bf_filter)}건 "
              f"({len(bf_place_ids)}개 장소) — 검증 안 된 장소 위반 {len(violations_bf)}건: {violations_bf}")
        print(f"{OK if real_violation_excluded_bf else HM} 필터 없이는 나왔다가 barrierFree=True에서 "
              f"빠진 장소 {len(excluded_bf)}개 중 실제 미검증 장소가 포함됨: {real_violation_excluded_bf}")
        print()

        print("=== 5. 둘 다 요구(교집합) ===")
        both = filter_chunks(
            db, EvidenceRequest(regionCode=CHUNCHEON, petAllowed=True, barrierFree=True)
        )
        both_place_ids = _place_ids(both)
        both_ok = all(
            _has_verified_theme(db, pid, THEME_PET_ALLOWED)
            and _has_verified_theme(db, pid, THEME_BARRIER_FREE)
            for pid in both_place_ids
        )
        print(f"{OK if both_ok else NO} petAllowed=True & barrierFree=True 결과 {len(both)}건 "
              f"({len(both_place_ids)}개 장소) — 전부 두 조건 동시 충족: {both_ok}")
        print()

        print("=== verified 분포 (판단 2 확인) ===")
        false_count = db.scalar(
            select(PlaceTheme.id).where(PlaceTheme.verified.is_(False)).limit(1)
        )
        print(f"{'⚠️  verified=false 행이 이미 존재함 — 문서 정정 필요' if false_count else OK + ' 현재 DB는 verified=false 행이 0건(문서 판단 2와 일치)'}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
