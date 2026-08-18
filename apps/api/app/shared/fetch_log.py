"""공공API 수집 이력 (`API_FETCH_LOG`, TTJ006·TTJ016) — 전 도메인 공용.

원본 응답을 통째로 보존해 재현성을 확보한다(TTJ019). `shared/`에 두는 이유는
`shared/tour_api.py`와 마찬가지로 특정 도메인 로직이 아니라 "API 하나 부를 때마다
남기는 흔적"이라는 순수 인프라이기 때문 — `TourApiResult`를 받아 그대로 로그 행으로
옮기는 얇은 어댑터 하나만 여기 둔다.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.shared.db import Base
from app.shared.tour_api import TourApiResult


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class ApiFetchLog(Base):
    """호출 1건 = 행 1개. `TourApiResult`(status: ok/no_data/fetch_failed)를

    그대로 옮기지 않고 `success`/`failed`로 좁힌다 — `ok`·`no_data` 모두 "우리가
    호출에는 성공했다"는 뜻이라 `success`고(TTJ014 R4: 데이터 없음은 실패가 아니다),
    `fetch_failed`만 `failed`다. `retrying`은 이 테이블이 안 쓴다 — 재시도는
    `TourApiClient`가 호출 안에서 이미 끝내고 최종 결과 하나만 여기 남기기 때문에,
    "재시도 중"이라는 중간 상태가 로그 시점에 존재하지 않는다.
    """

    __tablename__ = "api_fetch_log"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    source_api: Mapped[str] = mapped_column(String(64))  # ApiCode 값 + 오퍼레이션명
    raw_response: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(16))  # success | failed
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)


def record_fetch(db: Session, result: TourApiResult) -> ApiFetchLog:
    """`TourApiResult` 한 건을 `API_FETCH_LOG` 행으로 남긴다. commit은 호출부 책임 —

    보통 같은 트랜잭션에서 `METRIC_SNAPSHOT` 등 실제 데이터 행과 함께 커밋된다.
    """
    log = ApiFetchLog(
        source_api=f"{result.api}:{result.operation}",
        raw_response=result.raw_response,
        status="success" if result.status in ("ok", "no_data") else "failed",
        retry_count=result.retry_count,
        error_message=result.error_message,
    )
    db.add(log)
    db.flush()  # id 를 바로 써야 하는 호출부(METRIC_SNAPSHOT.fetch_log_id)를 위해
    return log
