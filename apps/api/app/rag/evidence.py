"""근거 패키지 조립 — **팀원1↔팀원2의 유일한 창구** (`functional-spec.md` F-R6, TTJ031).

팀원2는 이 파일의 함수만 부른다. 청킹·임베딩·검색·리랭킹은 몰라도 된다.

    from app.rag.evidence import build_evidence_package
    package = build_evidence_package(db, EvidenceRequest(regionCode="46720", barrierFree=True))

**구현보다 시그니처가 먼저다** (`checklist-team1.md` 3장). 실검색(P6)이 끝나기 전에도
팀원2가 TTJ034~042 를 끝까지 만들 수 있도록, 아래 `build_mock_evidence_package` 가
같은 타입의 진짜같은 데이터를 돌려준다. 팀원2는 처음부터 `build_evidence_package` 를
호출하면 되고, P6 완료 시 **호출부 수정 없이** 실데이터로 바뀐다.

왜 이 경계가 중요한가: 팀원2가 공공API나 `PLACE` 테이블을 직접 만지기 시작하면
"LLM 생성 장소 금지"(TTJ032, TTJ058)를 보장할 수 없다. 생성에 쓸 수 있는 장소는
**이 함수가 돌려준 것뿐**이라는 규칙이 곧 심사기준 '데이터 활용 적절성'의 근거다.

---

# TTJ031 구현 판단 (2026-09-02)

## 판단 1 — `RERANK_LOG` 커밋 책임은 **이 파일**이 진다 (별도 세션 즉시 커밋)

TTJ030이 남긴 Warning(아래 `build_evidence_package` docstring)이 요구한 결정이다.
두 선택지 중 «호출부(팀원2)가 커밋»은 채택하지 않았다 — 팀원2가 이 함수를 부르는
자리는 `POST /api/proposals` 핸들러이고, 그 트랜잭션에는 아직 확정되지 않은 도메인
쓰기(PROPOSAL·COURSE_ITEM …)가 함께 들어 있다. 그 세션을 우리가 커밋하면 **읽기
함수 하나가 남의 반쯤 만들어진 기획을 확정**시킨다. 반대로 커밋을 안 하고 놔두면
TTJ030이 경고한 대로 세션이 닫힐 때 로그가 **에러 없이** 사라진다.

그래서 `rerank(..., persist_log=False)`로 부르고, 로그 행은 `SessionLocal()`로 연
**독립 세션에서 즉시 커밋**한다(`_persist_rerank_log`). 감사 로그의 성질과도 맞는다
— 바깥 요청이 나중에 실패해 롤백돼도 «그때 이 순서로 리랭킹이 실제로 일어났다»는
사실 자체는 남아야 한다(TTJ061 입력). 로그 쓰기가 실패해도 패키지 조립은 계속한다
(로그는 부가 기능이고, 여기서 예외를 올리면 근거 없는 생성이 아니라 «생성 불가»가
된다).

## 판단 2 — `EvidencePlace.category` 는 `PLACE.category` 가 아니라 `content_type_id` 로 만든다

TTJ030이 실측한 어휘 불일치(`REQUEST_CATEGORY_TO_PLACE`)의 **반대 방향**이다.
계약 타입 `PlaceCategory`(관광지·문화시설·축제공연행사·숙박·음식점·레포츠·쇼핑)에
`PLACE.category` 실측값(관광지·음식·체험·숙박)을 그대로 넣으면 «음식»·«체험»이
**pydantic 검증에서 터진다** — 즉 조용한 오류가 아니라 요청 전체가 죽는다.

`PLACE.category`(4종)를 되돌리면 정보가 손실된다 — `collect_places.py`가
`contenttypeid` 12·14 를 **둘 다** «관광지»로 접었기 때문에 «문화시설»(14, 실측
35행)을 복원할 방법이 없어진다. 그래서 **원본 보존 컬럼 `PLACE.content_type_id`**
(12/14/28/32/39)로 되돌린다 — TTJ009가 그 컬럼에 "원본 보존"이라고 적어 둔 이유가
여기서 실제로 쓰인다. `PLACE.category` 기준 역매핑은 폴백으로만 남긴다.

## 판단 3 — 좌표를 못 쓰는 장소는 패키지에서 뺀다 (계약이 «좌표 없음»을 표현하지 못한다)

`EvidencePlace.lat`/`lng` 는 **필수 float** 이라 «좌표 없음»을 표현할 자리가 없다.
그런데 A1 원본에는 지리적으로 불가능한 좌표가 실재한다(춘천 의암수력발전소,
남중국해 — TTJ030 실측). 원본을 그대로 실으면 지도·이동거리·코스 순서가 전부
망가지고, 값을 고치면 R2 위반이다. 셋 중 유일하게 남는 선택이 **그 장소를 빼는
것**이다(현재 435행 중 1행). 계약을 `float | None` 으로 바꾸는 게 옳은 장기 해법이지만
`schema.py` 는 팀원2와의 계약이라 단독으로 바꾸지 않는다 — 사실만 남긴다.

## 판단 4 — `concentrationRisk` 는 후보 전원이 같은 값이다 (그게 맞다, 그리고 F-P2에 함의가 있다)

`concentration_risk`(F-D4)는 `METRIC_SNAPSHOT`에 **지역 단위로만** 저장된다
(TTJ008 설계결정 2 → TTJ021 결정 1에서 이미 확인). 그리고 `regionCode`는 F-R3
필수 필터라 **한 패키지의 후보는 전원 같은 지역**이다 — 따라서 전원이 같은 값을
갖는 게 데이터 정의상 맞다.

**함의**: F-P2의 «방문 분산형은 집중률 상위 장소를 1곳 이하로 제한» 규칙은 이 값
하나로는 장소를 가릴 수 없다(전원 동률이라 «상위»가 정의되지 않는다). 장소 단위
구분이 필요하면 `isCentralPlace`(A4 중심 여부)·`isDispersionCandidate`(F-O3 결과)를
쓰는 게 맞다 — 그 둘은 실제로 장소마다 갈린다. 팀원2에게 넘기는 사실이다.
값이 없으면(곡성처럼 A3 미수집) `None` 이고 **0으로 치환하지 않는다**(R4).

## 판단 5 — `fetch_failed` 는 이 경로에서 발생하지 않는다 (실측)

`EvidenceUnavailable.reason` 셋 중 `fetch_failed` 를 낼 자리가 없다. 이 함수는
공공API를 한 번도 부르지 않고(전부 이미 적재된 `PLACE_CHUNK`·`PLACE`·
`METRIC_SNAPSHOT` 조회다), 유일한 외부 호출인 쿼리 임베딩은 실패해도 예외가 아니라
«벡터 채널 없음»으로 흡수된다(`search.py::_embed_query`). TTJ019가 F-O1에서
`fetch_failed` 차단 조건이 «결코 발동하지 않는 죽은 코드»임을 발견한 것과 같은
구조다 — 없는 분기를 만들어 두지 않고 사실을 기록한다. 값은 계약에 그대로 남긴다
(TTJ032·팀원2 경로에서 쓰일 수 있다).

## 판단 6 — «지역 없음»과 «지역 미수집»은 둘 다 `region_not_collected` 다

TTJ028이 구분을 이 함수에 넘겼다(`search.py` 판단 4). 그런데 계약의 `reason` 은
세 값뿐이라 «없는 코드»에 줄 값이 따로 없고, 사용자 입장에서 둘은 같은 결과다 —
«그 지역으로는 만들 수 없다». 그래서 `reason` 은 같게 두고 **`message` 로 가른다**
(오타인지 미수집인지는 운영자가 알아야 하므로 문구에 남긴다). 판정은 셋을 순서대로
본다: ①`REGION` 행 존재 ②`is_place_collected()`(TTJ014가 정한 노출 범위)
③그 지역 `PLACE_CHUNK` 실재. 조건 충족 후보가 0이면 그때가 `no_match` 다.
"""

