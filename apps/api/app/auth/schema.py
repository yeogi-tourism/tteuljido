"""요청·응답 스키마 (`api-contract.md` 4장).

**ORM 객체를 그대로 반환하지 않는다.** `AppUser` 에는 `password_hash` 가 있고,
모델을 직접 내보내면 그게 응답에 실린다. 나갈 필드를 여기서 명시적으로 고른다.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    orgCode: str = Field(min_length=1, max_length=32)
    loginId: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class OrgOut(BaseModel):
    code: str
    name: str
    orgType: str
    # 법정동 시군구 5자리. 광역만 필요하면 앞 2자리를 자른다 (`external-api-spec.md` 5장)
    ldongCode: str


class UserOut(BaseModel):
    """password_hash·status 가 없다. 의도적이다."""

    id: uuid.UUID
    loginId: str
    name: str
    department: str
    title: str
    role: Literal["admin", "member"]
    mustChangePassword: bool


class SessionOut(BaseModel):
    user: UserOut
    org: OrgOut


class MemberOut(UserOut):
    """조직 관리 목록 행 (TTJ069). 관리자에게만 나간다."""

    status: Literal["active", "suspended"]
    lastLoginAt: datetime | None


class MembersResponse(BaseModel):
    members: list[MemberOut]


class CreateMemberRequest(BaseModel):
    loginId: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    name: str = Field(min_length=1, max_length=50)
    department: str = Field(default="", max_length=50)
    title: str = Field(default="", max_length=30)
    role: Literal["admin", "member"] = "member"


class CreateMemberResponse(BaseModel):
    """`temporaryPassword` 는 이 응답에서 **한 번만** 나간다.

    서버는 해시만 갖고 있어 이후 어떤 조회로도 복원할 수 없다 (F-A3).
    """

    member: MemberOut
    temporaryPassword: str


class UpdateMemberRequest(BaseModel):
    role: Literal["admin", "member"] | None = None
    status: Literal["active", "suspended"] | None = None


class ResetPasswordResponse(BaseModel):
    temporaryPassword: str


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(min_length=1, max_length=128)
    newPassword: str = Field(min_length=1, max_length=128)
