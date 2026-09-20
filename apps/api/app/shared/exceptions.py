"""공통 에러 응답 (`api-contract.md` 0장).

응답 형태를 한 곳에서 강제한다. 도메인마다 다른 모양으로 에러를 뱉으면
프론트가 화면 문구를 코드별로 매핑할 수 없다 (`screen-design.md` 2장).

    {"error": {"code": "...", "message": "...", "field": "..."}}
"""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """서비스가 의도적으로 던지는 에러. 여기 없는 예외는 500 으로 떨어진다."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "VALIDATION_FAILED"

    def __init__(
        self,
        message: str,
        *,
        field: str | None = None,
        details: dict | None = None,
        status_code: int | None = None,
        code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.field = field
        self.details = details or {}
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class ValidationFailed(AppError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "VALIDATION_FAILED"


class Unauthenticated(AppError):
    """미로그인·세션 만료·로그인 실패 (TTJ068).

    **로그인 실패 사유를 구분해 담지 않는다.** 회사코드가 없는 것인지 비밀번호가
    틀린 것인지 알려주면 계정 존재 여부가 새어 나간다 (functional-spec.md F-A1).
    """

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "UNAUTHENTICATED"


class Forbidden(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "FORBIDDEN"


class PasswordChangeRequired(AppError):
    """임시 비밀번호 상태 — 변경 전까지 다른 기능을 쓸 수 없다 (TTJ070)."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "PASSWORD_CHANGE_REQUIRED"


class NotFound(AppError):
    """리소스 없음.

    **타 회사 리소스도 여기로 떨어진다** (TTJ071). 403 을 주면
    "그 ID 는 존재한다"를 알려주는 셈이다.
    """

    status_code = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"


class UpstreamApiError(AppError):
    """공공 API나 RAG 근거 공급 단계가 실패한 경우.

    사용자 입력 오류가 아니라 외부 데이터 공급 문제이므로 502를 반환한다.
    내부 예외 메시지나 API 키는 사용자 응답에 포함하지 않는다.
    """

    status_code = status.HTTP_502_BAD_GATEWAY
    code = "UPSTREAM_API_ERROR"


class LlmGenerationFailed(AppError):
    """LLM 거절·중단 또는 구조 검증 재시도를 모두 소진한 경우다."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    code = "LLM_GENERATION_FAILED"


class LlmBudgetExceeded(AppError):
    """일일 호출 상한을 소진해 외부 모델 호출을 시작하지 않은 경우다."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "LLM_DAILY_BUDGET_EXCEEDED"


def _body(
    code: str,
    message: str,
    field: str | None = None,
    details: dict | None = None,
) -> dict:
    error: dict = {"code": code, "message": message}
    if field:
        error["field"] = field
    if details:
        error.update(details)
    return {"error": error}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(exc.code, exc.message, exc.field, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # pydantic 의 기본 응답 형태는 우리 계약과 다르다. 첫 번째 문제 필드만 알려준다
        first = exc.errors()[0] if exc.errors() else None
        field = None
        if first and first.get("loc"):
            field = str(first["loc"][-1])
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=_body("VALIDATION_FAILED", "입력값을 다시 확인해 주세요.", field),
        )