from __future__ import annotations

import logging
import math
import re
import uuid as uuid_mod
from collections.abc import Iterable
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.metrics.derive import MT_CONCENTRATION_RISK
from app.metrics.service import is_place_collected, latest_snapshot
from app.opportunities.service import get_dispersion_opportunities
from app.places.matching import usable_coords
from app.places.models import Place, PlaceHub, PlaceTheme
from app.rag.models import PlaceChunk
from app.rag.schema import (
    EvidencePackage,
    EvidencePlace,
    EvidenceRequest,
    EvidenceUnavailable,
)
from app.rag.search import (
    THEME_BARRIER_FREE,
    THEME_PET_ALLOWED,
    RerankedMatch,
    apply_hard_filters,
    build_rerank_log_row,
    hybrid_search,
    rerank,
    rerank_weights,
)
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.evidence_schema import Evidence

logger = logging.getLogger(__name__)

__all__ = [
    "api_category",
    "build_evidence_package",
    "get_replacement_candidates",
    "get_replacement_candidates_by_category",
    "build_mock_evidence_package",
]


# ---------------------------------------------------------------------------
# 어휘 대응표
# ---------------------------------------------------------------------------

# 판단 2 — A1 `contenttypeid` → 계약 어휘(`schema.py::PlaceCategory`).
# `collect_places.py::CATEGORY_BY_CONTENT_TYPE` 의 역방향이되, 12·14 를 갈라
# «문화시설»을 되살린다(`PLACE.category` 만 보면 둘 다 «관광지»로 접혀 있다).
CATEGORY_BY_CONTENT_TYPE: dict[str, str] = {
    "12": "관광지",
    "14": "문화시설",
    "28": "레포츠",
    "32": "숙박",
    "39": "음식점",
}

# 폴백 — `content_type_id` 가 위 표에 없는 값일 때만 쓴다(적재 정책이 바뀌었다는 뜻).
CATEGORY_BY_PLACE_CATEGORY: dict[str, str] = {
    "관광지": "관광지",
    "체험": "레포츠",
    "숙박": "숙박",
    "음식": "음식점",
}

# `PLACE_CHUNK.source_api`("A6:areaBasedList2") 앞자리 → 사람이 읽는 출처명.
# `api-contract.md` 0장 Evidence 예시의 어휘를 따른다(포털 정식명칭이 아니라 짧은 이름).
API_LABEL: dict[str, str] = {
    "A1": "국문 관광정보",
    "A3": "관광지 집중률 예측",
    "A4": "기초지자체 중심 관광지",
    "A5": "관광지별 연관 관광지",
    "A6": "무장애 여행 정보",
    "A7": "고캠핑",
    "A8": "두루누비 걷기여행",
    "A9": "관광사진",
    "A11": "웰니스 관광정보",
    "A12": "관광공모전 수상작",
    "A16": "반려동물 동반여행 서비스",
}

SUMMARY_MAX_CHARS = 200  # `EvidencePlace.summary` 의 계약 상한과 같다

