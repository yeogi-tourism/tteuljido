"""F-G3 사진 후보 조회 (TTJ055) — **팀원2(코스 편집·홍보물)가 부르는 진입점**.

장소(코스 장소의 `contentId`)를 주면 그 장소에 쓸 수 있는 사진 후보를 돌려준다.
후보 선정(누구를 목록에 넣을지)과 관련성 판정(그중 자동 선택 가능한지)은 다른
단계다 — 판정은 `media_relevance.judge_relevance()`(순수 함수)가 하고 여기서는
DB 조회와 조립만 한다(`evidence.py`↔`verification.py` 와 같은 경계).

**A9·A12 는 `PLACE` 에 ID 로 붙지 않는다**(`models.py::PlaceMedia`). 그래서 후보는
저장된 `place_id` 가 아니라 매 호출마다 출처 필드(제목·촬영지·키워드)로 다시
찾는다 — `collect_media` 재수집이 `place_id`·`relevance_verified` 를 되돌리는 것을
실측했기 때문이다. 상세: `docs/spec/functional-spec.md` F-G3 절.
"""

from __future__ import annotations

import uuid as uuid_module
from typing import Iterable, Sequence

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.places.matching import PlaceMatchIndex
from app.places.media_relevance import RelevanceVerdict, judge_relevance
from app.places.models import Place, PlaceMedia
from app.regions.models import Region

__all__ = [
    "PHOTO_MEDIA_TYPES",
    "PhotoCandidate",
    "PlacePhotoCandidates",
    "photo_candidates",
    "photo_candidates_for_places",
    "resolve_media_matches",
    "select_auto_photo",
]

# F-G3 는 «사진»만 다룬다. A10(`multilingual`)은 사진이 아니라 다국어 본문이라
# `lang_content.py`(TTJ056) 몫이다 — 판정 규칙(`resolve_media_matches`·
# `judge_relevance`)은 그대로 재사용하되 후보 목록에는 넣지 않는다.
PHOTO_MEDIA_TYPES: tuple[str, ...] = ("photo", "award_photo")

# 후보 정렬 시 판정 단계의 강도(작을수록 강함). `matching.py` 4단계 순서 그대로.
_METHOD_RANK = {"exact_name": 0, "alias_name": 1, "token_subset": 2, "similarity": 3}
_MATCHED_BY_RANK = {"title": 0, "shot_location": 1, "keyword": 2}


class PhotoCandidate(BaseModel):
    """사진 후보 1건. `relevanceVerified=false` 도 목록에 실린다 — 사람이 고를
    수는 있고 자동 선택만 안 된다(F-G3 완료 조건)."""

    mediaId: str
    sourceApi: str = Field(description="A9(관광사진갤러리) | A12(공모전 수상작)")
    mediaType: str
    title: str
    url: str | None = None
    thumbUrl: str | None = None
    photographer: str | None = Field(default=None, description="촬영자·제공자 (A9 `galPhotographer`)")
    shotLocation: str | None = None
    shotMonth: str | None = None
    keywords: str | None = None
    copyrightDivCode: str | None = Field(
        default=None,
        description="Type1(출처표시) | Type3(변경 금지). **A9 는 이 값을 주지 않아 항상 null**",
    )

    matchedBy: str = Field(description="후보를 찾은 출처 필드 — title | shot_location | keyword")
    matchMethod: str = Field(description="exact_name | alias_name | token_subset | similarity")
    matchedText: str = Field(description="실제로 그 장소에 맞춘 문자열")
    relevanceVerified: bool
    relevanceNote: str = Field(description="확인됨/못 함의 사유 한 줄")


class PlacePhotoCandidates(BaseModel):
    """장소 1곳의 사진 후보 묶음."""

    contentId: str
    placeName: str
    regionCode: str
    regionName: str
    candidates: list[PhotoCandidate]
    verifiedCount: int
    autoSelected: PhotoCandidate | None = Field(
        default=None,
        description="자동 선택된 사진. 확인된 후보가 없으면 null — 미확인 사진은 절대 여기 오지 않는다",
    )
    autoSelectNote: str


