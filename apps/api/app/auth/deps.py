"""인증 의존성.

**모든 라우터가 이 두 개만 주입받는다.** 도메인 라우터에 인증 코드를 흩뿌리면
팀원2 영역까지 인증 로직이 번진다 (`team-conventions.md` 7-A).

    @router.get("/")
    def list_something(ctx: CurrentUser):   # ← 이 한 줄이 전부
        ...
"""

from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.models import AppUser, Organization
from app.config import settings
from app.shared.db import get_db
from app.shared.exceptions import Forbidden, PasswordChangeRequired, Unauthenticated


class AuthContext:
    """로그인한 사용자와 그 회사. 회사 격리(TTJ071)의 기준점이다."""

    def __init__(self, user: AppUser, org: Organization) -> None:
        self.user = user
        self.org = org

    @property
    def org_id(self):
        return self.org.id

    @property
    def is_admin(self) -> bool:
        return self.user.role == "admin"


def _session_cookie(
    tj_session: Annotated[str | None, Cookie(alias=settings.SESSION_COOKIE_NAME)] = None,
) -> str | None:
    return tj_session


def get_auth_context(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Depends(_session_cookie)],
) -> AuthContext:
    """로그인만 확인한다. 비밀번호 변경 화면과 로그아웃이 쓴다."""
    resolved = service.resolve_session(db, token)
    if resolved is None:
        raise Unauthenticated("로그인이 필요합니다.")
    user, org = resolved
    return AuthContext(user, org)


def get_active_user(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
) -> AuthContext:
    """일반 기능용. 임시 비밀번호 상태면 여기서 막힌다 (TTJ070).

    프론트가 화면으로도 막지만 그건 편의고, **실제 차단은 이 줄이다.**
    """
    if ctx.user.must_change_password:
        raise PasswordChangeRequired("비밀번호를 먼저 변경해 주세요.")
    return ctx


def get_admin(
    ctx: Annotated[AuthContext, Depends(get_active_user)],
) -> AuthContext:
    """관리자 전용 기능 (TTJ069). 메뉴 숨김과 무관하게 여기서 거부한다."""
    if not ctx.is_admin:
        raise Forbidden("관리자만 사용할 수 있습니다.")
    return ctx


# 라우터에서 쓰는 별칭 — 시그니처가 짧아진다
CurrentSession = Annotated[AuthContext, Depends(get_auth_context)]
CurrentUser = Annotated[AuthContext, Depends(get_active_user)]
CurrentAdmin = Annotated[AuthContext, Depends(get_admin)]
DbSession = Annotated[Session, Depends(get_db)]