# 운영시간·휴무일·연락처는 우리가 **한 번도 수집한 적이 없다** — `detailIntro2` 를
# 부르지 않고(TTJ026은 `detailCommon2` 만 부른다), `PLACE.tel` 은 435행 전량 빈 값이다
# (TTJ030 실측). 그래서 이 확인사항은 지금 모든 장소에 붙는다 — 균일하지만 사실이다.
CONSTRAINT_OPERATION = "운영시간·휴무일·연락처 미확인 — 담당자 확인 필요"


# ---------------------------------------------------------------------------
# 계약 (팀원2가 부르는 것)
# ---------------------------------------------------------------------------


def build_evidence_package(
    db: Session,
    request: EvidenceRequest,
) -> EvidencePackage | EvidenceUnavailable:
    """조건에 맞는 장소를 찾아 근거 패키지로 조립한다. **상품 생성의 유일한 입력.**

    처리 순서 (`functional-spec.md` F-R3 → F-R4 → F-R5 → F-R6):

    1. **필수 조건으로 후보 제한** — 지역·반려동물·무장애·언어를 SQL `WHERE` 로 배제.
       위반 장소는 결과에 절대 포함되지 않는다 (TTJ028 완료 조건)
    2. **하이브리드 검색** — 키워드(FTS) + 벡터 유사도를 RRF 결합 (F-R4)
    3. **리랭킹** — 조건적합도·테마적합도·연결성·데이터충족도 가중합 (F-R5)
    4. **패키지 조립** — 같은 장소의 여러 청크는 요약 병합, 토큰 예산 초과 시
       `rerankScore` 하위부터 제거 (F-R6)

    Returns:
        `EvidencePackage` — 후보가 1건 이상일 때.
        `EvidenceUnavailable` — 후보가 0건일 때. **빈 패키지를 주지 않는다** —
        빈 패키지를 받은 LLM은 장소를 지어내기 때문이다.

    Note:
        호출자는 반환 타입을 **반드시 분기**해야 한다. `EvidenceUnavailable` 을
        받으면 생성을 중단하고 사용자에게 조건 완화를 안내한다 (F-P1 `unresolvedFields` 와 별개).

    Warning:
        ⚠️ **3단계(`search.py::rerank`)가 `RERANK_LOG` 행을 `db.add()`+`db.flush()`
        까지만 하고 커밋하지 않는다** — 요청 하나의 트랜잭션 경계를 그 함수가 임의로
        끊지 않기 위해서다. 이 함수는 읽기 전용 흐름이라 **호출부가 아무것도 커밋하지
        않으면 세션이 닫힐 때 그 로그가 조용히 롤백된다** — 에러도 안 난다. 그러면
        F-R5 완료 조건("결과 순서와 각 항목 점수를 평가 로그로 저장", TTJ061 입력)이
        실질적으로 무효가 된다. 이 함수를 구현할 때(TTJ031) **로그 커밋 책임을 어디에
        둘지 반드시 정할 것** — 호출부가 커밋하게 하거나, 감사 로그이므로 별도 세션에
        서 독립 커밋하거나 둘 중 하나다.

        → **[2026-09-02 TTJ031 결정] 후자.** 이 함수가 `persist_log=False` 로 부르고
        `_persist_rerank_log()` 가 독립 세션에서 즉시 커밋한다. 근거는 모듈
        docstring 판단 1. **호출자(팀원2)는 로그를 위해 아무것도 커밋할 필요가 없다.**
    """
    region = db.scalar(select(Region).where(Region.ldong_code == request.regionCode))
    if region is None:
        return EvidenceUnavailable(
            reason="region_not_collected",
            message=(
                f"지역 코드 '{request.regionCode}' 는 지역 마스터에 없습니다. "
                "법정동 시군구 5자리인지 확인해 주세요."
            ),
            unmetConditions=["regionCode"],
        )
    if not is_place_collected(request.regionCode):
        return EvidenceUnavailable(
            reason="region_not_collected",
            message=(
                f"'{region.sigungu_name}' 은 아직 관광지 데이터 수집 대상이 아닙니다. "
                "수집된 지역을 선택해 주세요."
            ),
            unmetConditions=["regionCode"],
        )

    region_chunks = db.scalar(
        select(func.count())
        .select_from(PlaceChunk)
        .where(PlaceChunk.region_id == region.id, PlaceChunk.deleted_at.is_(None))
    )
    if not region_chunks:
        return EvidenceUnavailable(
            reason="region_not_collected",
            message=(
                f"'{region.sigungu_name}' 의 관광정보 청크가 아직 만들어지지 않았습니다 "
                "(`python -m app.rag.collect_chunks` 필요)."
            ),
            unmetConditions=["regionCode"],
        )

    # 1~2단계 — 필수 필터(F-R3) 위에 하이브리드 검색(F-R4).
    # top_k 를 요청 크기에 맞춰 넓힌다: `limit` 이 채널당 K 보다 크면 상류에서 이미
    # 후보가 모자라 하류(F-E1 같은 카테고리 후보)가 굶는다.
    top_k = max(settings.HYBRID_SEARCH_TOP_K, request.limit)
    matches = hybrid_search(db, request, top_k=top_k)
    if not matches:
        return _no_match(db, request)

    # 3단계 — 리랭킹(F-R5). 로그는 우리가 독립 세션에서 커밋한다(판단 1).
    ranked = rerank(db, request, matches, persist_log=False)
    _persist_rerank_log(request, ranked, candidate_count=len(matches))
    if not ranked:
        return _no_match(db, request)

    # 4단계 — 패키지 조립(F-R6)
    places = _assemble_places(db, region, request, ranked)
    if not places:
        return _no_match(db, request)

    total_candidates = _count_candidate_places(db, request)
    selected, estimated = _apply_token_budget(places[: request.limit], request.tokenBudget)

    return EvidencePackage(
        places=selected,
        evidenceIds=[e.evidenceId for p in selected for e in p.evidences],
        totalCandidates=max(total_candidates, len(selected)),
        truncated=total_candidates > len(selected),
        estimatedTokens=estimated,
    )


