"""인증 테이블 정리 (SEC-05) — 만료 세션과 의미 없는 로그인 시도 행을 지운다."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from app.auth.models import AppSession, LoginAttempt


def purge(db: Session, now: datetime | None = None) -> dict[str, int]:
    """만료된 `app_session`, 잠금이 끝난 유휴 행, 30일 넘게 갱신 없던 `login_attempt`를 지운다."""
    now = now or datetime.now(timezone.utc)
    sessions = db.execute(delete(AppSession).where(AppSession.expires_at <= now)).rowcount
    attempts = db.execute(
        delete(LoginAttempt).where(
            or_(
                # 실패 카운터가 0이고 잠금이 끝난 행
                (LoginAttempt.failed_count == 0)
                & or_(LoginAttempt.locked_until.is_(None), LoginAttempt.locked_until <= now),
                # 30일 넘게 갱신이 없던 행(입력 대입 흔적)
                LoginAttempt.updated_at < now - timedelta(days=30),
            )
        )
    ).rowcount
    db.commit()
    return {"expiredSessions": sessions, "loginAttempts": attempts}
