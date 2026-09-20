"""TTJ010 — 테마 관광정보 수집 (A6 무장애 · A7 캠핑 · A8 걷기 · A11 웰니스 · A16 반려동물).

    docker compose run --rm api python -m app.places.collect_themes
    docker compose run --rm api python -m app.places.collect_themes --only A7,A8
    docker compose run --rm api python -m app.places.collect_themes --pet-detail

대상 지역은 기본이 `COLLECT_TARGET_REGIONS`(`config.py`)이고 `--regions`로 바꿀 수 있다.
**다만 그 목록이 적용되는 건 A6·A16 둘뿐이다** — 아래 설계 결정 2 참고.
여러 번 실행해도 안전하다((테마, 출처, 출처 식별자) 유니크로 upsert).

**설계 결정 — 코드 밖에도 근거를 남겨둔다. 전부 2026-08-19 실호출 실측이다:**

1. **출처가 두 부류로 갈린다. 하나로 다루면 안 된다.**

   | 출처 | 장소 식별자 | 지역 | `PLACE` 매칭 |
   |---|---|---|---|
   | A6 무장애 | `contentid` (**A1과 같은 체계**) | 법정동 코드 | 112/126 (춘천) · 21/22 (곡성) |
   | A11 웰니스 | `contentId` (〃) | 법정동 코드 | 3/3 (춘천) |
   | A16 반려동물 | `contentid` (〃) | 법정동 코드 | 22/75 (춘천) |
   | A7 고캠핑 | 고캠핑 자체 ID | **이름 문자열** | **0/3,090** |
   | A8 두루누비 | `crsIdx`(코스) | **이름 문자열** | 구조적으로 0 |

   앞의 셋은 `contentId` 직결이라 **명칭 매칭이 아예 필요 없다.** 못 붙은 행은 전부
   `PLACE`가 애초에 안 담는 관광타입(15·25·38)이다 — 춘천 A6 미매칭 14건 =
   `contenttypeid=38`(쇼핑) 14건으로 정확히 일치하고, A16은 75건 중 53건이 쇼핑이다.
   즉 **TTJ009의 25% 상한 문제는 여기서 재현되지 않는다.** 반대로 A7은 `contentId`라는
   같은 이름의 필드를 주지만 **A1과 겹치지 않는 별도 ID 공간**이라(전량 미매칭, 최댓값
   102326) 이름이 같다고 믿고 조인하면 조용히 0건이 된다.

2. **A7·A8·A11은 `COLLECT_TARGET_REGIONS`를 무시하고 전국을 한 번에 받는다.**
   셋 다 **지역 파라미터가 없어** 전국을 받아 우리 쪽에서 거르는 구조이고, 총량이
   작다(A7 3,090 · A8 144 · A11 169). 받아놓고 대상 지역만 남기면 나머지를 버리는
   셈인데, **버려도 호출 수는 똑같다.** 그래서 전량 저장한다. 부수 효과가 하나 더
   있는데 이게 결정적이다 — **춘천·곡성엔 두루누비 코스가 0건**이라(실측) 대상 지역만
   저장하면 `걷기` 테마가 한 행도 안 생겨 TTJ010 완료 기준("모든 테마 태그가 최소 1개
   출처와 연결됨")을 만족할 수 없다.
   A6·A16은 반대로 지역별 호출이라 대상 목록을 그대로 지킨다(전국은 269콜).

3. **A11은 `langDivCd`를 빼면 400이 아니라 조용히 0건이다.**
   `external-api-spec.md`에는 "빠뜨리면 400"으로 적혀 있었지만 실측은 `resultCode`도
   없이 `totalCount=0`이었다. A13의 `{지표}IxCd`와 **같은 종류의 함정**이라 파라미터를
   상수로 못박는다(`_A11_PARAMS`).

4. **A8의 지역은 2글자 약칭이다** — `"강원 고성군"`. `REGION_ALIAS`에 구·신 명칭만
   있던 상태에서는 **144개 전부 매칭 실패(0/144)**였다. `app/regions/seed.py`의
   별칭 목록에 시도 17종 약칭을 추가해 해소했다 — 그쪽 주석에 경위가 있다.

5. **`region_id`가 NULL인 행도 저장한다.** A7은 `sigunguNm`이 빈 문자열인 행이
   41/3,090 있고(세종의 읍면동 표기 포함) 지역을 특정할 수 없다. TTJ009와 같은 판단으로
   원본 표기를 남긴 채 FK만 비운다 — 별칭이 늘거나 주소 파싱이 붙으면 UPDATE로 채운다.

6. **A16 `detailPetTour2`(동반 조건)는 기본으로 부르지 않는다.** 장소 1곳당 1콜이라
   춘천만 75콜이고, 이건 TTJ010 완료 기준에 필요 없다. `--pet-detail`로 켠다 —
   TTJ028 메타 필터가 실제로 그 값을 쓸 때 배치에 넣으면 된다.

7. **`verified`는 전부 true다.** 그 서비스에 실렸다는 사실이 곧 근거이고, 추론으로
   태그를 붙이는 경로는 만들지 않는다(`external-api-spec.md` A6~A16 절, TTJ038).
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.places.models import Place, PlaceTheme
from app.places.naming import normalize
from app.regions.models import Region
from app.regions.service import resolve_by_name
from app.shared.db import SessionLocal
from app.shared.fetch_log import ApiFetchLog, DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

# 출처 → 테마. **1:1이지만 컬럼을 둘 다 둔다** — 테마는 조회 축이고 출처는 근거 표시라
# 역할이 다르고, 나중에 한 테마에 출처가 둘 이상 붙어도 스키마가 안 흔들린다.
THEME_BY_API: dict[str, str] = {
    "A6": "무장애",
    "A7": "캠핑",
    "A8": "걷기",
    "A11": "웰니스",
    "A16": "반려동물",
}

# A11 `wellnessThemaCd` — 매뉴얼 표 값이며 **7종 전부 실응답에 나타난다**
# (2026-08-19 실측 169건: EX050100 93 · EX050200 22 · EX050600 24 · EX050500 11 ·
#  EX050400 10 · EX050300 6 · EX050700 3). 포털 소개문의 "힐링·명상·뷰티·스파·
#  자연치유·푸드·스테이"와는 구성이 다르다 — **매뉴얼·실측 쪽이 맞다.**
WELLNESS_THEMA: dict[str, str] = {
    "EX050100": "온천·사우나·스파",
    "EX050200": "찜질방",
    "EX050300": "한방 체험",
    "EX050400": "힐링 명상",
    "EX050500": "뷰티 스파",
    "EX050600": "기타 웰니스",
    "EX050700": "자연 치유",
}

# A8 `brdDiv`. 실측 144건은 전부 DNWW(걷기길)였고 자전거길은 0건이었다 —
# 스키마가 자전거를 못 담는 게 아니라 지금 데이터에 없는 것이라 표는 그대로 둔다.
WALK_DIV: dict[str, str] = {"DNWW": "걷기길", "DNBW": "자전거길"}

_A11_PARAMS = {"langDivCd": "KOR"}  # 설계 결정 3 — 생략 금지
_PAGE_SIZE = 1000


# ---------------------------------------------------------------------------
# 공통
# ---------------------------------------------------------------------------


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


def _compact(item: dict[str, Any], keys: Iterable[str]) -> dict[str, Any] | None:
    """`detail` JSONB 에 넣을 값만 추린다 — 빈 값은 버린다(대부분이 빈 문자열이다)."""
    out = {k: str(item[k]).strip() for k in keys if str(item.get(k) or "").strip()}
    return out or None


@dataclass
class Upserter:
    """`(theme, source_api, source_content_id)` 기준 upsert + 집계.

    응답 안에 같은 식별자가 두 번 오는 경우가 있어(A7 실측) 세션 플러시 전에 중복이
    부딪히지 않도록 이번 실행에서 본 키를 따로 기억한다.
    """

    db: Session
    theme: str
    source_api: str
    seen: set[str]
    inserted: int = 0
    updated: int = 0
    duplicated: int = 0
    place_matched: int = 0
    region_missing: int = 0

    def add(self, source_content_id: str, values: dict[str, Any]) -> None:
        if not source_content_id:
            return
        if source_content_id in self.seen:
            self.duplicated += 1
            return
        self.seen.add(source_content_id)

        if values.get("place_id") is not None:
            self.place_matched += 1
        if values.get("region_id") is None:
            self.region_missing += 1

        existing = self.db.scalar(
            select(PlaceTheme).where(
                PlaceTheme.theme == self.theme,
                PlaceTheme.source_api == self.source_api,
                PlaceTheme.source_content_id == source_content_id,
            )
        )
        if existing is not None:
            for key, value in values.items():
                setattr(existing, key, value)
            self.updated += 1
        else:
            self.db.add(
                PlaceTheme(
                    theme=self.theme,
                    source_api=self.source_api,
                    source_content_id=source_content_id,
                    **values,
                )
            )
            self.inserted += 1

    def summary(self) -> str:
        text = f"신규 {self.inserted} · 갱신 {self.updated}"
        if self.duplicated:
            text += f" · 응답 내 중복 {self.duplicated}"
        text += f", PLACE 매칭 {self.place_matched}"
        if self.region_missing:
            text += f", 지역 미매칭 {self.region_missing}"
        return text


async def _fetch_pages(
    client: TourApiClient, db: Session, api: ApiCode, operation: str,
    params: dict[str, Any], label: str,
) -> tuple[list[dict[str, Any]], ApiFetchLog | None, str | None]:
    """`totalCount` 를 다 받을 때까지 페이지를 돈다.

    로그는 **페이지마다** 남긴다 — 한 건으로 합치면 `API_FETCH_LOG`의 호출 수가 실제
    소모량과 어긋나 한도 집계(TTJ016)가 틀어진다. 반환하는 로그는 마지막 페이지 것이고,
    행의 `fetch_log_id`는 그걸 가리킨다.
    """
    items: list[dict[str, Any]] = []
    log: ApiFetchLog | None = None
    page = 1
    while True:
        result: TourApiResult = await client.call(
            api, operation, params, num_of_rows=_PAGE_SIZE, page_no=page
        )
        log = record_fetch(db, result)
        db.commit()

        if result.status == "fetch_failed":
            return items, log, f"{label} — fetch_failed: {result.error_message}"
        if result.status == "no_data" or not result.items:
            if page == 1:
                return items, log, f"{label} — 0건"
            break

        items += result.items
        if len(items) >= (result.total_count or 0):
            break
        page += 1
    return items, log, None


# ---------------------------------------------------------------------------
# A6 무장애 · A16 반려동물 — contentId 직결, 지역별 호출
# ---------------------------------------------------------------------------


async def collect_content_theme(
    client: TourApiClient, db: Session, region: Region, api: ApiCode,
    place_by_content: dict[str, Any], pet_detail: bool = False,
) -> str:
    source_api = str(api)
    theme = THEME_BY_API[source_api]
    label = f"  {source_api} {region.sigungu_name}"

    items, log, err = await _fetch_pages(
        client, db, api, "areaBasedList2",
        {
            "lDongRegnCd": region.ldong_code[:2],
            "lDongSignguCd": region.ldong_code[2:],
            # 페이지 사이 정렬이 흔들리지 않게 제목순 고정 (collect_places.py 설계 결정 4)
            "arrange": "A",
        },
        label,
    )
    if err:
        return err

    up = Upserter(db, theme, source_api, set())
    unmatched_types: dict[str, int] = {}
    for item in items:
        content_id = str(item.get("contentid") or "")
        content_type_id = str(item.get("contenttypeid") or "")
        place_id = place_by_content.get(content_id)
        if place_id is None:
            unmatched_types[content_type_id] = unmatched_types.get(content_type_id, 0) + 1

        detail = _compact(item, ("addr1", "addr2", "tel", "firstimage", "cpyrhtDivCd",
                                 "lclsSystm1", "lclsSystm2", "lclsSystm3", "modifiedtime"))
        detail = {**(detail or {}), "contentTypeId": content_type_id}

        up.add(content_id, {
            "region_id": region.id,
            "place_id": place_id,
            "fetch_log_id": log.id,
            "source_name": str(item.get("title") or "")[:200],
            "source_name_normalized": normalize(item.get("title"))[:200],
            "source_area_name": region.area_name,
            "source_sigungu_name": region.sigungu_name,
            "sub_theme_code": None,
            "sub_theme_name": None,
            "detail": detail,
            "lat": _decimal_or_none(item.get("mapy")),
            "lng": _decimal_or_none(item.get("mapx")),
            "verified": True,
            "last_fetched_at": datetime.now(timezone.utc),
        })
    db.commit()

    if pet_detail and api is ApiCode.A16_PET:
        await _attach_pet_detail(client, db, theme, source_api, list(up.seen))

    text = f"{label} — {len(items)}건 수신, {up.summary()}"
    if unmatched_types:
        # 미매칭이 전부 12·14·28·32·39 밖의 타입이면 정상이다 (설계 결정 1)
        text += f", 미매칭 관광타입 {dict(sorted(unmatched_types.items()))}"
    return text


async def _attach_pet_detail(
    client: TourApiClient, db: Session, theme: str, source_api: str, content_ids: list[str],
) -> None:
    """A16 `detailPetTour2` — 장소당 1콜. 설계 결정 6 때문에 기본 비활성이다."""
    for content_id in content_ids:
        result = await client.call(
            ApiCode.A16_PET, "detailPetTour2", {"contentId": content_id}, num_of_rows=10
        )
        record_fetch(db, result)
        if not result.ok or not result.items:
            continue
        pet = result.items[0]
        row = db.scalar(
            select(PlaceTheme).where(
                PlaceTheme.theme == theme,
                PlaceTheme.source_api == source_api,
                PlaceTheme.source_content_id == content_id,
            )
        )
        if row is None:
            continue
        row.sub_theme_code = _text_or_none(pet.get("acmpyTypeCd"))
        row.sub_theme_name = _text_or_none(pet.get("acmpyTypeCd"))
        row.detail = {**(row.detail or {}), **(_compact(pet, (
            "acmpyTypeCd", "acmpyPsblCpam", "acmpyNeedMtr", "etcAcmpyInfo",
            "relaAcdntRiskMtr", "relaPosesFclty", "relaFrnshPrdlst",
            "relaPurcPrdlst", "relaRntlPrdlst",
        )) or {})}
    db.commit()


# ---------------------------------------------------------------------------
# A11 웰니스 — contentId 직결이지만 전국 1회 (설계 결정 2)
# ---------------------------------------------------------------------------


async def collect_wellness(
    client: TourApiClient, db: Session, region_by_code: dict[str, Region],
    place_by_content: dict[str, Any],
) -> str:
    items, log, err = await _fetch_pages(
        client, db, ApiCode.A11_WELLNESS, "areaBasedList", _A11_PARAMS, "  A11 전국"
    )
    if err:
        return err

    up = Upserter(db, THEME_BY_API["A11"], "A11", set())
    for item in items:
        ldong = f'{item.get("lDongRegnCd") or ""}{item.get("lDongSignguCd") or ""}'
        region = region_by_code.get(ldong)
        thema_cd = _text_or_none(item.get("wellnessThemaCd"))
        content_id = str(item.get("contentId") or "")

        up.add(content_id, {
            "region_id": region.id if region is not None else None,
            "place_id": place_by_content.get(content_id),
            "fetch_log_id": log.id,
            "source_name": str(item.get("title") or "")[:200],
            "source_name_normalized": normalize(item.get("title"))[:200],
            "source_area_name": region.area_name if region is not None else None,
            "source_sigungu_name": region.sigungu_name if region is not None else None,
            "sub_theme_code": thema_cd,
            "sub_theme_name": WELLNESS_THEMA.get(thema_cd or ""),
            "detail": _compact(item, ("baseAddr", "detailAddr", "tel", "orgImage",
                                      "cpyrhtDivCd", "contentTypeId", "mdfcnDt")),
            "lat": _decimal_or_none(item.get("mapY")),
            "lng": _decimal_or_none(item.get("mapX")),
            "verified": True,
            "last_fetched_at": datetime.now(timezone.utc),
        })
    db.commit()

    unknown = {c for c in (str(i.get("wellnessThemaCd") or "") for i in items)
               if c and c not in WELLNESS_THEMA}
    text = f"  A11 전국 — {len(items)}건 수신, {up.summary()}"
    if unknown:
        text += f", ⚠️ 표에 없는 wellnessThemaCd {sorted(unknown)}"
    return text


# ---------------------------------------------------------------------------
# A7 고캠핑 — 이름 문자열 매칭, 전국 1회
# ---------------------------------------------------------------------------


async def collect_camping(client: TourApiClient, db: Session) -> str:
    items, log, err = await _fetch_pages(
        client, db, ApiCode.A7_CAMPING, "basedList", {}, "  A7 전국"
    )
    if err:
        return err

    up = Upserter(db, THEME_BY_API["A7"], "A7", set())
    unresolved: dict[tuple[str, str], int] = {}
    for item in items:
        area_name = str(item.get("doNm") or "").strip()
        sigungu_name = str(item.get("sigunguNm") or "").strip()
        region = resolve_by_name(db, area_name, sigungu_name) if sigungu_name else None
        if region is None:
            key = (area_name, sigungu_name)
            unresolved[key] = unresolved.get(key, 0) + 1

        up.add(str(item.get("contentId") or ""), {
            "region_id": region.id if region is not None else None,
            # A7 `contentId` 는 A1 과 다른 ID 공간이다 — 절대 조인하지 않는다 (설계 결정 1)
            "place_id": None,  # 아래 `match_camping_to_places` 가 이름·좌표로 다시 잇는다
            "fetch_log_id": log.id,
            "source_name": str(item.get("facltNm") or "")[:200],
            "source_name_normalized": normalize(item.get("facltNm"))[:200],
            "source_area_name": area_name or None,
            "source_sigungu_name": sigungu_name or None,
            "sub_theme_code": None,
            "sub_theme_name": (str(item.get("induty") or "").split(",")[0].strip() or None),
            "detail": _compact(item, ("induty", "lctCl", "addr1", "tel", "homepage",
                                      "resveUrl", "resveCl", "themaEnvrnCl", "animalCmgCl",
                                      "operPdCl", "operDeCl", "sbrsCl", "firstImageUrl",
                                      "lineIntro", "manageSttus")),
            "lat": _decimal_or_none(item.get("mapY")),
            "lng": _decimal_or_none(item.get("mapX")),
            "verified": True,
            "last_fetched_at": datetime.now(timezone.utc),
        })
    db.commit()

    from app.places.match_camping import match_camping_to_places

    matched = match_camping_to_places(db)  # 위 upsert 가 place_id 를 NULL 로 덮어쓰므로 매번 다시 잇는다
    text = f"  A7 전국 — {len(items)}건 수신, {up.summary()}, 장소 연결 {matched.matched}/{matched.rows}"
    if unresolved:
        top = sorted(unresolved.items(), key=lambda kv: -kv[1])[:5]
        text += f", 지역 미매칭 표기 {len(unresolved)}종 (상위 {top})"
    return text


# ---------------------------------------------------------------------------
# A8 두루누비 — 코스, 전국 1회
# ---------------------------------------------------------------------------


async def collect_walking(client: TourApiClient, db: Session) -> str:
    # 길(routeList)은 4건뿐이라 1콜로 받아 코스의 상위 이름으로 붙인다.
    # 코스만 저장하면 "해파랑길 몇 코스"인지를 잃는다.
    route_result = await client.call(ApiCode.A8_WALKING, "routeList", {}, num_of_rows=100)
    record_fetch(db, route_result)
    db.commit()
    route_names = {
        str(i.get("routeIdx")): str(i.get("themeNm") or "") for i in route_result.items
    }

    items, log, err = await _fetch_pages(
        client, db, ApiCode.A8_WALKING, "courseList", {}, "  A8 전국"
    )
    if err:
        return err

    up = Upserter(db, THEME_BY_API["A8"], "A8", set())
    unresolved: dict[str, int] = {}
    for item in items:
        # `sigun` 은 `"강원 고성군"` 형태의 **약칭 + 시군구명**이다 (설계 결정 4).
        # 시군구명에 공백이 들어가는 경우(`창원시 진해구`)를 대비해 뒤를 통째로 넘긴다.
        sigun = str(item.get("sigun") or "").strip()
        parts = sigun.split()
        region = (
            resolve_by_name(db, parts[0], " ".join(parts[1:])) if len(parts) >= 2 else None
        )
        if region is None:
            unresolved[sigun] = unresolved.get(sigun, 0) + 1

        brd = _text_or_none(item.get("brdDiv"))
        route_idx = str(item.get("routeIdx") or "")

        up.add(str(item.get("crsIdx") or ""), {
            "region_id": region.id if region is not None else None,
            # 코스는 장소가 아니다 — 구조적으로 PLACE 에 붙지 않는다 (설계 결정 1)
            "place_id": None,
            "fetch_log_id": log.id,
            "source_name": str(item.get("crsKorNm") or "")[:200],
            "source_name_normalized": normalize(item.get("crsKorNm"))[:200],
            "source_area_name": parts[0] if parts else None,
            "source_sigungu_name": " ".join(parts[1:]) if len(parts) >= 2 else None,
            "sub_theme_code": brd,
            "sub_theme_name": WALK_DIV.get(brd or "", brd),
            "detail": {
                **(_compact(item, ("crsDstnc", "crsTotlRqrmHour", "crsLevel", "crsCycle",
                                   "crsSummary", "crsTourInfo", "travelerinfo", "gpxpath",
                                   "modifiedtime")) or {}),
                **({"routeIdx": route_idx} if route_idx else {}),
                **({"routeName": route_names[route_idx]} if route_idx in route_names else {}),
            },
            "lat": None,   # A8 은 좌표를 주지 않는다 (GPX 파일 경로만 있다)
            "lng": None,
            "verified": True,
            "last_fetched_at": datetime.now(timezone.utc),
        })
    db.commit()

    text = f"  A8 전국 — {len(items)}건 수신, 길 {len(route_names)}종, {up.summary()}"
    if unresolved:
        top = sorted(unresolved.items(), key=lambda kv: -kv[1])[:5]
        text += f", 지역 미매칭 표기 {len(unresolved)}종 (상위 {top})"
    return text


# ---------------------------------------------------------------------------


async def run(ldong_codes: list[str], only: set[str], pet_detail: bool) -> None:
    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        all_regions = db.scalars(select(Region)).all()
        region_by_code = {r.ldong_code: r for r in all_regions}
        targets = [region_by_code[c] for c in ldong_codes if c in region_by_code]

        missing = set(ldong_codes) - set(region_by_code)
        if missing:
            print(f"⚠️ REGION 에 없는 코드라 건너뜀: {sorted(missing)}")

        # `contentId -> place_id`. A6·A11·A16 은 이 사전만으로 붙는다 — 명칭 매칭 없음
        place_by_content = {
            cid: pid for pid, cid in db.execute(select(Place.id, Place.content_id)).all()
        }
        print(f"[PLACE] content_id 색인 {len(place_by_content)}건")

        # 전국 1회 출처 (설계 결정 2)
        if "A7" in only:
            print(await collect_camping(client, db))
        if "A8" in only:
            print(await collect_walking(client, db))
        if "A11" in only:
            print(await collect_wellness(client, db, region_by_code, place_by_content))

        # 지역별 출처
        if targets and ({"A6", "A16"} & only):
            for region in targets:
                print(f"[{region.ldong_code} {region.area_name} {region.sigungu_name}]")
                if "A6" in only:
                    print(await collect_content_theme(
                        client, db, region, ApiCode.A6_BARRIER_FREE, place_by_content
                    ))
                if "A16" in only:
                    print(await collect_content_theme(
                        client, db, region, ApiCode.A16_PET, place_by_content,
                        pet_detail=pet_detail,
                    ))
        elif {"A6", "A16"} & only:
            print("⚠️ 대상 지역이 하나도 REGION 에 없다 — A6·A16 을 건너뛴다.")

        _report(db)
    finally:
        await client.aclose()
        db.close()


def _report(db: Session) -> None:
    """TTJ010 완료 기준 확인 — **모든 테마 태그가 최소 1개 출처와 연결됐는가.**"""
    print("\n[TTJ010 완료 기준] 테마별 출처 연결 상태")
    ok = True
    for theme in ("무장애", "캠핑", "걷기", "웰니스", "반려동물"):
        rows = db.execute(
            select(PlaceTheme.source_api, PlaceTheme.verified)
            .where(PlaceTheme.theme == theme)
        ).all()
        sources = sorted({r[0] for r in rows})
        unverified = sum(1 for r in rows if not r[1])
        mark = "✅" if sources else "❌"
        ok &= bool(sources)
        print(f"  {mark} {theme}: {len(rows)}행 · 출처 {sources or '없음'}"
              + (f" · verified=false {unverified}행" if unverified else ""))
    orphan = db.scalar(
        select(PlaceTheme.id).where(PlaceTheme.source_api.is_(None)).limit(1)
    )
    print(f"  출처 없는 행: {'있음 ⚠️' if orphan else '없음'}")
    print("  →", "완료 기준 충족" if ok else "미충족 — 위 ❌ 테마의 출처를 확인할 것")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--regions", default=None,
        help="쉼표 구분 ldong_code 목록. 생략하면 COLLECT_TARGET_REGIONS(.env) 사용. "
             "A6·A16 에만 적용된다 (설계 결정 2)",
    )
    parser.add_argument(
        "--only", default=None,
        help="쉼표 구분 출처 목록 (A6,A7,A8,A11,A16). 생략하면 전부",
    )
    parser.add_argument(
        "--pet-detail", action="store_true",
        help="A16 detailPetTour2(동반 조건)까지 받는다 — 장소당 1콜 (설계 결정 6)",
    )
    args = parser.parse_args()

    codes = (
        [c.strip() for c in args.regions.split(",") if c.strip()]
        if args.regions else settings.collect_target_region_list
    )
    selected = (
        {s.strip().upper() for s in args.only.split(",") if s.strip()}
        if args.only else set(THEME_BY_API)
    )
    unknown = selected - set(THEME_BY_API)
    if unknown:
        raise SystemExit(f"알 수 없는 출처: {sorted(unknown)} (가능: {sorted(THEME_BY_API)})")

    asyncio.run(run(codes, selected, args.pet_detail))