def select_auto_photo(candidates: Sequence[PhotoCandidate]) -> PhotoCandidate | None:
    """자동 선택 — **`relevanceVerified=true` 인 것만** 대상 (F-G3 완료 조건).

    목록이 이미 결정적으로 정렬돼 있으므로 앞에서부터 처음 확인된 것을 고른다.
    """
    for candidate in candidates:
        if candidate.relevanceVerified:
            return candidate
    return None


def photo_candidates(
    db: Session, content_id: str, *, limit: int | None = None
) -> PlacePhotoCandidates | None:
    """장소 1곳의 사진 후보. `PLACE` 에 없는 `content_id` 면 `None`."""
    found = photo_candidates_for_places(db, [content_id], limit=limit)
    return found[0] if found else None


def photo_candidates_for_places(
    db: Session,
    content_ids: Sequence[str],
    *,
    limit: int | None = None,
    index: PlaceMatchIndex | None = None,
) -> list[PlacePhotoCandidates]:
    """코스 한 개(장소 여러 곳)의 사진 후보를 한 번에 조회한다.

    지역 미디어를 한 번만 훑으므로 장소마다 부르는 것보다 싸다. 결과는 입력
    `content_ids` 순서를 따르고, `PLACE` 에 없는 값은 조용히 빠진다.
    """
    if not content_ids:
        return []

    places = db.scalars(
        select(Place).where(Place.content_id.in_(list(content_ids)))
    ).all()
    if not places:
        return []

    regions = {
        r.id: r
        for r in db.scalars(
            select(Region).where(Region.id.in_({p.region_id for p in places}))
        ).all()
    }
    match_index = index or PlaceMatchIndex.build(db)
    buckets = _scan_region_media(db, places, match_index)

    by_content: dict[str, PlacePhotoCandidates] = {}
    for place in places:
        found = buckets.get(place.id, [])
        found.sort(key=_sort_key)
        if limit is not None:
            found = found[:limit]
        auto = select_auto_photo(found)
        region = regions.get(place.region_id)
        by_content[place.content_id] = PlacePhotoCandidates(
            contentId=place.content_id,
            placeName=place.name,
            regionCode=region.ldong_code if region else "",
            regionName=region.sigungu_name if region else "",
            candidates=found,
            verifiedCount=sum(1 for c in found if c.relevanceVerified),
            autoSelected=auto,
            autoSelectNote=_auto_note(found, auto),
        )

    return [by_content[cid] for cid in content_ids if cid in by_content]


# ---------------------------------------------------------------------------
# 내부
# ---------------------------------------------------------------------------


def _scan_region_media(
    db: Session, places: Sequence[Place], index: PlaceMatchIndex
) -> dict[uuid_module.UUID, list[PhotoCandidate]]:
    """대상 지역의 사진을 한 번 훑어 장소별 후보로 나눈다.

    한 사진이 여러 장소의 후보가 될 수 있다(키워드에 장소가 여럿 적힌 경우).
    """
    wanted = {p.id for p in places}
    region_ids = {p.region_id for p in places}
    buckets: dict[uuid_module.UUID, list[PhotoCandidate]] = {pid: [] for pid in wanted}

    rows = db.scalars(
        select(PlaceMedia).where(
            PlaceMedia.media_type.in_(PHOTO_MEDIA_TYPES),
            PlaceMedia.region_id.in_(region_ids),
        )
    ).all()

    place_region = {p.id: p.region_id for p in places}
    for media in rows:
        for place_id, matched_by, matched_text, method, score in resolve_media_matches(
            media, index, wanted
        ):
            verdict = judge_relevance(
                matched_by=matched_by,
                match_method=method,
                media_region_id=media.region_id,
                place_region_id=place_region[place_id],
            )
            buckets[place_id].append(
                _to_candidate(media, matched_by, matched_text, method, score, verdict)
            )
    return buckets


