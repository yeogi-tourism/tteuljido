"""계정 엔드포인트 (`api-contract.md` 4장).

라우터는 얇게 — 판단은 `service.py`, 권한은 `deps.py` 가 한다.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from app.auth import service
from app.auth.deps import CurrentAdmin, CurrentSession, CurrentUser, DbSession
from app.auth.schema import (
    ChangePasswordRequest,
    CreateMemberRequest,
    CreateMemberResponse,
    LoginRequest,
    MembersResponse,
    MemberOut,
    ResetPasswordResponse,
    SessionOut,
    UpdateMemberRequest,
)
from app.config import settings

auth_router = APIRouter(tags=["auth"])
org_router = APIRouter(tags=["org"])

SessionCookie = Annotated[str | None, Cookie(alias=settings.SESSION_COOKIE_NAME)]


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        # 스크립트가 읽을 수 없어야 한다 — XSS 한 번에 세션이 통째로 털린다 (F-A2)
        httponly=True,
        # local 은 http://localhost 라 Secure 를 켜면 쿠키가 아예 안 실린다
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.SESSION_TTL_HOURS * 3600,
        path="/",
    )


def _client_ip(request: Request) -> str:
    """Caddy 뒤에서는 uvicorn `--proxy-headers`가 `X-Forwarded-For`를 `request.client`에 반영한다."""
    return request.client.host if request.client else ""


@auth_router.post("/login", response_model=SessionOut)
def login(
    body: LoginRequest, request: Request, response: Response, db: DbSession
) -> SessionOut:
    token, user, org = service.login(
        db, body.orgCode, body.loginId, body.password, _client_ip(request)
    )
    _set_session_cookie(response, token)
    # 본문에 토큰을 담지 않는다. 쿠키로만 다닌다
    return service.to_session_out(user, org)


@auth_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, token: SessionCookie = None) -> None:
    service.logout(db, token)
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/")


@auth_router.get("/me", response_model=SessionOut)
def me(ctx: CurrentSession) -> SessionOut:
    """새로고침·재진입 시 세션 복원.

    임시 비밀번호 상태에서도 응답한다 — 프론트가 `mustChangePassword` 를 보고
    변경 화면으로 보내야 하기 때문이다.
    """
    return service.to_session_out(ctx.user, ctx.org)


@auth_router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    request: Request,
    ctx: CurrentSession,
    response: Response,
    db: DbSession,
) -> None:
    """임시 비밀번호 상태에서도 호출할 수 있어야 한다 — 그래야 잠금이 풀린다.

    그래서 `CurrentUser` 가 아니라 `CurrentSession` 을 쓴다.
    """
    service.change_password(db, ctx.user, body.currentPassword, body.newPassword)
    # 비밀번호가 바뀌면 기존 세션을 전부 끊으므로 지금 쿠키도 무효다. 다시 발급한다
    token, user, org = service.login(
        db, ctx.org.code, ctx.user.login_id, body.newPassword, _client_ip(request)
    )
    _set_session_cookie(response, token)
    _ = user, org


# ---------------------------------------------------------------- 조직 관리
# 전부 관리자 전용. `CurrentAdmin` 이 아니면 403 (TTJ069)


@org_router.get("/members", response_model=MembersResponse)
def list_members(ctx: CurrentAdmin, db: DbSession) -> MembersResponse:
    users = service.list_members(db, ctx.org_id)
    return MembersResponse(members=[service.to_member_out(u) for u in users])


@org_router.post(
    "/members", response_model=CreateMemberResponse, status_code=status.HTTP_201_CREATED
)
def create_member(
    body: CreateMemberRequest, ctx: CurrentAdmin, db: DbSession
) -> CreateMemberResponse:
    user, temporary = service.create_member(
        db,
        ctx.org_id,
        login_id=body.loginId,
        name=body.name,
        department=body.department,
        title=body.title,
        role=body.role,
    )
    return CreateMemberResponse(
        member=service.to_member_out(user), temporaryPassword=temporary
    )


@org_router.patch("/members/{member_id}", response_model=MemberOut)
def update_member(
    member_id: uuid.UUID,
    body: UpdateMemberRequest,
    ctx: CurrentAdmin,
    db: DbSession,
) -> MemberOut:
    user = service.update_member(
        db, ctx.org_id, member_id, ctx.user, role=body.role, status=body.status
    )
    return service.to_member_out(user)


@org_router.post("/members/{member_id}/reset-password", response_model=ResetPasswordResponse)
def reset_password(
    member_id: uuid.UUID, ctx: CurrentAdmin, db: DbSession
) -> ResetPasswordResponse:
    temporary = service.reset_member_password(db, ctx.org_id, member_id)
    return ResetPasswordResponse(temporaryPassword=temporary)


@org_router.post("/members/{member_id}/unlock", status_code=status.HTTP_204_NO_CONTENT)
def unlock_member(member_id: uuid.UUID, ctx: CurrentAdmin, db: DbSession) -> None:
    """로그인 실패 잠금 해제. 같은 회사 계정만 대상이다(타 회사는 404)."""
    service.unlock_member(db, ctx.org, member_id)