def get_replacement_candidates(
    db: Session,
    place_id: str,
    request: EvidenceRequest,
    limit: int = 5,
) -> list[EvidencePlace]:
    """코스 편집 시 교체 후보를 돌려준다 (`functional-spec.md` F-E1, TTJ045).

    규칙은 F-E1 그대로다 — **같은 `category`** 의 장소만, 같은 지역,
    `rerankScore` 상위 `limit` 개, 현재 코스에 이미 있는 장소는 제외
    (`request.excludePlaceIds`).

    교체 후보에도 근거·확인사항이 붙는다 (TTJ045 완료 조건) — 그래서 반환 타입이
    `EvidencePlace` 다. 교체했더니 근거가 사라지는 일이 없어야 한다.

    Args:
        place_id: 교체 대상 장소. 이 장소의 `category` 가 후보의 조건이 된다.
            **`contentId` 와 내부 UUID 를 둘 다 받는다** — 계약이 어느 쪽인지 명시한
            적이 없고(`build_mock_evidence_package` 는 `contentId` 로 비교하지만
            `COURSE_ITEM.place_id` 는 UUID다), 둘 중 하나만 받으면 다른 쪽을 넘겼을 때
            «조용히 빈 목록»이 된다.

    Returns:
        빈 목록 — 대상 장소를 못 찾았거나, 같은 유형의 대체 후보가 없을 때.
        `EvidenceUnavailable` 을 돌려주지 않는다: 교체 후보 0건은 «생성 중단» 사유가
        아니라 «지금 코스를 그대로 두라»는 정상 결과다.
    """
    target = _find_place(db, place_id)
    if target is None:
        logger.warning("교체 대상 장소를 찾을 수 없음: %s", place_id)
        return []

    return get_replacement_candidates_by_category(
        db,
        api_category(target),
        request,
        exclude={target.content_id, str(target.id)},
        limit=limit,
    )


def get_replacement_candidates_by_category(
    db: Session,
    category: str | None,
    request: EvidenceRequest,
    *,
    exclude: Iterable[str] = (),
    limit: int = 5,
) -> list[EvidencePlace]:
    """«같은 유형» 차순위 후보 — **F-E1(TTJ045)과 F-R7 4단계(TTJ032)의 공용 구현**.

    `get_replacement_candidates` 는 «교체 대상 장소»의 `PLACE` 행에서 유형을 얻지만,
    F-R7 이 대체하는 것은 **존재하지 않는 장소**라 되찾을 행 자체가 없다 — 그래서
    두 경로의 공통분모인 «유형 + 제외 목록»만 받는 이 함수를 갈라 뒀다. 규칙(같은
    지역·같은 유형·`rerankScore` 상위·이미 쓰인 장소 제외)은 한 곳에만 있다.

    Args:
        category: 계약 어휘(`schema.py::PlaceCategory`). `None` 이면 **빈 목록** —
            «같은 유형»을 정의할 수 없을 때 아무 장소나 끼워 넣지 않는다(R2).
        exclude: `contentId` 또는 내부 UUID. `request.excludePlaceIds` 와 합쳐진다.
    """
    if category is None:
        return []

    exclude_set = {*request.excludePlaceIds, *exclude}

    # 같은 유형만 남길 것이므로 넉넉히 뽑아 온다. 토큰 예산은 여기서 의미가 없다 —
    # 교체 후보는 «프롬프트에 통째로 실리는 패키지»가 아니라 화면에 뿌리는 목록이라,
    # 예산으로 잘리면 같은 유형 후보가 잘려 나가 F-E1 규칙 자체를 못 지킨다.
    probe = request.model_copy(
        update={
            "limit": min(100, max(limit * 8, 40)),
            "tokenBudget": max(request.tokenBudget * 4, 32_000),
            "excludePlaceIds": sorted(exclude_set),
            # 같은 유형을 리랭킹 조건적합도에도 반영해 상위로 끌어올린다(배제는 아니다)
            "categories": [category],
        }
    )
    package = build_evidence_package(db, probe)
    if isinstance(package, EvidenceUnavailable):
        return []

    return [
        p for p in package.places if p.category == category and p.contentId not in exclude_set
    ][:limit]


# ---------------------------------------------------------------------------
# 내부 — 조립
# ---------------------------------------------------------------------------


def _find_place(db: Session, place_id: str) -> Place | None:
    """`contentId` 우선, 그다음 내부 UUID 로 `PLACE` 를 찾는다."""
    found = db.scalar(select(Place).where(Place.content_id == place_id))
    if found is not None:
        return found
    try:
        as_uuid = uuid_mod.UUID(place_id)
    except (ValueError, AttributeError, TypeError):
        return None
    return db.scalar(select(Place).where(Place.id == as_uuid))


def api_category(place: Place) -> str | None:
    """`PLACE` → 계약 어휘(`PlaceCategory`) (판단 2)."""
    mapped = CATEGORY_BY_CONTENT_TYPE.get(place.content_type_id)
    if mapped:
        return mapped
    fallback = CATEGORY_BY_PLACE_CATEGORY.get(place.category)
    if fallback is None:
        logger.warning(
            "계약 어휘로 옮길 수 없는 관광 유형: place=%s content_type_id=%s category=%s",
            place.content_id, place.content_type_id, place.category,
        )
    return fallback


