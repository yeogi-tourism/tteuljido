"""SEC-01 — 로그인 잠금은 같은 IP의 연속 실패에만 걸리고, 관리자가 해제할 수 있다."""

import os
import uuid

import pytest
from sqlalchemy import delete

from app.auth import security, service
from app.auth.models import AppUser, LoginAttempt, Organization
from app.config import settings
from app.shared.db import SessionLocal
from app.shared.exceptions import Unauthenticated

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION") != "1",
    reason="RUN_POSTGRES_INTEGRATION=1일 때 실제 PostgreSQL에서 실행",
)

PASSWORD = "correct-horse-1234"


@pytest.fixture
def account():
    db = SessionLocal()
    code = f"LOCKTEST{uuid.uuid4().hex[:6]}".upper()
    org = Organization(code=code, name="잠금 테스트", org_type="gov", ldong_code="51110")
    db.add(org)
    db.flush()
    user = AppUser(
        org_id=org.id,
        login_id="tester",
        password_hash=security.hash_password(PASSWORD),
        name="테스터",
        role="admin",
        status="active",
        must_change_password=False,
    )
    db.add(user)
    db.commit()
    try:
        yield db, org, user
    finally:
        db.execute(delete(LoginAttempt).where(LoginAttempt.org_code == code))
        db.delete(user)
        db.delete(org)
        db.commit()
        db.close()


def _fail(db, org, ip, times):
    for _ in range(times):
        with pytest.raises(Unauthenticated):
            service.login(db, org.code, "tester", "wrong-password", ip)


def test_lock_is_scoped_to_client_ip(account) -> None:
    db, org, _ = account
    _fail(db, org, "203.0.113.1", settings.LOGIN_LOCK_THRESHOLD + 1)

    # 잠긴 IP는 올바른 비밀번호도 거부된다
    with pytest.raises(Unauthenticated):
        service.login(db, org.code, "tester", PASSWORD, "203.0.113.1")
    # 다른 IP의 정상 로그인은 영향받지 않는다
    token, user, _ = service.login(db, org.code, "tester", PASSWORD, "203.0.113.2")
    assert token and user.login_id == "tester"


def test_admin_unlock_clears_lock_immediately(account) -> None:
    db, org, user = account
    _fail(db, org, "203.0.113.1", settings.LOGIN_LOCK_THRESHOLD + 1)
    with pytest.raises(Unauthenticated):
        service.login(db, org.code, "tester", PASSWORD, "203.0.113.1")

    assert service.unlock_member(db, org, user.id) >= 1
    token, _, _ = service.login(db, org.code, "tester", PASSWORD, "203.0.113.1")
    assert token


def test_cleanup_purges_only_idle_attempts_and_expired_sessions(account) -> None:
    from datetime import datetime, timedelta, timezone

    from app.auth import cleanup
    from app.auth.models import AppSession

    db, org, user = account
    now = datetime.now(timezone.utc)
    db.add_all([
        LoginAttempt(org_code=org.code, login_id="idle", client_ip="1.1.1.1", failed_count=0),
        LoginAttempt(org_code=org.code, login_id="failing", client_ip="1.1.1.1", failed_count=3),
        LoginAttempt(org_code=org.code, login_id="locked", client_ip="1.1.1.1", failed_count=0, locked_until=now + timedelta(minutes=5)),
        AppSession(token_hash="e" * 64, user_id=user.id, expires_at=now - timedelta(hours=1)),
        AppSession(token_hash="f" * 64, user_id=user.id, expires_at=now + timedelta(hours=1)),
    ])
    db.commit()

    result = cleanup.purge(db, now)

    assert result["expiredSessions"] >= 1 and result["loginAttempts"] >= 1
    remaining = {a.login_id for a in db.query(LoginAttempt).filter(LoginAttempt.org_code == org.code)}
    assert remaining == {"failing", "locked"}
    tokens = {s.token_hash for s in db.query(AppSession).filter(AppSession.user_id == user.id)}
    assert tokens == {"f" * 64}
    db.query(AppSession).filter(AppSession.user_id == user.id).delete()
    db.commit()
