"""TTJ061 RAG 검색 품질 평가 — 평가셋 정의 + 지표 계산.

측정 대상은 F-R3 필터 → F-R4 하이브리드 검색 → F-R5 리랭킹 두 단계(`search`/`rerank`)다.
정답 집합은 사람이 고르지 않고 `PLACE_THEME.verified=true` 인 실제 장소에서 파생한다.
배치 진입점은 `apps/api/scripts/rag_eval.py`.

판정/통과 기준이 아니라 **점수 기록**이 목적이다 (`docs/spec/test-plan.md` 8장).
상세: docs/spec/functional-spec.md F-R9.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.places.models import Place, PlaceTheme
from app.rag.models import PlaceChunk
from app.rag.schema import EvidenceRequest
from app.rag.search import (
    THEME_BARRIER_FREE,
    THEME_PET_ALLOWED,
    RerankedMatch,
    SearchMatch,
    apply_hard_filters,
    hybrid_search,
    rerank,
)
from app.regions.models import Region

__all__ = [
    "EVAL_QUESTIONS",
    "AnswerSet",
    "EvalQuestion",
    "EvalReport",
    "PlaceHit",
    "QuestionResult",
    "StageMetrics",
    "answer_set",
    "default_k_values",
    "evaluate",
    "evaluate_question",
    "precision_at_k",
    "recall_at_k",
]

CHUNCHEON = "51110"
GOKSEONG = "12720"


# ---------------------------------------------------------------------------
# 평가셋 — 질문은 사람이 쓰고, 정답 집합은 DB 에서 파생한다
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EvalQuestion:
    """평가 질문 1건.

    `themes`/`barrier_free`/`pet_allowed` 는 그대로 `EvidenceRequest` 로 넘어가고,
    동시에 정답 집합의 정의(`answer_themes`)이기도 하다 — 정답을 따로 손으로 적지
    않으므로 질문과 정답이 어긋날 수 없다.
    """

    id: str
    family: str  # T(자연어) | S(선호 테마) | H(필수 필터) | Z(근거 없음)
    region_code: str
    query: str
    theme: str | None = None  # 이 질문이 겨냥하는 테마. 정답 집합의 기준
    themes: tuple[str, ...] = ()  # 선호(soft) 조건으로 넘길 테마
    barrier_free: bool = False  # 필수(hard) 조건
    pet_allowed: bool = False  # 필수(hard) 조건
    note: str = ""

    @property
    def answer_themes(self) -> tuple[str, ...]:
        """정답 집합이 만족해야 하는 검증 테마 태그 전부(교집합)."""
        out: list[str] = []
        if self.theme:
            out.append(self.theme)
        if self.barrier_free and THEME_BARRIER_FREE not in out:
            out.append(THEME_BARRIER_FREE)
        if self.pet_allowed and THEME_PET_ALLOWED not in out:
            out.append(THEME_PET_ALLOWED)
        return tuple(out)


# 질문 목록. **실제로 `PLACE_THEME.verified=true` 인 장소가 있는 조합만** 정답이
# 있는 질문으로 쓰고, 0건인 조합은 "0건이 정답"인 Z 계열로 명시해 둔다
# (곡성 반려동물·웰니스, 두 지역 걷기·캠핑 — 근거는 F-R9 절).
EVAL_QUESTIONS: tuple[EvalQuestion, ...] = (
    # --- T: 자연어 질의만. 테마를 조건으로 알려주지 않는다(순수 검색 품질) ---
    EvalQuestion(
        id="T-51110-무장애-a", family="T", region_code=CHUNCHEON, theme="무장애",
        query="춘천에서 휠체어로도 편하게 둘러볼 수 있는 곳",
        note="조사 포함 자연어",
    ),
    EvalQuestion(
        id="T-51110-무장애-b", family="T", region_code=CHUNCHEON, theme="무장애",
        query="무장애 관광지",
        note="조사 없는 명사구",
    ),
    EvalQuestion(
        id="T-51110-반려동물-a", family="T", region_code=CHUNCHEON, theme="반려동물",
        query="춘천에서 반려동물과 함께 갈 만한 곳",
        note="조사 포함 자연어",
    ),
    EvalQuestion(
        id="T-51110-반려동물-b", family="T", region_code=CHUNCHEON, theme="반려동물",
        query="반려동물 동반 카페",
        note="조사 없는 명사구",
    ),
    EvalQuestion(
        id="T-51110-웰니스-a", family="T", region_code=CHUNCHEON, theme="웰니스",
        query="춘천에서 몸과 마음을 쉬게 할 수 있는 곳",
        note="조사 포함 자연어. 정답 3곳뿐",
    ),
    EvalQuestion(
        id="T-51110-웰니스-b", family="T", region_code=CHUNCHEON, theme="웰니스",
        query="웰니스 온천 힐링",
        note="조사 없는 명사구",
    ),
    EvalQuestion(
        id="T-12720-무장애-a", family="T", region_code=GOKSEONG, theme="무장애",
        query="곡성에서 유모차나 휠체어로 다니기 좋은 곳",
        note="조사 포함 자연어",
    ),
    EvalQuestion(
        id="T-12720-무장애-b", family="T", region_code=GOKSEONG, theme="무장애",
        query="무장애 여행지",
        note="조사 없는 명사구",
    ),
    # --- S: 같은 질의에 선호(soft) 테마를 얹었을 때의 변화 ---
    # 주의: `themes` 는 F-R5 조건적합도의 입력이라 정답 태그 보유가 점수에 직접
    # 반영된다. T 계열과의 차이를 보는 용도이지, 이 값 자체가 검색 품질은 아니다.
    EvalQuestion(
        id="S-51110-무장애", family="S", region_code=CHUNCHEON, theme="무장애",
        themes=("무장애",), query="춘천에서 휠체어로도 편하게 둘러볼 수 있는 곳",
    ),
    EvalQuestion(
        id="S-51110-반려동물", family="S", region_code=CHUNCHEON, theme="반려동물",
        themes=("반려동물",), query="춘천에서 반려동물과 함께 갈 만한 곳",
    ),
    EvalQuestion(
        id="S-51110-웰니스", family="S", region_code=CHUNCHEON, theme="웰니스",
        themes=("웰니스",), query="춘천에서 몸과 마음을 쉬게 할 수 있는 곳",
    ),
    EvalQuestion(
        id="S-12720-무장애", family="S", region_code=GOKSEONG, theme="무장애",
        themes=("무장애",), query="곡성에서 유모차나 휠체어로 다니기 좋은 곳",
    ),
    # --- H: 필수(hard) 필터. 정밀도보다 **조건 위반 0건**이 관심사다 ---
    EvalQuestion(
        id="H-51110-무장애", family="H", region_code=CHUNCHEON,
        barrier_free=True, query="춘천 무장애 여행 코스",
    ),
    EvalQuestion(
        id="H-12720-무장애", family="H", region_code=GOKSEONG,
        barrier_free=True, query="곡성 무장애 여행 코스",
    ),
    EvalQuestion(
        id="H-51110-반려동물", family="H", region_code=CHUNCHEON,
        pet_allowed=True, query="춘천 반려견 동반 여행",
    ),
    EvalQuestion(
        id="H-51110-무장애+반려동물", family="H", region_code=CHUNCHEON,
        barrier_free=True, pet_allowed=True, query="춘천 무장애 반려동물 동반",
        note="두 필수 조건 동시. 정답은 교집합",
    ),
    # --- Z: 정답 0건이 맞는 질문 ---
    EvalQuestion(
        id="Z-12720-반려동물", family="Z", region_code=GOKSEONG,
        pet_allowed=True, query="곡성에서 반려동물과 갈 만한 곳",
        note="곡성 반려동물 `PLACE_THEME` 0행 — 필수 필터가 걸리면 0건이 정답",
    ),
    EvalQuestion(
        id="Z-51110-걷기", family="Z", region_code=CHUNCHEON, theme="걷기",
        query="춘천 걷기 좋은 둘레길",
        note="A8 걷기 144행 전량 `place_id` 미매칭 — 정답 0건",
    ),
    EvalQuestion(
        id="Z-12720-걷기", family="Z", region_code=GOKSEONG, theme="걷기",
        query="곡성 섬진강 따라 걷는 길",
        note="같은 사유로 정답 0건",
    ),
    EvalQuestion(
        id="Z-51110-캠핑", family="Z", region_code=CHUNCHEON, theme="캠핑",
        query="춘천 캠핑장",
        note="A7 캠핑 3,098행 전량 `place_id` 미매칭 — 정답 0건",
    ),
    EvalQuestion(
        id="Z-12720-캠핑", family="Z", region_code=GOKSEONG, theme="캠핑",
        query="곡성 오토캠핑장",
        note="같은 사유로 정답 0건",
    ),
)


def default_k_values() -> tuple[int, ...]:
    """`(5, 10, HYBRID_SEARCH_TOP_K)`. 5·10은 코스 길이(S5 5~8곳) 근처의 실사용
    구간이고, 마지막 값은 설정을 그대로 따라가 K가 설정과 어긋나지 않게 한다."""
    return (5, 10, settings.HYBRID_SEARCH_TOP_K)


# ---------------------------------------------------------------------------
# 정답 집합
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AnswerSet:
    """질문 1건의 정답 장소 집합 (`content_id`).

    `answer_themes` 를 **전부** 가진(`verified=true`) 그 지역의 `PLACE` 다.
    질문이 테마를 겨냥하지 않으면(H 계열 중 필터만 있는 경우 포함) 조건이 없을 수
    없다 — `answer_themes` 가 비면 정답 집합도 비운다(측정 대상에서 빠진다).
    """

    themes: tuple[str, ...]
    content_ids: frozenset[str]
    with_chunks: int  # 그중 살아 있는 청크가 하나라도 있는 장소 수 (검색 가능한 몫)


def answer_set(db: Session, question: EvalQuestion) -> AnswerSet:
    """`PLACE_THEME.verified=true` 로 정답 집합을 파생한다. 사람이 고르지 않는다."""
    themes = question.answer_themes
    if not themes:
        return AnswerSet(themes=(), content_ids=frozenset(), with_chunks=0)

    region_id = db.scalar(
        select(Region.id).where(Region.ldong_code == question.region_code)
    )
    if region_id is None:
        return AnswerSet(themes=themes, content_ids=frozenset(), with_chunks=0)

    stmt = select(Place.id, Place.content_id).where(Place.region_id == region_id)
    for theme in themes:
        stmt = stmt.where(
            select(PlaceTheme.id)
            .where(
                PlaceTheme.place_id == Place.id,
                PlaceTheme.theme == theme,
                PlaceTheme.verified.is_(True),
            )
            .exists()
        )
    rows = db.execute(stmt).all()
    place_ids = {pid for pid, _ in rows}

    with_chunks = 0
    if place_ids:
        with_chunks = db.scalar(
            select(func.count(func.distinct(PlaceChunk.place_id))).where(
                PlaceChunk.place_id.in_(place_ids), PlaceChunk.deleted_at.is_(None)
            )
        ) or 0

    return AnswerSet(
        themes=themes,
        content_ids=frozenset(cid for _, cid in rows),
        with_chunks=with_chunks,
    )


# ---------------------------------------------------------------------------
# 지표 (순수 함수)
# ---------------------------------------------------------------------------


def precision_at_k(ranked: list[str], answer: frozenset[str], k: int) -> float | None:
    """상위 K개 중 정답 비율. **분모는 `min(k, 실제 반환 수)`** — 후보가 K보다 적을
    때 K로 나누면 "덜 뽑았다"가 "틀렸다"로 둔갑한다. 반환이 0건이면 `None`."""
    head = ranked[:k]
    if not head:
        return None
    return sum(1 for cid in head if cid in answer) / len(head)


def recall_at_k(ranked: list[str], answer: frozenset[str], k: int) -> float | None:
    """상위 K개가 정답 집합의 몇 %를 덮는지. 정답이 없으면 `None`.
    정답이 K보다 많으면 상한이 `k/|answer|` 라 절대값 비교는 무의미하다 — 같은
    평가셋 안에서 회차 간 비교용."""
    if not answer:
        return None
    return sum(1 for cid in ranked[:k] if cid in answer) / len(answer)


# ---------------------------------------------------------------------------
# 파이프라인 실행 결과 → 장소 단위로 접기
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlaceHit:
    """검색 결과를 장소 단위로 접은 것. 순위는 그 장소가 처음 나온 자리다
    (`evidence.py::_assemble_places` 와 같은 규칙)."""

    place_id: uuid.UUID
    content_id: str
    name: str
    region_id: uuid.UUID
    lang_values: frozenset[str]
    chunk_themes: frozenset[str]  # 이 장소가 물고 온 테마 청크의 theme 값
    has_overview: bool
    data_completeness: float | None
    score: float


def _fold_search(matches: list[SearchMatch], places: dict[uuid.UUID, Place]) -> list[PlaceHit]:
    return _fold(
        [(m.chunk, m.final_score) for m in matches], places
    )


def _fold_rerank(ranked: list[RerankedMatch]) -> list[PlaceHit]:
    return _fold(
        [(r.match.chunk, r.rerank_score) for r in ranked],
        {r.place.id: r.place for r in ranked},
    )


def _fold(
    items: list[tuple[PlaceChunk, float]], places: dict[uuid.UUID, Place]
) -> list[PlaceHit]:
    order: list[uuid.UUID] = []
    langs: dict[uuid.UUID, set[str]] = {}
    themes: dict[uuid.UUID, set[str]] = {}
    overview: dict[uuid.UUID, bool] = {}
    score: dict[uuid.UUID, float] = {}

    for chunk, value in items:
        pid = chunk.place_id
        if pid not in score:
            order.append(pid)
            score[pid] = value
        langs.setdefault(pid, set()).add(chunk.lang)
        if chunk.chunk_type == "theme" and chunk.theme:
            themes.setdefault(pid, set()).add(chunk.theme)
        if chunk.chunk_type == "overview":
            overview[pid] = True

    out: list[PlaceHit] = []
    for pid in order:
        place = places.get(pid)
        if place is None:
            continue
        out.append(
            PlaceHit(
                place_id=pid,
                content_id=place.content_id,
                name=place.name,
                region_id=place.region_id,
                lang_values=frozenset(langs.get(pid, set())),
                chunk_themes=frozenset(themes.get(pid, set())),
                has_overview=overview.get(pid, False),
                data_completeness=(
                    float(place.data_completeness)
                    if place.data_completeness is not None
                    else None
                ),
                score=score[pid],
            )
        )
    return out


# ---------------------------------------------------------------------------
# 질문 1건 평가
# ---------------------------------------------------------------------------


@dataclass
class StageMetrics:
    """한 단계(`search` 또는 `rerank`)의 지표."""

    returned_places: int
    precision: dict[int, float | None] = field(default_factory=dict)
    recall: dict[int, float | None] = field(default_factory=dict)
    # 근거 적합도 — 상위 K 중 **정답으로 맞힌 장소**가 그 테마의 근거 청크를 실제로
    # 물고 왔는지. 맞힌 장소가 없으면 None
    evidence_theme_hit: dict[int, float | None] = field(default_factory=dict)
    # 근거 적합도(보조) — 상위 K 장소의 `PLACE.data_completeness` 평균
    mean_data_completeness: dict[int, float | None] = field(default_factory=dict)
    violations: int = 0
    violation_details: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "returnedPlaces": self.returned_places,
            "precisionAtK": {str(k): v for k, v in self.precision.items()},
            "recallAtK": {str(k): v for k, v in self.recall.items()},
            "evidenceThemeHitAtK": {
                str(k): v for k, v in self.evidence_theme_hit.items()
            },
            "meanDataCompletenessAtK": {
                str(k): v for k, v in self.mean_data_completeness.items()
            },
            "violations": self.violations,
            "violationDetails": self.violation_details[:10],
        }


@dataclass
class QuestionResult:
    question: EvalQuestion
    answer: AnswerSet
    stages: dict[str, StageMetrics]
    candidate_chunks: int  # F-R3 필터를 통과한 청크 수 (검색 이전의 모집단)
    keyword_hits: int
    vector_hits: int
    # 벡터 채널이 살아 있었는지. 후보가 있고 질의가 있는데 벡터 순위가 하나도 없으면
    # 임베딩 호출이 실패한 것이다(`_embed_query`는 실패를 `None`으로 삼키고 키워드
    # 채널만으로 진행한다). 후보가 0건이면 판정 불가라 `None`.
    vector_channel: bool | None
    # 리랭킹 성분 평균 — 지표가 아니라 다음 세션의 진단용 (F-R9 절 참고)
    mean_condition_fit: float | None
    mean_theme_fit: float | None

    def as_dict(self) -> dict:
        return {
            "id": self.question.id,
            "family": self.question.family,
            "regionCode": self.question.region_code,
            "query": self.question.query,
            "theme": self.question.theme,
            "softThemes": list(self.question.themes),
            "barrierFree": self.question.barrier_free,
            "petAllowed": self.question.pet_allowed,
            "answerThemes": list(self.answer.themes),
            "answerSize": len(self.answer.content_ids),
            "answerWithChunks": self.answer.with_chunks,
            "candidateChunks": self.candidate_chunks,
            "keywordChannelHits": self.keyword_hits,
            "vectorChannelHits": self.vector_hits,
            "vectorChannelAvailable": self.vector_channel,
            "meanConditionFit": self.mean_condition_fit,
            "meanThemeFit": self.mean_theme_fit,
            "stages": {name: m.as_dict() for name, m in self.stages.items()},
        }


def _build_request(question: EvalQuestion, limit: int) -> EvidenceRequest:
    return EvidenceRequest(
        regionCode=question.region_code,
        query=question.query,
        themes=list(question.themes),
        barrierFree=question.barrier_free or None,
        petAllowed=question.pet_allowed or None,
        limit=limit,
    )


def _violations(
    hits: list[PlaceHit],
    question: EvalQuestion,
    region_id: uuid.UUID | None,
    verified: dict[uuid.UUID, frozenset[str]],
    lang: str,
) -> tuple[int, list[str]]:
    """F-R3 필수 조건(지역·언어·무장애·반려동물)을 실제로 어긴 결과 수.

    `apply_hard_filters` 가 SQL `WHERE` 로 배제하므로 정상이면 항상 0이다 — 그
    보장이 살아 있는지를 결과 쪽에서 되짚는다(`hard_filter_smoke.py` 와 같은 검증).
    """
    count = 0
    details: list[str] = []
    for hit in hits:
        broken: list[str] = []
        if region_id is not None and hit.region_id != region_id:
            broken.append("regionCode")
        if hit.lang_values - {lang}:
            broken.append("lang")
        tags = verified.get(hit.place_id, frozenset())
        if question.barrier_free and THEME_BARRIER_FREE not in tags:
            broken.append("barrierFree")
        if question.pet_allowed and THEME_PET_ALLOWED not in tags:
            broken.append("petAllowed")
        if broken:
            count += 1
            details.append(f"{hit.name}({hit.content_id}): {', '.join(broken)}")
    return count, details


def _stage_metrics(
    hits: list[PlaceHit],
    answer: AnswerSet,
    question: EvalQuestion,
    k_values: tuple[int, ...],
    region_id: uuid.UUID | None,
    verified: dict[uuid.UUID, frozenset[str]],
    lang: str,
) -> StageMetrics:
    ranked = [h.content_id for h in hits]
    metrics = StageMetrics(returned_places=len(hits))
    by_content = {h.content_id: h for h in hits}

    for k in k_values:
        head = ranked[:k]
        # 정답 집합이 비면 정밀도는 «0점»이 아니라 **정의되지 않는다** — Z 계열을
        # 0으로 세면 평균이 정답 유무에 좌우된다. 그 질문의 관심사는 조건 위반률이다.
        metrics.precision[k] = (
            precision_at_k(ranked, answer.content_ids, k)
            if answer.content_ids
            else None
        )
        metrics.recall[k] = recall_at_k(ranked, answer.content_ids, k)

        correct = [cid for cid in head if cid in answer.content_ids]
        if correct and question.answer_themes:
            wanted = set(question.answer_themes)
            metrics.evidence_theme_hit[k] = sum(
                1 for cid in correct if by_content[cid].chunk_themes & wanted
            ) / len(correct)
        else:
            metrics.evidence_theme_hit[k] = None

        completeness = [
            by_content[cid].data_completeness
            for cid in head
            if by_content[cid].data_completeness is not None
        ]
        metrics.mean_data_completeness[k] = (
            sum(completeness) / len(completeness) if completeness else None
        )

    metrics.violations, metrics.violation_details = _violations(
        hits, question, region_id, verified, lang
    )
    return metrics


def evaluate_question(
    db: Session,
    question: EvalQuestion,
    k_values: tuple[int, ...] | None = None,
) -> QuestionResult:
    """질문 1건에 대해 F-R4·F-R5를 실제로 돌리고 지표를 계산한다.

    `rerank(persist_log=False)` — 평가 실행은 `RERANK_LOG` 에 남기지 않는다
    (사유는 F-R9 절).
    """
    ks = k_values or default_k_values()
    limit = max(ks)
    request = _build_request(question, limit)

    candidate_chunks = db.scalar(
        select(func.count()).select_from(apply_hard_filters(db, request).subquery())
    ) or 0

    # 프로덕션(`evidence.py`)과 같은 규칙으로 채널당 K를 넓힌다
    top_k = max(settings.HYBRID_SEARCH_TOP_K, limit)
    matches = hybrid_search(db, request, top_k=top_k)
    ranked = rerank(db, request, matches, persist_log=False)

    answer = answer_set(db, question)
    region_id = db.scalar(
        select(Region.id).where(Region.ldong_code == question.region_code)
    )

    place_ids = {m.chunk.place_id for m in matches}
    places = (
        {p.id: p for p in db.scalars(select(Place).where(Place.id.in_(place_ids)))}
        if place_ids
        else {}
    )
    verified = _verified_tags(db, place_ids)

    search_hits = _fold_search(matches, places)
    rerank_hits = _fold_rerank(ranked)

    stages = {
        "search": _stage_metrics(
            search_hits, answer, question, ks, region_id, verified, request.lang
        ),
        "rerank": _stage_metrics(
            rerank_hits, answer, question, ks, region_id, verified, request.lang
        ),
    }

    cond = [r.components.condition_fit for r in ranked if r.components.condition_fit is not None]
    theme_fits = [r.components.theme_fit for r in ranked if r.components.theme_fit is not None]

    vector_hits = sum(1 for m in matches if m.vector_rank is not None)
    if candidate_chunks == 0 or not request.query:
        vector_channel: bool | None = None
    else:
        vector_channel = vector_hits > 0

    return QuestionResult(
        question=question,
        answer=answer,
        stages=stages,
        candidate_chunks=candidate_chunks,
        keyword_hits=sum(1 for m in matches if m.keyword_rank is not None),
        vector_hits=vector_hits,
        vector_channel=vector_channel,
        mean_condition_fit=sum(cond) / len(cond) if cond else None,
        mean_theme_fit=sum(theme_fits) / len(theme_fits) if theme_fits else None,
    )


def _verified_tags(
    db: Session, place_ids: set[uuid.UUID]
) -> dict[uuid.UUID, frozenset[str]]:
    if not place_ids:
        return {}
    rows = db.execute(
        select(PlaceTheme.place_id, PlaceTheme.theme)
        .where(PlaceTheme.place_id.in_(place_ids), PlaceTheme.verified.is_(True))
        .distinct()
    ).all()
    out: dict[uuid.UUID, set[str]] = {}
    for pid, theme in rows:
        out.setdefault(pid, set()).add(theme)
    return {pid: frozenset(v) for pid, v in out.items()}


# ---------------------------------------------------------------------------
# 평가셋 전체
# ---------------------------------------------------------------------------


@dataclass
class EvalReport:
    k_values: tuple[int, ...]
    results: list[QuestionResult]

    def summary(self) -> dict:
        """계열(T/S/H/Z)·단계별 평균과 조건 위반률. **정답이 있는 질문만** 정밀도
        평균에 넣는다 — Z 계열(정답 0건)을 0점으로 세면 평균이 정답 유무에 좌우된다."""
        out: dict = {}
        for stage in ("search", "rerank"):
            stage_out: dict = {}
            for k in self.k_values:
                for name, picker in (
                    ("precisionAtK", lambda m, k=k: m.precision.get(k)),
                    ("recallAtK", lambda m, k=k: m.recall.get(k)),
                    ("evidenceThemeHitAtK", lambda m, k=k: m.evidence_theme_hit.get(k)),
                    (
                        "meanDataCompletenessAtK",
                        lambda m, k=k: m.mean_data_completeness.get(k),
                    ),
                ):
                    values = [
                        v
                        for r in self.results
                        if (v := picker(r.stages[stage])) is not None
                    ]
                    stage_out.setdefault(name, {})[str(k)] = (
                        round(sum(values) / len(values), 6) if values else None
                    )
            returned = sum(r.stages[stage].returned_places for r in self.results)
            violations = sum(r.stages[stage].violations for r in self.results)
            stage_out["returnedPlaces"] = returned
            stage_out["violations"] = violations
            stage_out["conditionViolationRate"] = (
                round(violations / returned, 6) if returned else None
            )
            out[stage] = stage_out

        out["byFamily"] = {
            fam: {
                "questions": len(rows),
                "meanPrecisionAtK": {
                    str(k): (
                        round(sum(vals) / len(vals), 6)
                        if (
                            vals := [
                                v
                                for r in rows
                                if (v := r.stages["rerank"].precision.get(k)) is not None
                            ]
                        )
                        else None
                    )
                    for k in self.k_values
                },
                "zeroAnswerQuestions": sum(1 for r in rows if not r.answer.content_ids),
            }
            for fam in sorted({r.question.family for r in self.results})
            if (rows := [r for r in self.results if r.question.family == fam])
        }
        out["questionCount"] = len(self.results)
        out["vectorChannelUnavailable"] = [
            r.question.id for r in self.results if r.vector_channel is False
        ]
        return out


def evaluate(
    db: Session,
    questions: tuple[EvalQuestion, ...] = EVAL_QUESTIONS,
    k_values: tuple[int, ...] | None = None,
    sleep_seconds: float = 0.0,
) -> EvalReport:
    """평가셋 전체 실행.

    Args:
        sleep_seconds: 질문 사이 대기. 질문 1건당 쿼리 임베딩을 1회 부르는데,
            무료 티어 분당 한도에 걸리면 그 질문만 벡터 채널 없이 측정돼 회차 간
            비교가 깨진다. 실패는 `vector_channel=False` 로 드러난다.
    """
    ks = k_values or default_k_values()
    results: list[QuestionResult] = []
    for i, question in enumerate(questions):
        if i and sleep_seconds > 0:
            time.sleep(sleep_seconds)
        results.append(evaluate_question(db, question, ks))
    return EvalReport(k_values=ks, results=results)