def _persist_rerank_log(
    request: EvidenceRequest, ranked: list[RerankedMatch], *, candidate_count: int
) -> uuid_mod.UUID | None:
    """`RERANK_LOG` 1행을 **독립 세션에서 커밋** (판단 1).

    호출자 세션(`db`)에는 손대지 않는다 — 그 세션엔 팀원2의 미확정 도메인 쓰기가
    들어 있을 수 있다. 실패해도 예외를 올리지 않는다(로그는 부가 기능이다).
    """
    if not settings.RERANK_LOG_ENABLED or not ranked:
        return None
    row = build_rerank_log_row(request, rerank_weights(), ranked, candidate_count)
    log_db = SessionLocal()
    try:
        log_db.add(row)
        log_db.commit()
        return row.id
    except Exception:  # noqa: BLE001 — 감사 로그 실패가 근거 조립을 막으면 안 된다
        log_db.rollback()
        logger.warning("RERANK_LOG 기록 실패 (패키지 조립은 계속한다)", exc_info=True)
        return None
    finally:
        log_db.close()


def _count_candidate_places(db: Session, request: EvidenceRequest) -> int:
    """F-R3 필터를 통과한 **장소** 수(청크 수가 아니다) — `totalCandidates`.

    `hybrid_search` 가 top-K 로 잘라 오기 전의 «원래 몇 곳이 조건을 만족했는가»다.
    `truncated` 가 "더 많은 후보가 있었다"를 뜻하려면 이 수여야 한다.
    """
    sub = apply_hard_filters(db, request).subquery()
    return db.scalar(select(func.count(func.distinct(sub.c.place_id)))) or 0


def _no_match(db: Session, request: EvidenceRequest) -> EvidenceUnavailable:
    """후보 0건 — 어떤 필수 조건이 막았는지 «하나씩 풀어 보고» 가린다.

    조건을 하나 빼면 후보가 생기는가? 생기면 그 조건이 범인이다. 전부 빼도 0이면
    (조건 조합이 아니라 질의·데이터 문제) 활성 조건을 전부 적어 준다 — 어느 쪽이든
    사용자가 «무엇을 완화하면 되는지» 알 수 있어야 한다(F-R6 완료 조건).
    """
    active: list[str] = []
    if request.barrierFree:
        active.append("barrierFree")
    if request.petAllowed:
        active.append("petAllowed")
    if request.lang != "ko":
        active.append("lang")

    unmet: list[str] = []
    for name in active:
        relaxed = request.model_copy(
            update={name: "ko" if name == "lang" else None}
        )
        if _count_candidate_places(db, relaxed) > 0:
            unmet.append(name)

    if active and not unmet:
        unmet = list(active)

    if unmet:
        message = (
            "조건을 만족하는 장소가 없습니다. 완화해 볼 조건: " + ", ".join(unmet)
        )
    elif _count_candidate_places(db, request) > 0:
        # 필터는 통과했는데 검색 단계에서 0건 — 질의가 너무 좁다
        message = (
            "필수 조건은 만족하지만 검색 질의에 맞는 관광정보를 찾지 못했습니다. "
            "질의를 짧은 핵심어로 바꾸거나 비워서 다시 시도해 주세요."
        )
    else:
        message = "조건을 만족하는 장소가 없습니다."

    return EvidenceUnavailable(reason="no_match", message=message, unmetConditions=unmet)


def _assemble_places(
    db: Session,
    region: Region,
    request: EvidenceRequest,
    ranked: list[RerankedMatch],
) -> list[EvidencePlace]:
    """F-R6 조립 — 청크 단위 리랭킹 결과를 **장소 단위**로 접는다.

    `ranked` 는 이미 `rerank_score` 내림차순이라, 장소별 첫 등장이 그 장소의 대표
    청크이자 그 장소의 점수다.

    **실측(2026-09-02): 같은 장소의 청크들은 `rerank_score` 가 항상 같다.** F-R5
    네 성분(조건적합도·theme_fit·연결성·data_completeness)이 전부 장소 속성이라
    청크마다 달라질 여지가 없다 — 그래서 «어느 청크를 대표로 삼을지»가 점수를
    바꾸지 않는다(대표 선택은 요약 병합 순서에만 영향을 준다).
    """
    by_place: dict[uuid_mod.UUID, list[RerankedMatch]] = {}
    for item in ranked:
        by_place.setdefault(item.place.id, []).append(item)

    place_ids = set(by_place)
    verified_themes = _verified_themes(db, place_ids)
    hub_place_ids = _hub_place_ids(db, region.id, place_ids)
    dispersion_place_ids = _dispersion_place_ids(db, region.ldong_code)
    risk_value, risk_at = _concentration_risk(db, region.id)

    out: list[EvidencePlace] = []
    for pid, items in by_place.items():
        place = items[0].place
        coords = usable_coords(place.lat, place.lng)
        if coords is None:
            # 판단 3 — 계약이 «좌표 없음»을 표현하지 못한다. 지어내지 않고 뺀다.
            logger.warning(
                "좌표를 쓸 수 없어 근거 패키지에서 제외: %s (%s) lat=%s lng=%s",
                place.name, place.content_id, place.lat, place.lng,
            )
            continue
        if place.data_completeness is None:
            logger.warning(
                "data_completeness 미계산이라 근거 패키지에서 제외: %s "
                "(`python -m app.places.compute_completeness` 필요)",
                place.content_id,
            )
            continue

        category = api_category(place)
        if category is None:
            continue

        themes = sorted(verified_themes.get(pid, set()))
        evidences = _build_evidences(items, risk_value, risk_at)
        if not evidences:
            # R1 — 근거 없는 장소는 애초에 담지 않는다(계약도 min_length=1 이다)
            logger.warning("근거가 없어 제외: %s", place.content_id)
            continue

        out.append(
            EvidencePlace(
                contentId=place.content_id,
                name=place.name,
                category=category,
                summary=_merge_summary(items),
                themes=themes,
                lat=coords[0],
                lng=coords[1],
                sourceApi=_source_label(items[0].match.chunk.source_api),
                fetchedAt=items[0].match.chunk.fetched_at,
                constraints=_build_constraints(items, themes),
                rerankScore=round(items[0].rerank_score, 6),
                dataCompleteness=float(place.data_completeness),
                isCentralPlace=pid in hub_place_ids,
                isDispersionCandidate=pid in dispersion_place_ids,
                concentrationRisk=risk_value,
                evidences=evidences,
            )
        )

    out.sort(key=lambda p: (-p.rerankScore, p.contentId))
    return out


