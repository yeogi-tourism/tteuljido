"""무장애(A6)·반려동물(A16) 테마 장소의 상세 조건을 받아 `PLACE_THEME.detail` 에 채운다.

목록 API 는 «이 장소는 무장애 테마로 소개된 장소다» 수준의 태그만 주므로 청크도 한 줄이었다. 상세 API
(`detailWithTour2` 주차·경로·엘리베이터·화장실…, `detailPetTour2` 동반 가능 범위·필요 준비물·기타 안내)를
장소당 1콜로 받아 채우면 `collect_chunks` 가 조건이 담긴 테마 청크를 만든다.
판단 근거와 실측은 docs/spec/external-api-spec.md «A6·A16 상세 조건» 절.

    docker compose exec api python -m app.places.collect_theme_details --themes 반려동물,무장애 --regions 26500,26350
    docker compose exec api python -m app.rag.collect_chunks --regions 26500,26350   # 그다음 청크 재생성
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.places.models import PlaceTheme
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.fetch_log import DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient

# theme -> (source_api, ApiCode, operation)
DETAIL_SOURCES = {
    "무장애": ("A6", ApiCode.A6_BARRIER_FREE, "detailWithTour2"),
    "반려동물": ("A16", ApiCode.A16_PET, "detailPetTour2"),
}
CHECKED_KEY = "detailFetchedAt"
MAX_CONSECUTIVE_FAILURES = 5


def merge_detail(existing: dict | None, item: dict) -> dict:
    """응답의 빈 값을 버리고 기존 detail 에 합친다. 응답이 비어도 «확인함» 표시는 남겨 다시 부르지 않는다."""
    merged = dict(existing or {})
    for key, value in item.items():
        if key.lower() == "contentid":
            continue
        text = str(value).strip() if value is not None else ""
        if text:
            merged[key] = text
    merged[CHECKED_KEY] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return merged


def pending_rows(db: Session, theme: str, region_ids: list) -> list[PlaceTheme]:
    source_api = DETAIL_SOURCES[theme][0]
    rows = db.scalars(
        select(PlaceTheme).where(
            PlaceTheme.theme == theme,
            PlaceTheme.source_api == source_api,
            PlaceTheme.place_id.is_not(None),
            PlaceTheme.region_id.in_(region_ids),
        )
    ).all()
    return [row for row in rows if CHECKED_KEY not in (row.detail or {})]


async def collect_details(
    db: Session, client: TourApiClient, theme: str, region_ids: list, *, limit: int | None = None,
) -> str:
    source_api, api_code, operation = DETAIL_SOURCES[theme]
    rows = pending_rows(db, theme, region_ids)
    # 지역 순서(호출자가 우선순위 순으로 넘긴다)를 유지한다
    order = {rid: i for i, rid in enumerate(region_ids)}
    rows.sort(key=lambda r: (order.get(r.region_id, 999), r.source_content_id))
    if limit is not None:
        rows = rows[:limit]
    done = empty = failed = consecutive = 0
    for i, row in enumerate(rows, 1):
        result = await client.call(api_code, operation, {"contentId": row.source_content_id})
        record_fetch(db, result)
        db.commit()
        if result.status == "fetch_failed":
            failed += 1
            consecutive += 1
            print(f"    {row.source_name} — fetch_failed: {result.error_message}")
            if consecutive >= MAX_CONSECUTIVE_FAILURES:
                print("  연속 실패로 중단한다(일일 쿼터일 수 있다).")
                break
            continue
        consecutive = 0
        item = result.items[0] if result.items else {}
        if not item:
            empty += 1
        row.detail = merge_detail(row.detail, item)  # 새 dict 를 넣어야 JSON 변경이 감지된다
        db.commit()
        done += 1
        if i % 100 == 0:
            print(f"  … {theme} 진행 {i}/{len(rows)}")
    return f"[{theme}] 대상 {len(rows)}건 → 저장 {done}(응답 없음 {empty}) · 실패 {failed}"


async def run(themes: list[str], ldong_codes: list[str], limit: int | None) -> None:
    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        by_code = {r.ldong_code: r for r in db.scalars(select(Region)).all()}
        region_ids = [by_code[c].id for c in ldong_codes if c in by_code]  # 넘긴 순서 = 우선순위
        for theme in themes:
            print(await collect_details(db, client, theme, region_ids, limit=limit))
    finally:
        await client.aclose()
        db.close()


if __name__ == "__main__":
    import app.main  # noqa: F401  # 모든 모델을 등록한다
    from app.config import settings

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--themes", default="반려동물,무장애", help="쉼표 구분. 기본 반려동물,무장애")
    parser.add_argument("--regions", default=None, help="쉼표 구분 ldong_code(우선순위 순). 생략하면 COLLECT_TARGET_REGIONS")
    parser.add_argument("--limit", type=int, default=None, help="테마당 최대 호출 수(일일 쿼터 보호)")
    args = parser.parse_args()
    chosen = [t.strip() for t in args.themes.split(",") if t.strip() in DETAIL_SOURCES]
    codes = [c.strip() for c in args.regions.split(",")] if args.regions else settings.collect_target_region_list
    asyncio.run(run(chosen, codes, args.limit))
