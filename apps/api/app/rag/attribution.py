"""F-R8 장소별 출처 표시 — **화면이 «왜 이 장소인가»를 말할 수 있게 한다.**

    from app.rag.attribution import attribute_places
    attribution = attribute_places(verification_result, package, request=request)
    for item in attribution.places:
        ...  # item.reasons / item.sources / item.fetchedAt / item.checkNeeded

`screen-design.md` M1(근거 상세 모달)의 여섯 줄(«추천 이유 / 사용 API / 조회일 /
테마 조건 ☑☐ / 확인 필요 / 원본 요약»)이 `PlaceAttribution` 필드와 1:1 이다 —
화면에 없는 값은 만들지 않았다.

**DB 를 모르는 순수 함수만.** 필요한 값이 `EvidencePlace`(F-R6)와 `PlaceVerdict`
(F-R7) 안에 전부 있어 조회할 것이 없다. 세 모듈의 호출 시점이 전부 다르고 의존이
한쪽으로만 흘러 파일을 나눠 뒀다: 조립(생성 전) → 검증(생성 후) → 표시(검증 후).

추천 이유는 **규칙 기반 조립만** 하고 LLM 문장을 인용하지 않는다. 쓰는 신호는 이미
계산된 다섯뿐이다 — 검증된 테마 태그 · `isCentralPlace` · `isDispersionCandidate` ·
리랭킹 순위+`rerankScore` · `dataCompleteness`. 판단 근거와 실측은
`docs/spec/functional-spec.md` F-R8 절.
"""

from __future__ import annotations

import logging
from typing import get_args

from app.rag.schema import (
    AttributionSource,
    EvidencePackage,
    EvidencePlace,
    EvidenceRequest,
    PlaceAttribution,
    PlaceAttributionResult,
    PlaceVerdict,
    PlaceVerificationResult,
    ThemeCheck,
    ThemeName,
    UnattributedPlace,
)

logger = logging.getLogger(__name__)

__all__ = ["attribute_places", "build_place_attribution", "build_reasons"]


# `ThemeName` 정의 순서를 그대로 표시 순서로 쓴다 — 정렬 기준을 새로 만들지 않는다.
THEME_ORDER: tuple[str, ...] = get_args(ThemeName)

THEME_UNCONFIRMED_NOTE = "테마 관광정보에서 확인되지 않음 — «해당 없음»이 아니라 «미확인»"


# ---------------------------------------------------------------------------
# 계약 (팀원2가 부르는 것)
# ---------------------------------------------------------------------------


def attribute_places(
    result: PlaceVerificationResult,
    package: EvidencePackage,
    *,
    request: EvidenceRequest | None = None,
) -> PlaceAttributionResult:
    """검증을 통과한 장소들에 **출처와 추천 이유**를 붙인다 (TTJ033).

    Args:
        result: `verify_generated_places()` 의 결과. `kept`(ok/corrected/replaced)만
            대상이다 — `removed` 는 일정에 없으므로 표시할 것도 없다.
        package: **그 검증에 실제로 쓴 근거 패키지.** 다른 패키지를 넘기면 근거를
            못 찾은 장소가 `unattributed` 로 빠진다.
        request: 원래 검색 조건. 주면 «요청 테마 충족»을 이유에 쓰고 테마 조건
            ☑/☐ 목록에 요청 테마를 포함시킨다. 없으면 장소가 가진 테마만 본다.

    Returns:
        `PlaceAttributionResult` — `places` 는 `kept` 순서 그대로. **`places` 의 모든
        항목은 출처를 1건 이상 갖는다**(완료 기준). 못 붙은 항목은 `unattributed`.
        **아무것도 저장하지 않는다.**
    """
    by_content_id: dict[str, tuple[EvidencePlace, int]] = {
        place.contentId: (place, rank)
        for rank, place in enumerate(package.places, start=1)
    }
    total = len(package.places)

    places: list[PlaceAttribution] = []
    unattributed: list[UnattributedPlace] = []

    for verdict in result.kept:
        source, rank, failure = _resolve_evidence(verdict, by_content_id)
        if source is None:
            unattributed.append(
                UnattributedPlace(
                    index=verdict.index,
                    slotKey=verdict.slotKey,
                    contentId=verdict.contentId,
                    name=verdict.name,
                    reason=failure or "no_evidence",
                )
            )
            logger.warning(
                "출처를 못 붙여 표시 목록에서 제외: index=%s contentId=%s (%s)",
                verdict.index, verdict.contentId, failure,
            )
            continue

        places.append(
            build_place_attribution(
                verdict, source, request=request, rank=rank, total=total
            )
        )

    return PlaceAttributionResult(
        places=places,
        unattributed=unattributed,
        sourceApis=sorted({s.sourceApi for p in places for s in p.sources}),
        duplicateNames=_duplicate_names(places),
    )


