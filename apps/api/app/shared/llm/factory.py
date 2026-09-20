"""환경변수 기반 프로바이더 선택 — 도메인 코드가 부르는 유일한 진입점.

`proposals/`·`documents/` 등 도메인 `service.py`는 `get_llm_client()`만 쓰고
`GeminiProvider`·`MockProvider`를 직접 import하지 않는다. 프로바이더를 바꿀 때
`LLM_PROVIDER` 값만 바꾸면 되게 하는 것이 이 파일의 유일한 존재 이유다.
"""

from functools import lru_cache

from app.config import settings
from app.shared.llm.base import EmbeddingClient, LLMClient
from app.shared.llm.mock_provider import MockEmbeddingProvider, MockProvider


@lru_cache
def get_llm_client() -> LLMClient:
    if settings.LLM_PROVIDER == "gemini":
        from app.shared.llm.gemini_provider import GeminiProvider

        return GeminiProvider()
    return MockProvider()


@lru_cache
def get_embedding_client() -> EmbeddingClient:
    """임베딩도 `LLM_PROVIDER`를 그대로 재사용한다 — 별도 스위치(`EMBEDDING_PROVIDER`
    같은)를 두지 않는다(TTJ027 결정). 생성과 임베딩이 같은 Google AI Studio 키를
    쓰는 같은 계정이라(실측 확인, `gemini_provider.py` 모듈 docstring), 축을 둘로
    나누면 "생성은 실키, 임베딩은 mock" 같은 어긋난 조합이 설정 실수로 생길 수 있다.
    """
    if settings.LLM_PROVIDER == "gemini":
        from app.shared.llm.gemini_provider import GeminiEmbeddingProvider

        return GeminiEmbeddingProvider()
    return MockEmbeddingProvider(dimensions=settings.EMBEDDING_DIMENSIONS)
