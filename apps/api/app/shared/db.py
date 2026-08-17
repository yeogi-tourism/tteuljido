"""DB 세션·엔진.

모든 도메인이 여기서 세션을 받는다. 라우터가 직접 엔진을 만들지 않는다.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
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
