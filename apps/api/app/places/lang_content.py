"""F-G3 공식 다국어 콘텐츠 조회 (TTJ056) — 팀원2(홍보물 생성) 진입점.

장소 + 언어 1개를 받아, 매칭·검증된 공식 콘텐츠(A10 영문 관광정보)가 있으면 그
내용을, 없으면 명시적으로 "미제공"(`available=False`)을 반환한다. 응답 shape은
`media_matching.py`(TTJ055)의 조회 패턴(팀원2 진입점, DB 조회만 하는 얇은 서비스
계층)을 따르되, 사진처럼 "여러 후보 중 사람이 고르는" 목적이 아니라 텍스트 1건을
바로 쓰는 목적이라 반환 타입은 목록이 아니라 단일 값이다.

매칭·관련성 판정은 `media_relevance.judge_relevance()`(TTJ055)를 그대로
재사용한다 — 새로 만들지 않는다. "이름이 그 장소와 같은가 + 출처가 말하는 위치가
그 장소 시군구와 같은가"라는 기준은 사진이든 번역 본문이든 "이 콘텐츠가 정말 그
장소 것인가"라는 같은 질문이고, `functional-spec.md` F-G3 구현 정정 5가 이미 A10을
포함해 이 위치 교차검증이 성립함을 실측해 뒀다.

**"임의 번역 생성 금지"는 이 모듈이 LLM을 전혀 호출하지 않는다는 사실 자체로
보장된다** — 저장된 `PLACE_MEDIA` 행만 읽고 없으면 `available=False`를 돌려줄
뿐이다. 이 보장은 호출부가 지킬 책임까지 대신하지 않는다 — `available=False`를
받고도 LLM에 "이 장소를 영어로 소개해줘" 식으로 새로 요청하면 이 함수가 막은
경로를 호출부가 다시 여는 것이다. 상세는 `docs/spec/functional-spec.md` F-G3 절.
"""

from __future__ import annotations

import uuid as uuid_module
from typing import Sequence

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.places.matching import PlaceMatchIndex
from app.places.media_matching import resolve_media_matches
from app.places.media_relevance import judge_relevance
from app.places.models import Place, PlaceMedia

__all__ = ["SUPPORTED_LANGS", "LangContent", "lang_content", "lang_content_for_places"]

# 이 서비스가 실제로 신청·수집한 다국어 서비스는 A10(영문)뿐이다 — 중국어·일본어 등은
# KTO 가 별도 API 로 제공하지만 신청 대상 밖이다(`collect_media.py` 설계 결정 1).
# 그래서 "en" 이외 언어는 실측할 것도 없이 항상 미제공이다 — 지어내지 않고 이 표
# 하나로 못박는다. 언어가 늘면 이 표만 늘리면 된다(수집기가 `lang` 을 이미 컬럼으로
# 갖고 있어 스키마 변경 불필요).
SUPPORTED_LANGS: dict[str, str] = {"en": "A10"}

_REASON_LANG_NOT_COLLECTED = "이 언어의 공식 콘텐츠를 수집하지 않음 — 현재 지원 언어: {langs}"
_REASON_NO_CANDIDATE = "이 장소·언어 조합의 공식 콘텐츠 후보가 없음"


class LangContent(BaseModel):
    """장소 1곳 + 언어 1개의 공식 다국어 콘텐츠. `available=false` 면 콘텐츠 필드는
    전부 null — 그 자체가 "미제공" 표시다(F-G3 완료 조건)."""

    contentId: str
    placeName: str
    lang: str
    available: bool
    reason: str = Field(description="미제공 사유, 또는 available=true 일 때의 검증 근거")

    matchedBy: str | None = Field(default=None, description="title — A10 은 키워드·촬영지 필드가 없어 이 경로뿐")
    matchMethod: str | None = Field(default=None, description="exact_name | alias_name | token_subset | similarity")

    title: str | None = None
    titleEn: str | None = None
    overview: str | None = Field(default=None, description="A10 detailCommon2 영문 개요. 미수집 상태면 항상 null")
    url: str | None = None
    sourceApi: str | None = None
    copyrightDivCode: str | None = None


def lang_content(db: Session, content_id: str, lang: str) -> LangContent | None:
    """장소 1곳의 다국어 콘텐츠. `PLACE` 에 없는 `content_id` 면 `None`(장소 자체가
    없음 — "언어 미제공"과는 다른 오류다)."""
    found = lang_content_for_places(db, [content_id], lang)
    return found[0] if found else None


def lang_content_for_places(
    db: Session,
    content_ids: Sequence[str],
    lang: str,
    *,
    index: PlaceMatchIndex | None = None,
) -> list[LangContent]:
    """코스 한 개(장소 여러 곳)의 다국어 콘텐츠를 한 언어로 한 번에 조회한다.

    결과는 입력 `content_ids` 순서를 따르고, `PLACE` 에 없는 값은 조용히 빠진다
    (`photo_candidates_for_places` 와 같은 계약).
    """
    if not content_ids:
        return []

    places = db.scalars(select(Place).where(Place.content_id.in_(list(content_ids)))).all()
    if not places:
        return []
    place_by_content = {p.content_id: p for p in places}

    if lang not in SUPPORTED_LANGS:
        reason = _REASON_LANG_NOT_COLLECTED.format(langs=sorted(SUPPORTED_LANGS))
        return [
            LangContent(contentId=cid, placeName=place_by_content[cid].name, lang=lang,
                        available=False, reason=reason)
            for cid in content_ids if cid in place_by_content
        ]

    match_index = index or PlaceMatchIndex.build(db)
    wanted = {p.id for p in places}
    place_region = {p.id: p.region_id for p in places}

    rows = db.scalars(
        select(PlaceMedia)
        .where(
            PlaceMedia.media_type == "multilingual",
            PlaceMedia.lang == lang,
            PlaceMedia.region_id.in_({p.region_id for p in places}),
        )
        .order_by(PlaceMedia.id)  # 재현성 — 동석 후보 중 고르는 순서를 고정한다
    ).all()

    best: dict[uuid_module.UUID, tuple] = {}
    for media in rows:
        for place_id, matched_by, _matched_text, method, _score in resolve_media_matches(
            media, match_index, wanted
        ):
            verdict = judge_relevance(
                matched_by=matched_by, match_method=method,
                media_region_id=media.region_id, place_region_id=place_region[place_id],
            )
            current = best.get(place_id)
            if current is None or (verdict.verified and not current[1].verified):
                best[place_id] = (media, verdict, matched_by, method)

    results: list[LangContent] = []
    for content_id in content_ids:
        place = place_by_content.get(content_id)
        if place is None:
            continue
        hit = best.get(place.id)
        if hit is None:
            results.append(LangContent(
                contentId=content_id, placeName=place.name, lang=lang,
                available=False, reason=_REASON_NO_CANDIDATE,
            ))
            continue
        media, verdict, matched_by, method = hit
        detail = media.detail or {}
        results.append(LangContent(
            contentId=content_id, placeName=place.name, lang=lang,
            available=verdict.verified, reason=verdict.reason,
            matchedBy=matched_by, matchMethod=method,
            title=media.title if verdict.verified else None,
            titleEn=media.title_en if verdict.verified else None,
            overview=(str(detail.get("overview")).strip() or None) if verdict.verified and detail.get("overview") else None,
            url=media.url if verdict.verified else None,
            sourceApi=media.source_api if verdict.verified else None,
            copyrightDivCode=media.cpyrht_div_cd if verdict.verified else None,
        ))
    return results