def resolve_media_matches(
    media: PlaceMedia, index: PlaceMatchIndex, wanted: set[uuid_module.UUID]
) -> list[tuple[uuid_module.UUID, str, str, str, float]]:
    """이 사진이 어느 장소의 후보인지 — F-G3 "지역+키워드 일치" 경로 포함.

    제목/촬영지로 걸리면 키워드는 보지 않는다. 같은 사진이 같은 장소에 두 경로로
    실리면 화면에 중복으로 보인다.
    """
    hits: list[tuple[uuid_module.UUID, str, str, str, float]] = []

    title_hit = index.match(media.region_id, media.title)
    if title_hit is not None and title_hit.place_id in wanted:
        return [(title_hit.place_id, "title", media.title, title_hit.method, title_hit.score)]

    # A12 는 제목이 작품명이라 장소가 아니다 — 촬영지 선언(쉼표 뒤)이 장소를 가리킨다.
    spot = _shot_spot(media)
    if spot:
        spot_hit = index.match(media.region_id, spot)
        if spot_hit is not None and spot_hit.place_id in wanted:
            return [(spot_hit.place_id, "shot_location", spot, spot_hit.method, spot_hit.score)]

    seen: set[uuid_module.UUID] = set()
    for keyword in _keywords(media):
        hit = index.match(media.region_id, keyword)
        if hit is None or hit.place_id not in wanted or hit.place_id in seen:
            continue
        seen.add(hit.place_id)
        hits.append((hit.place_id, "keyword", keyword, hit.method, hit.score))
    return hits


def _shot_spot(media: PlaceMedia) -> str | None:
    """A12 `koFilmst` 의 쉼표 뒤 장소명 — `"경북 경주시 신평동, 보문정"` → `"보문정"`.

    `collect_media.collect_award_photos` 와 같은 규칙이다(파싱을 두 벌로 만들지 않게
    형태만 맞춘다).
    """
    if not media.shot_location:
        return None
    _, sep, spot = media.shot_location.partition(",")
    if not sep:
        return None
    return spot.strip() or None


def _keywords(media: PlaceMedia) -> Iterable[str]:
    """쉼표 구분 원문을 조각으로. 원문을 배열로 굳히지 않는 `models.py` 정책 그대로."""
    for raw in (media.keywords or "").split(","):
        keyword = raw.strip()
        if keyword:
            yield keyword


def _to_candidate(
    media: PlaceMedia, matched_by: str, matched_text: str,
    method: str, score: float, verdict: RelevanceVerdict,
) -> PhotoCandidate:
    return PhotoCandidate(
        mediaId=str(media.id),
        sourceApi=media.source_api,
        mediaType=media.media_type,
        title=media.title,
        url=media.url,
        thumbUrl=media.thumb_url,
        photographer=media.source,
        shotLocation=media.shot_location,
        shotMonth=media.shot_month,
        keywords=media.keywords,
        copyrightDivCode=media.cpyrht_div_cd,
        matchedBy=matched_by,
        matchMethod=method,
        matchedText=matched_text[:300],
        relevanceVerified=verdict.verified,
        relevanceNote=verdict.reason,
    )


def _sort_key(candidate: PhotoCandidate) -> tuple:
    """확인된 것 먼저 → 강한 경로 → 강한 판정 → `mediaId`.

    마지막 `mediaId` 가 재현성을 만든다 — 앞의 세 축이 같은 후보가 많다(같은 장소
    사진 100여 건이 전부 `title`·`exact_name` 이다).
    """
    return (
        not candidate.relevanceVerified,
        _MATCHED_BY_RANK.get(candidate.matchedBy, 9),
        _METHOD_RANK.get(candidate.matchMethod, 9),
        candidate.mediaId,
    )


def _auto_note(candidates: Sequence[PhotoCandidate], auto: PhotoCandidate | None) -> str:
    if auto is not None:
        return f"'{auto.title}' 자동 선택 — {auto.relevanceNote}"
    if not candidates:
        return "사진 후보 없음"
    return (
        f"후보 {len(candidates)}건은 있으나 관련성이 확인된 사진이 없어 자동 선택하지 않음 "
        "— 사람이 고르면 쓸 수 있다"
    )
