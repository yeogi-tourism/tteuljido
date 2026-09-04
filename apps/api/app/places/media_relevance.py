"""F-G3 사진 관련성 판정 (TTJ055) — `PLACE_MEDIA.relevance_verified` 를 정하는 규칙.

DB 를 모르는 순수 함수만 — `completeness.py`·`derive.py`·`chunking.py` 와 같은 분리
원칙이고, DB 조회는 `media_matching.py`(조회) · `verify_media.py`(배치) 가 맡는다.

판정은 두 가지가 **함께** 성립할 때만 «확인됨»이다: 이름이 같을 것(겹치는 정도가
아니라), 그리고 출처 자신이 말하는 위치가 그 장소의 시군구와 같을 것.
판단 근거와 실측은 `docs/spec/functional-spec.md` F-G3 절.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

__all__ = [
    "MATCHED_BY",
    "VERIFIABLE_METHODS",
    "MatchedBy",
    "RelevanceVerdict",
    "judge_relevance",
]

MatchedBy = Literal["title", "shot_location", "keyword"]

# 후보를 찾은 출처 필드. 셋의 의미가 다르다 —
#   title         : 사진 제목 (A9 `galTitle` · A10 괄호 국문명)
#   shot_location : 촬영지 선언 (A12 `koFilmst` 쉼표 뒤)
#   keyword       : 검색 키워드 나열 (A9 `galSearchKeyword` · A12 `koKeyWord`)
MATCHED_BY: tuple[str, ...] = ("title", "shot_location", "keyword")

# 「이름이 같다」로 인정하는 판정 단계 (`matching.py` 4단계 중 앞 둘).
# 뒤 둘(`token_subset`·`similarity`)은 이름이 **겹치는** 것이지 같은 것이 아니다.
VERIFIABLE_METHODS: frozenset[str] = frozenset({"exact_name", "alias_name"})

_REASONS = {
    "ok": "명칭 완전 일치({method}) + 출처 촬영지역이 장소 시군구와 일치",
    "weak_method": "명칭이 부분적으로만 겹침({method}) — 같은 이름이 아니다",
    "keyword_only": "사진 제목이 아니라 검색 키워드에서 걸림 — 피사체가 그 장소라는 근거가 아니다",
    "no_region": "출처에 촬영지역이 없어(시도까지만·미상) 교차검증 불가",
    "region_mismatch": "출처 촬영지역이 장소 시군구와 다름",
}


@dataclass(frozen=True)
class RelevanceVerdict:
    """관련성 판정 1건. `verified` 가 곧 자동 선택 가능 여부다 (F-G3 완료 조건)."""

    verified: bool
    reason: str
    matched_by: str
    match_method: str


def judge_relevance(
    *,
    matched_by: str,
    match_method: str,
    media_region_id: object | None,
    place_region_id: object | None,
) -> RelevanceVerdict:
    """이 미디어를 그 장소의 사진으로 «확인됨» 처리해도 되는지 판정한다.

    Args:
        matched_by: 후보를 찾아낸 출처 필드 (`MATCHED_BY`).
        match_method: `matching.PlaceMatchIndex` 가 낸 판정 단계.
        media_region_id: 출처 자신이 말하는 촬영 시군구. 못 정했으면 `None`.
        place_region_id: 그 장소의 시군구.

    Returns:
        `RelevanceVerdict`. 조건을 하나라도 못 채우면 `verified=False` 이고
        `reason` 에 **어느 조건이 빠졌는지**가 남는다 — 화면이 "관련 없음"과
        "확인 못 함"을 구분해 보여줄 수 있어야 한다(`attribution.py` 와 같은 태도).
    """
    if matched_by == "keyword":
        return RelevanceVerdict(False, _REASONS["keyword_only"], matched_by, match_method)
    if match_method not in VERIFIABLE_METHODS:
        return RelevanceVerdict(
            False, _REASONS["weak_method"].format(method=match_method),
            matched_by, match_method,
        )
    if media_region_id is None:
        return RelevanceVerdict(False, _REASONS["no_region"], matched_by, match_method)
    if media_region_id != place_region_id:
        return RelevanceVerdict(False, _REASONS["region_mismatch"], matched_by, match_method)
    return RelevanceVerdict(
        True, _REASONS["ok"].format(method=match_method), matched_by, match_method
    )
