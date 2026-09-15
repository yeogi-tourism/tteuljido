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

---

**임베딩(TTJ027, 2026-09-01 실측 추가).** 생성(`interactions.create`)과 표면이 다르다
— `client.models.embed_content(model=..., contents=..., config=EmbedContentConfig(...))`.
실측으로 확인한 것 셋:

1. **모델은 `gemini-embedding-2`.** `text-embedding-004`는 2026-01-14 종료됐다(공식
   릴리스노트). 기본 차원은 3072, `output_dimensionality`로 128~3072 사이 축소 가능
   (MRL) — Google 권장 값은 768/1536/3072. 실측(`embed_content(...,
   config=EmbedContentConfig(output_dimensionality=768))`)으로 768 차원이 정상
   반환됨을 확인, 저장 비용·HNSW 인덱스 성능을 감안해 768을 확정했다
   (`config.py::EMBEDDING_DIMENSIONS`).
2. **`contents`에 문자열 리스트를 그대로 넣으면 안 된다.** 실측 결과 `contents=[text1,
   text2, text3]`는 텍스트별 벡터가 아니라 **셋을 뭉친 임베딩 1개**를 돌려준다
   (`len(r.embeddings) == 1`). 텍스트별로 따로 받으려면 각 텍스트를
   `types.Content(parts=[types.Part(text=t)])`로 감싼 리스트를 넘겨야 한다(실측
   확인, `len(r.embeddings) == len(texts)`) — 이 SDK 표면을 모르고 짰으면 594개
   청크가 조용히 청크 1개짜리 임베딩으로 뭉개졌을 것이다.
3. **무료 티어 쿼터가 요청 건수가 아니라 배치 안 항목 수 기준이다.** 실측(2026-09-01):
   50개 항목 배치는 성공, 그 직후 100개 항목 배치는 `429 RESOURCE_EXHAUSTED`
   (`quotaId=EmbedContentRequestsPerMinutePerUserPerProjectPerModel-FreeTier`,
   `quotaValue=100`, `retryDelay`가 25~54초로 관찰됨 — 분당 롤링 윈도우로 보임).
   API 키는 `LLM_API_KEY`를 그대로 재사용한다(별도 키 불필요, 실측 확인 — 같은
   Google AI Studio 프로젝트 키가 생성·임베딩 두 엔드포인트 모두에 통한다).
