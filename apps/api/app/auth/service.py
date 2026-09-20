"""계정 로직 (TTJ067~071) — 규칙은 `functional-spec.md` F-A1~A4.

라우터는 얇게 두고 판단은 전부 여기서 한다.
"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.auth import security
from app.auth.models import AppSession, AppUser, LoginAttempt, Organization
from app.auth.schema import MemberOut, OrgOut, SessionOut, UserOut
from app.config import settings
from app.shared.exceptions import Forbidden, NotFound, Unauthenticated, ValidationFailed


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- 변환

def to_user_out(user: AppUser) -> UserOut:
    return UserOut(
        id=user.id,
        loginId=user.login_id,
        name=user.name,
        department=user.department,
        title=user.title,
        role=user.role,  # type: ignore[arg-type]
        mustChangePassword=user.must_change_password,
    )


def to_member_out(user: AppUser) -> MemberOut:
    return MemberOut(
        **to_user_out(user).model_dump(),
        status=user.status,  # type: ignore[arg-type]
        lastLoginAt=user.last_login_at,
    )


def to_org_out(org: Organization) -> OrgOut:
    return OrgOut(
        code=org.code,
        name=org.name,
        orgType=org.org_type,
        ldongCode=org.ldong_code,
    )


def to_session_out(user: AppUser, org: Organization) -> SessionOut:
    return SessionOut(user=to_user_out(user), org=to_org_out(org))


# ---------------------------------------------------------------- 로그인

def _attempt_row(db: Session, org_code: str, login_id: str, client_ip: str) -> LoginAttempt:
    where = (
        LoginAttempt.org_code == org_code,
        LoginAttempt.login_id == login_id,
        LoginAttempt.client_ip == client_ip,
    )
    row = db.scalar(select(LoginAttempt).where(*where))
    if row is None:
        # 동시에 같은 첫 시도가 오면 유니크 충돌이 나므로 ON CONFLICT DO NOTHING 후 다시 읽는다 (BUG-03)
        db.execute(
            pg_insert(LoginAttempt)
            .values(org_code=org_code, login_id=login_id, client_ip=client_ip, failed_count=0)
            .on_conflict_do_nothing(constraint="uq_login_attempt_ip")
        )
        row = db.scalar(select(LoginAttempt).where(*where))
    return row


def _ip_flooded(db: Session, client_ip: str) -> bool:
    """한 IP 가 윈도 안에 서로 다른 계정으로 실패·잠금을 이만큼 쌓았는지 (SEC-05)."""
    if not client_ip:
        return False
    now = _now()
    since = now - timedelta(minutes=settings.LOGIN_IP_WINDOW_MINUTES)
    count = db.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(
            LoginAttempt.client_ip == client_ip,
            LoginAttempt.updated_at >= since,
            or_(LoginAttempt.failed_count > 0, LoginAttempt.locked_until > now),
        )
    )
    return (count or 0) >= settings.LOGIN_IP_MAX_ACCOUNTS


def login(
    db: Session,
    org_code_raw: str,
    login_id_raw: str,
    password: str,
    client_ip: str = "",
) -> tuple[str, AppUser, Organization]:
    """성공하면 (세션 토큰, 사용자, 회사)를 돌려준다.

    잠금은 같은 `client_ip`의 연속 실패에만 걸린다 — 회사코드·아이디만 알면
    남의 계정을 잠글 수 있던 구조를 막는다.

    실패는 전부 같은 예외·같은 문구다. 회사코드가 없는지 비밀번호가 틀린지
    구분해 알려주면 계정 존재 여부가 새어 나간다 (F-A1).
    """
    org_code = security.normalize_org_code(org_code_raw)
    login_id = login_id_raw.strip()

    client_ip = client_ip[:45]
    if _ip_flooded(db, client_ip):
        raise Unauthenticated(
            f"로그인 시도가 너무 많습니다. {settings.LOGIN_IP_WINDOW_MINUTES}분 후 다시 시도해 주세요."
        )

    attempt = _attempt_row(db, org_code, login_id, client_ip)
    if attempt.locked_until and attempt.locked_until > _now():
        db.commit()
        raise Unauthenticated(
            f"로그인 시도가 너무 많습니다. {settings.LOGIN_LOCK_MINUTES}분 후 다시 시도해 주세요."
        )

    org = db.scalar(select(Organization).where(Organization.code == org_code))
    user = None
    if org is not None and org.status == "active":
        user = db.scalar(
            select(AppUser).where(AppUser.org_id == org.id, AppUser.login_id == login_id)
        )

    if user is None:
        # 계정을 못 찾았어도 해시 검증에 쓰는 시간만큼 흘려보낸다 (F-A1)
        security.waste_password_time()
        _record_failure(db, attempt)
        raise Unauthenticated("회사코드, 아이디 또는 비밀번호가 올바르지 않습니다.")

    if not security.verify_password(password, user.password_hash) or user.status != "active":
        _record_failure(db, attempt)
        raise Unauthenticated("회사코드, 아이디 또는 비밀번호가 올바르지 않습니다.")

    # 성공 — 실패 카운터를 지운다
    attempt.failed_count = 0
    attempt.locked_until = None

    user.last_login_at = _now()
    token = _create_session(db, user)
    db.commit()

    assert org is not None
    return token, user, org


def _record_failure(db: Session, attempt: LoginAttempt) -> None:
    attempt.failed_count += 1
    attempt.updated_at = _now()
    if attempt.failed_count >= settings.LOGIN_LOCK_THRESHOLD:
        attempt.locked_until = _now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
        attempt.failed_count = 0
    db.commit()


def start_session(db: Session, user: AppUser) -> str:
    """검증을 이미 마친 사용자에게 새 세션을 발급한다(잠금 카운터를 거치지 않는다, BUG-02)."""
    user.last_login_at = _now()
    token = _create_session(db, user)
    db.commit()
    return token


def _create_session(db: Session, user: AppUser) -> str:
    token = security.make_session_token()
    db.add(
        AppSession(
            token_hash=security.hash_session_token(token),
            user_id=user.id,
            expires_at=_now() + timedelta(hours=settings.SESSION_TTL_HOURS),
        )
    )
    return token


def resolve_session(db: Session, token: str | None) -> tuple[AppUser, Organization] | None:
    """쿠키의 토큰으로 사용자를 찾는다. 없으면 None — 여기서 예외를 던지지 않는다."""
    if not token:
        return None

    row = db.get(AppSession, security.hash_session_token(token))
    if row is None:
        return None
    if row.expires_at <= _now():
        db.delete(row)
        db.commit()
        return None

    user = db.get(AppUser, row.user_id)
    # 계정이 중지되면 기존 세션도 즉시 끊긴다 (T-A-13).
    # 서명 쿠키였다면 만료 전까지 회수할 방법이 없었을 부분이다
    if user is None or user.status != "active":
        return None

    org = db.get(Organization, user.org_id)
    if org is None or org.status != "active":
        return None

    return user, org


def logout(db: Session, token: str | None) -> None:
    if not token:
        return
    row = db.get(AppSession, security.hash_session_token(token))
    if row is not None:
        db.delete(row)
        db.commit()


def _drop_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    """비밀번호가 바뀌면 다른 기기의 세션을 전부 끊는다."""
    for row in db.scalars(select(AppSession).where(AppSession.user_id == user_id)):
        db.delete(row)


# ---------------------------------------------------------------- 비밀번호

def change_password(db: Session, user: AppUser, current: str, new: str) -> None:
    if not security.verify_password(current, user.password_hash):
        raise ValidationFailed("현재 비밀번호가 올바르지 않습니다.", field="currentPassword")
    if len(new) < settings.PASSWORD_MIN_LENGTH:
        raise ValidationFailed(
            f"새 비밀번호는 {settings.PASSWORD_MIN_LENGTH}자 이상이어야 합니다.",
            field="newPassword",
        )
    if new == current:
        raise ValidationFailed("지금 쓰는 비밀번호와 달라야 합니다.", field="newPassword")

    user.password_hash = security.hash_password(new)
    user.must_change_password = False
    _drop_all_sessions(db, user.id)
    db.commit()


# ---------------------------------------------------------------- 조직 관리

def list_members(db: Session, org_id: uuid.UUID) -> list[AppUser]:
    # 회사 격리 — 조건에 org_id 가 없으면 남의 회사 직원이 딸려 나온다 (TTJ071)
    return list(
        db.scalars(
            select(AppUser).where(AppUser.org_id == org_id).order_by(AppUser.created_at)
        )
    )


def create_member(
    db: Session,
    org_id: uuid.UUID,
    *,
    login_id: str,
    name: str,
    department: str,
    title: str,
    role: str,
) -> tuple[AppUser, str]:
    login_id = login_id.strip()
    exists = db.scalar(
        select(AppUser).where(AppUser.org_id == org_id, AppUser.login_id == login_id)
    )
    if exists is not None:
        raise ValidationFailed("이미 사용 중인 아이디입니다.", field="loginId")

    temporary = security.make_temporary_password()
    user = AppUser(
        org_id=org_id,
        login_id=login_id,
        password_hash=security.hash_password(temporary),
        name=name.strip(),
        department=department.strip(),
        title=title.strip(),
        role=role,
        status="active",
        must_change_password=True,
    )
    db.add(user)
    db.commit()
    # 임시 비밀번호는 여기서 한 번만 돌려준다. 저장된 건 해시뿐이라 다시 못 꺼낸다
    return user, temporary


def _get_member(db: Session, org_id: uuid.UUID, member_id: uuid.UUID) -> AppUser:
    user = db.get(AppUser, member_id)
    # 다른 회사 직원이면 403 이 아니라 404 다. 403 은 "그 ID 는 존재한다"를 알려준다 (TTJ071)
    if user is None or user.org_id != org_id:
        raise NotFound("찾을 수 없는 계정입니다.")
    return user


def update_member(
    db: Session,
    org_id: uuid.UUID,
    member_id: uuid.UUID,
    actor: AppUser,
    *,
    role: str | None,
    status: str | None,
) -> AppUser:
    user = _get_member(db, org_id, member_id)

    # 관리자가 스스로를 강등하거나 중지하면 회사에 관리자가 0명이 될 수 있다
    if user.id == actor.id and (role is not None or status is not None):
        raise Forbidden("자기 계정의 권한과 상태는 바꿀 수 없습니다.")

    if role is not None:
        user.role = role
    if status is not None:
        user.status = status
        if status == "suspended":
            # 중지하면 이미 로그인해 있는 세션도 끊는다
            _drop_all_sessions(db, user.id)

    db.commit()
    return user


def unlock_member(db: Session, org: Organization, member_id: uuid.UUID) -> int:
    """해당 계정의 로그인 실패 카운터·잠금을 모든 IP에 대해 초기화한다. 지운 행 수를 돌려준다."""
    user = _get_member(db, org.id, member_id)
    result = db.execute(
        delete(LoginAttempt).where(
            LoginAttempt.org_code == org.code, LoginAttempt.login_id == user.login_id
        )
    )
    db.commit()
    return result.rowcount


def reset_member_password(
    db: Session, org_id: uuid.UUID, member_id: uuid.UUID
) -> str:
    user = _get_member(db, org_id, member_id)
    temporary = security.make_temporary_password()
    user.password_hash = security.hash_password(temporary)
    user.must_change_password = True
    _drop_all_sessions(db, user.id)
    db.commit()
    return temporary