def build_place_attribution(
    verdict: PlaceVerdict,
    place: EvidencePlace,
    *,
    request: EvidenceRequest | None = None,
    rank: int | None = None,
    total: int | None = None,
) -> PlaceAttribution:
    """장소 1건의 출처 표시를 만든다. 단독으로도 쓸 수 있게 공개해 둔다.

    `place` 는 **이 판정이 실제로 가리키는 장소의 근거**여야 한다 —
    `replaced` 면 `verdict.replacement` 다 — `attribute_places()` 가 그 분기를
    대신 해 준다.
    """
    sources = [
        AttributionSource(
            sourceApi=ev.sourceApi,
            fetchedAt=ev.fetchedAt,
            evidenceId=ev.evidenceId,
            note=ev.note,
        )
        for ev in place.evidences
    ]

    return PlaceAttribution(
        contentId=place.contentId,
        name=place.name,
        category=place.category,
        slotKey=verdict.slotKey,
        index=verdict.index,
        selection=_selection(verdict.status),
        selectionNote=_selection_note(verdict, place),
        reasons=build_reasons(place, request=request, rank=rank, total=total),
        sources=sources,
        fetchedAt=max(s.fetchedAt for s in sources),
        themeChecks=_theme_checks(place, request),
        checkNeeded=list(place.constraints),  # 다시 만들면 R2 판정 기준이 두 벌이 된다
        summary=place.summary,
        evidenceIds=[s.evidenceId for s in sources],
    )


def build_reasons(
    place: EvidencePlace,
    *,
    request: EvidenceRequest | None = None,
    rank: int | None = None,
    total: int | None = None,
) -> list[str]:
    """«추천 이유» 문장 목록 — **규칙 기반 조립만.**

    새 값을 계산하지 않는다. 이미 있는 다섯 신호를 순서대로 문장으로 만들 뿐이라,
    같은 입력이면 언제나 같은 문장이 나온다(재현성).
    """
    reasons: list[str] = []
    requested = [t for t in THEME_ORDER if request and t in request.themes]
    place_themes = set(place.themes)

    # ① 요청 테마 충족 — 가장 직접적인 이유라 맨 앞
    for theme in requested:
        if theme in place_themes:
            reasons.append(f"요청 테마 '{theme}' 충족 — 테마 관광정보에 등재된 장소")

    # ①-b 요청에는 없지만 이 장소가 가진 테마 (부가 근거)
    extras = [t for t in THEME_ORDER if t in place_themes and t not in requested]
    if extras:
        reasons.append(f"'{'·'.join(extras)}' 테마 관광정보에 등재된 장소")

    # ② A4 중심 관광지
    if place.isCentralPlace:
        reasons.append("기초지자체 중심 관광지(A4)로 집계된 장소")

    # ③ F-O3 분산 후보
    if place.isDispersionCandidate:
        reasons.append("방문 분산 후보 — 중심 관광지의 연관 장소이면서 아직 중심으로 집계되지 않음")

    # ④ 리랭킹 상대 순위 (대체 후보처럼 패키지 밖 장소면 순위가 없다)
    if rank is not None and total:
        reasons.append(
            f"조건 적합도 {rank}위 / 근거 후보 {total}곳 (리랭킹 점수 {place.rerankScore:.3f})"
        )

    # ⑤ 데이터 충족도 — 임계값 없이 항상. `reasons` 가 비지 않게 하는 바닥이다
    reasons.append(
        f"데이터 충족도 {place.dataCompleteness:.2f} — 주소·분류·이미지·좌표·소개문 기재 비율"
    )
    return reasons


