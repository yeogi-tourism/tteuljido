"""TTJ027 — 벡터 임베딩 (`functional-spec.md` F-R2). `app/rag/chunking.py`(TTJ026)와
같은 원칙을 시도했다 — 이 모듈은 config 도, DB 세션도, `PlaceChunk` ORM 모델도 모른다.

**다만 chunking.py 만큼 "순수"하지는 않다.** F-R1(청킹)의 핵심 로직(문단 분할)은
정말로 입력→출력 변환뿐이라 완전히 순수 함수로 떨어졌지만, F-R2(임베딩)의 핵심 로직은
"텍스트를 벡터로 바꾸는" 외부 API 호출 자체다 — 이건 본질적으로 순수할 수 없다(I/O).
그래서 이 모듈이 순수하게 담당하는 건 실제로는 좁다: **무엇을 다시 임베딩해야 하는지
판정하는 것**과 **몇 개씩 나눠 보낼지**뿐이다. API 호출(`EmbeddingClient.embed()`)과
DB 갱신은 배치 진입점 `app/rag/collect_embeddings.py`가 한다 — `derive.py`(계산)와
`derive_metrics.py`(저장)가 나뉜 것과 같은 경계선이다.

증분 갱신 판정(F-R2 "바뀐 것만 다시 계산")은 `content_hash`(청크의 "현재" 내용 해시)와
`embedded_content_hash`(마지막으로 임베딩한 시점의 해시 스냅샷) 비교로 한다 — 왜 둘로
나눴는지는 `app/rag/models.py::PlaceChunk` docstring 참고.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import TypeVar

__all__ = [
    "EMBEDDING_BATCH_SIZE",
    "needs_embedding",
    "batched",
]

# `config.py::EMBEDDING_BATCH_SIZE`와 같은 기본값 — chunking.py가 CHUNK_TARGET_MIN 등을
# config 없이도 갖고 있는 것과 같은 이유(단위 테스트가 설정 로딩 없이 돌아가야 한다).
# 무료 티어 쿼터 실측 근거는 `config.py`·`gemini_provider.py` 모듈 docstring.
EMBEDDING_BATCH_SIZE = 80

T = TypeVar("T")


def needs_embedding(*, content_hash: str, embedded_content_hash: str | None) -> bool:
    """F-R2 증분 갱신 판정.

    `embedded_content_hash`가 `None`(한 번도 임베딩 안 됨)이거나 `content_hash`와
    다르면(내용이 바뀜) True. 같으면 재임베딩할 필요가 없다 — 완료 기준 "같은 내용의
    중복 벡터 없음"은 이 판정으로 재임베딩 자체를 건너뛰어 보장한다(UPDATE 조차
    안 함, 새 INSERT는 더더욱 없음).
    """
    return embedded_content_hash != content_hash


def batched(items: Sequence[T], size: int) -> Iterator[list[T]]:
    """`items`를 `size`개씩 잘라낸다. 무료 티어 분당 항목 수 쿼터(실측 100건, 여유
    둔 기본값 `EMBEDDING_BATCH_SIZE`=80) 안에서 한 번의 `embed()` 호출로 보내기
    위한 단위."""
    if size <= 0:
        raise ValueError("size 는 양수여야 한다")
    for i in range(0, len(items), size):
        yield list(items[i : i + size])
