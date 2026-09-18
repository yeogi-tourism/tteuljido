from types import SimpleNamespace
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.deps import get_active_user
from app.proposals import service
from app.proposals.router import proposals_router
from app.proposals.schema import ProposalDetail
from app.shared.db import get_db
from tests.fixtures.proposals import conditions_fixture, valid_candidate_set_payload


def test_create_route_returns_201_and_generated_id(monkeypatch):
    proposal_id = str(uuid.uuid4())
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()
    expected = ProposalDetail(
        id=proposal_id,
        docNo="TTJ-20260908-ABC123",
        title="곡성 여행",
        status="draft",
        conditions=conditions_fixture(),
        candidates=valid_candidate_set_payload()["candidates"],
    )
    captured = {}

    def fake_create(db, payload, actual_org_id, actual_user_id, *, on_progress=None):
        captured.update(payload=payload, org_id=actual_org_id, user_id=actual_user_id)
        return expected

    monkeypatch.setattr(service, "create_proposal", fake_create)
    app = FastAPI()
    app.include_router(proposals_router, prefix="/api/proposals")
    app.dependency_overrides[get_db] = lambda: SimpleNamespace()
    app.dependency_overrides[get_active_user] = lambda: SimpleNamespace(
        org_id=org_id, user=SimpleNamespace(id=user_id)
    )

    response = TestClient(app).post(
        "/api/proposals",
        json={"conditions": conditions_fixture().model_dump(by_alias=True)},
    )

    assert response.status_code == 201
    assert response.json() == {"id": proposal_id}
    assert captured["org_id"] == org_id
    assert captured["user_id"] == user_id
    assert captured["payload"].conditions.ldongCode == "12720"


def test_create_route_forwards_source_card_id(monkeypatch):
    proposal_id = str(uuid.uuid4())
    source_card_id = str(uuid.uuid4())
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()
    expected = ProposalDetail(
        id=proposal_id,
        docNo="TTJ-20260911-ABC123",
        title="기회 카드 기반 곡성 여행",
        status="draft",
        conditions=conditions_fixture(),
        candidates=valid_candidate_set_payload()["candidates"],
    )
    captured = {}

    def fake_create(db, payload, actual_org_id, actual_user_id, *, on_progress=None):
        captured["source_card_id"] = payload.sourceCardId
        return expected

    monkeypatch.setattr(service, "create_proposal", fake_create)
    app = FastAPI()
    app.include_router(proposals_router, prefix="/api/proposals")
    app.dependency_overrides[get_db] = lambda: SimpleNamespace()
    app.dependency_overrides[get_active_user] = lambda: SimpleNamespace(
        org_id=org_id, user=SimpleNamespace(id=user_id)
    )

    response = TestClient(app).post(
        "/api/proposals",
        json={
            "conditions": conditions_fixture().model_dump(by_alias=True),
            "sourceCardId": source_card_id,
        },
    )

    assert response.status_code == 201
    assert captured["source_card_id"] == source_card_id