# ---------------------------------------------------------------------------
# 내부
# ---------------------------------------------------------------------------


def _resolve_evidence(
    verdict: PlaceVerdict,
    by_content_id: dict[str, tuple[EvidencePlace, int]],
) -> tuple[EvidencePlace | None, int | None, str | None]:
    """이 판정이 가리키는 장소의 **근거**를 찾는다.

    Returns:
        `(place, rank, failure)`. `rank` 는 근거 패키지 안에서의 순위(없으면 `None`).
    """
    if verdict.status == "replaced":
        # 원래 LLM 이 말한 장소는 실재하지 않는다 — 그 근거를 실재 장소에 붙이면
        # 거짓말이 된다. `package` 를 보지 않고 대체 장소 자신의 근거만 쓴다.
        if verdict.replacement is None:
            return None, None, "no_evidence"
        found = by_content_id.get(verdict.replacement.contentId)
        return verdict.replacement, (found[1] if found else None), None

    if verdict.contentId is None:
        return None, None, "no_evidence"

    found = by_content_id.get(verdict.contentId)
    if found is None:
        return None, None, "not_in_package"
    return found[0], found[1], None


def _selection(status: str) -> str:
    return {
        "ok": "ai_selected",
        "corrected": "ai_corrected",
        "replaced": "system_replaced",
    }[status]


def _selection_note(verdict: PlaceVerdict, place: EvidencePlace) -> str | None:
    """«AI 추천»과 «시스템 교체»를 화면이 구분할 수 있게 하는 한 줄."""
    if verdict.status == "replaced":
        original = verdict.inputName or verdict.inputContentId or "이름 미상"
        return (
            f"AI 가 지목한 '{original}' 은(는) 실재하지 않아 "
            f"같은 유형('{place.category}') 차순위 후보로 교체함 — AI 가 고른 장소가 아니다"
        )
    if verdict.status == "corrected":
        return (
            f"AI 가 말한 콘텐츠 ID({verdict.inputContentId or '없음'})가 실제와 달라 "
            f"'{place.contentId}' 로 보정함 (경로: {verdict.matchedBy})"
        )
    return None


def _theme_checks(
    place: EvidencePlace, request: EvidenceRequest | None
) -> list[ThemeCheck]:
    """M1 «테마 조건 ☑☐». 요청 테마 ∪ 이 장소가 가진 테마. 미충족은 «아니다»가
    아니라 «미확인»으로 표기한다(R2)."""
    wanted = set(place.themes) | set(request.themes if request else [])
    confirmed = set(place.themes)
    return [
        ThemeCheck(
            theme=theme,
            confirmed=theme in confirmed,
            note=None if theme in confirmed else THEME_UNCONFIRMED_NOTE,
        )
        for theme in THEME_ORDER
        if theme in wanted
    ]


def _duplicate_names(places: list[PlaceAttribution]) -> list[str]:
    """이름은 같은데 `contentId` 가 다른 장소. 합치지 않고 드러낸다 — 여기서 접으면
    동일성 판정 규칙이 `verification.py` 와 두 벌이 된다."""
    ids_by_name: dict[str, set[str]] = {}
    for place in places:
        ids_by_name.setdefault(place.name, set()).add(place.contentId)
    return sorted(name for name, ids in ids_by_name.items() if len(ids) > 1)
