"""환경변수 기반 프로바이더 선택 — 도메인 코드가 부르는 유일한 진입점.

`proposals/`·`documents/` 등 도메인 `service.py`는 `get_llm_client()`만 쓰고
`GeminiProvider`·`MockProvider`를 직접 import하지 않는다. 프로바이더를 바꿀 때
`LLM_PROVIDER` 값만 바꾸면 되게 하는 것이 이 파일의 유일한 존재 이유다.
"""

from functools import lru_cache

from app.config import settings
from app.shared.llm.base import LLMClient
from app.shared.llm.mock_provider import MockProvider


@lru_cache
def get_llm_client() -> LLMClient:
    if settings.LLM_PROVIDER == "gemini":
        from app.shared.llm.gemini_provider import GeminiProvider

        return GeminiProvider()
    return MockProvider()
