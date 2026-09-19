"""TTJ011 — 사진·다국어 정보 수집 (A9 관광사진 · A12 공모전 수상작 · A10 영문 관광정보).

    docker compose run --rm api python -m app.places.collect_media
    docker compose run --rm api python -m app.places.collect_media --only A10 --eng-overview
    docker compose run --rm api python -m app.places.collect_media --regions 51110,12720

대상 지역은 기본이 `COLLECT_TARGET_REGIONS`(`config.py`)이고 `--regions`로 바꿀 수 있다.
**그 목록이 적용되는 건 A10 과 A9 의 키워드 검색뿐이다** — 설계 결정 2 참고.
여러 번 실행해도 안전하다((종류, 출처, 출처 식별자) 유니크로 upsert).

**설계 결정 — 코드 밖에도 근거를 남겨둔다. 전부 2026-08-19 실호출 실측이다:**

1. **셋 다 `PLACE` 에 ID 로 붙지 않는다. 이름이 유일한 연결 수단이다.**

   | 출처 | 장소 식별자 | 지역 | `PLACE` 매칭 |
   |---|---|---|---|
   | A9 관광사진 | 없음 (`galContentId` 는 사진 ID) | **이름 문자열** | 제목 385/709(춘천) · 89/280(곡성) |
   | A12 수상작 | `contentId` = `"ZXTDwv"` (**별도 ID 공간**) | `lDongRegnCd` 시도 2자리뿐 | 촬영지 문자열뿐 |
   | A10 영문 | `contentid` 숫자 (**별도 ID 공간**) | 법정동 코드 | 괄호 국문 28/100 · 4/7 |

   **A10 이 이번의 핵심 정정이다.** `external-api-spec.md` 4·5·6장은 "A10 `contentId` 는
   국문과 같은 체계라 ID 조인이 된다 — A3·A5·A9와 달리 여기만 깔끔하다"고 적고 있었는데,
   **한 건도 겹치지 않는다.** 청평사(춘천)가 A1 은 `125762`, A10 은 `264164` 다.
   춘천 전량 대조에서 A1 420건 ∩ A10 100건 = **0**이고, 교차 `detailCommon2` 도 양방향
   0건이다(자기 서비스 ID 로는 정상 응답하는 **대조군**을 함께 확인했다 — 그게 없으면
   "detailCommon2 호출이 잘못됐다"와 구분되지 않는다). **A7 고캠핑에서 겪은 함정이
   A10 에서 반복된 것**이고, 이번엔 매뉴얼·정본 문서까지 같은 오해를 담고 있었다.

   그래서 A10 은 영문 제목에 괄호로 딸려 오는 국문명을 뽑아 매칭한다
   (`naming.korean_in_parens`). 못 붙는 72/100(춘천)은 대부분 `PLACE` 가 애초에 안 담는
   관광타입이다 — A10 춘천 100건 중 79(쇼핑) 62건 + 85(축제) 2건이고, 적재 대상 타입
   36건 중에서는 28건이 붙는다.

2. **A9·A12 는 `COLLECT_TARGET_REGIONS` 를 무시하고 전국을 적재한다. A10 은 지킨다.**
   A9 `galleryList1` 과 A12 `phokoAwrdList` 는 **지역으로 좁히는 수단이 없거나(A9)
   시도 단위뿐(A12)** 이고, 전국 총량이 각각 6,118건(7콜) · 95건(1콜)이라 받아놓고 버려도
   호출 수가 같다. A7·A8·A11 에서 내린 것과 같은 판단이다.
   결정적인 근거도 같다 — **A12 는 춘천·곡성 수상작이 0건**이라(`koFilmst` 전수 확인)
   대상 지역만 저장하면 `award_photo` 가 한 행도 안 생긴다.
   A10 은 `lDongRegnCd`+`lDongSignguCd` 를 받으므로 대상 지역만 부른다(전국은 269콜).

3. **A9 는 목록과 검색이 사실상 다른 집합이라 둘 다 부른다.**
   `galleryList1` 은 매뉴얼대로 **제목으로 그룹화된 대표 사진**이고(전국 6,118행, 고유
   제목 6,117), `gallerySearchList1` 은 그룹화 전 원본을 준다. 실측하면 겹치는 게 거의
   없다 — 춘천 검색 709건 중 `galleryList1` 에 있는 건 **35건뿐**, 곡성은 280건 중 13건.
   즉 **전국 목록만 받으면 대상 지역 사진의 95%를 잃는다.** 반대로 검색만 하면 우리가
   키워드를 떠올리지 못한 지역이 통째로 빈다. 둘 다 받아 같은 유니크 키로 upsert 한다.

   ⚠️ **검색어는 시군구명이 아니라 접미사를 뗀 stem 이다.** `"곡성"` 280건 vs
   `"곡성군"` **82건**, `"춘천"` 709건 vs `"춘천시"` 631건 — 처음에 `sigungu_name` 을
   그대로 넘겼다가 곡성 사진의 70%를 놓쳤다. 사진 키워드·촬영장소 쪽이 접미사를 자주
   생략하기 때문이고, 짧은 쪽으로 부르면 두 표기가 모두 걸린다.

4. **A9 촬영장소는 시군구 접미사가 생략된 표기가 섞인다** — `"강원도 춘천"`.
   시도 쪽 구·신 명칭 혼재는 A7·A8 때 겪어 별칭으로 해결했지만, **시군구에서 `시`/`군`
   을 떼는 표기는 여기서 처음 나왔다**(춘천 709건 중 47건, 곡성 280건 중 44건).
   `regions.service.RegionNameIndex` 가 정확 일치 → 접미사 생략형 순으로 본다.
   같은 시도 안에서 stem 이 겹치면 아예 매칭하지 않는다 — 조용히 틀린 지역에 붙는 것보다
   NULL 이 낫다.

5. **`relevance_verified` 는 전부 false 로 넣는다. true 로 만드는 경로는 없다.**
   TTJ055 가 "관련성이 확인되지 않은 사진은 자동 선택하지 않는다"를 요구하는데, 셋 다
   장소를 이름으로만 붙이므로 **수집 단계에서 관련성을 확정할 근거가 존재하지 않는다.**
   `place_id` 는 후보 링크이고, 무엇으로 붙였는지는 `match_method` 에 남긴다.

6. **A10 의 영문 개요(`detailCommon2`)는 `--eng-overview` 로만 받는다.** 장소당 1콜이라
   대상 2개 지역만 해도 107콜이다. TTJ056(공식 다국어 매칭)이 실제로 쓰는 본문이라
   가치는 크지만, 기본 배치에 넣으면 지역을 늘릴 때마다 A10 한도를 먼저 태운다.
   A16 `detailPetTour2` 와 같은 판단이다.

7. **`cpyrhtDivCd` 는 A12·A10 만 준다. A9 는 아예 없다** (6,118건 전량 확인).
   `external-api-spec.md` 6장의 "A1 이미지, A9, A12 → `cpyrhtDivCd` 필수 저장"은 A9 에
   대해선 성립하지 않는다 — 문서를 정정했다. 없는 값을 `Type3` 로 채워 넣지 않는다.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.places.models import Place, PlaceMedia
from app.places.naming import korean_in_parens, normalize
from app.regions.models import Region
from app.regions.service import RegionNameIndex, sigungu_stem
from app.shared.db import SessionLocal
from app.shared.fetch_log import ApiFetchLog, DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

# 출처 → 미디어 종류. PLACE_THEME 의 theme/source_api 와 같은 이유로 둘 다 둔다 —
# 종류는 조회 축, 출처는 근거 표시라 역할이 다르다.
MEDIA_TYPE_BY_API: dict[str, str] = {
    "A9": "photo",
    "A12": "award_photo",
    "A10": "multilingual",
}

_PAGE_SIZE = 1000
_A10_LANG = "en"  # A10 은 영문 전용 서비스다. 다른 언어는 아예 다른 API(신청 대상 외)


def _text_or_none(value: object, limit: int | None = None) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    return text[:limit] if limit else text


def _compact(item: dict[str, Any], keys: Iterable[str]) -> dict[str, Any] | None:
    out = {k: str(item[k]).strip() for k in keys if str(item.get(k) or "").strip()}
    return out or None


@dataclass
class PlaceIndex:
    """`PLACE.name_normalized` → place_id. **모호한 이름은 아예 안 붙인다.**

    정규화명이 겹치는 장소가 둘 이상이면(실측 435건 중 2건) 어느 쪽인지 알 수 없다.
    사진이 엉뚱한 장소에 붙는 건 TTJ032(존재하지 않는 장소 추천)와 같은 종류의 사고라,
    모호하면 NULL 로 두고 `ambiguous` 로 센다.
    """

    by_name: dict[str, Any] = field(default_factory=dict)
    ambiguous_names: set[str] = field(default_factory=set)
    ambiguous_hits: int = 0
    by_region_name: dict[tuple[Any, str], Any] = field(default_factory=dict)
    ambiguous_region_names: set[tuple[Any, str]] = field(default_factory=set)

    @classmethod
    def build(cls, db: Session) -> "PlaceIndex":
        index = cls()
        for place_id, region_id, name in db.execute(
            select(Place.id, Place.region_id, Place.name_normalized)
        ).all():
            if name in index.by_name and index.by_name[name] != place_id:
                index.ambiguous_names.add(name)
            index.by_name[name] = place_id
            region_key = (region_id, name)
            if region_key in index.by_region_name and index.by_region_name[region_key] != place_id:
                index.ambiguous_region_names.add(region_key)
            index.by_region_name[region_key] = place_id
        for name in index.ambiguous_names:
            index.by_name.pop(name, None)
        for region_key in index.ambiguous_region_names:
            index.by_region_name.pop(region_key, None)
        return index

    def lookup(self, name: str | None, region_id: Any | None = None) -> Any | None:
        """이름으로 `PLACE` 를 찾는다. `region_id` 가 있으면 **그 지역 안에서만** 찾는다.

        지역이 이미 정해진 호출부에서 지역을 무시하고 이름만 보면, 같은 이름이 다른
        지역에도 있을 때 엉뚱한 지역의 장소로 조용히 연결된다 — `matching.py` 가
        재매칭을 지역별로 가두는 것과 같은 이유다. 지역을 못 정한 행(`region is None`)만
        기존처럼 전국 범위 이름 매칭으로 최선을 다한다.
        """
        key = normalize(name)
        if not key:
            return None
        if region_id is not None:
            region_key = (region_id, key)
            if region_key in self.ambiguous_region_names:
                self.ambiguous_hits += 1
                return None
            return self.by_region_name.get(region_key)
        if key in self.ambiguous_names:
            self.ambiguous_hits += 1
            return None
        return self.by_name.get(key)


@dataclass
class Upserter:
    """`(media_type, source_api, source_content_id)` 기준 upsert + 집계."""

    db: Session
    media_type: str
    source_api: str
    seen: set[str] = field(default_factory=set)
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
            select(PlaceMedia).where(
                PlaceMedia.media_type == self.media_type,
                PlaceMedia.source_api == self.source_api,
                PlaceMedia.source_content_id == source_content_id,
            )
        )
        if existing is not None:
            for key, value in values.items():
                setattr(existing, key, value)
            self.updated += 1
        else:
            self.db.add(
                PlaceMedia(
                    media_type=self.media_type,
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
        text += f", PLACE 후보 매칭 {self.place_matched}"
        if self.region_missing:
            text += f", 지역 미매칭 {self.region_missing}"
        return text


async def _fetch_pages(
    client: TourApiClient, db: Session, api: ApiCode, operation: str,
    params: dict[str, Any], label: str,
) -> tuple[list[dict[str, Any]], ApiFetchLog | None, str | None]:
    """`totalCount` 를 다 받을 때까지 페이지를 돈다 (collect_themes 와 같은 규칙).

    로그는 **페이지마다** 남긴다 — 한 건으로 합치면 `API_FETCH_LOG` 의 호출 수가 실제
    소모량과 어긋나 한도 집계(TTJ016)가 틀어진다.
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
# A9 관광사진 — 지역 파라미터 없음. 목록(전국) + 검색(대상 지역) 둘 다 (설계 결정 3)
# ---------------------------------------------------------------------------


