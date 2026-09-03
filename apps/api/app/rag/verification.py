"""F-R7 생성 장소 존재 검증 — **LLM 이 지어낸 장소를 일정에서 걷어낸다.**

    from app.rag.verification import verify_generated_places
    result = verify_generated_places(db, refs, request=request, package=package)
    for verdict in result.kept:
        ...  # verdict.contentId 는 PLACE 에 실재하는 장소다

`evidence.py`(F-R6)와 짝이지만 **호출 시점이 반대**다 — 그쪽은 LLM 을 부르기 **전**에
«무엇을 줄까»를 정하고, 여기는 부른 **뒤**에 «무엇을 지울까»를 정한다. 의존도 한쪽으로만
흐른다(검증 → 조립). 팀원2가 아는 표면은 두 모듈 합쳐 함수 셋이다.

판정 순서: `contentId` → 병합 이력(`PLACE.merged_from_ids`) → 요청 지역 안에서 명칭
일치. 못 찾으면 제거하고, 유형(`category`)을 알면 같은 유형 차순위 후보로 대체한다.
근거 패키지를 함께 주면 «패키지 밖 장소»도 제거한다(`out_of_evidence`).

**아무것도 저장하지 않는다** — `LLM_RUN_LOG` 는 TTJ064 소유라 여기서 만들지 않고,
`log_payload()` 가 그 jsonb 컬럼에 그대로 넣을 모양을 준다. 판단 근거와 실측은
`docs/spec/functional-spec.md` F-R7 절.
"""

from __future__ import annotations

import logging
import uuid as uuid_mod
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.places.models import Place
from app.places.naming import match_keys
from app.rag.evidence import api_category, get_replacement_candidates_by_category
from app.rag.schema import (
    EvidencePackage,
    EvidenceRequest,
    GeneratedPlaceRef,
    PlaceVerdict,
    PlaceVerificationResult,
)
from app.regions.models import Region

logger = logging.getLogger(__name__)

__all__ = ["verify_generated_places", "resolve_place"]


# ---------------------------------------------------------------------------
# 계약 (팀원2가 부르는 것)
# ---------------------------------------------------------------------------


def verify_generated_places(
    db: Session,
    places: Sequence[GeneratedPlaceRef],
    *,
    request: EvidenceRequest | None = None,
    package: EvidencePackage | None = None,
    replace: bool = True,
) -> PlaceVerificationResult:
    """LLM 이 생성한 장소들이 **실재하는지** 검증하고, 없는 것은 제거·대체한다 (F-R7).

    Args:
        places: LLM 응답에서 뽑은 장소 참조. 순서가 곧 일정 순서다.
        request: 대체 후보를 찾을 때 쓰는 원래 검색 조건(지역·필수 조건).
            **없으면 대체를 하지 않는다**(`replacementFailure="no_request"`) —
            지역을 모르면 «같은 지역 차순위 후보»가 성립하지 않는다.
            명칭 매칭을 그 지역으로 한정하는 데도 쓰인다.
        package: LLM 에게 실제로 준 근거 패키지. 주면 **패키지 밖 장소도 제거**한다
            안 주면 F-R7 원문 그대로 «`PLACE` 존재»만 본다.
        replace: `False` 면 제거만 하고 대체하지 않는다(대체 후보 조회가 검색을
            다시 돌리므로, 미리보기처럼 비용을 아껴야 하는 경로용).

    Returns:
        `PlaceVerificationResult` — 입력 순서 그대로의 판정 목록. 제거된 항목도
        빠지지 않고 남는다(어느 슬롯이 왜 비었는지 호출자가 알아야 한다).
        **아무것도 저장하지 않는다.**
    """
    region_id = _region_id(db, request)
    allowed = (
        {p.contentId for p in package.places} if package is not None else None
    )

    # --- 1 패스: 존재 판정 ------------------------------------------------
    verdicts: list[PlaceVerdict] = []
    for index, ref in enumerate(places):
        verdicts.append(_judge(db, index, ref, region_id=region_id, allowed=allowed))

    # --- 2 패스: 빈 슬롯 대체 -----------------------------------------------
    _assign_replacements(db, verdicts, places, request=request, replace=replace)

    result = PlaceVerificationResult(verdicts=verdicts)
    counts = result.counts()
    if counts["removed"] or counts["replaced"] or counts["corrected"]:
        logger.info("F-R7 장소 존재 검증: %s", counts)
    return result


