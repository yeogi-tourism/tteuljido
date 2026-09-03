"""RAG 검색 — F-R3 필수 필터 · F-R4 하이브리드 검색 · F-R5 리랭킹 진입점.

`evidence.py::build_evidence_package`(F-R6)가 이 순서로 부른다:
`apply_hard_filters` → `hybrid_search` → `rerank`.

- `apply_hard_filters` / `filter_chunks` — F-R3 (TTJ028)
- `hybrid_search` — F-R4 (TTJ029). 키워드(FTS) + 벡터(pgvector) 상위 K개를 RRF로
  결합하고 `PLACE_RELATION` 중심·연관 가산점을 더한다
- `rerank` — F-R5 (TTJ030). 채점 자체는 `app/rag/rerank.py`(DB 모르는 순수 함수)에
  있고 여기서는 DB 값 조회·정렬·`RERANK_LOG` 기록만 한다

`SearchMatch.final_score`(RRF + 관계 가산점)는 검색 랭커 자체의 점수다 — `rerank()`의
가중합 입력이 아니고, 로그에 `searchFinalScore`로 나란히 남겨 비교만 한다.

한계: 키워드 채널의 `to_tsvector('simple', ...)`는 조사를 분리하지 못해 조사가 붙은
자연어 질의는 매칭에 실패한다(벡터 채널이 RRF 안에서 메운다). 판단 근거와 실측은
`docs/spec/functional-spec.md` F-R3·F-R4·F-R5 절.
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
    """F-R3 필수 필터(지역·반려동물·무장애·언어 + `excludePlaceIds`)가 걸린
    `PLACE_CHUNK` 쿼리를 반환한다. 소프트 삭제된 청크도 항상 제외한다.

    실행은 안 함 — `hybrid_search()`가 이 위에 정렬 조건을 이어 붙인다.
    배제는 전부 SQL `WHERE`(EXISTS 포함)로 걸어 위반 장소가 결과 집합에 아예 없게
    한다. 테마·관광 유형은 선호(soft) 조건이라 여기서 안 거르고 F-R5 가산점 몫이다.
    """
    stmt: Select = select(PlaceChunk).where(PlaceChunk.deleted_at.is_(None))

    region = db.scalar(select(Region).where(Region.ldong_code == request.regionCode))
    if region is None:
        return stmt.where(false())  # 없는 지역코드는 예외가 아니라 빈 결과

    stmt = stmt.where(PlaceChunk.region_id == region.id)
    stmt = stmt.where(PlaceChunk.lang == request.lang)  # 지금은 ko만 존재해 항상 참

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

    `contentId`와 내부 UUID를 둘 다 본다 — 계약이 어느 쪽인지 명시한 적이 없어,
    한쪽만 받으면 다른 쪽을 넘겼을 때 "아무것도 제외되지 않는" 조용한 실패가 된다.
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
    """이 청크가 속한 장소가 `theme_name`의 검증된 태그를 갖는지 (상관 서브쿼리).

    청크가 아니라 **장소** 단위로 묻는다 — 청크의 `theme` 컬럼으로 비교하면 검증된
    장소의 소개문 청크(그 컬럼이 항상 NULL)까지 잘못 걸러진다.
    """
    return exists(
        select(PlaceTheme.id).where(
            PlaceTheme.place_id == PlaceChunk.place_id,
            PlaceTheme.theme == theme_name,
            PlaceTheme.verified.is_(True),
        )
    )


def filter_chunks(db: Session, request: EvidenceRequest) -> list[PlaceChunk]:
    """`apply_hard_filters`를 실행해 실제 청크 목록을 돌려준다 (검증·단독 호출용)."""
    return list(db.scalars(apply_hard_filters(db, request)))


# ---------------------------------------------------------------------------
# F-R4 — 하이브리드 검색 (TTJ029)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SearchMatch:
    """하이브리드 검색 결과 1건 — 청크 + 점수 + 매칭 근거.

    `final_score`는 검색 랭커의 점수이고 F-R5 `rerankScore`와는 다른 값이다.
    """

    chunk: PlaceChunk
    keyword_rank: int | None  # FTS 채널 순위(1부터). 그 채널에 없으면 None
    vector_rank: int | None  # 벡터 채널 순위(1부터). 그 채널에 없으면 None
    rrf_score: float  # query 없으면 항상 0.0
    relation_bonus: float  # PLACE_RELATION 가산점. 안 붙으면 0.0 (배제 아님)
    final_score: float  # rrf_score + relation_bonus. 정렬 기준
    match_reasons: list[str] = field(default_factory=list)  # 사람이 읽는 근거 문구


def _embed_query(query: str) -> list[float] | None:
    """쿼리 텍스트 1건을 벡터로 바꾼다. 실패(쿼터·인증 등)하면 `None`.

    호출부는 `None`을 "벡터 채널 없음"으로 취급하고 키워드 채널만으로 진행한다 —
    이 함수 자신은 재시도하지 않는다(F-Q2 재시도 정책과 같은 원칙).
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
    """`place_ids` 중 (중심으로 등장하는 집합, 연관일 때의 최선 rank).

    둘 다 없는 place_id는 어디에도 안 담긴다 — 가산점 0.0이지 배제가 아니다.
    연관은 여러 중심에 걸려도 최선 rank 하나만 쓴다(합산하지 않는다).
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
    """F-R4 하이브리드 검색. `apply_hard_filters()`의 `Select` 위에 키워드(FTS)·
    벡터(pgvector) 순위 조건을 이어 걸어 RRF로 결합하고 관계 가산점을 더한다.

    F-R3 필터를 다시 실행하지 않고 그 `Select`에 `.where()`/`.order_by()`/
    `.limit()`만 얹는다. 결과는 `final_score` 내림차순, 동점은 `chunk.id` 오름차순
    (재현성). `request.query`가 없으면 두 채널을 건너뛰고 하드 필터 통과분만 준다.

    Args:
        top_k: 채널당 상위 몇 개. 생략 시 `settings.HYBRID_SEARCH_TOP_K`.
    """
    k = top_k or settings.HYBRID_SEARCH_TOP_K
    base_stmt = apply_hard_filters(db, request)

    if not request.query:
        # 질의 없음 — 결정적 순서로 후보만 확보하고 관계 가산점만 적용한다.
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

    원래 `SearchMatch`를 `match`로 안고 간다 — F-R6이 검색 근거와 리랭킹 근거를
    둘 다 쓰고, 두 순위를 나란히 봐야 로그가 읽힌다.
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
    """후보 장소의 `PLACE` 행과 검증된 테마 태그 집합.

    `verified=true`만 센다 — `apply_hard_filters`와 같은 기준.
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

    `evidence.py`가 로그 행을 자기 세션에서 조립하므로 공개 함수다.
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
    """`RERANK_LOG` 행 1개를 조립만 한다 — 세션에 넣지도, 커밋하지도 않는다.

    커밋은 `evidence.py`가 자기 세션에서 한다. 조립 규칙이 두 벌이 되지 않도록
    양쪽이 이 함수를 공유한다.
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

    채점 규칙은 `app/rag/rerank.py`(순수 함수)에 있고, 여기서는 셋만 한다 —
    (1) 후보 장소의 DB 값을 순수 함수 입력으로 변환 (2) 채점·정렬
    (3) `RERANK_LOG` 기록. 정렬은 `rerank_score` 내림차순, 동점은 `chunk.id`
    오름차순(`hybrid_search()`와 같은 타이브레이크 — 재현성).

    Args:
        matches: `hybrid_search()`의 결과. 비어 있으면 빈 리스트(로그도 안 남김).
        persist_log: 생략 시 `settings.RERANK_LOG_ENABLED`. 로그 행은 `db.add()` +
            `db.flush()`까지만 하고 커밋은 호출부 몫이다. F-R6 경로는
            `persist_log=False`로 부르고 `evidence.py`가 별도 세션에서 커밋한다.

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