def _photo_values(
    item: dict[str, Any], log_id: Any, regions: RegionNameIndex, places: PlaceIndex,
) -> tuple[str, dict[str, Any]]:
    title = str(item.get("galTitle") or "")
    location = str(item.get("galPhotographyLocation") or "").strip()
    parts = location.split()

    # `"강원특별자치도 춘천시 남산면"` / `"강원도 춘천"` / `"경북"` / `"서울 경복궁"`.
    # 앞 두 토큰만 본다 — 세 번째는 읍면동이거나 장소명이라 지역 판정에 쓰지 않는다.
    region = regions.resolve(parts[0], parts[1]) if len(parts) >= 2 else None
    place_id = places.lookup(title, region.id if region is not None else None)

    return str(item.get("galContentId") or ""), {
        "region_id": region.id if region is not None else None,
        "place_id": place_id,
        "fetch_log_id": log_id,
        "lang": None,
        "title": title[:300],
        "title_normalized": normalize(title)[:300],
        "title_en": None,
        "url": _text_or_none(item.get("galWebImageUrl"), 500),
        "thumb_url": None,
        "source": _text_or_none(item.get("galPhotographer"), 200),
        "shot_location": location[:300] or None,
        "shot_location_en": None,
        "shot_month": _text_or_none(item.get("galPhotographyMonth"), 6),
        "keywords": _text_or_none(item.get("galSearchKeyword")),
        "keywords_en": None,
        # A9 는 저작권 구분을 주지 않는다 — 없는 값을 채우지 않는다 (설계 결정 7)
        "cpyrht_div_cd": None,
        "source_area_name": parts[0][:50] if parts else None,
        "source_sigungu_name": parts[1][:50] if len(parts) >= 2 else None,
        "match_method": "title" if place_id is not None else None,
        "relevance_verified": False,  # 설계 결정 5
        "detail": _compact(item, ("galContentTypeId", "galCreatedtime", "galModifiedtime")),
        "last_fetched_at": datetime.now(timezone.utc),
    }


