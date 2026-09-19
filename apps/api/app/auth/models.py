"""계정 테이블 (TTJ067~071) — `data-model.md` 1-A 장.

테이블명이 `app_user` 인 것은 오타가 아니다. `user` 는 PostgreSQL 예약어라
매 쿼리에 따옴표를 붙여야 한다.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class Organization(Base):
    """회사 — 계약 단위. **운영자가 시드로 등록한다. 생성 API 는 없다** (TTJ067)."""

    __tablename__ = "organization"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    # 로그인 시 대소문자를 무시한다 → 저장·비교 모두 대문자로 정규화한다
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    org_type: Mapped[str] = mapped_column(String(16))  # gov | dmo | agency | durae
    # 관할 지역 — 로그인 직후 지역 셀렉터 초기값 (TTJ002).
    # **법정동 시군구 5자리**가 정본이다 (곡성군 `46720`, 춘천시 `51110`).
    # 구 TourAPI 코드(`38/7`, `32/1`)는 쓰지 않는다 — 공공API 16종 중 7종이 그 체계를
    # 아예 받지 않는다 (`external-api-spec.md` 5장).
    ldong_code: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(16), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    users: Mapped[list["AppUser"]] = relationship(back_populates="org")


class AppUser(Base):
    """직원 계정. 회사 관리자가 발급한다 (TTJ069)."""

    __tablename__ = "app_user"
    # 아이디는 **회사 안에서만** 유일하면 된다.
    # 곡성군청 kim 과 춘천투어 kim 이 공존한다
    __table_args__ = (UniqueConstraint("org_id", "login_id", name="uq_app_user_org_login"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organization.id", ondelete="CASCADE"), index=True)

    login_id: Mapped[str] = mapped_column(String(64))
    # 해시만 저장한다. 원문·복호화 가능 형태 금지 (TTJ070)
    password_hash: Mapped[str] = mapped_column(String(255))

    name: Mapped[str] = mapped_column(String(50))
    # 부서는 회사가 아니라 사람에 붙는다 — 같은 군청의 다른 과를 별개 회사로 만들지 않기 위해
    department: Mapped[str] = mapped_column(String(50), default="")
    # 과장·주임 — 문서 발신 명의에 쓰이는 표시값이다. 권한이 아니다
    title: Mapped[str] = mapped_column(String(30), default="")

    role: Mapped[str] = mapped_column(String(16), default="member")  # admin | member
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | suspended
    # true 면 비밀번호 변경 외 모든 요청이 403 이다 (TTJ070)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True)

    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    org: Mapped[Organization] = relationship(back_populates="users")


class AppSession(Base):
    """로그인 세션.

    서명 쿠키가 아니라 **서버측 테이블**을 쓴다. 계정을 중지시키면 기존 세션도
    즉시 끊어야 하는데(T-A-13), 서명 쿠키는 만료 전까지 회수할 방법이 없다.

    토큰 원문을 저장하지 않고 **해시를 저장한다.** DB 가 새더라도 그 값으로는
    로그인할 수 없다 — 비밀번호를 해시하는 것과 같은 이유다.
    """

    __tablename__ = "app_session"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoginAttempt(Base):
    """연속 실패 잠금 (functional-spec.md F-A1).

    계정이 없어도 행을 만든다. 존재하는 계정만 잠기면 잠금 여부로
    계정 존재를 알아낼 수 있다. 카운터는 `(회사코드, 아이디, 접속 IP)` 단위라
    다른 IP의 실패가 정상 사용자를 잠그지 못한다.
    """

    __tablename__ = "login_attempt"
    __table_args__ = (
        UniqueConstraint("org_code", "login_id", "client_ip", name="uq_login_attempt_ip"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    org_code: Mapped[str] = mapped_column(String(32))
    login_id: Mapped[str] = mapped_column(String(64))
    client_ip: Mapped[str] = mapped_column(String(45), default="", server_default="")
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # 마지막 실패 시각 — 오래된 행 정리와 IP 단위 상한 계산에 쓴다
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=lambda: datetime.now(timezone.utc)
    )
