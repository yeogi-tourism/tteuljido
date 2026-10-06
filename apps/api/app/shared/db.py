"""DB 세션·엔진.

모든 도메인이 여기서 세션을 받는다. 라우터가 직접 엔진을 만들지 않는다.
"""

import logging
import uuid
from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    # 연결이 끊긴 커넥션을 재사용하면 첫 쿼리가 죽는다. 컨테이너 재시작·유휴 시간이 잦은
    # 개발 환경에서 특히 자주 겪는다
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """모든 모델의 부모. Alembic 이 이 metadata 를 보고 마이그레이션을 만든다."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI 의존성. 요청 하나당 세션 하나."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def warm_up_db(bind: Engine = engine) -> bool:
    """기동 직후 UUID 파라미터 쿼리를 한 번 실행해 드라이버 어댑터를 미리 로드한다.

    재시작 직후 첫 동시 요청이 `cannot adapt type 'UUID'`로 500이 난 적이 있어 둔 방어책이다
    (원인 확정 전). DB 가 아직 안 떠 있어도 기동은 막지 않는다.
    """
    try:
        with bind.connect() as conn:
            conn.execute(text("SELECT CAST(:id AS uuid)"), {"id": uuid.uuid4()})
        return True
    except Exception:  # noqa: BLE001 — 워밍업 실패가 서비스 기동을 막으면 안 된다
        logging.getLogger(__name__).warning("DB 워밍업 실패 — 첫 요청이 늦거나 실패할 수 있다", exc_info=True)
        return False