async def collect_photos(
    client: TourApiClient, db: Session, targets: list[Region],
    regions: RegionNameIndex, places: PlaceIndex,
) -> list[str]:
    lines: list[str] = []
    up = Upserter(db, MEDIA_TYPE_BY_API["A9"], "A9")

    # (1) 전국 대표 목록 — 제목별 1장 (설계 결정 3)
    items, log, err = await _fetch_pages(
        client, db, ApiCode.A9_PHOTO, "galleryList1", {"arrange": "C"}, "  A9 전국 목록"
    )
    if err:
        lines.append(err)
    else:
        for item in items:
            content_id, values = _photo_values(item, log.id, regions, places)
            up.add(content_id, values)
        db.commit()
        lines.append(f"  A9 전국 목록 — {len(items)}건 수신")

    # (2) 대상 지역 키워드 검색 — 그룹화 전 원본. 목록과 거의 안 겹친다
    for region in targets:
        # **시군구명 그대로가 아니라 접미사를 뗀 쪽으로 검색한다** [실측 2026-08-19].
        # `"곡성"` 280건 vs `"곡성군"` 82건, `"춘천"` 709건 vs `"춘천시"` 631건 —
        # 사진 키워드·촬영장소가 접미사를 자주 생략해서, 짧은 쪽이 두 표기를 다 걷는다.
        # 접미사를 떼면 한 글자가 되는 `"중구"` 같은 이름은 `sigungu_stem` 이 그대로 둔다.
        keyword = sigungu_stem(region.sigungu_name)
        found, log, err = await _fetch_pages(
            client, db, ApiCode.A9_PHOTO, "gallerySearchList1",
            {"keyword": keyword}, f"  A9 검색 '{keyword}'",
        )
        if err:
            lines.append(err)
            continue
        before = up.inserted + up.updated
        for item in found:
            content_id, values = _photo_values(item, log.id, regions, places)
            up.add(content_id, values)
        db.commit()
        lines.append(
            f"  A9 검색 '{keyword}' — {len(found)}건 수신 (신규 적재 기여 "
            f"{up.inserted + up.updated - before})"
        )

    lines.append(f"  A9 합계 — {up.summary()}")
    if places.ambiguous_hits:
        lines.append(f"  ⚠️ 정규화명이 모호해 안 붙인 행 {places.ambiguous_hits}")
    return lines


