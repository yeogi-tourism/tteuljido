"""공공API 수집 이력 (`API_FETCH_LOG`, TTJ006·TTJ016) — 전 도메인 공용.

원본 응답을 통째로 보존해 재현성을 확보한다(TTJ019). `shared/`에 두는 이유는
`shared/tour_api.py`와 마찬가지로 특정 도메인 로직이 아니라 "API 하나 부를 때마다
남기는 흔적"이라는 순수 인프라이기 때문 — `TourApiResult`를 받아 그대로 로그 행으로
옮기는 얇은 어댑터 하나만 여기 둔다.
"""

import uuid
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import DateTime, Integer, String, func, select
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.config import settings
from app.shared.db import Base
from app.shared.tour_api import ApiCode, TourApiResult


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


class DbQuotaTracker:
    """`API_FETCH_LOG` 집계로 오늘 호출 수를 센다 — `tour_api.py::QuotaTracker` 구현체.

    프로세스를 재시작해도(크래시 → 컨테이너 재기동 등) DB에 쌓인 로그로 세므로
    카운트가 유지된다. `docs/checklist-team1.md` 0장의 `InMemoryQuotaTracker`
    한계(재시작 시 0으로 리셋) 항목 해결.

    `record()`는 일부러 no-op이다 — 실제 기록은 `record_fetch(db, result)`가
    이미 하고 있어서, 여기서 또 카운트하면 중복 집계가 된다. `TourApiClient`가
    재시도 루프 안에서 `quota.record()`를 호출하지만, `api_fetch_log`는 `call()`
    1회당 최종 결과 1행만 남기는 구조라 재시도로 소모된 포털 쪽 실제 호출 횟수는
    다 못 센다 — `DAILY_API_CALL_BUDGET × API_BUDGET_STOP_RATIO`가 이미 20% 마진을
    두고 있어 이 과소집계는 허용 범위로 판단했다(정지선 자체가 안전 마진이므로).
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def used_today(self, api: ApiCode) -> int:
        # 일일 한도의 리셋 기준 시간대. 포털이 KST 자정에 리셋하는지는 미확인이라 기본은 UTC(기존 동작)다.
        tz = ZoneInfo(settings.QUOTA_RESET_TZ)
        today_start = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        return (
            self._db.scalar(
                select(func.count())
                .select_from(ApiFetchLog)
                .where(
                    ApiFetchLog.source_api.startswith(f"{api}:"),
                    ApiFetchLog.fetched_at >= today_start,
                )
            )
            or 0
        )

    def record(self, api: ApiCode) -> None:
        """no-op — 실제 기록은 `record_fetch()`가 한다(위 docstring 참고)."""
