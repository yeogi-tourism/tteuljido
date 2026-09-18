from types import SimpleNamespace
import uuid

from app.observability.service import LoggedLLMClient, mask_sensitive
from app.shared.llm.base import LLMResult


def test_mask_sensitive_removes_keys_and_personal_information() -> None:
    value = (
        "010-1234-5678 user@example.com serviceKey=secret "
        "Authorization: Bearer token-value sk-abcdefghijklmnop"
    )
    masked = mask_sensitive(value)
    for secret in ("010-1234-5678", "user@example.com", "secret", "token-value", "sk-abcdefghijklmnop"):
        assert secret not in masked
    assert masked.count("[MASKED]") == 5


def test_logged_client_keeps_required_metadata(monkeypatch) -> None:
    stored = []
    db = SimpleNamespace(add=stored.append, commit=lambda: None, scalar=lambda *_: 0)
    template = SimpleNamespace(id=uuid.uuid4(), version=3)

    class Client:
        def generate(self, **kwargs):
            return LLMResult("{}", {}, 11, 7, "complete", "model-x", 123)

    monkeypatch.setattr(
        "app.observability.service.settings.LLM_INPUT_COST_PER_MILLION_USD", 1.0
    )
    monkeypatch.setattr(
        "app.observability.service.settings.LLM_OUTPUT_COST_PER_MILLION_USD", 2.0
    )
    client = LoggedLLMClient(
        Client(), db, org_id=uuid.uuid4(), template=template,
        feature="parse_conditions", user_input="me@example.com", retry_count=1,
    )
    result = client.generate("system", "user", {}, "strict", 100)
    assert result.model == "model-x"
    row = stored[0]
    assert row.prompt_version == 3
    assert row.masked_user_input == "[MASKED]"
    assert row.retry_count == 1
    assert row.latency_ms == 123
    assert float(row.estimated_cost) == 0.000025