"""

import json
import logging
import re
import time

from google import genai
from google.genai import types

from app.config import settings
from app.shared.llm.base import (
    EmbeddingErrorKind,
    EmbeddingResult,
    LLMResult,
    Profile,
    StopReason,
)

logger = logging.getLogger(__name__)

# Google GenAI interactions 클라이언트는 기본적으로 429와 5xx를 내부 재시도한다.
# 무료 티어에서는 화면의 1회 요청을 실제 네트워크 요청 1회로 제한해야 하므로 SDK의
# 상태 코드·연결 오류 재시도를 모두 끈다. SDK 공개 HttpRetryOptions만으로는 현재
# interactions 클라이언트의 재시도 횟수를 0으로 만들 수 없어 생성된 설정을 명시한다.
def _disable_sdk_retries(client: genai.Client) -> None:
    retry_config = client.interactions.sdk_configuration.retry_config
    retry_config.max_retries = 0
    retry_config.retry_connection_errors = False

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
        # TTJ066(F-Q4) — 타임아웃 없이 무한 대기하던 것을 고쳤다. 실패 시
        # 아래 except 블록이 stop_reason="error"로 돌려준다.
        timeout_ms = int(settings.TIMEOUT_GENERATION_SEC * 1000)
        self._client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=timeout_ms))
        _disable_sdk_retries(self._client)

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
            retry_after = _parse_retry_after_sec(exc) if rate_limited else None
            return LLMResult(
                text="", parsed=None, input_tokens=0, output_tokens=0,
                stop_reason="rate_limited" if rate_limited else "error", model=model,
                latency_ms=int((time.monotonic() - started) * 1000),
                retry_after_sec=retry_after,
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


_RETRY_DELAY_RE = re.compile(r"(\d+(?:\.\d+)?)\s*s")


def _parse_retry_after_sec(exc: Exception) -> float | None:
    """`ClientError.details`의 `RetryInfo.retryDelay`(예: `"25s"`)를 초 단위로 뽑는다.

    구조화 필드에서 못 찾으면 오류 메시지 문자열의 "Please retry in 25.68...s" 를
    정규식으로 근사한다(실측 응답에 둘 다 있었지만, 구조 필드가 더 신뢰할 수 있다).
    """
    details = getattr(exc, "details", None)
    if isinstance(details, dict):
        for item in details.get("error", {}).get("details", []) or []:
            delay = item.get("retryDelay")
            if isinstance(delay, str):
                match = _RETRY_DELAY_RE.search(delay)
                if match:
                    return float(match.group(1))
    match = _RETRY_DELAY_RE.search(str(exc))
    return float(match.group(1)) if match else None


def _classify_embedding_error(exc: Exception) -> EmbeddingErrorKind:
    code = getattr(exc, "code", None)
    status = getattr(exc, "status", None)
    if code == 429 or status == "RESOURCE_EXHAUSTED":
        return "quota"
    if code in (401, 403) or status in ("UNAUTHENTICATED", "PERMISSION_DENIED"):
        return "auth"
    return "other"


class GeminiEmbeddingProvider:
    """`EmbeddingClient` 계약 구현체 (TTJ027). 모듈 docstring "임베딩" 절의 실측 근거를
    그대로 반영한다 — ①모델·차원 ②`types.Content`로 감싸야 텍스트별 벡터가 나옴
    ③무료 티어 쿼터가 항목 수 기준.

    `generate()`와 같은 원칙으로 **재시도하지 않는다** — 실패하면 즉시 `status="error"`로
    돌려주고, 쿼터 초과(429)면 응답에서 파싱한 `retry_after_sec`를 함께 준다.
    재시도 여부는 호출부(`app/rag/collect_embeddings.py`) 책임이다(F-Q2 정책과 같은 분리).
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        dimensions: int | None = None,
    ) -> None:
        key = api_key if api_key is not None else settings.LLM_API_KEY
        if not key:
            raise ValueError(
                "LLM_API_KEY 가 비어 있다. LLM_PROVIDER=gemini 로 쓰려면 "
                "https://aistudio.google.com/apikey 에서 발급받은 키를 .env 에 넣는다. "
                "(생성·임베딩 두 엔드포인트가 같은 키를 쓴다 — 실측 확인, 2026-09-01)"
            )
        # TTJ066(F-Q4) — RAG 검색(목표 3초)이 이 호출 하나에 무한정 발목 잡히지
        # 않도록 생성용보다 짧게 잡는다(`config.py::EMBEDDING_TIMEOUT_SEC` 주석 참고).
        timeout_ms = int(settings.EMBEDDING_TIMEOUT_SEC * 1000)
        self._client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=timeout_ms))
        self._model = model or settings.EMBEDDING_MODEL
        self._dimensions = dimensions or settings.EMBEDDING_DIMENSIONS

    def embed(self, texts: list[str]) -> EmbeddingResult:
        started = time.monotonic()
        # 문자열 리스트를 그대로 넘기면 뭉쳐진 벡터 1개가 온다(모듈 docstring 실측
        # 근거 ②) — 텍스트마다 Content 로 감싸야 개별 벡터를 받는다.
        contents = [types.Content(parts=[types.Part(text=t)]) for t in texts]
        config = types.EmbedContentConfig(output_dimensionality=self._dimensions)

        try:
            response = self._client.models.embed_content(
                model=self._model, contents=contents, config=config,
            )
        except Exception as exc:  # noqa: BLE001 — 배치 전체를 세우지 않는다
            error_kind = _classify_embedding_error(exc)
            retry_after = _parse_retry_after_sec(exc) if error_kind == "quota" else None
            logger.warning(
                "Gemini 임베딩 실패 (%s, %d건, kind=%s): %s",
                self._model, len(texts), error_kind, exc,
            )
            return EmbeddingResult(
                vectors=None, model=self._model, dimensions=self._dimensions,
                status="error", error_kind=error_kind, error_message=str(exc),
                retry_after_sec=retry_after,
                latency_ms=int((time.monotonic() - started) * 1000),
            )

        latency_ms = int((time.monotonic() - started) * 1000)
        vectors = [list(e.values) for e in response.embeddings]

        if len(vectors) != len(texts):
            # 실측상 발생한 적은 없지만(모듈 docstring 근거 ②로 방지), 조용히
            # 순서가 어긋난 채 DB 에 들어가는 것보다 명시적 실패가 낫다.
            logger.warning(
                "Gemini 임베딩 개수 불일치: 요청 %d건, 응답 %d건", len(texts), len(vectors)
            )
            return EmbeddingResult(
                vectors=None, model=self._model, dimensions=self._dimensions,
                status="error", error_kind="other",
                error_message=f"응답 개수 불일치: 요청 {len(texts)}, 응답 {len(vectors)}",
                latency_ms=latency_ms,
            )

        return EmbeddingResult(
            vectors=vectors, model=self._model, dimensions=self._dimensions,
            status="ok", latency_ms=latency_ms,
        )