# ---------------------------------------------------------------------------
# A12 공모전 수상작 — 전국 1콜 (설계 결정 2)
# ---------------------------------------------------------------------------


async def collect_award_photos(
    client: TourApiClient, db: Session, regions: RegionNameIndex, places: PlaceIndex,
) -> str:
    items, log, err = await _fetch_pages(
        client, db, ApiCode.A12_AWARD_PHOTO, "phokoAwrdList", {"arrange": "C"}, "  A12 전국"
    )
    if err:
        return err

    up = Upserter(db, MEDIA_TYPE_BY_API["A12"], "A12")
    for item in items:
        # `"강원특별자치도 정선군 남면, 민둥산"` — 쉼표 앞이 행정구역, 뒤가 장소명이다
        filmst = str(item.get("koFilmst") or "").strip()
        admin, _, spot = filmst.partition(",")
        parts = admin.split()
        region = regions.resolve(parts[0], parts[1]) if len(parts) >= 2 else None

        # 촬영지 장소명(쉼표 뒤)으로 PLACE 후보를 찾는다. 제목은 작품명이라 장소가 아니다
        place_id = (
            places.lookup(spot.strip(), region.id if region is not None else None)
            if spot.strip() else None
        )

        up.add(str(item.get("contentId") or ""), {
            "region_id": region.id if region is not None else None,
            "place_id": place_id,
            "fetch_log_id": log.id,
            "lang": None,
            "title": str(item.get("koTitle") or "")[:300],
            "title_normalized": normalize(item.get("koTitle"))[:300],
            "title_en": _text_or_none(item.get("enTitle"), 300),
            "url": _text_or_none(item.get("orgImage"), 500),
            "thumb_url": _text_or_none(item.get("thumbImage"), 500),
            "source": _text_or_none(item.get("koCmanNm"), 200),
            "shot_location": filmst[:300] or None,
            "shot_location_en": _text_or_none(item.get("enFilmst"), 400),
            "shot_month": _text_or_none(item.get("filmDay"), 6),
            # ⚠️ 실측: 실제 응답은 `koKeyWord`(대문자 W)다. 매뉴얼 응답표는 `koKeyword`
            # 로 적어놨고 같은 문서의 JSON 샘플만 대문자다 — 표를 믿었으면 항상 NULL 이
            # 됐을 자리라 양쪽을 다 본다.
            "keywords": _text_or_none(item.get("koKeyWord") or item.get("koKeyword")),
            "keywords_en": _text_or_none(item.get("enKeyWord") or item.get("enKeyword")),
            "cpyrht_div_cd": _text_or_none(item.get("cpyrhtDivCd"), 10),
            "source_area_name": parts[0][:50] if parts else None,
            "source_sigungu_name": parts[1][:50] if len(parts) >= 2 else None,
            "match_method": "shot_location" if place_id is not None else None,
            "relevance_verified": False,
            "detail": _compact(item, ("lDongRegnCd", "koWnprzDiz", "enWnprzDiz",
                                      "regDt", "mdfcnDt")),
            "last_fetched_at": datetime.now(timezone.utc),
        })
    db.commit()
    return f"  A12 전국 — {len(items)}건 수신, {up.summary()}"


