"""`PLACE_CHUNK` — RAG 청크 (TTJ026 · TTJ027) · `RERANK_LOG` — 리랭킹 평가 로그 (TTJ030).
`data-model.md` PLACE_CHUNK / RERANK_LOG 절.

**`data-model.md` 정본보다 컬럼이 늘었다.** 정본은 `id`/`place_id`/`content`/`embedding`/
`content_hash`/`lang`/`source_api`/`fetched_at`만 적어 뒀지만, 실제 구현은 `region_id`·
`category`·`content_id`(place로부터 비정규화)·`chunk_type`·`theme`·`chunk_index`를
더 둔다. 근거:

1. **`content_id`/`region_id`/`category`는 `place_id` FK로 이미 조인 가능한데도 비정규화했다.**
   F-R1 완료 기준이 "원본 복원 가능"이고, 이 프로젝트 관례상 F-R3(TTJ028) 필수(hard) 필터의
   대상이 정확히 `region_id`다(`functional-spec.md` F-R3 표) — 검색 경로마다 매번 `place`
   조인을 강제하는 대신 필터 대상 컬럼을 청크 자체에 갖게 했다. `category`는 F-R3에서
   선호(soft) 조건이라 필터 성능상 필수는 아니지만, "이 청크가 어느 장소의 무엇에 대한
   설명인가"를 SQL 한 줄로 답하게 하는 게 "원본 복원" 완료 기준에 더 직접적으로 부합한다.
2. **`chunk_type`/`theme`/`chunk_index`는 F-R1 원문에 없던 축이다.** 이 요구사항이 "장소
   소개문 + 테마 상세정보"를 한 문장으로 묶어 적었지만 실제로는 출처(A1 개요 vs
   A6~A16 테마)와 신선도(overview는 정적, 테마는 테마별로 갱신 시점이 다르다)가 다른
   콘텐츠라 한 컬럼으로 구분할 수 없으면 "이 청크가 소개문인지 테마 설명인지"를 텍스트
   내용을 보고 추측해야 한다(`app/rag/chunking.py` 모듈 docstring 참고).

**`place_id`는 NOT NULL이다.** `PLACE`↔`PLACE_HUB`/`PLACE_RELATION`/`PLACE_THEME`/
`PLACE_MEDIA`가 명칭 매칭 상한(25%~75%) 때문에 전부 nullable FK를 썼던 것과 이유가
다르다 — 청크는 원본 텍스트(A1 `detailCommon2.overview`) 자체가 `PLACE.content_id`로
호출한 결과이므로 애초에 매칭 문제가 없다(장소 자체가 시작점). 테마 청크도 마찬가지로
`PLACE_THEME.place_id`가 이미 채워진 행에서만 만든다 — 매칭 안 된 테마 행(A7·A8 다수)은
청크로 만들 "장소"가 없으므로 대상에서 제외한다(`collect_chunks.py`).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.places.models import Place
from app.shared.db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class PlaceChunk(Base):
    """RAG 청크 1건. `content_id`로 원본 `PLACE`를 역추적할 수 있다(F-R1 완료 조건).

    **TTJ027(2026-09-01)이 임베딩 차원을 `vector(768)`로 확정했다** — 모델은
    `gemini-embedding-2`(실측 근거는 `shared/llm/gemini_provider.py` 모듈 docstring
    "임베딩" 절, 차원 선택 근거는 `config.py::EMBEDDING_DIMENSIONS`). HNSW 인덱스는
    마이그레이션에서 `WHERE deleted_at IS NULL` 부분 인덱스로 만든다 — 소프트 삭제된
    청크가 검색 인덱스에 애초에 들어가지 않게(F-R2 "검색 대상 제외" 완료 조건).

    **`embedded_content_hash`가 `content_hash`와 별도 컬럼인 이유.** F-R2 증분 갱신은
    "이 청크가 마지막으로 임베딩됐을 때의 해시"와 "지금 내용의 해시"를 비교해야
    하는데, `content_hash` 하나만 있으면 이걸 할 수 없다 — `collect_chunks.py`의
    `_upsert_chunk`가 내용이 바뀔 때마다 `content_hash`를 **즉시** 최신값으로
    덮어쓰기 때문이다(임베딩 배치가 돌기도 전에). 그래서 `embedded_content_hash`(=
    임베딩 시점에 박아 둔 스냅샷)를 따로 둬야 "바뀐 것만 다시 계산"이 성립한다 —
    `embedded_content_hash != content_hash`(NULL 포함)면 재임베딩 대상
    (`app/rag/embedding.py::needs_embedding`).

    **`deleted_at`은 TTJ027이 추가했다** — F-R2 "삭제된 원본 콘텐츠의 청크는 soft
    delete" 요구 때문. 다만 실제로 소프트 삭제되는 경로는 **테마 청크 중 재실행 시
    더 이상 만들어지지 않는 것**뿐이다(`collect_chunks.py::_soft_delete_stale_theme_chunks`).
    `PLACE` 행 자체가 지워지는 경우(TTJ013 병합)는 `place_id`가
    `ondelete="CASCADE"`라 청크가 이미 하드 삭제돼 있어 소프트 삭제할 대상이 없다 —
    이 컬럼은 "장소는 살아있지만 이 장소의 특정 테마 청크가 더는 유효하지 않다"는
    경우만 표현한다. overview 청크는 이미 있으면 재수집을 건너뛰므로(TTJ026 설계
    결정 2) 소프트 삭제 판정 대상이 아니다 — 이 한계는 TTJ026과 동일하게 남겨둔다.
    """

    __tablename__ = "place_chunk"
    __table_args__ = (
        # 재실행 안전성(collect_places.py 등과 같은 관례) — 같은 원본에서 다시 만든
        # 청크는 upsert 대상이지 새 행이 아니다.
        UniqueConstraint(
            "place_id", "chunk_type", "theme", "source_api", "chunk_index",
            name="uq_place_chunk_identity",
        ),
        # F-R3 필수(hard) 필터 — 지역·언어로 먼저 좁힌 뒤 벡터 검색(TTJ029).
        # place_id·region_id 단일 컬럼 인덱스는 아래 컬럼 정의의 `index=True`가 만든다 —
        # 여기 또 만들면 같은 컬럼에 인덱스가 중복된다.
        Index("ix_place_chunk_region_lang", "region_id", "lang"),
        # F-R4 벡터 검색(TTJ029) 준비 — HNSW·코사인 거리. `WHERE deleted_at IS NULL`
        # 부분 인덱스로 소프트 삭제된 청크를 인덱스 자체에서 배제한다(TTJ027).
        Index(
            "ix_place_chunk_embedding_hnsw", "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
            # 컬럼 객체가 이 시점(__table_args__ 는 컬럼 선언보다 위에 있다)엔 아직
            # 없어 text() 로 조건을 준다 — deleted_at.is_(None) 대신.
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)

    place_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("place.id", ondelete="CASCADE"), index=True
    )
    # place.content_id 비정규화 스냅샷 — 원본 복원·TTJ032 검증을 조인 없이 하기 위함
    content_id: Mapped[str] = mapped_column(String(20))
    region_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("region.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(8))  # place.category 비정규화 스냅샷

    chunk_type: Mapped[str] = mapped_column(String(10))  # overview | theme
    # chunk_type == "theme" 일 때만 값이 있다 (무장애|캠핑|걷기|웰니스|반려동물)
    theme: Mapped[str | None] = mapped_column(String(10), nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)

    content: Mapped[str] = mapped_column(Text)
    # TTJ027이 gemini-embedding-2 (768차원, config.py::EMBEDDING_DIMENSIONS) 로 확정
    embedding: Mapped[list[float] | None] = mapped_column(Vector(768), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64))  # sha256 hex, 청크 "현재" 내용 해시

    lang: Mapped[str] = mapped_column(String(5), default="ko")
    source_api: Mapped[str] = mapped_column(String(40))  # "A1:detailCommon2" 형식
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # 원본 수집 시각

    # F-R2 증분 갱신 키 — "임베딩된 시점의" content_hash 스냅샷. NULL이면 아직 임베딩
    # 안 됨. content_hash 와 다르면(NULL 포함) 재임베딩 대상 (TTJ027)
    embedded_content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 소프트 삭제 — 검색(TTJ028·029)은 이 컬럼이 NULL 인 행만 대상으로 한다.
    # 실제로 채워지는 경로는 PlaceChunk docstring 참고 (TTJ027)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    place: Mapped["Place"] = relationship()


class RerankLog(Base):
    """리랭킹 **1회 호출** = 행 1개 (`RERANK_LOG`, TTJ030). F-R5 완료 조건.

    F-R5 는 "결과 순서와 각 항목 점수를 평가 로그로 저장"을 완료 조건으로 요구하고,
    그 독자는 TTJ061(RAG 검색 품질 평가)이다.

    **후보별로 행을 나누지 않고 `results` jsonb 배열 하나에 담는다.** 평가의 단위가
    후보가 아니라 «질의 1건»이기 때문이다 — TTJ061 이 답해야 하는 질문은 "이 질의에
    대해 나온 순서가 타당한가"이지 "이 청크의 점수가 얼마인가"가 아니다. 후보를 행으로
    펴면 순서를 읽으려면 매번 GROUP BY 로 다시 묶어야 하고, 한 요청의 스냅샷이 여러
    행에 흩어져 부분 저장이 가능해진다. 이 프로젝트가 이미 같은 이유로 jsonb 를 쓴
    선례가 있다 — `OPPORTUNITY_CARD.score_inputs`(F-O1 성분 스냅샷),
    `API_FETCH_LOG.raw_response`, `JOB_RUN.summary`.

    **`weights` 를 반드시 함께 남긴다.** F-R5 원문이 "가중치는 설정값 — TTJ061~063
    평가로 보정"이라고 못박았으므로, 가중치는 앞으로 **바뀌는 값**이다. 어떤 가중치로
    나온 순서인지 없으면 보정 전후 로그를 나란히 놓고 비교할 수 없다 — 로그가
    남아 있는데도 평가에 쓸 수 없게 된다.

    **요청 원문(`request`)도 통째로 남긴다.** `region_code`·`query` 만 컬럼으로 빼
    조회 축으로 쓰고, 나머지 조건(`themes`/`categories`/`petAllowed`/…)은 스키마가
    늘어나도 마이그레이션 없이 따라가도록 jsonb 에 둔다.
    """

    __tablename__ = "rerank_log"
    __table_args__ = (
        Index("ix_rerank_log_region_created", "region_code", "created_at"),
        Index("ix_rerank_log_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)

    # 조회 축 — TTJ061 이 "이 지역/이 질의의 최근 결과"를 바로 뽑을 수 있게 뺀 컬럼.
    # 값 자체는 `request` 안에도 그대로 들어 있다(중복은 의도적).
    region_code: Mapped[str] = mapped_column(String(5))
    query: Mapped[str | None] = mapped_column(Text, nullable=True)

    request: Mapped[dict] = mapped_column(JSONB)   # EvidenceRequest 전체 스냅샷
    weights: Mapped[dict] = mapped_column(JSONB)   # 설정 원본 RERANK_WEIGHT_* 4개

    candidate_count: Mapped[int] = mapped_column(Integer)  # 리랭킹 입력(=검색 결과) 수
    logged_count: Mapped[int] = mapped_column(Integer)     # results 에 실제로 담긴 수

    # 순서대로. 원소: rank·chunkId·placeId·contentId·name·category·
    # conditionFit·themeFit·connectivity·dataCompleteness·rerankScore·
    # effectiveWeights·excluded·searchFinalScore·keywordRank·vectorRank·reasons
    results: Mapped[list] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
