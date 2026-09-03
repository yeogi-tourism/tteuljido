"""F-R3 메타데이터 필수(hard) 필터 (TTJ028) + F-R4 하이브리드 검색 (TTJ029)
+ F-R5 리랭킹 진입점 (TTJ030).

`build_evidence_package`(F-R6, TTJ031)가 이 함수들을 1~3단계로 순서대로 호출할
예정이다(`evidence.py::build_evidence_package` docstring "처리 순서"):
`apply_hard_filters` → `hybrid_search` → `rerank`.

`hybrid_search()`가 돌려주는 `SearchMatch.final_score`(RRF + 관계 가산점)는
TTJ030의 4항목 가중합(조건적합도·테마적합도·연결성·데이터충족도) 중 어디에도
속하지 않는, 검색 랭커 자체의 점수다 — **`rerank()`는 이 값을 가중합 입력으로 쓰지
않는다.** 로그에는 `searchFinalScore`로 나란히 남겨 두 순위를 비교할 수 있게만 한다.

## F-R5 — 리랭킹 (`rerank`, TTJ030 신규)

채점 규칙(4항목 가중합, 성분별 판단 근거)은 전부 `app/rag/rerank.py` 모듈
docstring에 있다 — 그 파일은 DB를 모르는 순수 함수고, 여기 `rerank()`는 그 함수에
필요한 DB 값(`PLACE` 좌표·카테고리·`data_completeness`, `PLACE_THEME` 검증 태그)을
읽어 넘기고 결과를 `RERANK_LOG`에 남기는 층이다(`derive.py`↔`derive_metrics.py`와
같은 분리).

## F-R4 — 하이브리드 검색 (`hybrid_search`, TTJ029 신규)

`apply_hard_filters()`가 돌려준 `Select`(F-R3 필수 필터 통과분)를 그대로 이어받아
그 위에 정렬 조건만 SQL 레벨로 얹는다 — 새로 필터링하지 않는다. 키워드(PostgreSQL
FTS, `to_tsvector('simple', content)`) 상위 K개 + 벡터 유사도(pgvector HNSW,
`embedding <=> 쿼리벡터`) 상위 K개를 뽑아 RRF(Reciprocal Rank Fusion)로 결합하고,
`PLACE_RELATION`의 중심·연관 가산점을 더한다.

## 판단 1 — 쿼리 임베딩은 `EmbeddingClient.embed()`를 그대로 쓴다, 새 프로토콜 안 만든다

`app/rag/embedding.py`(TTJ027)의 `needs_embedding`·`batched`는 **증분 갱신 판정과
배치 분할**을 위한 함수라 쿼리 1건 임베딩과는 관계가 없다 — 실제로 텍스트를
벡터로 바꾸는 호출은 애초부터 `EmbeddingClient.embed(texts: list[str])`
(`shared/llm/base.py`)뿐이고, 이 계약은 이미 "목록"을 받게 설계돼 있어 `[query]`
길이 1짜리 리스트를 넣는 것만으로 쿼리 임베딩에 그대로 재사용된다 — 배치용
함수를 억지로 우회하거나 쿼리 전용 Protocol을 새로 만들 필요가 없었다. 이 파일의
`_embed_query()`는 그 결과(`EmbeddingResult`)를 벡터 하나 또는 `None`(실패 시)으로
얇게 감싸는 것뿐이다 — I/O 호출이라 `embedding.py`(순수 함수 전용)가 아니라 이미
DB 세션을 다루는 `search.py`에 둔다(`collect_embeddings.py`가 실제 API 호출을
`embedding.py` 밖에 둔 것과 같은 경계).

## 판단 2 — PostgreSQL FTS `simple` 설정은 조사가 붙은 자연어 질의에 취약하다 (실측)

한국어 형태소 분석기(`mecab` 등)를 새로 설치하는 건 스코프 밖이라(과제 지시)
PostgreSQL 기본 제공 `simple`/`english` 중 `simple`을 썼다 — `english`는 라틴
문자 전용 스테머라 한글에 스테밍을 전혀 적용하지 않고 원문 그대로 토큰화하는
점에서 `simple`과 실질적으로 같지만, `simple`이 이름 그대로 "형태소 분석 없음"
임을 명시하기 때문에 더 정직한 선택이다.

**실측(로컬 DB, 594청크)으로 확인한 한계**: `to_tsvector('simple', ...)`는 공백
단위로 토큰을 자르되 조사를 어절에서 분리하지 않는다 — `'반려동물과 함께 걷기
좋은 곳'` → `to_tsvector`가 `'반려동물과'`(조사 결합 원형 그대로) 하나의 토큰을
만든다. 본문에 `'반려동물'`(조사 없는 원형)만 33건 있는 이 DB에서
`plainto_tsquery('simple', '반려동물과 함께 걷기 좋은 곳')`는 **0건**을 반환했다
— "함께"·"좋은"·"곳"도 각각 본문과 정확히 일치하는 토큰이 없어 AND 결합
자체가 항상 실패한다. 반대로 조사 없는 명사 그대로("남이섬", "카페 체험")를
질의하면 정상적으로 매칭된다(각각 5건, 3건, `hybrid_search_smoke.py` 실측).
**결론: 이 FTS는 "정확히 그 형태의 단어가 포함됐는가"에 가깝고, 자연어 문장에서
조사를 뗀 형태소 매칭은 못 한다.** 이 한계는 고치지 않고 그대로 둔다(스코프 밖) —
대신 벡터 검색이 같은 RRF 결합 안에서 이 빈틈을 메운다: 조사가 붙어 키워드 채널이
0건이어도 벡터 채널은 의미 유사도로 여전히 후보를 낸다(`hybrid_search_smoke.py`
질의 1이 실측으로 이를 보여준다 — 키워드 0건이어도 최종 결과가 빔이 아니다).
TTJ034(자연어 조건 파싱)가 이 청크 검색에 넘길 질의 문자열을 짧은 핵심 명사구로
다듬어 주면(예: "반려동물과 함께 걷기 좋은 곳" → "반려동물 동반 산책") 키워드
채널의 기여도가 실질적으로 올라간다 — 이번 세션은 검색기만 만들고 그 다듬기는
TTJ034 몫으로 남긴다.

## 판단 3 — 중심·연관 가산점은 `PLACE_RELATION.center_place_id`/`related_place_id`로 잡는다

`PLACE_RELATION`은 `PLACE`(A1) 기준이 아니라 A4/A5 Tmap 코드(`center_tats_cd`/
`related_tats_cd`) 기준이지만, TTJ009가 이미 `place_id`(NULLABLE FK)로 매칭
성공분을 연결해 뒀다(`center_place_id`/`related_place_id`) — 그 컬럼을 그대로
쓰면 된다. `PLACE_CHUNK.place_id`(NOT NULL, A1 원본)로 `PLACE_RELATION.
center_place_id`/`related_place_id`와 직접 조인 가능하다.

**매칭률 실측(로컬 DB)**: `PLACE_CHUNK`가 커버하는 고유 장소 432곳 중 39곳
(9%)이 `PLACE_RELATION`의 중심으로, 134곳(31%)이 연관으로 등장한다 — TTJ009·013이
이미 확인해 둔 A1↔A5 매칭 상한(25~75%)과 같은 구조이므로 새로울 것은 없다. **안
붙는 청크(장소가 어느 쪽에도 없음, 60%)는 가산점이 그냥 0.0이 된다 — 배제가
아니다.** RRF 점수만으로 결과에 남고, 매칭 근거(`match_reasons`)에도 관계
가산점 항목이 빠질 뿐 다른 근거(키워드·벡터 랭크)는 그대로 유지된다.

**같은 장소가 중심과 연관 양쪽에 동시에 걸리면 중심 가산점을 우선한다** — 고정
가산점(+0.10)이 연관 가산점의 최댓값(+0.05 × 1/1위 = 0.05)보다 항상 크므로,
가산점 크기 순으로 자연스럽게 우선순위가 매겨진다. **연관으로 여러 중심에
동시에 걸리면(예: TTJ021이 실측한 "카페감자밭"처럼 여러 중심의 연관으로 반복
등장) 가장 좋은(가장 작은) `rank`만 반영한다** — `MIN(rank) GROUP BY
related_place_id`. 여러 관계의 가산점을 합산하지 않는다 — 합산하면 "여러
중심과 연관됐다"는 사실이 곧 검색 순위 조작 수단이 될 수 있어(TTJ021이 실측한
"카페감자밭 편중" 문제가 검색 랭킹에도 재현될 것), 최선의 관계 하나만 신호로
쓴다.

## 판단 4 — `request.query`가 없으면 키워드·벡터 채널 둘 다 건너뛴다

F-R4는 "질의 텍스트"를 전제로 한 규칙이라 `EvidenceRequest.query`가 `None`이면
RRF를 계산할 랭크 자체가 없다. 이 경우 하드 필터 통과분을 `id` 오름차순(결정적)
으로 `HYBRID_SEARCH_TOP_K * 2`개까지 가져와 `rrf_score=0.0`으로 채운다 — 그래도
`PLACE_RELATION` 가산점은 그대로 적용되므로, 질의 없이도 "중심 관광지가 앞에
온다" 정도의 순서는 유지된다. 완전히 빈 리스트를 주지 않는 이유는 TTJ031이 이
함수를 항상 호출 가능한 것으로 다루게 하기 위해서다(질의 유무로 반환 타입이
갈리면 호출부 분기가 늘어난다).

## 이전 세션(TTJ028) 문서 — F-R3 필수(hard) 필터

## 무엇에 필터를 거는가

`PLACE_CHUNK`에 직접 건다 — TTJ026이 `region_id`·`lang`을 `place`로부터
비정규화해 둔 이유가 정확히 이 필터 성능이다(`app/rag/models.py::PlaceChunk`
docstring 판단 1: "검색 경로마다 매번 `place` 조인을 강제하지 않기 위해"). 지역·
언어는 청크 자체 컬럼으로 `place` 조인 없이 걸린다.

반려동물·무장애는 다르다 — `PLACE_CHUNK`엔 검증 여부(`verified`)가 없다.
`collect_chunks.py::_fetch_place_theme_rows`가 `place_id`로만 `PLACE_THEME`을
읽고 `verified`로 거르지 않기 때문에(실측 확인, 아래 판단 2), 테마 청크는 검증
여부와 무관하게 전부 만들어진다. 그래서 이 필터만 `place_theme`과 **상관
서브쿼리(EXISTS)로 조인**한다.

## 판단 1 — 장소 단위로 거른다, 청크 단위가 아니다

같은 장소가 소개문 청크 1개 + 테마 청크 여러 개(예: 캠핑·걷기)를 가질 수 있다.
`barrierFree=True`인데 그 장소에 검증된 `무장애` 태그가 없으면, 그 장소의
**모든** 청크(소개문 포함)가 결과에서 빠져야 한다 — "무장애 아닌 곳의 캠핑
설명"만 남기는 건 F-R3 의도("무장애 조건을 위반하는 장소가 결과에 없음")를
반쪽만 지키는 것이다. 그래서 청크 자신의 `theme` 컬럼(테마 청크만 값이 있고
소개문 청크는 NULL이라 이걸로는 소개문 청크를 절대 못 거른다)을 직접 비교하지
않고, `EXISTS(PLACE_THEME WHERE place_id = 이 청크의 place_id AND theme = ...
AND verified)`로 **장소 단위** EXISTS를 건다.

## 판단 2 — 실측: 지금 이 DB에선 verified가 전부 True다

`PlaceTheme.verified`는 공공API 출처가 있는 행만 만들어지므로(모델 docstring)
현재 전량 `True`다(로컬 DB 594청크 원본 `place_theme` 전수 확인, 아래 검증
스크립트) — 즉 지금 실행하면 이 EXISTS 조건은 "검증됐는지"가 아니라 "그 테마
태그 자체가 있는지"와 사실상 같다. 그래도 조건을 없애지 않는다 — TTJ038(추론
태깅)이 `verified=false` 행을 만들기 시작하면 이 필터가 그 즉시 의도대로 걸러야
하고, 지금 없애면 그때 다시 만들어야 한다.

## 판단 3 — lang 필터는 지금 항상 통과한다

TTJ026 스코프가 국문만(`lang="ko"`)이라 `PLACE_CHUNK.lang`은 현재 전량 `"ko"`다.
`EvidenceRequest.lang` 기본값도 `"ko"`라 이 필터는 지금 자명하게 항상 통과다 —
**지우지 않는다.** TTJ056(다국어 매칭)이 `lang != "ko"` 청크를 만들기 시작하면
이 조건이 그 즉시 의미를 갖는다. 실측(로컬 DB): `SELECT DISTINCT lang FROM
place_chunk` → `{"ko"}` 1개뿐임을 확인.

## 판단 4 — 지역 없음은 예외가 아니라 빈 결과

`regionCode`가 `REGION`에 없으면(오타·미시딩 코드) 이 함수는 예외를 던지지
않고 빈 `Select`(`WHERE false()`)를 돌려준다 — `trends/service.py::_find_region`
(TTJ017)이 `NotFound`를 던지는 것과 다른 선택이다. 이유: `trends`는 지역 1곳을
**단수 리소스로 조회**하지만, 이 필터는 F-R6(`build_evidence_package`)의 1단계일
뿐이고 그 함수의 계약(`evidence.py` docstring)은 "후보 0건 → `EvidenceUnavailable`"
이지 예외가 아니다 — TTJ023이 같은 이유로 목록 필터에서 404 대신 빈 배열을 택한
것과 같은 원칙(`checklist-team1.md` TTJ023 절). "왜 0건인지"(reason:
`region_not_collected` vs `no_match`)를 가리는 건 TTJ031(`build_evidence_package`)
몫으로 남긴다 — 이 함수는 그 구분에 필요한 재료(지역 존재 여부)를 감추지 않도록
그냥 빈 결과만 돌려준다.

## 함수 시그니처

`(db: Session, request: EvidenceRequest)` — `evidence.py::build_evidence_package`,
`get_replacement_candidates`와 동일하다. TTJ031에서 이 함수를 그대로 호출부에
꽂을 수 있게 미리 맞춰 뒀다(`checklist-team1.md` TTJ028 지시 3).

실행(`db.scalars(...)`)은 하지 않고 `Select`를 돌려준다 — TTJ029가 이 위에
키워드(FTS)/벡터 순위 조건을 더 걸어야 하는데, 여기서 실행까지 하면 이미 뽑힌
행에 순위만 매기는 형태가 되어 DB가 아니라 애플리케이션 레벨에서 재필터링하는
모양이 된다(이 작업의 스코프 제한 — "애플리케이션 레벨 필터링으로 우회하지 말 것"
—과 어긋난다). 대신 실행까지 하는 `filter_chunks()`를 검증·단독 호출용으로
따로 둔다.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import Select, exists, false, func, or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.places.matching import usable_coords
from app.places.models import Place, PlaceRelation, PlaceTheme
from app.rag.models import PlaceChunk, RerankLog
from app.rag.rerank import (
    RerankCandidate,
    RerankComponents,
    RerankWeights,
    score_candidates,
)
from app.rag.schema import EvidenceRequest
from app.regions.models import Region
from app.shared.llm.factory import get_embedding_client

__all__ = [
    "apply_hard_filters",
    "build_rerank_log_row",
    "filter_chunks",
    "hybrid_search",
    "rerank",
    "rerank_weights",
    "RerankedMatch",
    "SearchMatch",
    "THEME_BARRIER_FREE",
    "THEME_PET_ALLOWED",
]

THEME_BARRIER_FREE = "무장애"
THEME_PET_ALLOWED = "반려동물"


def apply_hard_filters(db: Session, request: EvidenceRequest) -> Select:
    """F-R3 필수(hard) 필터가 걸린 `PLACE_CHUNK` `Select`.

    지역·반려동물·무장애·언어 넷 다 SQL `WHERE`(EXISTS 포함)로 배제한다 —
    위반 장소가 결과 집합 자체에 없다(애플리케이션에서 사후 필터링하지 않는다).
    소프트 삭제(`deleted_at IS NOT NULL`)된 청크도 항상 제외한다(F-R2 "검색 대상
    제외" 완료 조건, `PlaceChunk` 모델 docstring).

    테마(`request.themes`)·관광 유형(`request.categories`)은 F-R3 선호(soft)
    조건이라 여기서 배제하지 않는다 — F-R5 리랭킹(TTJ030) 가산점 몫으로 그대로
    둔다.

    **`request.excludePlaceIds`는 TTJ031이 추가했다.** F-R3 원문의 필수 조건 넷에는
    없지만 성질이 같다 — "이미 코스에 있으니 빼라"는 배제이지 가산점이 아니고,
    F-E1(교체 후보)은 **제외한 장소가 후보에 다시 나오면 기능 자체가 성립하지
    않는다.** 사후 필터링으로 풀면 `hybrid_search`의 top-K 자리를 제외 대상이
    먼저 차지해 실제 후보가 줄어든다(제외 장소가 상위권일수록 그렇다) — 그래서
    SQL 배제로 둔다. 기본값이 빈 목록이라 TTJ028 시점의 동작은 그대로다.
    """
    stmt: Select = select(PlaceChunk).where(PlaceChunk.deleted_at.is_(None))

    region = db.scalar(select(Region).where(Region.ldong_code == request.regionCode))
    if region is None:
        return stmt.where(false())  # 판단 4 — 예외 대신 빈 결과

    stmt = stmt.where(PlaceChunk.region_id == region.id)
    stmt = stmt.where(PlaceChunk.lang == request.lang)  # 판단 3 — 지금은 항상 참(ko만 존재)

    if request.barrierFree:
        stmt = stmt.where(_verified_theme_exists(THEME_BARRIER_FREE))
    if request.petAllowed:
        stmt = stmt.where(_verified_theme_exists(THEME_PET_ALLOWED))

    excluded = _exclude_predicate(request.excludePlaceIds)
    if excluded is not None:
        stmt = stmt.where(~excluded)

    return stmt


def _exclude_predicate(exclude_ids: list[str]):
    """`excludePlaceIds` 배제 조건. 없으면 `None`.

    **`contentId`와 내부 UUID 를 둘 다 받는다.** 계약(`schema.py`)은 이 목록이 무엇의
    id인지 명시하지 않았고, `build_mock_evidence_package`는 `contentId` 로 비교하는
    반면 `COURSE_ITEM.place_id`(팀원2 DB)는 내부 UUID다 — 어느 쪽이 오든 조용히
    "아무것도 제외되지 않는" 실패가 나지 않도록 둘 다 본다.
    """
    if not exclude_ids:
        return None
    predicate = PlaceChunk.content_id.in_(exclude_ids)
    uuids: list[uuid.UUID] = []
    for raw in exclude_ids:
        try:
            uuids.append(uuid.UUID(raw))
        except (ValueError, AttributeError, TypeError):
            continue
    if uuids:
        predicate = or_(predicate, PlaceChunk.place_id.in_(uuids))
    return predicate


def _verified_theme_exists(theme_name: str):
    """이 청크가 속한 장소(`PLACE_CHUNK.place_id`)가 `theme_name`에 대해 검증된
    태그(`PLACE_THEME.verified=true`)를 갖는지 (판단 1·2). 상관 서브쿼리 —
    `PlaceChunk`는 바깥 `Select`의 FROM에서 자동 상관(correlate)된다."""
    return exists(
        select(PlaceTheme.id).where(
            PlaceTheme.place_id == PlaceChunk.place_id,
            PlaceTheme.theme == theme_name,
            PlaceTheme.verified.is_(True),
        )
    )


def filter_chunks(db: Session, request: EvidenceRequest) -> list[PlaceChunk]:
    """`apply_hard_filters`를 실행해 실제 청크 목록을 돌려준다.

    TTJ029가 이 위에 검색(FTS·벡터)을 얹기 전까지, 검증 스크립트와 단독 호출용.
    """
    return list(db.scalars(apply_hard_filters(db, request)))


# ---------------------------------------------------------------------------
# F-R4 — 하이브리드 검색 (TTJ029)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SearchMatch:
    """하이브리드 검색 결과 1건 — 청크 + 점수 + 매칭 근거 (완료 조건).

    `rerankScore`(F-R5, TTJ030)와는 다른 점수다 — 이건 검색 랭커 자체의 점수
    (RRF + 관계 가산점)이고, TTJ030은 이 위에 조건적합도·테마적합도 등을 새로
    가중합한다. `evidence.py::build_evidence_package`가 F-R6 조립 단계에서 이
    필드들을 `EvidencePlace`로 옮길 때 참고할 원재료다.
    """

    chunk: PlaceChunk
    keyword_rank: int | None  # FTS 채널 순위(1부터). 그 채널에 없으면 None
    vector_rank: int | None  # 벡터 채널 순위(1부터). 그 채널에 없으면 None
    rrf_score: float  # 판단 4 — query 없으면 항상 0.0
    relation_bonus: float  # PLACE_RELATION 가산점. 안 붙으면 0.0 (배제 아님)
    final_score: float  # rrf_score + relation_bonus. 정렬 기준
    match_reasons: list[str] = field(default_factory=list)  # 사람이 읽는 근거 문구


def _embed_query(query: str) -> list[float] | None:
    """쿼리 텍스트 1건을 벡터로 바꾼다 (판단 1).

    `EmbeddingClient.embed()`는 이미 텍스트 목록을 받게 설계돼 있어 길이 1짜리
    리스트로 그대로 재사용한다 — 별도 쿼리 전용 프로토콜을 만들지 않는다. 실패
    (쿼터·인증 등)하면 `None` — 호출부(`hybrid_search`)는 이를 "벡터 채널 없음"
    으로 취급하고 키워드 채널만으로 진행한다(F-Q2 재시도 정책과 같은 원칙 —
    이 함수 자신은 재시도하지 않는다).
    """
    result = get_embedding_client().embed([query])
    if result.status != "ok" or not result.vectors:
        return None
    return result.vectors[0]


def _rank_map(rows: list[PlaceChunk]) -> dict[uuid.UUID, int]:
    return {chunk.id: i + 1 for i, chunk in enumerate(rows)}


def _relation_bonuses(
    db: Session, place_ids: set[uuid.UUID]
) -> tuple[set[uuid.UUID], dict[uuid.UUID, int]]:
    """`place_ids` 중 (중심으로 등장하는 집합, 연관으로 등장할 때 최선 rank) (판단 3).

    중심·연관 둘 다 없는 place_id 는 두 자료구조 어디에도 없다 — 가산점 0.0,
    배제 아님(모듈 docstring 판단 3).
    """
    if not place_ids:
        return set(), {}

    center_ids = set(
        db.scalars(
            select(PlaceRelation.center_place_id)
            .where(PlaceRelation.center_place_id.in_(place_ids))
            .distinct()
        ).all()
    )

    related_rows = db.execute(
        select(PlaceRelation.related_place_id, func.min(PlaceRelation.rank))
        .where(PlaceRelation.related_place_id.in_(place_ids))
        .group_by(PlaceRelation.related_place_id)
    ).all()
    related_best_rank = {pid: rank for pid, rank in related_rows}

    return center_ids, related_best_rank


def hybrid_search(
    db: Session,
    request: EvidenceRequest,
    *,
    top_k: int | None = None,
) -> list[SearchMatch]:
    """F-R4 하이브리드 검색. `apply_hard_filters()`가 돌려준 `Select` 위에 키워드
    (FTS)·벡터(pgvector) 순위 조건을 이어 걸고 RRF로 결합한 뒤, `PLACE_RELATION`
    중심·연관 가산점을 더한다. 결과는 `final_score` 내림차순(동점은 `chunk.id`
    오름차순 — 결정적 재현성).

    F-R3 필터를 다시 실행하지 않는다 — `apply_hard_filters()`가 반환한 `Select`
    자체에 두 채널 각각 `.where()`/`.order_by()`/`.limit()`만 추가로 얹는다
    (모듈 docstring "이 위에 정렬 조건만 SQL 레벨로 얹는 게 이번 과제" 그대로).

    Args:
        top_k: 채널(키워드·벡터)당 상위 몇 개를 가져올지. 생략 시
            `settings.HYBRID_SEARCH_TOP_K`.
    """
    k = top_k or settings.HYBRID_SEARCH_TOP_K
    base_stmt = apply_hard_filters(db, request)

    if not request.query:
        # 판단 4 — 질의 없음. 결정적 순서로 후보만 확보해 관계 가산점만 적용한다.
        chunks = list(
            db.scalars(base_stmt.order_by(PlaceChunk.id).limit(k * 2))
        )
        keyword_rows: list[PlaceChunk] = []
        vector_rows: list[PlaceChunk] = []
    else:
        tsvector = func.to_tsvector("simple", PlaceChunk.content)
        tsquery = func.plainto_tsquery("simple", request.query)
        keyword_stmt = (
            base_stmt.where(tsvector.op("@@")(tsquery))
            .order_by(func.ts_rank(tsvector, tsquery).desc(), PlaceChunk.id)
            .limit(k)
        )
        keyword_rows = list(db.scalars(keyword_stmt))

        query_vector = _embed_query(request.query)
        if query_vector is None:
            vector_rows = []
        else:
            vector_stmt = (
                base_stmt.where(PlaceChunk.embedding.is_not(None))
                .order_by(PlaceChunk.embedding.cosine_distance(query_vector))
                .limit(k)
            )
            vector_rows = list(db.scalars(vector_stmt))

        chunk_by_id = {c.id: c for c in keyword_rows} | {c.id: c for c in vector_rows}
        chunks = list(chunk_by_id.values())

    chunk_by_id = {c.id: c for c in chunks}
    kw_ranks = _rank_map(keyword_rows)
    vec_ranks = _rank_map(vector_rows)

    place_ids = {c.place_id for c in chunks}
    center_place_ids, related_best_rank = _relation_bonuses(db, place_ids)

    rrf_k = settings.RRF_K
    matches: list[SearchMatch] = []
    for cid, chunk in chunk_by_id.items():
        kr = kw_ranks.get(cid)
        vr = vec_ranks.get(cid)
        rrf_score = 0.0
        reasons: list[str] = []
        if kr is not None:
            rrf_score += 1.0 / (rrf_k + kr)
            reasons.append(f"키워드 검색 {kr}위")
        if vr is not None:
            rrf_score += 1.0 / (rrf_k + vr)
            reasons.append(f"벡터 검색 {vr}위")

        pid = chunk.place_id
        relation_bonus = 0.0
        if pid in center_place_ids:
            relation_bonus = settings.HYBRID_SEARCH_CENTRAL_BONUS
            reasons.append(f"PLACE_RELATION 중심 관광지 (+{relation_bonus:.2f})")
        elif pid in related_best_rank:
            rank = related_best_rank[pid]
            relation_bonus = settings.HYBRID_SEARCH_RELATED_BONUS * (1.0 / rank)
            reasons.append(f"PLACE_RELATION 연관 관광지 {rank}위 (+{relation_bonus:.3f})")

        matches.append(
            SearchMatch(
                chunk=chunk,
                keyword_rank=kr,
                vector_rank=vr,
                rrf_score=rrf_score,
                relation_bonus=relation_bonus,
                final_score=rrf_score + relation_bonus,
                match_reasons=reasons,
            )
        )

    matches.sort(key=lambda m: (-m.final_score, str(m.chunk.id)))
    return matches


# ---------------------------------------------------------------------------
# F-R5 — 리랭킹 (TTJ030)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RerankedMatch:
    """리랭킹 결과 1건 — 검색 결과 + 4항목 점수 + 최종 순위.

    `hybrid_search()`의 `SearchMatch`를 버리지 않고 `match`로 그대로 안고 간다 —
    F-R6(TTJ031)이 `EvidencePlace`를 조립할 때 검색 근거(`match_reasons`)와 리랭킹
    근거(`components.reasons`)를 둘 다 써야 하고, 두 순위를 비교해야 로그가 읽힌다.
    """

    match: SearchMatch
    place: Place
    components: RerankComponents
    rerank_score: float
    rank: int                       # 1부터. `rerank_score` 내림차순
    log_id: uuid.UUID | None        # 이 결과가 기록된 `RERANK_LOG` 행 (전 항목 동일)


def _load_place_context(
    db: Session, place_ids: set[uuid.UUID]
) -> tuple[dict[uuid.UUID, Place], dict[uuid.UUID, frozenset[str]]]:
    """후보 장소의 `PLACE` 행과 **검증된** 테마 태그 집합.

    테마는 `verified=true` 만 센다 — `apply_hard_filters`의 판단 1·2와 같은 기준이다
    (지금은 전량 true라 사실상 "태그 존재"와 같지만, TTJ038이 `false` 행을 만들면
    그 즉시 갈린다).
    """
    if not place_ids:
        return {}, {}

    places = {p.id: p for p in db.scalars(select(Place).where(Place.id.in_(place_ids)))}

    theme_rows = db.execute(
        select(PlaceTheme.place_id, PlaceTheme.theme)
        .where(PlaceTheme.place_id.in_(place_ids), PlaceTheme.verified.is_(True))
        .distinct()
    ).all()
    themes: dict[uuid.UUID, set[str]] = {}
    for pid, theme in theme_rows:
        themes.setdefault(pid, set()).add(theme)

    return places, {pid: frozenset(v) for pid, v in themes.items()}


def rerank_weights() -> RerankWeights:
    """설정(`RERANK_WEIGHT_*`) 원본값 4개.

    **TTJ031이 공개(private `_weights` → public)로 바꿨다** — `build_evidence_package`
    가 로그 행을 **자기 세션에서** 만들어 커밋하기 때문에(아래 `rerank()` Note),
    같은 가중치로 행을 조립할 수단이 필요하다.
    """
    return RerankWeights(
        condition=settings.RERANK_WEIGHT_CONDITION,
        theme=settings.RERANK_WEIGHT_THEME,
        connectivity=settings.RERANK_WEIGHT_CONNECTIVITY,
        completeness=settings.RERANK_WEIGHT_COMPLETENESS,
    )


def build_rerank_log_row(
    request: EvidenceRequest,
    weights: RerankWeights,
    ranked: list[RerankedMatch],
    candidate_count: int,
) -> RerankLog:
    """`RERANK_LOG` 행 1개를 **조립만** 한다 — 세션에 넣지도, 커밋하지도 않는다.

    TTJ031이 공개로 바꿨다(구 `_log_row`). 커밋 책임을 `build_evidence_package` 가
    가져가면서(`evidence.py` 판단 1) 그쪽에서 같은 모양의 행을 만들어야 하는데,
    조립 규칙이 두 벌이 되면 로그 형식이 조용히 갈린다.
    """
    limit = settings.RERANK_LOG_MAX_RESULTS
    results = [
        {
            "rank": r.rank,
            "chunkId": str(r.match.chunk.id),
            "placeId": str(r.place.id),
            "contentId": r.place.content_id,
            "name": r.place.name,
            "category": r.place.category,
            "chunkType": r.match.chunk.chunk_type,
            "theme": r.match.chunk.theme,
            "conditionFit": r.components.condition_fit,
            "themeFit": r.components.theme_fit,
            "connectivity": r.components.connectivity,
            "dataCompleteness": r.components.data_completeness,
            "rerankScore": r.rerank_score,
            "effectiveWeights": r.components.effective_weights,
            "excluded": r.components.excluded,
            # 검색 랭커 쪽 점수 — 리랭킹 입력이 아니고, 두 순위를 비교하기 위한 참고값
            "searchFinalScore": r.match.final_score,
            "keywordRank": r.match.keyword_rank,
            "vectorRank": r.match.vector_rank,
            "reasons": [*r.match.match_reasons, *r.components.reasons],
        }
        for r in ranked[:limit]
    ]
    return RerankLog(
        region_code=request.regionCode,
        query=request.query,
        request=request.model_dump(mode="json"),
        weights=weights.as_dict(),
        candidate_count=candidate_count,
        logged_count=len(results),
        results=results,
    )


def rerank(
    db: Session,
    request: EvidenceRequest,
    matches: list[SearchMatch],
    *,
    persist_log: bool | None = None,
) -> list[RerankedMatch]:
    """F-R5 리랭킹. `hybrid_search()`의 결과를 4항목 가중합으로 다시 정렬한다.

    채점 규칙과 그 판단 근거는 `app/rag/rerank.py` 모듈 docstring에 있다. 여기서
    하는 일은 셋이다 — (1) 후보 장소의 DB 값을 읽어 순수 함수 입력으로 변환,
    (2) 채점·정렬, (3) `RERANK_LOG` 기록(F-R5 완료 조건, TTJ061 입력).

    정렬은 `rerank_score` 내림차순, 동점은 `chunk.id` 오름차순 — `hybrid_search()`와
    같은 타이브레이크라 같은 입력이면 항상 같은 순서다(재현성).

    Args:
        matches: `hybrid_search()`의 결과. 빈 리스트면 아무 일도 하지 않고 빈
            리스트를 돌려준다(로그도 남기지 않는다 — 평가할 순서가 없다).
        persist_log: 생략 시 `settings.RERANK_LOG_ENABLED`. 로그 행은 `db.add()` +
            `db.flush()` 까지만 한다 — **커밋은 호출부 몫**이다(요청 하나의 트랜잭션
            경계를 이 함수가 임의로 끊지 않는다).

    Note:
        **커밋 책임은 TTJ031이 정했다 — `build_evidence_package`는 이 함수를
        `persist_log=False`로 부르고, 로그를 자기 손으로 «별도 세션에서 즉시 커밋»
        한다**(`evidence.py::_persist_rerank_log`, 판단 1). 그래서 F-R6 경로에서는
        여기 `flush()` 분기가 아예 타지 않는다. 이 분기는 `rerank()`를 단독으로
        부르는 쪽(검증 스크립트 `rerank_smoke.py` 등)을 위해 그대로 남는다.

    Returns:
        `rerank_score` 내림차순 `RerankedMatch` 목록.
    """
    if not matches:
        return []

    weights = rerank_weights()
    place_ids = {m.chunk.place_id for m in matches}
    places, verified_themes = _load_place_context(db, place_ids)

    candidates: list[RerankCandidate] = []
    for m in matches:
        place = places.get(m.chunk.place_id)
        if place is None:
            # `PLACE_CHUNK.place_id`는 NOT NULL + CASCADE라 정상적으로는 없을 수 없다.
            continue
        coords = usable_coords(place.lat, place.lng)
        candidates.append(
            RerankCandidate(
                key=str(m.chunk.id),
                place_key=str(place.id),
                category=place.category,
                verified_themes=verified_themes.get(place.id, frozenset()),
                lat=coords[0] if coords else None,
                lng=coords[1] if coords else None,
                data_completeness=(
                    float(place.data_completeness)
                    if place.data_completeness is not None
                    else None
                ),
            )
        )

    components = score_candidates(
        candidates,
        themes=list(request.themes),
        categories=list(request.categories),
        weights=weights,
    )

    scored: list[tuple[SearchMatch, Place, RerankComponents]] = [
        (m, places[m.chunk.place_id], components[str(m.chunk.id)])
        for m in matches
        if m.chunk.place_id in places and str(m.chunk.id) in components
    ]
    scored.sort(key=lambda t: (-t[2].score, str(t[0].chunk.id)))

    ranked = [
        RerankedMatch(
            match=m,
            place=place,
            components=comp,
            rerank_score=comp.score,
            rank=i + 1,
            log_id=None,
        )
        for i, (m, place, comp) in enumerate(scored)
    ]

    should_log = settings.RERANK_LOG_ENABLED if persist_log is None else persist_log
    if not should_log or not ranked:
        return ranked

    row = build_rerank_log_row(request, weights, ranked, candidate_count=len(matches))
    db.add(row)
    db.flush()  # id 확보 — 커밋은 호출부(문서화된 계약)
    return [
        RerankedMatch(
            match=r.match,
            place=r.place,
            components=r.components,
            rerank_score=r.rerank_score,
            rank=r.rank,
            log_id=row.id,
        )
        for r in ranked
    ]
