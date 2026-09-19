"""POST /api/proposals/parse의 인증과 공통 오류 계약 테스트."""

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.auth.deps import get_active_user
from app.proposals import service
from app.proposals.router import proposals_router
from app.proposals.schema import ParseConditionsResponse, ParseResponse
from app.shared.db import get_db
from app.shared.exceptions import (
    PasswordChangeRequired,
    Unauthenticated,
    register_error_handlers,
)


def _test_app() -> FastAPI:
    """운영 라우터와 오류 핸들러만 올린 작은 테스트 앱을 만든다."""
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(proposals_router, prefix="/api/proposals")
    app.dependency_overrides[get_db] = lambda: SimpleNamespace()
    return app


def _raise(error: Exception):
    """FastAPI 의존성에서 지정한 인증 오류를 발생시키는 헬퍼다."""
    def dependency():
        raise error

    return dependency


@pytest.mark.parametrize(
    ("dependency", "status_code", "code"),
    [
        (_raise(Unauthenticated("로그인이 필요합니다.")), 401, "UNAUTHENTICATED"),
        (
            _raise(PasswordChangeRequired("비밀번호를 먼저 변경해 주세요.")),
            403,
            "PASSWORD_CHANGE_REQUIRED",
        ),
    ],
)
def test_parse_requires_active_user(dependency, status_code: int, code: str) -> None:
    """미로그인과 임시 비밀번호 사용자는 Gemini 호출 전에 차단한다."""
    app = _test_app()
    app.dependency_overrides[get_active_user] = dependency

    response = TestClient(app).post("/api/proposals/parse", json={"text": "춘천 당일"})

    assert response.status_code == status_code
    assert response.json()["error"]["code"] == code


@pytest.mark.parametrize("text", ["", "   ", "가" * 501])
def test_parse_input_uses_common_validation_shape(text: str) -> None:
    """빈 값·공백·길이 초과 입력은 공통 400 형태로 반환한다."""
    app = _test_app()
    app.dependency_overrides[get_active_user] = lambda: SimpleNamespace(org_id="org")

    response = TestClient(app).post("/api/proposals/parse", json={"text": text})

    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "VALIDATION_FAILED",
            "message": "입력값을 다시 확인해 주세요.",
            "field": "text",
        }
    }


def test_parse_route_returns_service_contract(monkeypatch) -> None:
    """인증된 요청은 서비스 결과를 변경하지 않고 API 응답으로 전달한다."""
    app = _test_app()
    app.dependency_overrides[get_active_user] = lambda: SimpleNamespace(org_id="org")
    expected = ParseResponse(
        conditions=ParseConditionsResponse(
            ldongCode="51110", regionLabel="강원특별자치도 춘천시",
            nights=0, days=1,
        )
    )
    monkeypatch.setattr(service, "parse_request_conditions", lambda db, text, org_id=None: expected)

    response = TestClient(app).post("/api/proposals/parse", json={"text": "춘천 당일"})

    assert response.status_code == 200
    assert response.json()["conditions"]["ldongCode"] == "51110"
