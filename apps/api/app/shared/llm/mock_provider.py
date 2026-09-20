"""`LLM_PROVIDER=mock`(기본값)일 때 쓰는 결정적 구현.

실키 없이도 전 구간 개발이 가능하게 하는 것이 유일한 목적 — `rag/evidence.py`의
`build_mock_evidence_package`와 같은 이유다. **실제 프롬프트 내용을 이해하지 않는다** —
`schema`가 있으면 스키마 모양대로 더미값을 채워 반환하고, 없으면 고정 문자열을 돌려준다.
호출부가 `LLMResult`를 다루는 코드(파싱, `stop_reason` 분기)를 실프로바이더 전환 없이
미리 검증할 수 있으면 충분하다.
"""

import hashlib
import random
import time
from typing import Any

from app.shared.llm.base import EmbeddingResult, LLMResult, Profile

_FALLBACK_TEXT = (
    "[mock] LLM_PROVIDER=mock 상태의 더미 응답이다. 실제 프로바이더로 바꾸려면 "
    ".env 에 LLM_PROVIDER=gemini, LLM_API_KEY=<발급받은 키> 를 넣는다."
)


def _dummy_value(node: dict[str, Any]) -> Any:
    """JSON Schema 노드 하나를 보고 타입에 맞는 더미값을 만든다.

    스키마 검증 통과가 목적이 아니라 "이 모양의 데이터가 온다"는 걸 호출부가 미리
    다뤄볼 수 있게 하는 것이 목적이라, `enum`·`const`·복잡한 조합(`oneOf` 등)은
    첫 값이나 단순 근사로 처리하고 깊이 파고들지 않는다.
    """
    if "const" in node:
        return node["const"]
    if node.get("enum"):
        return node["enum"][0]

    schema_type = node.get("type")
    if schema_type == "object" or "properties" in node:
        return {
            key: _dummy_value(sub)
            for key, sub in node.get("properties", {}).items()
        }
    if schema_type == "array":
        item_schema = node.get("items", {"type": "string"})
        return [_dummy_value(item_schema)]
    if schema_type == "integer":
        return 0
    if schema_type == "number":
        return 0.0
    if schema_type == "boolean":
        return False
    if schema_type == "null":
        return None
    # string 이거나 타입 불명 — 문자열로 근사
    return "[mock]"


class MockProvider:
    """`LLMClient` 계약을 그대로 구현한 결정적 더미. 실제 텍스트를 생성하지 않는다."""

    def generate(
        self,
        system: str,
        user: str,
        schema: dict | None,
        profile: Profile,
        max_output_tokens: int,
    ) -> LLMResult:
        started = time.monotonic()

        parsed = _dummy_value(schema) if schema is not None else None
        text = _FALLBACK_TEXT if parsed is None else str(parsed)

        # 대략치 — 실제 토크나이저를 쓰지 않는다. 글자수/4 는 한국어 기준으로도
        # "0 이 아닌 그럴듯한 값"이면 충분하다(호출부 로직 검증용).
        input_tokens = max(1, len(system + user) // 4)
        output_tokens = max(1, len(text) // 4)

        return LLMResult(
            text=text,
            parsed=parsed,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            stop_reason="complete",
            model=f"mock-{profile}",
            latency_ms=int((time.monotonic() - started) * 1000),
        )


class MockEmbeddingProvider:
    """`EmbeddingClient` 계약을 그대로 구현한 결정적 더미 (TTJ027).

    실제 임베딩 모델을 부르지 않는다 — 텍스트의 sha256 해시를 시드로 한
    의사난수 벡터를 만든다. **결정적**이라는 게 핵심이다: 같은 텍스트는 항상 같은
    벡터를 내놓으므로, F-R2 "같은 내용이면 재임베딩 안 함" 로직을 실키 없이도
    검증할 수 있다(해시가 같은 청크를 두 번 넣었을 때 벡터도 같은지로 확인 가능).
    """

    def __init__(self, dimensions: int) -> None:
        self._dimensions = dimensions

    def embed(self, texts: list[str]) -> EmbeddingResult:
        started = time.monotonic()
        vectors = []
        for text in texts:
            seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16)
            rng = random.Random(seed)
            vectors.append([rng.uniform(-1.0, 1.0) for _ in range(self._dimensions)])
        return EmbeddingResult(
            vectors=vectors,
            model=f"mock-embedding-{self._dimensions}d",
            dimensions=self._dimensions,
            status="ok",
            latency_ms=int((time.monotonic() - started) * 1000),
        )
