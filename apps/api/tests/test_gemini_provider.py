from types import SimpleNamespace

from app.shared.llm.gemini_provider import GeminiProvider


def test_gemini_provider_does_not_retry_rate_limits(monkeypatch):
    captured = {}

    def fake_client(**kwargs):
        captured.update(kwargs)
        retry_config = SimpleNamespace(
            max_retries=3,
            retry_connection_errors=True,
        )
        return SimpleNamespace(
            interactions=SimpleNamespace(
                sdk_configuration=SimpleNamespace(retry_config=retry_config)
            )
        )

    monkeypatch.setattr("app.shared.llm.gemini_provider.genai.Client", fake_client)

    provider = GeminiProvider(api_key="test-key")

    retry_config = provider._client.interactions.sdk_configuration.retry_config
    assert captured["api_key"] == "test-key"
    assert captured["http_options"].timeout == 30_000
    assert retry_config.max_retries == 0
    assert retry_config.retry_connection_errors is False
