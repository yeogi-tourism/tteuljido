"""`PLACE.data_completeness` 채우기 배치 (TTJ030).

    python -m app.places.compute_completeness            # 전체
    python -m app.places.compute_completeness --regions 51110,12720
    python -m app.places.compute_completeness --dry-run

`app/places/completeness.py`(순수 함수)를 DB 에 잇는 얇은 층이다 —
`derive.py`↔`derive_metrics.py`, `chunking.py`↔`collect_chunks.py` 와 같은 분리.

**공공API 를 한 번도 부르지 않는다.** 필요한 값이 전부 이미 적재된 `PLACE` 컬럼과
`PLACE_CHUNK` 존재 여부뿐이라, 재실행이 항상 안전하고 쿼터를 쓰지 않는다
(`metrics/backfill_legacy_visitor.py` 가 재수집 없이 로그만 다시 읽어 고친 것과 같은
성격).

**`app/jobs/collect.py` 에 등록하지 않는다.** TTJ026·TTJ027 의 P6 배치
(`collect_chunks`·`collect_embeddings`)도 아직 등록돼 있지 않다 — P6 배치를 언제
어떤 순서로 스케줄러에 태울지는 P6 이 끝난 뒤 한 번에 정하는 게 맞다고 보고 같은
선을 유지했다(등록 자체는 `JOBS` 한 줄 + `_run_target` 분기 하나다). 다만 이 배치는
`collect_places`(월간)·`collect_chunks` 뒤에 와야 한다 — 소개문 청크 존재 여부를
읽기 때문이다.
"""

from __future__ import annotations

import argparse
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.places.completeness import CompletenessInput, data_completeness
from app.places.matching import usable_coords
from app.places.models import Place
from app.rag.models import PlaceChunk
from app.regions.models import Region
from app.shared.db import SessionLocal

# `Place.fetch_log_id` FK 의 대상 테이블. import 하지 않으면 flush 시점에
# `NoReferencedTableError` 가 난다 — **`--dry-run` 은 flush 를 안 해서 조용히
# 통과하고 실제 실행에서만 터진다**(TTJ015 가 `derive_metrics.py` 에서 겪은 함정과
# 같은 것으로, 이번 세션에서도 그대로 재현됐다).
from app.shared.fetch_log import ApiFetchLog  # noqa: F401

__all__ = ["run", "compute_for_place"]


def _overview_place_ids(db: Session, place_ids: list) -> set:
    """소개문(overview) 청크를 가진 장소 id 집합.

    소프트 삭제(`deleted_at`)된 청크는 세지 않는다 — 검색에서 빠진 청크는 근거로
    쓸 수 없으므로 «소개문 있음»이 아니다(F-R2 "검색 대상 제외"와 판정 일치).
    """
    if not place_ids:
        return set()
    rows = db.scalars(
        select(PlaceChunk.place_id)
        .where(
            PlaceChunk.place_id.in_(place_ids),
            PlaceChunk.chunk_type == "overview",
            PlaceChunk.deleted_at.is_(None),
        )
        .distinct()
    ).all()
    return set(rows)


def compute_for_place(place: Place, has_overview: bool):
    """`Place` 한 행 → `CompletenessResult`. 리랭킹(TTJ030)도 폴백에서 이걸 쓴다."""
    return data_completeness(
        CompletenessInput(
            addr1=place.addr1,
            addr2=place.addr2,
            lat=place.lat,
            lng=place.lng,
            first_image=place.first_image,
            lcls_systm1=place.lcls_systm1,
            lcls_systm2=place.lcls_systm2,
            lcls_systm3=place.lcls_systm3,
            modified_time=place.modified_time,
            has_overview=has_overview,
            coords_usable=usable_coords(place.lat, place.lng) is not None,
        )
    )


def run(region_codes: list[str] | None = None, *, dry_run: bool = False) -> None:
    db = SessionLocal()
    try:
        stmt = select(Place)
        label = "전국"
        if region_codes:
            regions = list(
                db.scalars(select(Region).where(Region.ldong_code.in_(region_codes)))
            )
            found = {r.ldong_code for r in regions}
            for code in region_codes:
                if code not in found:
                    print(f"⚠️  지역코드 {code} — `REGION` 에 없음, 건너뜀")
            if not regions:
                print("[집계] 대상 지역 0곳 — 종료")
                return
            stmt = stmt.where(Place.region_id.in_([r.id for r in regions]))
            label = ", ".join(r.sigungu_name for r in regions)

        places = list(db.scalars(stmt))
        if not places:
            print(f"[집계] {label} — `PLACE` 0행, 종료")
            return

        overview_ids = _overview_place_ids(db, [p.id for p in places])

        changed = 0
        unchanged = 0
        histogram: dict[str, int] = {}
        missing_counts: dict[str, int] = {}

        for place in places:
            result = compute_for_place(place, place.id in overview_ids)
            # Numeric(4,3) — 0.000~1.000. 7분모라 무한소수가 나오므로 3자리로 맞춘다.
            value = Decimal(f"{result.score:.3f}")
            if place.data_completeness == value:
                unchanged += 1
            else:
                changed += 1
                if not dry_run:
                    place.data_completeness = value
            histogram[f"{value}"] = histogram.get(f"{value}", 0) + 1
            for label_ in result.missing:
                missing_counts[label_] = missing_counts.get(label_, 0) + 1

        if dry_run:
            db.rollback()
        else:
            db.commit()

        print(f"[집계] {label} — `PLACE` {len(places)}행 처리 "
              f"(갱신 {changed} · 동일 {unchanged}{' · DRY-RUN, 저장 안 함' if dry_run else ''})")
        print("  분포: " + ", ".join(
            f"{k}×{v}" for k, v in sorted(histogram.items(), reverse=True)
        ))
        if missing_counts:
            print("  누락 항목: " + ", ".join(
                f"{k} {v}건" for k, v in sorted(
                    missing_counts.items(), key=lambda kv: -kv[1]
                )
            ))
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PLACE.data_completeness 계산 (TTJ030)")
    parser.add_argument(
        "--regions", default=None,
        help="쉼표 구분 ldong_code 목록. 생략하면 전국(`PLACE` 전체)",
    )
    parser.add_argument("--dry-run", action="store_true", help="계산만 하고 저장하지 않는다")
    args = parser.parse_args()
    codes = (
        [c.strip() for c in args.regions.split(",") if c.strip()]
        if args.regions
        else None
    )
    # `COLLECT_TARGET_REGIONS` 를 기본값으로 쓰지 않는다 — 이 배치는 API 를 부르지
    # 않아 대상을 좁힐 이유(쿼터)가 없고, 좁히면 그 지역 밖 장소가 영구히 NULL 로
    # 남아 리랭킹에서 조용히 성분 하나가 빠진다.
    run(codes, dry_run=args.dry_run)
