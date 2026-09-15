"""LLM 어댑터 최소 계약 (`docs/spec/prompt-spec.md` 0-1장).

프롬프트 원문은 프로바이더 중립으로 쓰고, 프로바이더별 차이는 이 인터페이스를 구현하는
어댑터(`mock_provider.py`, `gemini_provider.py`)가 흡수한다. 도메인 코드(`proposals/`,
`documents/` 등)는 `LLMClient`만 알고, 구체 프로바이더 SDK를 직접 import하지 않는다
(`factory.py`가 유일한 조립 지점).
"""

from dataclasses import dataclass
from typing import Literal, Protocol

# "complete" — 정상 종료. "max_tokens" — max_output_tokens 에 걸려 잘림(F-Q2 재시도 대상).
# "refusal" — 프로바이더가 안전 등의 이유로 거부. "error" — 그 외 실패(네트워크·파싱 등).
StopReason = Literal[
    "complete", "max_tokens", "refusal", "rate_limited", "error"
]

# "strict" — 근거 검증·구조화 출력 위주. "balanced" — 기획서 본문. "creative" — 홍보 카피.
# 프로필→모델 매핑은 프로바이더 어댑터 책임 (`config.py` LLM_MODEL_STRICT/_BALANCED/_CREATIVE).
Profile = Literal["strict", "balanced", "creative"]


@dataclass
class LLMResult:
    text: str
    parsed: dict | None  # schema 를 줬으면 파싱 결과. 파싱 실패 시 None (text 는 원문 유지)
    input_tokens: int
    output_tokens: int
    stop_reason: StopReason
    model: str
    latency_ms: int
    # stop_reason="rate_limited"일 때만 프로바이더가 응답에서 파싱해 준 대기 시간(초).
    # `EmbeddingResult.retry_after_sec`와 같은 목적 — 없으면 None.
    retry_after_sec: float | None = None


class LLMClient(Protocol):
    def generate(
        self,
        system: str,
        user: str,
        schema: dict | None,
        profile: Profile,
        max_output_tokens: int,
    ) -> LLMResult:
        """system/user 프롬프트로 텍스트(또는 스키마 강제 시 구조화 데이터)를 생성한다.

        Args:
            system: SYSTEM 블록 — `preamble.SP_CORE` 를 포함해 호출부가 조립한다.
            user: DATA + 지시가 합쳐진 완성본.
            schema: JSON Schema. `None`이면 자유 텍스트, 있으면 그 형태로 강제한다.
            profile: "strict" | "balanced" | "creative" — 쓸 모델을 결정한다.
            max_output_tokens: 출력 토큰 상한.

        Returns:
            `LLMResult`. **`stop_reason`을 먼저 확인한 뒤 `text`를 읽는다** — 거절·
            토큰초과 시 본문이 비었거나 잘려 있고, 그대로 파싱하면 재시도 카운터만
            소모한다(`prompt-spec.md` 0-1장 경고 그대로).
        """
        ...


# ---------------------------------------------------------------------------
# 임베딩 (TTJ027, `functional-spec.md` F-R2)
# ---------------------------------------------------------------------------
#
# `LLMClient` 와 별도 Protocol 로 뒀다 — 계약 모양 자체가 다르다. `generate()`는
# system/user/profile 로 텍스트를 만들고, 임베딩은 텍스트 목록 → 벡터 목록으로
# "생성"이 아니라 "변환"이다(system 프롬프트도, strict/balanced/creative 프로필도
# 개념이 없다). 하나의 Protocol에 억지로 합치면 둘 다 안 쓰는 파라미터가 늘어난다.
#
# **재시도는 이 계약 밖이다.** `GeminiProvider.generate()`가 실패 시 예외를 던지지
# 않고 `stop_reason="error"`로 돌려주고 재시도 여부(F-Q2)를 호출부에 맡기는 것과
# 같은 원칙 — `embed()`도 단발 호출 1회만 하고, 무료 티어 분당 한도(429)를 만나면
# 재시도 루프를 돌지 않고 그 자리에서 실패를 구조화해 돌려준다. 호출부
# (`app/rag/collect_embeddings.py`)가 재실행 여부를 정한다 — idempotent 배치라
# 1분 뒤 재실행이 곧 재시도다.

EmbeddingErrorKind = Literal["quota", "auth", "other"]


@dataclass
class EmbeddingResult:
    vectors: list[list[float]] | None  # 입력 순서와 1:1. 실패 시 None
    model: str
    dimensions: int
    status: Literal["ok", "error"]
    error_kind: EmbeddingErrorKind | None = None
    error_message: str | None = None
    # 429(쿼터 초과)일 때 프로바이더가 응답에서 파싱해 준 대기 시간(초). 있으면
    # 호출부가 이 값만큼 쉬고 재시도하는 게 무의미한 재시도보다 낫다.
    retry_after_sec: float | None = None
    latency_ms: int = 0


class EmbeddingClient(Protocol):
    def embed(self, texts: list[str]) -> EmbeddingResult:
        """텍스트 목록 → 벡터 목록. **한 번의 프로바이더 호출로 묶어서** 처리한다
        (호출부가 자체적으로 텍스트 개수를 배치 크기로 미리 나눠 넘긴다 —
        `app/rag/embedding.py::batched()`).

        Args:
            texts: 임베딩할 청크 본문 목록. 순서가 결과 `vectors`의 순서와 같다.

        Returns:
            `EmbeddingResult`. `status="ok"`면 `len(vectors) == len(texts)`가
            보장된다. `status="error"`면 `vectors is None`이고 `error_kind`로
            원인(쿼터/인증/기타)을 구분한다 — TTJ020이 429를 뭉뚱그려 "실패"로
            남기지 않고 원인을 구체화한 것과 같은 이유다.
        """
        ...
