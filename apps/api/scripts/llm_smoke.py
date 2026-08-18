"""Gemini 키 발급 후 연결 확인용 — `tour_api_smoke.py`와 같은 패턴.

    docker compose run --rm api python scripts/llm_smoke.py

`apps/api/.env`의 `LLM_PROVIDER=gemini`, `LLM_API_KEY`를 읽는다. **키를 화면에
찍지 않는다** — 앞뒤 4글자만 남긴 지문으로만 표시한다(TTJ064 마스킹 원칙, `tour_api_smoke.py`
와 동일).

`LLM_PROVIDER=mock`(기본값) 상태에서 돌리면 실호출 없이 `MockProvider` 계약만 확인한다 —
키 발급 전에도 이 스크립트로 어댑터 배선 자체는 검증할 수 있다.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings  # noqa: E402
from app.shared.llm.factory import get_llm_client  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "


def fingerprint(key: str) -> str:
    if len(key) < 12:
        return "(너무 짧음 — 키가 잘렸을 수 있다)"
    return f"{key[:4]}…{key[-4:]} (길이 {len(key)})"


def main() -> None:
    print(f"LLM_PROVIDER = {settings.LLM_PROVIDER}")
    if settings.LLM_PROVIDER == "gemini":
        if not settings.LLM_API_KEY:
            print(f"{NO} LLM_API_KEY 가 비어 있다. .env 에 발급받은 키를 넣어라.")
            sys.exit(1)
        print(f"LLM_API_KEY 지문: {fingerprint(settings.LLM_API_KEY)}")
    else:
        print(f"{HM} mock 프로바이더다 — 실제 Gemini 호출은 하지 않는다.")

    client = get_llm_client()

    schema = {
        "type": "object",
        "properties": {"greeting": {"type": "string"}},
        "required": ["greeting"],
    }
    result = client.generate(
        system="너는 연결 테스트용 어시스턴트다. 지시된 JSON 스키마로만 답한다.",
        user='{"greeting"} 키 하나에 "연결 확인" 이라는 값을 담아 JSON으로만 답하라.',
        schema=schema,
        profile="strict",
        max_output_tokens=200,
    )

    print(f"\nmodel        = {result.model}")
    print(f"stop_reason  = {result.stop_reason}")
    print(f"text         = {result.text!r}")
    print(f"parsed       = {result.parsed}")
    print(f"tokens       = in {result.input_tokens} / out {result.output_tokens}")
    print(f"latency_ms   = {result.latency_ms}")

    if result.stop_reason == "complete":
        print(f"\n{OK} 정상 응답.")
    else:
        print(f"\n{NO} stop_reason={result.stop_reason} — 위 로그·경고 메시지를 확인해라.")
        sys.exit(1)


if __name__ == "__main__":
    main()
