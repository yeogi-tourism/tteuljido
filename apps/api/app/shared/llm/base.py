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