def resolve_place(
    db: Session,
    *,
    content_id: str | None,
    name: str = "",
    region_id: uuid_mod.UUID | None = None,
) -> tuple[Place | None, str | None, str | None]:
    """F-R7 1~2단계 — `PLACE` 를 되찾는다. 단독으로도 쓸 수 있게 공개해 둔다.

    Returns:
        `(place, matched_by, failure)`.
        `place` 가 `None` 이면 `failure` 는 `"not_found"` 또는 `"ambiguous_name"`.
    """
    # 1단계 — contentId 정확 일치. 전역 유일이라 지역을 좁히지 않는다.
    if content_id:
        found = db.scalar(select(Place).where(Place.content_id == content_id))
        if found is not None:
            return found, "content_id", None

        # 1-b단계 — 병합으로 사라진 옛 contentId. GIN 인덱스가 걸려 있다.
        merged = db.scalars(
            select(Place).where(Place.merged_from_ids.contains([content_id]))
        ).all()
        if len(merged) == 1:
            return merged[0], "merged_content_id", None
        if len(merged) > 1:
            # 같은 옛 ID가 여러 대표에 기록됐다 = 병합 이력이 깨진 상태다.
            logger.warning("병합 이력이 여러 장소에 중복 기록됨: content_id=%s", content_id)
            return None, None, "ambiguous_name"

    # 2단계 — 명칭 완전 일치. 지역을 안 좁히면 «다른 지역의 같은 이름»으로 조용히
    # 보정돼, 지어낸 장소를 «찾았다»고 통과시킨다.
    keys = [k for k in match_keys(name) if k]
    if not keys:
        return None, None, "not_found"

    stmt = select(Place).where(Place.name_normalized.in_(keys))
    if region_id is not None:
        stmt = stmt.where(Place.region_id == region_id)
    candidates = list(db.scalars(stmt).all())

    if not candidates:
        return None, None, "not_found"
    if len(candidates) == 1:
        return candidates[0], "name_normalized", None

    canonical = _canonical_of_merged_group(candidates)
    if canonical is not None:
        return canonical, "name_normalized", None

    logger.warning(
        "명칭이 서로 다른 장소 %d곳에 걸려 제거: name=%r keys=%s",
        len(candidates), name, keys,
    )
    return None, None, "ambiguous_name"


# ---------------------------------------------------------------------------
# 내부
# ---------------------------------------------------------------------------


def _region_id(db: Session, request: EvidenceRequest | None) -> uuid_mod.UUID | None:
    if request is None:
        return None
    return db.scalar(select(Region.id).where(Region.ldong_code == request.regionCode))


def _canonical_of_merged_group(candidates: list[Place]) -> Place | None:
    """동명 후보들이 이미 병합 판정된 같은 장소면 대표를 고른다. 아니면 `None`.

    근거는 «대표의 `merged_from_ids` 가 나머지 후보의 `content_id` 를 전부 담고
    있는가»다 — 동일성을 여기서 새로 판단하지 않고 기록된 결론만 읽는다.
    """
    with_history = [p for p in candidates if p.merged_from_ids]
    if len(with_history) != 1:
        return None
    canonical = with_history[0]
    merged = {str(x) for x in (canonical.merged_from_ids or [])}
    others = {p.content_id for p in candidates if p.id != canonical.id}
    return canonical if others and others <= merged else None


