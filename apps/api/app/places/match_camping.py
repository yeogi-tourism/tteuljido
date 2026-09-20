"""A7 고캠핑 테마 행을 A1 장소(`PLACE`)에 연결한다 — 이름 유사도 + 좌표 근접도 둘 다 통과할 때만.

A7 의 `contentId` 는 A1 과 다른 ID 공간이라 조인하지 않는다(`collect_themes.py` 설계 결정 1). 대신
같은 지역 안에서 좌표가 가깝고 이름이 닮은 장소만 잇는다. 연결돼야 `PLACE_THEME.place_id` 가 채워져
캠핑 테마 판정(`rag/evidence.py`)과 테마 청크(`rag/collect_chunks.py`)가 만들어진다.
판단 근거와 실측은 docs/spec/external-api-spec.md «A7 고캠핑 장소 연결» 절.

    docker compose exec api python -m app.places.match_camping --dry-run
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from math import asin, cos, radians, sin, sqrt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.places.models import Place, PlaceTheme

MATCH_METHOD = "name_geo"
MAX_DISTANCE_M = 300.0
MIN_SIMILARITY = 0.7
# 좌표가 사실상 같은 자리(30m)면 표기 차이(«버즈글램핑»/«강촌버즈글램핑»)를 봐주고 기준을 낮춘다.
SAME_SPOT_M = 30.0
SAME_SPOT_MIN_SIMILARITY = 0.5
MIN_CONTAINED_CORE = 3

# 캠핑 장소로 볼 수 있는 A1 종류. 이름 일부만 겹치는 폭포·해변·스키장 같은 이웃 시설을 거르려는 조건이다.
_CAMPING_CATEGORIES = {"체험", "숙박"}
_CAMPING_WORDS = ("캠핑", "야영", "글램핑", "카라반", "캠프", "휴양림")
# 같은 단지 안의 다른 시설(스키장·해변·폭포…)은 이름에 캠핑 관련어가 없으면 캠핑장으로 보지 않는다.
_OTHER_FACILITY_WORDS = ("스키", "눈썰매", "수상레저", "해수욕장", "폭포", "공원", "박물관", "미술관", "수영장", "골프")

# 업종·시설 일반명 — 이름 비교에서 뺀다. «○○캠핑장»과 «○○카라반캠핑장»이 같은 곳으로 읽히게 한다.
_GENERIC = (
    "자연휴양림", "휴양림", "오토캠핑장", "오토캠핑", "캠핑파크", "글램핑장", "글램핑", "카라반",
    "캠핑장", "야영장", "캠핑", "캠프", "펜션", "리조트", "주식회사", "농원", "파크", "(주)",
)


@dataclass
class MatchResult:
    rows: int = 0
    matched: int = 0
    unmatched: int = 0
    pairs: list[tuple[str, str, float, float]] = field(default_factory=list)  # (캠핑장, 장소, 거리m, 유사도)


def _distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * 6371000 * asin(sqrt(a))


def _core(normalized_name: str) -> str:
    core = normalized_name
    for word in _GENERIC:
        core = core.replace(word, "")
    return core or normalized_name


def similarity(a: str, b: str) -> float:
    """정규화된 두 이름의 유사도(0~1). 일반명을 뺀 핵심 이름이 서로 포함되면 1."""
    core_a, core_b = _core(a), _core(b)
    if not core_a or not core_b:
        return 0.0
    if min(len(core_a), len(core_b)) >= MIN_CONTAINED_CORE and (core_a in core_b or core_b in core_a):
        return 1.0
    return SequenceMatcher(None, core_a, core_b).ratio()


def _is_camping_kind(place: Place) -> bool:
    if any(w in place.name for w in _CAMPING_WORDS):
        return True
    return place.category in _CAMPING_CATEGORIES and not any(w in place.name for w in _OTHER_FACILITY_WORDS)


def best_place(theme: PlaceTheme, places: list[Place]) -> tuple[Place, float, float] | None:
    """거리 300m 이내이면서 이름 유사도가 기준 이상인 장소 중 가장 닮은 것(동률이면 가까운 것)."""
    best: tuple[Place, float, float] | None = None
    for place in places:
        if place.lat is None or place.lng is None:
            continue
        if not _is_camping_kind(place):
            continue
        distance = _distance_m(float(theme.lat), float(theme.lng), float(place.lat), float(place.lng))
        if distance > MAX_DISTANCE_M:
            continue
        score = similarity(theme.source_name_normalized, place.name_normalized)
        if score < (SAME_SPOT_MIN_SIMILARITY if distance <= SAME_SPOT_M else MIN_SIMILARITY):
            continue
        if best is None or (score, -distance) > (best[2], -best[1]):
            best = (place, distance, score)
    return best


def match_camping_to_places(db: Session, *, dry_run: bool = False) -> MatchResult:
    """A7 행을 장소에 연결한다. 다시 돌려도 결과가 같다(재수집이 `place_id` 를 NULL 로 덮어써도 복구된다)."""
    result = MatchResult()
    rows = db.scalars(
        select(PlaceTheme).where(
            PlaceTheme.source_api == "A7",
            PlaceTheme.region_id.is_not(None),
            PlaceTheme.lat.is_not(None),
            PlaceTheme.lng.is_not(None),
        )
    ).all()
    places_by_region: dict[object, list[Place]] = {}
    for region_id in {row.region_id for row in rows}:
        places_by_region[region_id] = list(db.scalars(select(Place).where(Place.region_id == region_id)).all())

    for row in rows:
        candidates = places_by_region.get(row.region_id, [])
        if not candidates:
            continue  # 이 지역은 장소를 수집하지 않았다(대상 지역 밖)
        result.rows += 1
        found = best_place(row, candidates)
        if found is None:
            result.unmatched += 1
            if not dry_run and row.match_method == MATCH_METHOD:
                row.place_id, row.match_method = None, None
            continue
        place, distance, score = found
        result.matched += 1
        result.pairs.append((row.source_name, place.name, round(distance), round(score, 2)))
        if not dry_run:
            row.place_id, row.match_method = place.id, MATCH_METHOD
    if not dry_run:
        db.commit()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="저장하지 않고 연결될 쌍만 출력한다")
    args = parser.parse_args()

    import app.main  # noqa: F401  # 모든 모델을 등록한다
    from app.shared.db import SessionLocal

    session = SessionLocal()
    try:
        outcome = match_camping_to_places(session, dry_run=args.dry_run)
    finally:
        session.close()
    print(f"[A7 장소 연결] 대상 {outcome.rows}건 → 연결 {outcome.matched} · 미연결 {outcome.unmatched}"
          + (" (dry-run, 저장 안 함)" if args.dry_run else ""))
    for camp, place, distance, score in sorted(outcome.pairs, key=lambda p: (p[3], -p[2])):
        print(f"  {score:.2f} {distance:>4}m  {camp}  →  {place}")
