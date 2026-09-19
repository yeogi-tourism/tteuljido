from types import SimpleNamespace
from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

import pytest

from app.auth import models as _auth_models  # noqa: F401
from app.opportunities import models as _opportunity_models  # noqa: F401
from app.regions import models as _region_models  # noqa: F401
from app.observability.service import LoggedLLMClient, mask_sensitive, usage_summary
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
    db = SimpleNamespace(scalar=lambda _: 0)
    monkeypatch.setattr("app.observability.service._persist_log", stored.append)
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


def test_failed_call_records_elapsed_time_and_bounded_masked_error(monkeypatch) -> None:
    stored = []
    db = SimpleNamespace(scalar=lambda _: 0)
    monkeypatch.setattr("app.observability.service._persist_log", stored.append)
    ticks = iter([10.0, 12.5])
    monkeypatch.setattr("app.observability.service.perf_counter", lambda: next(ticks))

    class Client:
        def generate(self, **kwargs):
            raise RuntimeError("serviceKey=private " + "x" * 800)

    client = LoggedLLMClient(
        Client(), db, org_id=uuid.uuid4(),
        template=SimpleNamespace(id=uuid.uuid4(), version=1), feature="test",
    )
    with pytest.raises(RuntimeError):
        client.generate("system", "user", {}, "strict", 100)
    assert stored[0].latency_ms == 2500
    assert stored[0].stop_reason == "error"
    assert len(stored[0].error) == 500
    assert "private" not in stored[0].error


@pytest.mark.parametrize("attempts,expected", [(4, 0), (5, 1)])
def test_excessive_retry_excludes_initial_call(monkeypatch, attempts, expected) -> None:
    request_id = uuid.uuid4()
    day = date(2026, 9, 17)
    rows = [SimpleNamespace(
        created_at=datetime(2026, 9, 17, tzinfo=timezone.utc), feature="test",
        input_tokens=10, output_tokens=5, estimated_cost=Decimal("0.01"),
        latency_ms=100, stop_reason="complete", request_id=request_id, retry_count=i,
    ) for i in range(attempts)]
    db = SimpleNamespace(scalars=lambda _: SimpleNamespace(all=lambda: rows))
    monkeypatch.setattr("app.observability.service.settings.LLM_DAILY_CALL_BUDGET", 100)
    result = usage_summary(db, uuid.uuid4(), day, day)
    item = result["items"][0]
    assert item["calls"] == attempts
    assert item["retries"] == attempts - 1
    assert item["duplicateCalls"] == attempts - 1
    assert item["excessiveRetryRequests"] == expected
    assert sum(a["code"] == "EXCESSIVE_RETRY" for a in result["alerts"]) == expected


def test_daily_budget_alert_is_once_per_day_across_features(monkeypatch) -> None:
    day = date(2026, 9, 17)
    rows = [SimpleNamespace(
        created_at=datetime(2026, 9, 17, tzinfo=timezone.utc), feature=feature,
        input_tokens=10, output_tokens=5, estimated_cost=Decimal("0"),
        latency_ms=100, stop_reason="complete", request_id=uuid.uuid4(), retry_count=0,
    ) for feature in ("first", "second")]
    db = SimpleNamespace(scalars=lambda _: SimpleNamespace(all=lambda: rows))
    monkeypatch.setattr("app.observability.service.settings.LLM_DAILY_CALL_BUDGET", 2)
    result = usage_summary(db, uuid.uuid4(), day, day)
    assert all(item["budgetExceeded"] for item in result["items"])
    assert [a for a in result["alerts"] if a["code"] == "DAILY_BUDGET"] == [
        {"code": "DAILY_BUDGET", "date": day, "feature": None, "count": 2},
    ]
