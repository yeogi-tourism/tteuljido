"""OPS-07 — 주입 없이 만든 TourApiClient 는 HTTP 클라이언트를 재사용하고 aclose() 로 닫는다."""

import asyncio

from app.shared import tour_api


class _FakeResponse:
    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return {"ok": True}


class _FakeAsyncClient:
    created = 0
    closed = 0

    def __init__(self, *args, **kwargs) -> None:
        type(self).created += 1

    async def get(self, url, params=None, timeout=None):
        return _FakeResponse()

    async def aclose(self) -> None:
        type(self).closed += 1


def test_owned_http_client_is_reused_and_closed(monkeypatch) -> None:
    _FakeAsyncClient.created = _FakeAsyncClient.closed = 0
    monkeypatch.setattr(tour_api.httpx, "AsyncClient", _FakeAsyncClient)
    client = tour_api.TourApiClient()

    async def scenario() -> None:
        await client._request("https://example.test", {})
        await client._request("https://example.test", {})
        await client.aclose()

    asyncio.run(scenario())
    assert _FakeAsyncClient.created == 1
    assert _FakeAsyncClient.closed == 1