def _verified_themes(
    db: Session, place_ids: set[uuid_mod.UUID]
) -> dict[uuid_mod.UUID, set[str]]:
    """장소별 **검증된**(`verified=true`) 테마 태그 — F-R3 판단 1과 같은 기준."""
    if not place_ids:
        return {}
    rows = db.execute(
        select(PlaceTheme.place_id, PlaceTheme.theme)
        .where(PlaceTheme.place_id.in_(place_ids), PlaceTheme.verified.is_(True))
        .distinct()
    ).all()
    out: dict[uuid_mod.UUID, set[str]] = {}
    for pid, theme in rows:
        out.setdefault(pid, set()).add(theme)
    return out


def _hub_place_ids(
    db: Session, region_id: uuid_mod.UUID, place_ids: set[uuid_mod.UUID]
) -> set[uuid_mod.UUID]:
    """`isCentralPlace` — 그 지역 `PLACE_HUB`(A4) **최신 `base_ym`** 에 오른 장소.

    달마다 쌓이는 테이블이라 최신 한 달만 본다(`opportunities/service.py::
    _latest_place_hub_rows` 와 같은 기준). 곡성처럼 A4가 0건인 지역은 빈 집합이다
    — 결함이 아니라 «A4가 소규모 군을 집계 대상으로 보지 않는다»는 사실이다(TTJ009).
    """
    if not place_ids:
        return set()
    latest_ym = db.scalar(
        select(func.max(PlaceHub.base_ym)).where(PlaceHub.region_id == region_id)
    )
    if latest_ym is None:
        return set()
    return set(
        db.scalars(
            select(PlaceHub.place_id).where(
                PlaceHub.region_id == region_id,
                PlaceHub.base_ym == latest_ym,
                PlaceHub.place_id.in_(place_ids),
            )
        )
    )


def _dispersion_place_ids(db: Session, ldong_code: str) -> set[uuid_mod.UUID]:
    """`isDispersionCandidate` — F-O3(TTJ021) 결과를 **그대로 재사용**한다.

    새 규칙을 만들지 않는다. F-O3가 이미 «중심 관광지 → 연관 장소 중 이미 알려진
    중심이 아닌 곳»을 선정해 뒀고, `EvidencePlace.isDispersionCandidate` 의 계약
    설명도 "F-O3 방문 분산 후보 여부"다.

    **집중률 게이팅이 그대로 따라온다** — F-O3는 `concentration_risk >= 1.3` 인
    지역에서만 후보를 낸다. 그래서 곡성(집중률 `no_data`)은 전원 `False` 다. 이건
    누락이 아니라 «분산이 필요하다는 근거가 없다»는 사실 그대로다.
    """
    result = get_dispersion_opportunities(db, ldong_code)
    if result.gated:
        return set()
    return {
        candidate.place_id
        for hub in result.hubs
        for candidate in hub.candidates
        if candidate.place_id is not None
    }


def _concentration_risk(
    db: Session, region_id: uuid_mod.UUID
) -> tuple[float | None, datetime | None]:
    """지역 단위 `concentration_risk` 최신값 (판단 4). `status != "ok"` 면 `None`."""
    snapshot = latest_snapshot(db, region_id, MT_CONCENTRATION_RISK)
    if snapshot is None or snapshot.status != "ok" or snapshot.value is None:
        return None, None
    return float(snapshot.value), snapshot.created_at


def _source_label(source_api: str) -> str:
    """`"A6:areaBasedList2"` → `"무장애 여행 정보"`."""
    code = source_api.split(":", 1)[0]
    return API_LABEL.get(code, source_api)


_SENTENCE_END = re.compile(r"[.!?。]\s|다\.\s")


def _merge_summary(items: list[RerankedMatch], max_chars: int = SUMMARY_MAX_CHARS) -> str:
    """같은 장소의 여러 청크를 **200자 이내 하나의 요약**으로 병합 (F-R6).

    순서는 소개문(overview) 먼저, 그다음 테마 청크(리랭킹 순서). 소개문이 그 장소가
    무엇인지 말하고 테마 청크는 «이 장소는 '무장애' 테마로 소개된 장소다» 같은 부가
    사실이라, 잘려야 한다면 뒤가 잘리는 게 맞다.

    «중복 문맥 제거»(F-R6 원문)는 **이미 담은 조각에 포함되는 문자열을 버리는 것**으로
    구현한다 — 테마 청크가 소개문의 한 문장을 그대로 반복하는 경우가 실제로 있다.

    자를 때는 문장 경계를 먼저 찾는다. 못 찾으면 하드 컷 + `…` — 어느 경우든 계약
    상한(200자)을 절대 넘기지 않는다(넘기면 pydantic 이 요청 전체를 죽인다).
    """
    ordered = sorted(
        items,
        key=lambda r: (0 if r.match.chunk.chunk_type == "overview" else 1, r.match.chunk.chunk_index, str(r.match.chunk.id)),
    )
    parts: list[str] = []
    for item in ordered:
        text = " ".join(item.match.chunk.content.split())
        if not text:
            continue
        if any(text in kept or kept in text for kept in parts):
            continue
        parts.append(text)

    merged = " / ".join(parts)
    if len(merged) <= max_chars:
        return merged
    return _truncate(merged, max_chars)