# ---------------------------------------------------------------------------
# A10 영문 관광정보 — 지역별 호출, 괄호 국문으로 매칭 (설계 결정 1)
# ---------------------------------------------------------------------------


async def collect_multilingual(
    client: TourApiClient, db: Session, region: Region, places: PlaceIndex,
    with_overview: bool = False,
) -> str:
    label = f"  A10 {region.sigungu_name}"
    items, log, err = await _fetch_pages(
        client, db, ApiCode.A10_ENG, "areaBasedList2",
        {
            "lDongRegnCd": region.ldong_code[:2],
            "lDongSignguCd": region.ldong_code[2:],
            "arrange": "A",  # 페이지 간 정렬이 흔들리지 않게 제목순 고정
        },
        label,
    )
    if err:
        return err

    up = Upserter(db, MEDIA_TYPE_BY_API["A10"], "A10")
    no_korean = 0
    unmatched_types: dict[str, int] = {}
    for item in items:
        title_en = str(item.get("title") or "")
        korean = korean_in_parens(title_en)
        if korean is None:
            no_korean += 1
        place_id = places.lookup(korean, region.id) if korean else None
        if place_id is None:
            ctype = str(item.get("contenttypeid") or "")
            unmatched_types[ctype] = unmatched_types.get(ctype, 0) + 1

        up.add(str(item.get("contentid") or ""), {
            "region_id": region.id,
            "place_id": place_id,
            "fetch_log_id": log.id,
            "lang": _A10_LANG,
            # 국문명을 `title` 로 둔다 — 이 테이블의 조회 축은 우리 서비스 언어(국문)다.
            # 영문 원제는 `title_en` 에 그대로 남는다.
            "title": (korean or title_en)[:300],
            "title_normalized": normalize(korean or title_en)[:300],
            "title_en": title_en[:300] or None,
            "url": _text_or_none(item.get("firstimage"), 500),
            "thumb_url": _text_or_none(item.get("firstimage2"), 500),
            "source": None,  # 촬영자 개념이 없다. 출처는 A10 서비스 자체다
            "shot_location": None,
            "shot_location_en": _text_or_none(item.get("addr1"), 400),
            "shot_month": None,
            "keywords": None,
            "keywords_en": None,
            "cpyrht_div_cd": _text_or_none(item.get("cpyrhtDivCd"), 10),
            "source_area_name": region.area_name,
            "source_sigungu_name": region.sigungu_name,
            "match_method": "korean_in_parens" if place_id is not None else None,
            "relevance_verified": False,
            "detail": _compact(item, ("contenttypeid", "addr2", "tel", "zipcode",
                                      "mapx", "mapy", "lclsSystm1", "lclsSystm2",
                                      "lclsSystm3", "modifiedtime")),
            "last_fetched_at": datetime.now(timezone.utc),
        })
    db.commit()

    if with_overview:
        await _attach_overview(client, db, list(up.seen))

    text = f"{label} — {len(items)}건 수신, {up.summary()}"
    if no_korean:
        text += f", 괄호 국문 없음 {no_korean}"
    if unmatched_types:
        # 미매칭이 79(쇼핑)·85(축제)에 몰려 있으면 정상이다 — PLACE 가 안 담는 타입이다
        text += f", 미매칭 관광타입 {dict(sorted(unmatched_types.items()))}"
    return text


