"""TTJ026 — 관광정보 청킹 배치. `app/rag/chunking.py`의 순수 함수로 만든 청크를
`PLACE_CHUNK`에 적재한다.

    docker compose run --rm api python -m app.rag.collect_chunks
    docker compose run --rm api python -m app.rag.collect_chunks --regions 51110,12720

대상 지역은 기본 `COLLECT_TARGET_REGIONS`. `PLACE`(TTJ009)·`PLACE_THEME`(TTJ010)가
이미 적재돼 있어야 한다 — 이 스크립트는 새로 수집하지 않고 기존 데이터 위에서만 돈다
(단, 소개문만은 예외 — 아래 설계 결정 1).

**설계 결정 — 코드 밖에도 근거를 남겨둔다:**

1. **소개문(overview)은 이번에 A1 `detailCommon2`를 처음 호출한다.** `PLACE`엔 소개문이
   없다(`places/models.py` Place docstring, `collect_places.py`는 `areaBasedList2`만
   부른다) — `API_FETCH_LOG`에 `A1:detailCommon2` 행이 이 세션 이전엔 0건이었다(실측).
   장소당 1콜이고, 대상 지역 435건이 A1 일일한도(1,000, 정지선 800) 안에 든다.
2. **이미 overview 청크가 있는 장소는 건너뛴다** — API 재호출 없음. overview는 정적
   콘텐츠라 매일 재수집할 이유가 없다(A4·A5의 월 단위 스킵, TTJ009와 같은 판단). 이
   판단의 대가: 다음에 F-R1 청킹 규칙(예: `CHUNK_TARGET_MAX_CHARS`)이 바뀌면 기존
   장소는 자동 재청킹되지 않는다 — 규칙을 바꾼 세션이 명시적으로 재실행해야 한다.
3. **테마 청크는 새 API 호출 없이 DB의 `PLACE_THEME`(place_id 매칭된 것만)에서 만든다.**
   테마 수집(TTJ010)과 매칭(TTJ013)은 이미 끝난 파이프라인이고, 청킹은 그 결과를
   텍스트로 바꾸는 것뿐이다 — 여기서 또 A6~A16을 호출하면 같은 데이터를 두 번 받는다.
   `place_id`가 아직 안 붙은 테마 행(A7·A8 다수)은 청크로 만들 "장소"가 없어 제외한다
   (`chunking.py` 모듈 docstring "추가 실측" 참고 — 이 DB의 A7은 현재 0건 매칭이다).
4. **upsert 키는 `(place_id, chunk_type, theme, source_api, chunk_index)`.** 재실행해도
   안전하다(`collect_places.py`와 같은 관례) — 같은 원본에서 다시 만든 청크는 새 행이
   아니라 갱신 대상이다.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.places.models import Place, PlaceTheme
from app.rag.chunking import ChunkDraft, build_overview_chunks, build_theme_chunks
from app.rag.models import PlaceChunk
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.fetch_log import record_fetch
from app.shared.tour_api import ApiCode, TourApiClient

# PlaceTheme.source_api ("A6".."A16") -> `ApiFetchLog.source_api` 표기.
# collect_themes.py 가 실제로 호출한 오퍼레이션과 맞춘다 (`app/places/collect_themes.py`).
_THEME_SOURCE_OPERATION: dict[str, str] = {
    "A6": "A6:areaBasedList2",
    "A7": "A7:basedList",
    "A8": "A8:courseList",
    "A11": "A11:areaBasedList",
    "A16": "A16:areaBasedList2",
}


def _upsert_chunk(db: Session, place: Place, draft: ChunkDraft) -> bool:
    """draft 1건을 upsert. 새 행이면 True."""
    existing = db.scalar(
        select(PlaceChunk).where(
            PlaceChunk.place_id == place.id,
            PlaceChunk.chunk_type == draft.chunk_type,
            PlaceChunk.theme == draft.theme,
            PlaceChunk.source_api == draft.source_api,
            PlaceChunk.chunk_index == draft.chunk_index,
        )
    )
    if existing is not None:
        existing.content = draft.content
        existing.content_hash = draft.content_hash
        existing.lang = draft.lang
        existing.fetched_at = draft.fetched_at
        # place 쪽 비정규화 스냅샷도 최신화 — 병합(TTJ013)으로 category 등이 바뀔 수 있다
        existing.content_id = place.content_id
        existing.region_id = place.region_id
        existing.category = place.category
        return False
    db.add(
        PlaceChunk(
            place_id=place.id,
            content_id=place.content_id,
            region_id=place.region_id,
            category=place.category,
            chunk_type=draft.chunk_type,
            theme=draft.theme,
            chunk_index=draft.chunk_index,
            content=draft.content,
            content_hash=draft.content_hash,
            lang=draft.lang,
            source_api=draft.source_api,
            fetched_at=draft.fetched_at,
        )
    )
    return True


async def collect_overview_chunk_of_place(
    client: TourApiClient, db: Session, place: Place,
) -> str | None:
    """장소 1건의 소개문 청크. 이미 있으면 API 호출 없이 건너뛴다(설계 결정 2)."""
    already = db.scalar(
        select(PlaceChunk.id)
        .where(PlaceChunk.place_id == place.id, PlaceChunk.chunk_type == "overview")
        .limit(1)
    )
    if already is not None:
        return None

    result = await client.call(ApiCode.A1_KOR, "detailCommon2", {"contentId": place.content_id})
    record_fetch(db, result)
    db.commit()

    if result.status == "fetch_failed":
        return f"    {place.name} — fetch_failed: {result.error_message}"
    if result.status == "no_data" or not result.items:
        return f"    {place.name} — no_data (detailCommon2 응답 없음)"

    overview = str(result.items[0].get("overview") or "").strip()
    if not overview:
        return f"    {place.name} — overview 빈 값"

    drafts = build_overview_chunks(overview, fetched_at=datetime.now(timezone.utc))
    created = sum(_upsert_chunk(db, place, d) for d in drafts)
    db.commit()
    return f"    {place.name} — {len(drafts)}청크(신규 {created})"


def collect_theme_chunks_of_place(db: Session, place: Place) -> int:
    """DB의 기존 `PLACE_THEME`(place_id 매칭된 것만)로 테마 청크를 만든다. API 호출 없음."""
    rows = db.scalars(select(PlaceTheme).where(PlaceTheme.place_id == place.id)).all()
    created = 0
    for row in rows:
        api_operation = _THEME_SOURCE_OPERATION.get(row.source_api)
        if api_operation is None:
            continue  # 레지스트리에 없는 출처 — 방어적 스킵(오타 등)
        drafts = build_theme_chunks(
            source_api=row.source_api,
            api_operation=api_operation,
            theme=row.theme,
            sub_theme_name=row.sub_theme_name,
            detail=row.detail,
            fetched_at=row.last_fetched_at,
        )
        for draft in drafts:
            created += _upsert_chunk(db, place, draft)
    return created


async def run(ldong_codes: list[str]) -> None:
    client = TourApiClient()
    db = SessionLocal()
    try:
        all_regions = db.scalars(select(Region)).all()
        region_by_code = {r.ldong_code: r for r in all_regions}
        target_regions = [region_by_code[c] for c in ldong_codes if c in region_by_code]

        missing = set(ldong_codes) - set(region_by_code)
        if missing:
            print(f"⚠️ REGION 에 없는 코드라 건너뜀: {sorted(missing)}")
        if not target_regions:
            raise SystemExit("수집 대상 지역이 하나도 REGION 에 없다.")

        region_ids = [r.id for r in target_regions]
        places = db.scalars(
            select(Place).where(Place.region_id.in_(region_ids)).order_by(Place.name)
        ).all()
        if not places:
            raise SystemExit(
                "PLACE 가 비어 있다 — app.places.collect_places(TTJ009)를 먼저 돌려야 한다."
            )

        print(f"[대상] {len(places)}곳 ({', '.join(r.sigungu_name for r in target_regions)})")

        # -- 1) 소개문 청크 (A1 detailCommon2 호출) --
        processed, skipped = 0, 0
        for i, place in enumerate(places, 1):
            msg = await collect_overview_chunk_of_place(client, db, place)
            if msg is None:
                skipped += 1
            else:
                processed += 1
                print(msg)
            if i % 100 == 0:
                print(f"  … 진행 {i}/{len(places)}")
        print(f"[소개문 청킹] 신규 호출 {processed}곳, 이미 있어 건너뜀 {skipped}곳")

        # -- 2) 테마 상세정보 청크 (API 호출 없음, PLACE_THEME 재사용) --
        theme_created = 0
        for place in places:
            theme_created += collect_theme_chunks_of_place(db, place)
        db.commit()
        print(f"[테마 청킹] 신규/갱신 청크 {theme_created}건")

        total = db.scalar(
            select(PlaceChunk.id).where(PlaceChunk.region_id.in_(region_ids))
        )
        overview_total = len(
            db.scalars(
                select(PlaceChunk.id).where(
                    PlaceChunk.region_id.in_(region_ids), PlaceChunk.chunk_type == "overview"
                )
            ).all()
        )
        theme_total = len(
            db.scalars(
                select(PlaceChunk.id).where(
                    PlaceChunk.region_id.in_(region_ids), PlaceChunk.chunk_type == "theme"
                )
            ).all()
        )
        print(f"[집계] 대상 지역 전체 PLACE_CHUNK — 소개문 {overview_total}건, 테마 {theme_total}건")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--regions", default=None,
        help="쉼표 구분 ldong_code 목록. 생략하면 COLLECT_TARGET_REGIONS(.env) 사용",
    )
    args = parser.parse_args()
    codes = (
        [c.strip() for c in args.regions.split(",") if c.strip()]
        if args.regions else settings.collect_target_region_list
    )
    if not codes:
        raise SystemExit("수집 대상 지역이 없다 — --regions 또는 COLLECT_TARGET_REGIONS 를 확인해라.")

    asyncio.run(run(codes))