def _truncate(text: str, max_chars: int) -> str:
    head = text[:max_chars]
    boundaries = [m.end() for m in _SENTENCE_END.finditer(head)]
    if boundaries and boundaries[-1] >= max_chars // 2:
        return head[: boundaries[-1]].strip()
    return head[: max_chars - 1].rstrip() + "…"


def _build_constraints(items: list[RerankedMatch], themes: list[str]) -> list[str]:
    """«미확인 사항» — 확인된 것처럼 만들지 않기 위한 목록 (R2, TTJ048 '확인 필요').

    데이터가 «없다»를 적는 것이지 «아니다»를 적는 게 아니다 — 무장애 태그가 없는
    장소는 «무장애가 아니다»가 아니라 «무장애 여부를 확인하지 못했다»이다.
    """
    out: list[str] = []
    if THEME_BARRIER_FREE not in themes:
        out.append("무장애 여부 미확인")
    if THEME_PET_ALLOWED not in themes:
        out.append("반려동물 동반 가능 여부 미확인")
    if not any(r.match.chunk.chunk_type == "overview" for r in items):
        out.append("장소 소개문 없음 — 테마 정보만으로 판단")
    out.append(CONSTRAINT_OPERATION)
    return out


def _build_evidences(
    items: list[RerankedMatch], risk_value: float | None, risk_at: datetime | None
) -> list[Evidence]:
    """장소 1건의 근거 목록 — **출처 API 단위로 접는다** (청크 단위가 아니다).

    같은 장소의 소개문 청크가 2개로 쪼개졌다고 «국문 관광정보» 근거가 두 개가 되는
    건 근거가 아니라 중복이다. 대신 `evidenceId` 는 그 출처의 **대표 청크 UUID**를
    그대로 담는다 — `LLM_RUN_LOG.evidence_ids` 에 기록된 값으로 `PLACE_CHUNK` 행을
    바로 되짚을 수 있어야 «사용 근거 추적»(F-R6 완료 조건)이 성립한다. 무작위 id를
    쓰면 그 추적이 끊긴다.
    """
    groups: dict[str, list[RerankedMatch]] = {}
    for item in items:
        groups.setdefault(item.match.chunk.source_api, []).append(item)

    evidences: list[Evidence] = []
    for source_api, group in sorted(groups.items()):
        rep = min(group, key=lambda r: str(r.match.chunk.id))
        evidences.append(
            Evidence(
                evidenceId=f"ev-chunk-{rep.match.chunk.id}",
                sourceApi=_source_label(source_api),
                fetchedAt=max(r.match.chunk.fetched_at for r in group),
                note=None,
            )
        )

    if not evidences:
        return []

    if risk_value is not None and risk_at is not None:
        evidences.append(
            Evidence(
                evidenceId=f"ev-metric-{items[0].place.id}-concentration",
                sourceApi=API_LABEL["A3"],
                fetchedAt=risk_at,
                note="예측값 — 실제 방문자 수와 다를 수 있음",
            )
        )
    else:
        # R4 — «집중률 0» 이 아니라 «집중률을 모른다». 근거에 그 사실을 남긴다.
        first = evidences[0]
        evidences[0] = first.model_copy(
            update={"note": "집중률 예측 데이터 없음 — 혼잡도 판단 불가"}
        )
    return evidences


def _estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / settings.EVIDENCE_CHARS_PER_TOKEN)


def _apply_token_budget(
    places: list[EvidencePlace], token_budget: int
) -> tuple[list[EvidencePlace], int]:
    """토큰 예산 초과 시 `rerankScore` **하위부터** 제거 (F-R6).

    `places` 는 이미 `rerankScore` 내림차순이므로 앞에서부터 예산이 닿는 데까지
    담고 나머지를 버린다.

    **최소 1곳은 남긴다.** 예산이 비현실적으로 작아 0곳이 되면 «빈 패키지 금지»
    (모듈 계약)를 스스로 어기게 되고, 빈 패키지를 받은 LLM 이 장소를 지어낸다 —
    그럴 바엔 예산을 넘기더라도 근거 1건을 주는 편이 낫다.
    """
    kept: list[EvidencePlace] = []
    used = 0
    for place in places:
        cost = _estimate_tokens(place.model_dump_json())
        if kept and used + cost > token_budget:
            break
        kept.append(place)
        used += cost
    return kept, used


# ---------------------------------------------------------------------------
# Mock (P6 완료 전까지 팀원2가 쓰는 것)
# ---------------------------------------------------------------------------

_MOCK_FETCHED_AT = datetime(2026, 8, 16, 9, 0, 0, tzinfo=timezone.utc)


