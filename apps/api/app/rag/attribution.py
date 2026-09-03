"""장소별 출처 표시 (TTJ033) — **화면이 «왜 이 장소인가»를 말할 수 있게 한다.**

    from app.rag.attribution import attribute_places
    attribution = attribute_places(verification_result, package, request=request)
    for item in attribution.places:
        ...  # item.reasons / item.sources / item.fetchedAt / item.checkNeeded

`screen-design.md` M1(근거 상세 모달)이 이 모듈의 출력 형태를 그대로 정한다 —
«추천 이유 / 사용 API / 조회일 / 테마 조건 ☑☐ / 확인 필요 / 원본 요약» 여섯 줄이
`PlaceAttribution` 의 필드와 1:1 이다. 화면에 없는 값은 만들지 않았다.

**DB 를 모르는 순수 함수만 있다.** 필요한 값이 이미 `EvidencePlace`(F-R6) 와
`PlaceVerdict`(F-R7) 안에 전부 들어 있어서 조회할 것이 없다 —
`metrics/derive.py` · `opportunities/scoring.py` · `places/completeness.py` ·
`rag/rerank.py` 와 같은 분리 원칙이다.

---

# TTJ033 구현 판단 (2026-09-03)

## 판단 1 — 왜 `verification.py` 도 `evidence.py` 도 아닌 **별도 파일**인가

TTJ032 가 세운 기준(«의존이 한쪽으로만 흐르면 파일을 나눈다»)을 그대로 적용했다.
이 모듈은 `verification.py` 의 결과와 `evidence.py` 의 결과를 **읽기만** 하고, 둘 중
어느 쪽도 이 모듈을 부르지 않는다. 호출 시점도 셋이 전부 다르다:

| 모듈 | 시점 | 묻는 것 |
|---|---|---|
| `evidence.py` (F-R6) | 생성 **전** | 무엇을 줄까 |
| `verification.py` (F-R7) | 생성 **후** | 무엇을 지울까 |
| `attribution.py` (TTJ033) | 검증 **후** | 무엇을 **보여줄까** |

`verification.py` 에 넣으면 «지우는 일»과 «보여주는 일»이 한 파일에서 섞이고,
`evidence.py`(이미 958줄)에 넣으면 생성 전/후 코드가 한 파일에 들어간다.

## 판단 2 — 🚨 `replaced` 항목의 이유는 **대체 장소의 근거**로 만든다

`PlaceVerdict.status == "replaced"` 인 항목은 **LLM 이 고른 장소가 아니다** — 그것이
실재하지 않아 우리가 같은 유형 차순위 후보로 갈아 끼운 것이다(F-R7 4단계). 그런데
슬롯·`index` 는 그대로라, 원래 LLM 이 말한 이름으로 `package.places` 를 뒤져 이유를
만들면 **«존재하지 않는 장소의 근거»를 실재 장소의 추천 이유로 붙이게 된다.** 조용히
틀리는 종류의 오류다(에러가 안 난다).

그래서 `replaced` 는 `package` 를 아예 보지 않고 `verdict.replacement`
(`EvidencePlace`, 근거가 이미 붙어 있다)만 쓴다. 그리고 그 사실을 감추지 않는다 —
`selection="system_replaced"` 와 `selectionNote`(LLM 이 원래 지목했던 이름)로 화면이
«AI 추천»과 «시스템 교체»를 구분할 수 있게 한다.

## 판단 3 — 이유는 **이미 계산된 값만** 문장으로 조립한다 (새 값을 만들지 않는다)

`opportunities/cards.py::build_theme_card` 가 `reason` 을 규칙 기반으로만 만들고
LLM `pitch` 는 별도 컬럼에 보존한 것과 같은 원칙이다. 쓰는 신호는 다섯이고 전부
`EvidencePlace` 에 이미 있다:

| 신호 | 출처 | 왜 «이유» 가 되는가 |
|---|---|---|
| 검증된 테마 태그 | `PLACE_THEME.verified` (F-R3 판단 1) | 요청 테마 충족의 **유일한 근거** |
| `isCentralPlace` | A4 기초지자체 중심 관광지 | 그 지역이 실제로 중심으로 집계한 곳 |
| `isDispersionCandidate` | F-O3 (TTJ021) | 분산 상품의 근거 |
| `rerankScore` + 순위 | F-R5 (TTJ030) | «후보 N곳 중 M위» — 상대적 근거 |
| `dataCompleteness` | TTJ030 계산식 | 근거로 쓸 만한 데이터가 얼마나 있는가 |

**`concentrationRisk` 는 이유에 넣지 않았다.** 지역 단위 지표라 한 패키지의 후보가
**전원 같은 값**을 갖는다(`evidence.py` 판단 4). 장소별 «추천 이유»에 적으면 그
장소가 선택된 근거처럼 보이지만 실제로는 지역 전체의 사실이라, 다른 후보와 이 장소를
가르지 못한다. 대신 A3 근거는 `sources`(«사용 API»)에 그대로 남아 화면에 보인다 —
버리는 게 아니라 **맞는 줄에 놓는 것**이다.

`dataCompleteness` 만은 임계값 없이 **항상** 한 줄로 넣는다. 그래야 테마 태그도
중심도 아닌 장소(실측상 흔하다)도 `reasons` 가 비지 않는다 — `min_length=1` 을
스키마가 아니라 «값이 항상 있어서» 만족시킨다.

## 판단 4 — 출처를 못 찾은 장소는 **표시 목록에 넣지 않는다** (완료 기준의 형태)

완료 기준 «모든 추천 장소에 출처 1개 이상»을 «출처가 0이면 그 장소는 애초에
`PlaceAttribution` 이 되지 못한다»로 구현했다(R1 과 같은 형태). 못 붙은 항목은
버리지 않고 `unattributed` 에 사유와 함께 남는다 — TTJ032 가 제거된 슬롯을 결과에
남긴 것과 같은 이유다(조용히 사라지면 호출자가 모른다).

`EvidencePlace.evidences` 가 이미 `min_length=1` 이므로 **패키지 안에서 찾기만 하면
출처는 반드시 1건 이상**이다. 즉 이 분기는 «검증에 쓴 패키지 ≠ 표시에 넘긴 패키지»
일 때만 걸린다. 실제로 그렇게 될 수 있다 — `verify_generated_places` 는 `package`
없이도 불릴 수 있고(F-R7 원문 모드), 그 결과를 이 함수에 넘기면 `ok` 인데도 근거가
없다. 그래서 방어 분기를 두고 스모크에서 실제로 재현했다.

## 판단 5 — TTJ013 병합 회귀로 인한 중복은 **합치지 않고 드러낸다**

재수집이 TTJ013 병합을 되돌려 `PLACE` 에 같은 장소가 두 행으로 남아 있을 수 있다
(TTJ032 실측, `data-model.md` PLACE 절). 그러면 이름은 같은데 `contentId` 가 다른
장소가 결과에 둘 들어올 수 있다.

여기서 우리가 임의로 접으면 **동일성 판정 규칙이 두 벌**이 된다 —
`verification.py` 는 «TTJ013 이 기록해 둔 결론(`merged_from_ids`)을 읽을 뿐»이라는
원칙을 지키고 있는데, 이름이 같다는 이유로 접는 규칙을 여기서 새로 만들면 그 원칙이
깨진다(그리고 이름이 같은 서로 다른 장소는 실재한다 — `ambiguous_name` 이 그래서
있다). 그래서 `duplicateNames` 로 **사실만 드러낸다.**

한편 집계값 `sourceApis` 는 라벨의 집합이라 중복 행이 있어도 **부풀지 않는다** —
왜곡이 눈에 보이는 자리를 이 하나로 줄인 것이 이번 설계의 몫이다.

## 판단 6 — «확인 필요»는 새로 만들지 않고 `constraints` 를 그대로 옮긴다

`EvidencePlace.constraints`(TTJ031 ⑨)가 이미 R2 원칙대로 조립돼 있다 — «데이터가
없다»를 적는 것이지 «아니다»를 적는 게 아니다. 여기서 다시 만들면 두 벌이 된다.
지금 이 목록은 **모든 장소에 최소 1건**(운영시간·휴무일·연락처 미수집) 붙으므로
«확인 필요 없음» 상태는 현재 데이터로 도달 불가다 — 화면은 이 줄이 항상 있다고
가정해도 된다(그게 사실이다).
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
            못 찾은 장소가 `unattributed` 로 빠진다(판단 4).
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
    `replaced` 면 `verdict.replacement` 다(판단 2). `attribute_places()` 가 그
    분기를 대신 해 준다.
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
        checkNeeded=list(place.constraints),  # 판단 6 — 그대로 옮긴다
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
    """«추천 이유» 문장 목록 — **규칙 기반 조립만** (판단 3).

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
    """이 판정이 가리키는 장소의 **근거**를 찾는다 (판단 2가 여기 산다).

    Returns:
        `(place, rank, failure)`. `rank` 는 근거 패키지 안에서의 순위(없으면 `None`).
    """
    if verdict.status == "replaced":
        # 🚨 판단 2 — 원래 LLM 이 말한 장소의 근거를 쓰면 거짓말이 된다.
        # `package` 를 보지 않고 대체 장소 자신의 근거만 쓴다.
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
    """«AI 추천»과 «시스템 교체»를 화면이 구분할 수 있게 하는 한 줄 (판단 2)."""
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
    """M1 «테마 조건 ☑☐». 요청 테마 ∪ 이 장소가 가진 테마 (판단 6과 같은 R2 원칙)."""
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
    """이름은 같은데 `contentId` 가 다른 장소 (판단 5). 합치지 않고 드러낸다."""
    ids_by_name: dict[str, set[str]] = {}
    for place in places:
        ids_by_name.setdefault(place.name, set()).add(place.contentId)
    return sorted(name for name, ids in ids_by_name.items() if len(ids) > 1)
