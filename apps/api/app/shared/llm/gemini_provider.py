"""Google Gemini 어댑터 (`docs/spec/prompt-spec.md` 0-1장 계약 구현).

SDK 패키지·호출 문법은 추측하지 않고 2026-08-18 Google 공식 문서(quickstart,
api-key, structured-output, interactions-api reference)를 실측해 확정했다 —
`shared/tour_api.py`의 `API_REGISTRY`와 같은 원칙이다. 학습 시점 지식(구 SDK의
`generate_content()` 계열)과 달라 실측 없이 짰으면 조용히 틀렸을 것이다.

    pip install google-genai==2.18.1   # requirements.txt

확인된 표면:
    from google import genai
    client = genai.Client(api_key=...)
    interaction = client.interactions.create(
        model=..., input=..., system_instruction=...,
        response_format={"type": "text", "mime_type": "application/json", "schema": {...}},
        generation_config={"max_output_tokens": ...},
    )
    interaction.output_text
    interaction.usage.total_input_tokens / .total_output_tokens
    interaction.status  # in_progress|requires_action|completed|failed|cancelled|incomplete|budget_exceeded|queued

**불확실하게 남은 것 (공식 문서에서 못 찾음):** 안전 거부(refusal)를 가리키는 전용
필드. `failed` 상태 안에 섞여 온다고 보고 보수적으로 처리한다 — 아래 `_STATUS_MAP` 참고.
"""

import json
import logging
import time

from google import genai

from app.config import settings
from app.shared.llm.base import LLMResult, Profile, StopReason

logger = logging.getLogger(__name__)

_PROFILE_MODEL: dict[Profile, str] = {
    "strict": settings.LLM_MODEL_STRICT,
    "balanced": settings.LLM_MODEL_BALANCED,
    "creative": settings.LLM_MODEL_CREATIVE,
}

# interaction.status -> 계약의 StopReason. 공식 문서가 refusal 전용 필드를 안 주므로
# "failed"를 refusal 이 아니라 error 로 보수적으로 묶는다 — 잘못 "거절"로 분류하면
# 호출부가 재시도 없이 포기하게 되는데, 실제로는 네트워크 오류처럼 재시도할 가치가
# 있는 실패일 수 있다 (F-Q2 재시도 정책과 어긋나지 않는 쪽을 택함).
_STATUS_MAP: dict[str, StopReason] = {
    "completed": "complete",
    "incomplete": "max_tokens",  # 문서상 명시적 확인은 못 했으나 가장 근사한 해석
    "failed": "error",
    "cancelled": "error",
    "budget_exceeded": "error",
}


class GeminiProvider:
    """`LLMClient` 계약 구현체. 실패해도 예외를 올리지 않고 `stop_reason="error"`로

    돌려준다 — `shared/tour_api.py`가 배치 전체를 세우지 않는 것과 같은 이유다.
    """

    def __init__(self, api_key: str | None = None) -> None:
        key = api_key if api_key is not None else settings.LLM_API_KEY
        if not key:
            raise ValueError(
                "LLM_API_KEY 가 비어 있다. LLM_PROVIDER=gemini 로 쓰려면 "
                "https://aistudio.google.com/apikey 에서 발급받은 키를 .env 에 넣는다."
            )
        self._client = genai.Client(api_key=key)

    def generate(
        self,
        system: str,
        user: str,
        schema: dict | None,
        profile: Profile,
        max_output_tokens: int,
    ) -> LLMResult:
        model = _PROFILE_MODEL[profile]
        started = time.monotonic()

        response_format = (
            {"type": "text", "mime_type": "application/json", "schema": schema}
            if schema is not None
            else None
        )

        try:
            interaction = self._client.interactions.create(
                model=model,
                input=user,
                system_instruction=system,
                response_format=response_format,
                generation_config={"max_output_tokens": max_output_tokens},
            )
        except Exception as exc:  # noqa: BLE001 — 프로바이더 실패로 배치를 세우지 않는다
            logger.warning("Gemini 호출 실패 (%s): %s", model, exc)
            # 무료 티어 429는 출력 오류가 아니며 즉시 재호출해도 같은 분 한도를
            # 다시 소모한다. 호출부가 재시도하지 않고 정확한 안내를 내보내게 구분한다.
            error_code = getattr(exc, "code", None)
            rate_limited = error_code == 429 or "429" in str(exc)
            return LLMResult(
                text="", parsed=None, input_tokens=0, output_tokens=0,
                stop_reason="rate_limited" if rate_limited else "error", model=model,
                latency_ms=int((time.monotonic() - started) * 1000),
            )

        latency_ms = int((time.monotonic() - started) * 1000)
        text = interaction.output_text or ""

        parsed: dict | None = None
        if schema is not None and text:
            try:
                parsed = json.loads(text)
            except ValueError:
                logger.warning(
                    "Gemini 응답이 schema=application/json 인데 JSON 파싱 실패 (%s)", model
                )

        status = getattr(interaction, "status", None)
        stop_reason = _STATUS_MAP.get(status, "error")
        if status not in _STATUS_MAP:
            logger.warning("Gemini interaction.status 미매핑 값: %r — error 로 처리", status)

        usage = getattr(interaction, "usage", None)
        input_tokens = getattr(usage, "total_input_tokens", 0) or 0
        output_tokens = getattr(usage, "total_output_tokens", 0) or 0

        return LLMResult(
            text=text,
            parsed=parsed,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            stop_reason=stop_reason,
            model=getattr(interaction, "model", None) or model,
            latency_ms=latency_ms,
        )