def build_mock_evidence_package(request: EvidenceRequest) -> EvidencePackage:
    """실검색 없이 같은 타입의 데이터를 돌려준다. **DB 를 건드리지 않는다.**

    실데이터에서 실제로 마주칠 상황을 일부러 섞어놨다 — 이걸로 개발하면
    P6 교체 시점에 놀랄 일이 줄어든다:

    - `constraints` 가 빈 장소와 있는 장소 (TTJ048 '확인 필요' 렌더링 확인용)
    - `concentrationRisk` 가 `None` 인 장소 (**0 과 다르게 처리해야 함** — R4)
    - `isCentralPlace` / `isDispersionCandidate` 가 갈리는 장소 (F-P2 세 안의 선택 규칙 확인용)
    - 카테고리 혼합 (F-P3 슬롯 배치 규칙 확인용 — 숙박은 저녁, 음식점은 오전 금지)
    """
    places = [
        EvidencePlace(
            contentId="126508",
            name="죽녹원",
            category="관광지",
            summary="대나무 숲 산책로. 완만한 경사와 데크길이 있어 이동이 비교적 편하다.",
            themes=["걷기", "무장애"],
            lat=35.3253,
            lng=127.1503,
            sourceApi="국문 관광정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=[],
            rerankScore=0.91,
            dataCompleteness=0.95,
            isCentralPlace=True,
            isDispersionCandidate=False,
            concentrationRisk=1.62,  # 집중률 높음 → 방문 분산형에서는 1곳 제한 대상
            evidences=[
                Evidence(
                    evidenceId="ev-mock-001",
                    sourceApi="국문 관광정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                ),
                Evidence(
                    evidenceId="ev-mock-002",
                    sourceApi="관광지 집중률 방문자 추이 예측 정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="예측값 — 실제 방문자 수와 다를 수 있음",
                ),
            ],
        ),
        EvidencePlace(
            contentId="2733967",
            name="섬진강 기차마을",
            category="관광지",
            summary="증기기관차 체험과 장미공원. 주차장에서 매표소까지 무장애 동선이 확보돼 있다.",
            themes=["무장애"],
            lat=35.2820,
            lng=127.2921,
            sourceApi="무장애 여행 정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["운영시간 미확인 — 담당자 확인 필요"],
            rerankScore=0.84,
            dataCompleteness=0.78,
            isCentralPlace=True,
            isDispersionCandidate=False,
            concentrationRisk=1.10,
            evidences=[
                Evidence(
                    evidenceId="ev-mock-003",
                    sourceApi="무장애 여행 정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="무장애 등급 세부 항목은 미제공",
                ),
            ],
        ),
        EvidencePlace(
            contentId="2612345",
            name="곡성 침실습지",
            category="관광지",
            summary="섬진강변 습지 생태 탐방로. 방문객이 적어 혼잡도가 낮다.",
            themes=["걷기"],
            lat=35.2447,
            lng=127.2698,
            sourceApi="국문 관광정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["무장애 여부 미확인", "반려동물 동반 가능 여부 미확인"],
            rerankScore=0.67,
            dataCompleteness=0.52,
            isCentralPlace=False,
            isDispersionCandidate=True,  # 방문 분산형이 우선 선택
            concentrationRisk=None,  # 집중률 데이터 없음 — 0 이 아니다 (R4)
            evidences=[
                Evidence(
                    evidenceId="ev-mock-004",
                    sourceApi="국문 관광정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="집중률 예측 데이터 없음 — 혼잡도 판단 불가",
                ),
            ],
        ),
        EvidencePlace(
            contentId="2598765",
            name="곡성 한옥마을 스테이",
            category="숙박",
            summary="한옥 독채 숙소. 마당이 있어 반려동물 동반이 가능하다.",
            themes=["반려동물"],
            lat=35.2801,
            lng=127.2915,
            sourceApi="반려동물 동반여행 서비스",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["동반 가능 체중 제한 미확인"],
            rerankScore=0.73,
            dataCompleteness=0.66,
            isCentralPlace=False,
            isDispersionCandidate=False,
            concentrationRisk=None,
            evidences=[
                Evidence(
                    evidenceId="ev-mock-005",
                    sourceApi="반려동물 동반여행 서비스",
                    fetchedAt=_MOCK_FETCHED_AT,
                ),
            ],
        ),
        EvidencePlace(
            contentId="2587654",
            name="섬진강 재첩국집",
            category="음식점",
            summary="섬진강 재첩을 쓰는 향토 음식점.",
            themes=[],
            lat=35.2786,
            lng=127.2880,
            sourceApi="국문 관광정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["휴무일 미확인", "가격 정보 없음"],
            rerankScore=0.58,
            dataCompleteness=0.41,
            isCentralPlace=False,
            isDispersionCandidate=True,
            concentrationRisk=None,
            evidences=[
                Evidence(
                    evidenceId="ev-mock-006",
                    sourceApi="국문 관광정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="영업 정보 미확인 — 방문 전 확인 필요",
                ),
            ],
        ),
    ]

    # 실함수와 동일하게 필수 조건을 적용한다 — mock 이라고 느슨하면
    # 팀원2가 "무장애만 요청했는데 아닌 곳이 온다"를 P6 에서야 발견하게 된다.
    if request.barrierFree:
        places = [p for p in places if "무장애" in p.themes]
    if request.petAllowed:
        places = [p for p in places if "반려동물" in p.themes]
    if request.excludePlaceIds:
        places = [p for p in places if p.contentId not in request.excludePlaceIds]

    total = len(places)
    places = sorted(places, key=lambda p: p.rerankScore, reverse=True)[: request.limit]

    return EvidencePackage(
        places=places,
        evidenceIds=[e.evidenceId for p in places for e in p.evidences],
        totalCandidates=total,
        truncated=total > len(places),
        estimatedTokens=len(places) * 120,  # 실제 토큰 계산은 P6 에서
    )