async def _attach_overview(client: TourApiClient, db: Session, content_ids: list[str]) -> None:
    """A10 `detailCommon2` — 장소당 1콜. 설계 결정 6 때문에 기본 비활성이다.

    영문 개요(`overview`)가 TTJ056 이 실제로 쓰는 본문이라 `detail` 에 넣는다. 임의 번역은
    만들지 않는다 — 공식 다국어 콘텐츠가 없으면 없는 것으로 남긴다(요구사항 4.1 범위 제외).
    """
    filled = 0
    for content_id in content_ids:
        result = await client.call(
            ApiCode.A10_ENG, "detailCommon2", {"contentId": content_id}, num_of_rows=10
        )
        record_fetch(db, result)
        if not result.ok or not result.items:
            continue
        overview = str(result.items[0].get("overview") or "").strip()
        if not overview:
            continue
        row = db.scalar(
            select(PlaceMedia).where(
                PlaceMedia.media_type == MEDIA_TYPE_BY_API["A10"],
                PlaceMedia.source_api == "A10",
                PlaceMedia.source_content_id == content_id,
            )
        )
        if row is None:
            continue
        row.detail = {**(row.detail or {}), "overview": overview,
                      "homepage": str(result.items[0].get("homepage") or "")}
        filled += 1
    db.commit()
    print(f"    A10 영문 개요 적재 {filled}/{len(content_ids)}")


# ---------------------------------------------------------------------------