def _judge(
    db: Session,
    index: int,
    ref: GeneratedPlaceRef,
    *,
    region_id: uuid_mod.UUID | None,
    allowed: set[str] | None,
) -> PlaceVerdict:
    base = dict(
        index=index,
        slotKey=ref.slotKey,
        inputContentId=ref.contentId,
        inputName=ref.name,
    )

    place, matched_by, failure = resolve_place(
        db, content_id=ref.contentId, name=ref.name, region_id=region_id
    )
    if place is None:
        return PlaceVerdict(
            **base,
            status="removed",
            removalReason=failure or "not_found",
            note=(
                "명칭이 여러 장소에 걸려 임의로 고르지 않았다"
                if failure == "ambiguous_name"
                else "PLACE 에 존재하지 않는 장소"
            ),
        )

    # PLACE 에는 있지만 근거 패키지 밖 — «환각»과 사유를 구분해 남긴다
    if allowed is not None and place.content_id not in allowed:
        return PlaceVerdict(
            **base,
            status="removed",
            removalReason="out_of_evidence",
            note=(
                f"실재하는 장소이지만 이 요청의 근거 패키지에 없다 "
                f"(contentId={place.content_id})"
            ),
        )

    category = api_category(place)
    corrected = matched_by != "content_id" or ref.contentId != place.content_id
    return PlaceVerdict(
        **base,
        status="corrected" if corrected else "ok",
        contentId=place.content_id,
        name=place.name,
        category=category,
        matchedBy=matched_by,
        note=(
            f"contentId 보정: {ref.contentId!r} → {place.content_id!r} ({matched_by})"
            if corrected
            else None
        ),
    )


def _assign_replacements(
    db: Session,
    verdicts: list[PlaceVerdict],
    places: Sequence[GeneratedPlaceRef],
    *,
    request: EvidenceRequest | None,
    replace: bool,
) -> None:
    """제거된 슬롯을 «같은 유형 차순위 후보»로 대체한다 (F-R7 4단계).

    `verdicts` 를 **제자리에서** 고친다. 유형별로 한 번씩만 후보를 조회한다 —
    후보 조회 1회가 검색 파이프라인 전체(F-R3~F-R6)를 다시 돌리므로 슬롯마다
    부르면 그만큼 비싸진다.
    """
    holes = [v for v in verdicts if v.status == "removed"]
    if not holes:
        return

    if not replace:
        for verdict in holes:
            verdict.replacementFailure = "disabled"
        return
    if request is None:
        for verdict in holes:
            verdict.replacementFailure = "no_request"
        return

    # 살아남은 장소 전체를 먼저 제외 목록에 넣는다 — 뒤 슬롯과 겹치지 않게.
    used: set[str] = {v.contentId for v in verdicts if v.contentId}

    # 유형별 필요 수만큼 한 번에 뽑는다. 유형은 **LLM 이 말한 것**뿐이다 —
    # 제거된 항목엔 되찾은 `PLACE` 가 없으므로 `PlaceVerdict.category`(확정된 유형)가
    # 비어 있다. 그래서 입력 참조를 그대로 다시 본다.
    wanted: dict[int, str | None] = {
        v.index: places[v.index].category for v in holes if 0 <= v.index < len(places)
    }

    need: dict[str, int] = {}
    for verdict in holes:
        original = wanted.get(verdict.index)
        if original is None:
            verdict.replacementFailure = "category_unknown"
            continue
        need[original] = need.get(original, 0) + 1

    pools: dict[str, list] = {}
    for category, count in need.items():
        pools[category] = get_replacement_candidates_by_category(
            db, category, request, exclude=used, limit=count
        )

    for verdict in holes:
        if verdict.replacementFailure is not None:
            continue
        category = wanted.get(verdict.index)
        pool = pools.get(category or "", [])
        candidate = next((c for c in pool if c.contentId not in used), None)
        if candidate is None:
            verdict.replacementFailure = "no_candidate"
            verdict.note = (
                (verdict.note or "") + f" / 같은 유형('{category}') 대체 후보 없음"
            ).strip(" /")
            continue

        used.add(candidate.contentId)
        verdict.status = "replaced"
        verdict.contentId = candidate.contentId
        verdict.name = candidate.name
        verdict.category = candidate.category
        verdict.replacement = candidate
        verdict.note = (
            (verdict.note or "")
            + f" / 같은 유형('{category}') 차순위 후보로 대체: {candidate.name}"
        ).strip(" /")
