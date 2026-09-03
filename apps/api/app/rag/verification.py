"""F-R7 생성 장소 존재 검증 (TTJ032) — **LLM 이 지어낸 장소를 일정에서 걷어낸다.**

    from app.rag.verification import verify_generated_places
    result = verify_generated_places(db, refs, request=request, package=package)
    for verdict in result.kept:
        ...  # verdict.contentId 는 PLACE 에 실재하는 장소다

`evidence.py`(F-R6)와 짝을 이루지만 **호출 시점이 반대**다 — `evidence.py` 는 LLM 을
부르기 **전**에 «무엇을 줄까»를 정하고, 이 파일은 부른 **뒤**에 «무엇을 지울까»를
정한다. 팀원2가 아는 표면은 두 모듈 합쳐 함수 셋뿐이다
(`build_evidence_package` · `get_replacement_candidates` · `verify_generated_places`).

---

# TTJ032 구현 판단 (2026-09-03)

## 판단 1 — 왜 `evidence.py` 가 아니라 별도 파일인가

`backend-structure.md`·`fastapi-backend-build` 스킬은 TTJ031·032 를 둘 다
`evidence.py` 로 적어 뒀지만, 구현해 보니 **의존 방향이 한쪽으로만 흐른다** —
검증은 대체 후보를 얻으려고 `evidence.py` 를 부르고, `evidence.py` 는 검증을 전혀
부르지 않는다. 한 파일에 넣으면 그 사실이 파일 안에서 보이지 않게 되고, 그렇다고
`evidence.py` 에서 이 모듈을 re-export 하면 순환 import 를 아슬아슬하게 피하는
구조가 된다(«바닥에서만 import» 같은 규칙에 기대는 코드는 다음 사람이 줄을 옮기는
순간 깨진다). 그래서 파일을 나누고 문서를 코드에 맞췄다. 부수 효과로
`evidence.py`(이미 900줄 넘음)가 더 커지지 않는다.

## 판단 2 — F-R7 1·2단계 사이에 **병합 이력 조회**를 끼워 넣었다

원문은 `contentId` → 명칭 두 경로뿐이지만, `PLACE.merged_from_ids`(TTJ013 병합으로
흡수된 쪽의 `content_id`)를 보지 않으면 **실재하는 장소를 «없는 장소»로 판정**한다
(`places/models.py` 주석이 TTJ032 앞으로 남겨 둔 경고). 이건 명칭 매칭이 아니라
여전히 `contentId` 로 찾는 것이라 2단계가 아니라 1단계의 연장으로 뒀고, 되찾은 뒤
**대표 `content_id` 로 보정**하므로 상태는 `corrected` 다.

🚨 **실측(2026-09-03, 로컬 DB)에서 이 경로가 지금은 «죽은 분기»임을 확인했고, 그
이유가 더 중요하다** — 병합으로 지워졌어야 할 `2787559`·`3353336` 두 행이 `place`
테이블에 **되살아나 있다**(`created_at` 2026-08-24 = TTJ013 병합 2026-08-19 보다
뒤). TTJ016 스케줄러가 `collect_places` 를 다시 돌리면서 재삽입한 것이고,
`merged_from_ids` 에는 병합 기록이 그대로 남아 있다. 즉 **재수집이 병합을 조용히
되돌린다**(TTJ013 회귀). 지금은 1단계에서 바로 걸려 이 분기가 안 쓰이지만, 그건
«병합 이력을 봤기 때문»이 아니라 «병합이 무효화됐기 때문»이다 — 회귀가 고쳐지면
이 분기가 곧바로 필요해진다. 회귀 자체는 `places/`(TTJ013·016) 소유라 여기서
고치지 않고 사실만 남긴다.

## 판단 3 — 명칭 매칭은 **요청 지역 안에서만**, `contentId` 는 전국

`contentId` 는 전역 유일(`PLACE.content_id` UNIQUE)이라 지역을 좁힐 이유가 없다.
반대로 명칭은 동명 장소가 실재하므로, 지역을 좁히지 않으면 «다른 지역의 같은 이름»
으로 조용히 보정된다 — LLM 이 지어낸 장소를 «찾았다»고 통과시키는 최악의 실패다.
그래서 `request.regionCode` 가 주어지면 명칭 조회를 그 지역으로 한정한다.

후보가 **여럿**이면 임의로 고르지 않고 `ambiguous_name` 으로 제거한다 — 단,
그 여럿이 **TTJ013 이 같은 장소로 판정한 병합 쌍**이면 대표(merged_from_ids 가 있는
쪽)를 고른다. 실측에서 이 예외가 실제로 필요했다: 위 판단 2 의 재삽입 때문에
`신장절공묘역`·`춘천꿈자람어린이공원` 이 `name_normalized` 중복 2쌍으로 남아 있고
(435행 중 유일한 중복), 예외가 없으면 **실재하는 장소 둘이 `ambiguous_name` 으로
거부된다.**

명칭 키는 `places/naming.py::match_keys()` 를 그대로 쓴다(TTJ009 규칙). 새 규칙을
만들지 않는다 — 정규화가 두 벌이 되는 순간 «수집 때는 붙었는데 검증 때는 안 붙는»
장소가 생긴다.

## 판단 4 — 근거 패키지를 주면 «패키지 밖 장소»도 제거한다 (`out_of_evidence`)

F-R7 원문은 «`PLACE` 에 있는가»만 묻지만, R1(«생성에 쓸 수 있는 장소는 근거 패키지가
돌려준 것뿐»)을 지키려면 그것으로 모자란다 — 전국 435곳 중 아무 실재 장소나
`contentId` 를 맞춰 부르면 원문 규칙은 통과한다. `package` 를 넘기면 그 안에 없는
장소는 `out_of_evidence` 로 제거하고, `not_found`(아예 없는 장소)와 **사유를 구분해**
남긴다 — 둘은 원인도 대응도 다르다(전자는 프롬프트가 근거를 벗어난 것, 후자는
환각). `package` 를 안 넘기면 F-R7 원문 그대로 동작한다.

## 판단 5 — 대체는 **유형을 알 때만** 한다

F-R7 4단계는 «같은 유형 차순위 후보»다. 그런데 대체 대상은 존재하지 않는 장소라
되찾을 `PLACE` 행이 없고, 유형의 유일한 출처는 **LLM 이 말한
`GeneratedPlaceRef.category`** 뿐이다(팀원2의 `CourseItem.category` 는 필수 필드라
실제로 늘 온다). 그 값이 없으면 «같은 유형»을 정의할 수 없으므로 아무거나 끼워
넣지 않고 슬롯을 삭제하며 `replacementFailure="category_unknown"` 을 남긴다 — R2
(모르는 것을 아는 것처럼 만들지 않는다). LLM 이 말한 유형이 틀렸을 수는 있지만,
그건 «지어낸 장소 대신 다른 유형의 장소를 몰래 끼워 넣는 것»보다 낫다.

후보 조회는 새로 짜지 않고 `evidence.py::get_replacement_candidates_by_category()`
를 부른다 — F-E1(TTJ045)이 쓰는 것과 **같은 함수**다. 그래서 «같은 지역·같은
유형·`rerankScore` 상위·이미 쓰인 장소 제외» 규칙이 두 군데로 흩어지지 않는다.
(그 함수를 이번에 `get_replacement_candidates` 에서 갈라냈다 — 기존 시그니처·동작은
그대로다.)

## 판단 6 — 2 패스로 나눈다 (대체 후보가 «뒤에 나올 장소»와 겹치면 안 된다)

1 패스로 앞에서부터 처리하면, 3번 슬롯을 대체하면서 5번 슬롯에 이미 있는 장소를
고를 수 있다 — 같은 일정에 같은 장소가 두 번 들어간다. 그래서 ①먼저 전부 판정하고
②살아남은 장소 전체를 제외 목록에 넣은 뒤 대체를 배정한다. 대체끼리도 겹치지
않도록 배정할 때마다 제외 목록에 더한다. 결과는 입력 순서·후보 순위 모두 결정적이다.

## 판단 7 — `LLM_RUN_LOG` 는 **쓰지 않는다** (테이블이 없다, TTJ064 소유)

F-R7 3단계는 «제거하고 `LLM_RUN_LOG` 에 기록»이라고 적혀 있지만 그 테이블은 아직
없다. 여기서 만들면 TTJ064 의 스키마 결정을 미리 못 박게 되므로, 이 모듈은 **아무
것도 저장하지 않고** 구조화된 결과(`PlaceVerificationResult`)만 돌려준다 —
`log_payload()` 가 jsonb 컬럼에 그대로 넣을 모양이다. 영속화는 호출부(또는 TTJ064)
책임이다. TTJ030 이 `RERANK_LOG` 커밋 책임을 문서로 넘긴 것과 같은 방식.

## 판단 8 — «DB 차원 2중 방어»는 아직 **없다** (실측)

F-R7 원문의 두 번째 방어선은 `COURSE_ITEM.place_id` FK 다. 실측 결과 그 테이블은
모델도 마이그레이션도 없다 — `proposals/schema.py::CourseItem`(pydantic 계약)만
있고 `contentId` 를 **문자열로** 들고 있다. 즉 지금 «존재하지 않는 장소가 저장되지
않는다»를 보장하는 것은 **이 함수 하나뿐**이다. 팀원2가 `COURSE_ITEM` 을 만들 때
`place_id` 를 `place.id` FK 로 잡아야 원문의 2중 방어가 성립한다(우리가 만들 수
없다 — 팀원2 소유 테이블).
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
            명칭 매칭의 지역 한정에도 쓰인다(판단 3).
        package: LLM 에게 실제로 준 근거 패키지. 주면 **패키지 밖 장소도 제거**한다
            (판단 4). 안 주면 F-R7 원문 그대로 «`PLACE` 존재»만 본다.
        replace: `False` 면 제거만 하고 대체하지 않는다(대체 후보 조회가 검색을
            다시 돌리므로, 미리보기처럼 비용을 아껴야 하는 경로용).

    Returns:
        `PlaceVerificationResult` — 입력 순서 그대로의 판정 목록. 제거된 항목도
        빠지지 않고 남는다(어느 슬롯이 왜 비었는지 호출자가 알아야 한다).
        **아무것도 저장하지 않는다** (판단 7).
    """
    region_id = _region_id(db, request)
    allowed = (
        {p.contentId for p in package.places} if package is not None else None
    )

    # --- 1 패스: 존재 판정 ------------------------------------------------
    verdicts: list[PlaceVerdict] = []
    for index, ref in enumerate(places):
        verdicts.append(_judge(db, index, ref, region_id=region_id, allowed=allowed))

    # --- 2 패스: 빈 슬롯 대체 (판단 6) -------------------------------------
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
    # 1단계 — contentId 정확 일치. 전역 유일이라 지역을 좁히지 않는다 (판단 3).
    if content_id:
        found = db.scalar(select(Place).where(Place.content_id == content_id))
        if found is not None:
            return found, "content_id", None

        # 1-b단계 — 병합으로 사라진 옛 contentId (판단 2). GIN 인덱스가 걸려 있다.
        merged = db.scalars(
            select(Place).where(Place.merged_from_ids.contains([content_id]))
        ).all()
        if len(merged) == 1:
            return merged[0], "merged_content_id", None
        if len(merged) > 1:
            # 같은 옛 ID가 여러 대표에 기록됐다 = 병합 이력이 깨진 상태다.
            logger.warning("병합 이력이 여러 장소에 중복 기록됨: content_id=%s", content_id)
            return None, None, "ambiguous_name"

    # 2단계 — 명칭 완전 일치. 요청 지역 안에서만 본다 (판단 3).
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
    """동명 후보들이 **TTJ013 이 같은 장소로 판정한 병합 쌍**이면 대표를 고른다 (판단 3).

    판정 근거는 «대표의 `merged_from_ids` 가 나머지 후보의 `content_id` 를 전부
    담고 있는가»다 — 우리가 새로 동일성을 판단하는 게 아니라 TTJ013 이 이미 기록해
    둔 결론을 읽을 뿐이다. 아니면 `None`(→ `ambiguous_name`).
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

    # 판단 4 — PLACE 에는 있지만 근거 패키지 밖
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
    """제거된 슬롯을 «같은 유형 차순위 후보»로 대체한다 (F-R7 4단계, 판단 5·6).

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

    # 살아남은 장소 전체를 먼저 제외 목록에 넣는다 — 뒤 슬롯과 겹치지 않게 (판단 6).
    used: set[str] = {v.contentId for v in verdicts if v.contentId}

    # 유형별 필요 수만큼 한 번에 뽑는다. 유형은 **LLM 이 말한 것**뿐이다 (판단 5) —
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