async def run(ldong_codes: list[str], only: set[str], with_overview: bool) -> None:
    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        all_regions = db.scalars(select(Region)).all()
        region_by_code = {r.ldong_code: r for r in all_regions}
        targets = [region_by_code[c] for c in ldong_codes if c in region_by_code]

        missing = set(ldong_codes) - set(region_by_code)
        if missing:
            print(f"⚠️ REGION 에 없는 코드라 건너뜀: {sorted(missing)}")

        regions = RegionNameIndex.build(db)
        places = PlaceIndex.build(db)
        print(f"[색인] REGION {len(all_regions)}개 · PLACE 정규화명 {len(places.by_name)}건"
              + (f" (모호해 제외 {len(places.ambiguous_names)}건)"
                 if places.ambiguous_names else ""))

        if "A9" in only:
            for line in await collect_photos(client, db, targets, regions, places):
                print(line)
        if "A12" in only:
            print(await collect_award_photos(client, db, regions, places))
        if "A10" in only:
            if not targets:
                print("⚠️ 대상 지역이 하나도 REGION 에 없다 — A10 을 건너뛴다.")
            for region in targets:
                print(await collect_multilingual(
                    client, db, region, places, with_overview=with_overview
                ))

        _report(db, targets)
    finally:
        await client.aclose()
        db.close()


def _report(db: Session, targets: list[Region]) -> None:
    """TTJ011 완료 기준 확인 — **상품 장소와 일치하는 콘텐츠 후보를 조회할 수 있는가.**"""
    print("\n[TTJ011 완료 기준] 미디어 종류별 적재 · 대상 지역 장소의 후보 보유율")
    ok = True
    for media_type in ("photo", "award_photo", "multilingual"):
        rows = db.execute(
            select(PlaceMedia.source_api, PlaceMedia.place_id)
            .where(PlaceMedia.media_type == media_type)
        ).all()
        sources = sorted({r[0] for r in rows})
        linked = sum(1 for r in rows if r[1] is not None)
        mark = "✅" if sources else "❌"
        ok &= bool(sources)
        print(f"  {mark} {media_type}: {len(rows)}행 · 출처 {sources or '없음'} · "
              f"PLACE 후보 연결 {linked}행")

    for region in targets:
        place_ids = [
            pid for (pid,) in db.execute(
                select(Place.id).where(Place.region_id == region.id)
            ).all()
        ]
        if not place_ids:
            continue
        with_media = db.execute(
            select(PlaceMedia.place_id)
            .where(PlaceMedia.place_id.in_(place_ids))
            .distinct()
        ).all()
        rate = len(with_media) / len(place_ids) * 100
        print(f"  · {region.sigungu_name}: PLACE {len(place_ids)}곳 중 "
              f"미디어 후보가 있는 곳 {len(with_media)} ({rate:.0f}%)")

    orphan = db.scalar(select(PlaceMedia.id).where(PlaceMedia.source_api.is_(None)).limit(1))
    print(f"  출처 없는 행: {'있음 ⚠️' if orphan else '없음'}")
    print("  →", "완료 기준 충족" if ok else "미충족 — 위 ❌ 종류의 출처를 확인할 것")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--regions", default=None,
        help="쉼표 구분 ldong_code 목록. 생략하면 COLLECT_TARGET_REGIONS(.env) 사용. "
             "A10 과 A9 키워드 검색에만 적용된다 (설계 결정 2)",
    )
    parser.add_argument(
        "--only", default=None, help="쉼표 구분 출처 목록 (A9,A10,A12). 생략하면 전부",
    )
    parser.add_argument(
        "--eng-overview", action="store_true",
        help="A10 detailCommon2(영문 개요)까지 받는다 — 장소당 1콜 (설계 결정 6)",
    )
    args = parser.parse_args()

    codes = (
        [c.strip() for c in args.regions.split(",") if c.strip()]
        if args.regions else settings.collect_target_region_list
    )
    selected = (
        {s.strip().upper() for s in args.only.split(",") if s.strip()}
        if args.only else set(MEDIA_TYPE_BY_API)
    )
    unknown = selected - set(MEDIA_TYPE_BY_API)
    if unknown:
        raise SystemExit(f"알 수 없는 출처: {sorted(unknown)} (가능: {sorted(MEDIA_TYPE_BY_API)})")

    asyncio.run(run(codes, selected, args.eng_overview))
