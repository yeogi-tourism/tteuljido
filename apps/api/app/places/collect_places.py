"""TTJ009 — 중심·연관 관광지 수집 (A1 장소 마스터 · A4 중심 · A5 연관).

    docker compose run --rm api python -m app.places.collect_places --base-ym 202607

대상 지역은 기본이 `COLLECT_TARGET_REGIONS`(`config.py`)다. `--regions` 로 직접
ldong_code 목록을 넘길 수 있다. 여러 번 실행해도 안전하다 — A4·A5 는 (지역, 기준월)이
이미 적재돼 있으면 호출 자체를 건너뛰고, A1 은 오늘 이미 받았으면 건너뛴다.

**설계 결정 — 코드 밖에도 근거를 남겨둔다:**

1. **A1·A4·A5 를 한 스크립트에서 순서대로 돌린다.** A4·A5 의 장소를 `PLACE` 에 붙이려면
   그 지역 A1 장소가 먼저 있어야 하기 때문이다. 세 API 는 실패해도 서로를 막지 않는다 —
   A1 이 비어도 A4·A5 는 원본 코드·명칭으로 그대로 저장된다(`models.py` 모듈 docstring).
2. **`baseYm` 은 자동 추정하지 않고 인자로 받는다.** A4·A5 는 "월 1회, 매월 8일 갱신"인데
   **실측(2026-08-18)상 최신 데이터는 `202607` 이고 `202608` 은 오류 없이 0건**이다.
   갱신일이 지났어도 그 달 데이터가 오는 게 아니라 한 달 전 데이터가 최신인 셈이라,
   "이번 달"을 자동으로 넣으면 매번 빈 응답을 받는다. TTJ006·TTJ007 과 같은 판단이다.
3. **A1 은 `contentTypeId` 12·14·28·32·39 만 적재한다.** 15(축제)·25(여행코스)·38(쇼핑)은
   `data-model.md` PLACE.category enum(관광지·음식·숙박·체험)에 대응하는 값이 없다.
   억지로 넣으면 category 가 빈 값이거나 임의 분류가 되는데, 그건 TTJ020(테마 후보)·
   TTJ028(메타 필터)에서 조용히 틀린 결과를 만든다. **버리는 게 아니라 미적재**이고
   원본은 `API_FETCH_LOG.raw_response` 에 남는다.
4. **A1 은 페이징이 필요하다.** 시군구당 건수 편차가 크다(실측: 곡성 103 / 춘천 421 /
   강남구 **1,131**). `numOfRows=1000` 한 장으로는 대도시가 잘린다 — `totalCount` 를
   보고 다음 페이지를 계속 받는다. 정렬은 `arrange=A`(제목순)로 고정한다. 페이지마다
   정렬이 흔들리면 중간 항목이 통째로 빠질 수 있기 때문이다.
5. **A4·A5 는 `(지역, base_ym)` 단위로 스킵한다.** 월 1회 갱신이라 같은 달을 다시 부르는
   건 예산 낭비다. 반대로 **덮어쓰지 않고 달마다 쌓는다** — 순위 변동 자체가 TTJ021 의
   입력이다(`models.py` PlaceHub docstring).
6. **명칭 매칭은 같은 시군구 안에서만 한다.** `우리식당`·`제일식당` 같은 이름은 전국에
   널려 있어 지역을 안 걸면 오탐이 곧 "존재하지 않는 장소 추천"(TTJ032 위반)이 된다.
   A5 연관 장소가 타 시군구면 그 지역 `PLACE` 가 적재돼 있을 때만 붙고, 아니면
   `related_place_id` 는 NULL 로 두고 원본 코드·명칭만 남긴다.
7. **곡성군은 A4 가 0건이다** (실측 2026-08-18, `status=ok` · `totalCount=0`). 소규모 군은
   중심 관광지 100위 집계 대상이 아니다. 오류가 아니므로 그냥 넘기고 A5 로 간다 —
   곡성도 A5 는 168행이 정상적으로 온다.
   **부작용을 알고 둔다:** 0건인 지역은 저장된 행이 없으니 "이미 수집됨" 판정을 영영
   못 받아 실행할 때마다 A4 를 다시 부른다(지역당 1콜). `collect_demand.py` 설계 결정 6
   과 같은 상황이고 같은 판단을 한다 — 빈 결과를 "수집 완료"로 기록하는 표식 테이블을
   만드는 것보다, 월 1회 배치에서 지역당 1콜(A4 한도 1,000)을 더 쓰는 편이 싸다.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.places.models import Place, PlaceHub, PlaceRelation
from app.places.naming import branch_head, match_keys, normalize
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.fetch_log import ApiFetchLog, DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

# A1 contentTypeId -> PLACE.category (`external-api-spec.md` A1 절, `data-model.md`)
CATEGORY_BY_CONTENT_TYPE: dict[str, str] = {
    "12": "관광지",
    "14": "관광지",   # 문화시설
    "28": "체험",     # 레포츠
    "32": "숙박",
    "39": "음식",
}

_A1_PAGE_SIZE = 1000
_A5_PAGE_SIZE = 1000   # totalCount 기반 페이지 순회. API별 최대 허용치 변화에도 누락 없음


@dataclass
class NameIndex:
    """`(region_id, 정규화 명칭) -> place_id`. A4·A5 명칭을 A1 장소에 붙이는 데만 쓴다.

    같은 지역 안에서 정규화 결과가 겹치는 장소가 있으면 **먼저 온 것을 남긴다** —
    어느 쪽인지 확신할 수 없는 상황에서 뒤엣것으로 덮어쓰면 결과가 실행 순서에
    따라 달라진다(TTJ019 재현성). `arrange=A` 로 고정 정렬해 받으므로 "먼저 온 것"이
    실행마다 같다.
    """

    _by_key: dict[tuple[object, str], object]

    @classmethod
    def build(cls, db: Session, region_ids: list[object]) -> "NameIndex":
        by_key: dict[tuple[object, str], object] = {}
        if not region_ids:
            return cls(by_key)
        rows = db.execute(
            select(Place.id, Place.region_id, Place.name, Place.name_normalized)
            .where(Place.region_id.in_(region_ids))
            .order_by(Place.name)
        ).all()
        for place_id, region_id, name, name_norm in rows:
            # 저장된 정규화 키 + 브랜치 표기 키 둘 다 색인한다. 브랜치 키는 DB 컬럼으로
            # 두지 않는다 — 실측 기여가 +9/417 수준이라 컬럼·인덱스를 늘릴 값이 아니다
            for key in (name_norm, branch_head(name)):
                by_key.setdefault((region_id, key), place_id)
        return cls(by_key)

    def find(self, region_id: object | None, name: str) -> object | None:
        if region_id is None:
            return None
        for key in match_keys(name):
            hit = self._by_key.get((region_id, key))
            if hit is not None:
                return hit
        return None


def _decimal_or_none(value: object) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def _text_or_none(value: object) -> str | None:
    text = str(value or "").strip()
    return text or None


# ---------------------------------------------------------------------------
# A1 — 장소 마스터
# ---------------------------------------------------------------------------


def _a1_already_collected_today(db: Session, region_id: object) -> bool:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.scalar(
            select(Place.id)
            .where(Place.region_id == region_id, Place.last_fetched_at >= today_start)
            .limit(1)
        )
        is not None
    )


async def collect_places_of_region(
    client: TourApiClient, db: Session, region: Region,
) -> str:
    if _a1_already_collected_today(db, region.id):
        return f"  A1 {region.sigungu_name} — 오늘 이미 수집됨, 건너뜀"

    page_no, saved, skipped_type, received = 1, 0, 0, 0
    total_count = None
    log: ApiFetchLog | None = None

    while True:
        result: TourApiResult = await client.call(
            ApiCode.A1_KOR, "areaBasedList2",
            {
                "lDongRegnCd": region.ldong_code[:2],
                "lDongSignguCd": region.ldong_code[2:],
                "arrange": "A",  # 제목순 — 페이지 사이 정렬이 흔들리지 않게 (설계 결정 4)
            },
            num_of_rows=_A1_PAGE_SIZE, page_no=page_no,
        )
        log = record_fetch(db, result)
        db.commit()

        if result.status == "no_data":
            return f"  A1 {region.sigungu_name} — no_data"
        if result.status == "fetch_failed":
            return f"  A1 {region.sigungu_name} — fetch_failed: {result.error_message}"

        total_count = result.total_count
        received += len(result.items)

        for item in result.items:
            content_type_id = str(item.get("contenttypeid") or "")
            category = CATEGORY_BY_CONTENT_TYPE.get(content_type_id)
            if category is None:
                skipped_type += 1
                continue  # 설계 결정 3
            content_id = str(item.get("contentid") or "")
            if not content_id:
                continue

            values = {
                "region_id": region.id,
                "fetch_log_id": log.id,
                "content_type_id": content_type_id,
                "category": category,
                "name": str(item.get("title") or "")[:200],
                "name_normalized": normalize(item.get("title"))[:200],
                "addr1": _text_or_none(item.get("addr1")),
                "addr2": _text_or_none(item.get("addr2")),
                "tel": _text_or_none(item.get("tel")),
                "lat": _decimal_or_none(item.get("mapy")),
                "lng": _decimal_or_none(item.get("mapx")),
                "first_image": _text_or_none(item.get("firstimage")),
                "cpyrht_div_cd": _text_or_none(item.get("cpyrhtDivCd")),
                "lcls_systm1": _text_or_none(item.get("lclsSystm1")),
                "lcls_systm2": _text_or_none(item.get("lclsSystm2")),
                "lcls_systm3": _text_or_none(item.get("lclsSystm3")),
                "modified_time": _text_or_none(item.get("modifiedtime")),
                "last_fetched_at": datetime.now(timezone.utc),
            }

            existing = db.scalar(select(Place).where(Place.content_id == content_id))
            if existing is not None:
                for key, value in values.items():
                    setattr(existing, key, value)
            else:
                db.add(Place(content_id=content_id, **values))
            saved += 1

        db.commit()

        if not result.items or received >= (total_count or 0):
            break
        page_no += 1

    summary = f"  A1 {region.sigungu_name} — {saved}건 반영 (전체 {total_count}, {page_no}페이지)"
    if skipped_type:
        summary += f", 미적재 유형 {skipped_type}건(15·25·38)"
    return summary


# ---------------------------------------------------------------------------
# A4 — 중심 관광지
# ---------------------------------------------------------------------------


def _has_rows(db: Session, model, region_id: object, base_ym: str) -> bool:
    return (
        db.scalar(
            select(func.count())
            .select_from(model)
            .where(model.region_id == region_id, model.base_ym == base_ym)
        )
        or 0
    ) > 0


async def collect_hubs_of_region(
    client: TourApiClient, db: Session, region: Region, base_ym: str, index: NameIndex,
) -> str:
    if _has_rows(db, PlaceHub, region.id, base_ym):
        return f"  A4 {region.sigungu_name} {base_ym} — 이미 수집됨, 건너뜀"

    result = await client.call(
        ApiCode.A4_CENTRAL, "areaBasedList1",
        {"baseYm": base_ym, "areaCd": region.ldong_code[:2], "signguCd": region.ldong_code},
        num_of_rows=200,  # 상위 100위가 정원 — 여유를 둬 페이징을 없앤다
    )
    log = record_fetch(db, result)
    db.commit()

    if result.status == "fetch_failed":
        return f"  A4 {region.sigungu_name} {base_ym} — fetch_failed: {result.error_message}"
    if result.status == "no_data" or not result.items:
        # 곡성군 실측 케이스 — 오류가 아니다 (설계 결정 7)
        return f"  A4 {region.sigungu_name} {base_ym} — 0건 (중심 관광지 집계 대상 아님)"

    matched = 0
    for item in result.items:
        hub_cd = str(item.get("hubTatsCd") or "")
        if not hub_cd:
            continue
        hub_name = str(item.get("hubTatsNm") or "")
        place_id = index.find(region.id, hub_name)
        matched += place_id is not None

        try:
            hub_rank = int(item.get("hubRank"))
        except (TypeError, ValueError):
            continue

        db.add(
            PlaceHub(
                region_id=region.id, fetch_log_id=log.id, place_id=place_id,
                base_ym=base_ym,
                hub_tats_cd=hub_cd,
                hub_name=hub_name[:200],
                hub_name_normalized=normalize(hub_name)[:200],
                hub_rank=hub_rank,
                lcls_name=_text_or_none(item.get("hubCtgryLclsNm")),
                mcls_name=_text_or_none(item.get("hubCtgryMclsNm")),
                lat=_decimal_or_none(item.get("mapY")),
                lng=_decimal_or_none(item.get("mapX")),
            )
        )
    db.commit()
    return (
        f"  A4 {region.sigungu_name} {base_ym} — {len(result.items)}건 저장, "
        f"PLACE 매칭 {matched}건"
    )


# ---------------------------------------------------------------------------
# A5 — 연관 관광지
# ---------------------------------------------------------------------------


async def collect_relations_of_region(
    client: TourApiClient, db: Session, region: Region, base_ym: str,
    index: NameIndex, region_by_code: dict[str, Region],
) -> str:
    if _has_rows(db, PlaceRelation, region.id, base_ym):
        return f"  A5 {region.sigungu_name} {base_ym} — 이미 수집됨, 건너뜀"

    page_no = 1
    received = 0
    fetched: list[tuple[dict, ApiFetchLog]] = []
    total_count = 0
    while True:
        result = await client.call(
            ApiCode.A5_RELATED, "areaBasedList1",
            {"baseYm": base_ym, "areaCd": region.ldong_code[:2], "signguCd": region.ldong_code},
            num_of_rows=_A5_PAGE_SIZE, page_no=page_no,
        )
        log = record_fetch(db, result)
        db.commit()
        if result.status == "fetch_failed":
            return f"  A5 {region.sigungu_name} {base_ym} — fetch_failed: {result.error_message}"
        if result.status == "no_data":
            break
        total_count = result.total_count or total_count
        fetched.extend((item, log) for item in result.items)
        received += len(result.items)
        if not result.items or received >= total_count:
            break
        page_no += 1

    if not fetched:
        return f"  A5 {region.sigungu_name} {base_ym} — 0건"

    centers: set[str] = set()
    matched_centers: set[str] = set()
    related_all: set[str] = set()
    matched_related: set[str] = set()
    cross_region = 0
    seen: set[tuple[str, str]] = set()

    for item, item_log in fetched:
        center_cd = str(item.get("tAtsCd") or "")
        related_cd = str(item.get("rlteTatsCd") or "")
        if not center_cd or not related_cd:
            continue
        if (center_cd, related_cd) in seen:
            continue  # 유니크 키(base_ym, center, related) 방어 — 같은 응답 안 중복
        seen.add((center_cd, related_cd))

        center_name = str(item.get("tAtsNm") or "")
        related_name = str(item.get("rlteTatsNm") or "")
        related_signgu = _text_or_none(item.get("rlteSignguCd"))
        related_region = region_by_code.get(related_signgu or "")

        center_place_id = index.find(region.id, center_name)
        related_place_id = index.find(
            related_region.id if related_region is not None else None, related_name
        )

        try:
            rank = int(item.get("rlteRank"))
        except (TypeError, ValueError):
            continue

        # 매칭률은 **행이 아니라 장소 단위**로 센다 — 인기 장소가 여러 중심의 연관으로
        # 반복 등장해서 행 기준으로 세면 실제보다 후하게 나온다
        centers.add(center_cd)
        related_all.add(related_cd)
        if center_place_id is not None:
            matched_centers.add(center_cd)
        if related_place_id is not None:
            matched_related.add(related_cd)
        cross_region += related_signgu != region.ldong_code

        db.add(
            PlaceRelation(
                region_id=region.id, fetch_log_id=item_log.id, base_ym=base_ym,
                center_tats_cd=center_cd,
                center_name=center_name[:200],
                center_name_normalized=normalize(center_name)[:200],
                center_place_id=center_place_id,
                related_tats_cd=related_cd,
                related_name=related_name[:200],
                related_name_normalized=normalize(related_name)[:200],
                related_place_id=related_place_id,
                related_region_id=related_region.id if related_region is not None else None,
                related_signgu_cd=related_signgu,
                rank=rank,
                relation_type=str(item.get("rlteCtgryLclsNm") or "")[:10],
                category_mid=_text_or_none(item.get("rlteCtgryMclsNm")),
                category_small=_text_or_none(item.get("rlteCtgrySclsNm")),
            )
        )
    db.commit()
    return (
        f"  A5 {region.sigungu_name} {base_ym} — {len(seen)}행 저장 ({page_no}페이지) "
        f"(중심 {len(centers)}곳, 타 시군구 연관 {cross_region}행), "
        f"PLACE 매칭 중심 {len(matched_centers)}/{len(centers)} · "
        f"연관 {len(matched_related)}/{len(related_all)}"
    )


# ---------------------------------------------------------------------------


async def run(ldong_codes: list[str], base_ym: str) -> None:
    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        all_regions = db.scalars(select(Region)).all()
        region_by_code = {r.ldong_code: r for r in all_regions}
        targets = [region_by_code[c] for c in ldong_codes if c in region_by_code]

        missing = set(ldong_codes) - set(region_by_code)
        if missing:
            print(f"⚠️ REGION 에 없는 코드라 건너뜀: {sorted(missing)}")
        if not targets:
            raise SystemExit("수집 대상 지역이 하나도 REGION 에 없다 — 코드를 확인해라.")

        for region in targets:
            print(f"[{region.ldong_code} {region.area_name} {region.sigungu_name}]")
            print(await collect_places_of_region(client, db, region))

            # A1 적재 직후에 색인을 만든다 — A4·A5 매칭이 이 색인을 쓴다 (설계 결정 1·6).
            # 연관 장소가 타 시군구일 수 있어 대상 지역 전체를 한 번에 올린다.
            index = NameIndex.build(db, [r.id for r in targets])

            print(await collect_hubs_of_region(client, db, region, base_ym, index))
            print(await collect_relations_of_region(
                client, db, region, base_ym, index, region_by_code
            ))
    finally:
        await client.aclose()
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-ym", required=True,
        help="A4·A5 기준월 YYYYMM. 실측상 최신은 호출 시점의 **전달**이다 (설계 결정 2)",
    )
    parser.add_argument(
        "--regions", default=None,
        help="쉼표 구분 ldong_code 목록. 생략하면 COLLECT_TARGET_REGIONS(.env) 사용",
    )
    args = parser.parse_args()

    if len(args.base_ym) != 6 or not args.base_ym.isdigit():
        raise SystemExit("--base-ym 은 YYYYMM 형식이어야 한다 (예: 202607).")
    codes = (
        [c.strip() for c in args.regions.split(",") if c.strip()]
        if args.regions else settings.collect_target_region_list
    )
    if not codes:
        raise SystemExit("수집 대상 지역이 없다 — --regions 또는 COLLECT_TARGET_REGIONS 를 확인해라.")

    asyncio.run(run(codes, args.base_ym))
