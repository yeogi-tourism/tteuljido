"""`DbQuotaTracker`가 `API_FETCH_LOG` 집계로 정확히 세는지 실제 PostgreSQL로 검증한다.

`InMemoryQuotaTracker`와 달리 프로세스 재시작에도 카운트가 유지돼야 하는 것이 이
클래스의 존재 이유이므로, 매 검증마다 **새 인스턴스**를 만들어 값이 유지되는지까지 본다.
"""

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete

from app.shared.db import SessionLocal
from app.shared.fetch_log import ApiFetchLog, DbQuotaTracker
from app.shared.tour_api import ApiCode

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION") != "1",
    reason="RUN_POSTGRES_INTEGRATION=1일 때 실제 PostgreSQL에서 실행",
)


def _log(source_api: str, fetched_at: datetime, log_id: uuid.UUID | None = None) -> ApiFetchLog:
    return ApiFetchLog(
        id=log_id or uuid.uuid4(),
        source_api=source_api,
        raw_response={},
        status="success",
        retry_count=0,
        fetched_at=fetched_at,
    )


class TestDbQuotaTracker:
    def setup_method(self) -> None:
        self.db = SessionLocal()
        self.created_ids: list[uuid.UUID] = []

    def teardown_method(self) -> None:
        self.db.rollback()
        if self.created_ids:
            self.db.execute(delete(ApiFetchLog).where(ApiFetchLog.id.in_(self.created_ids)))
            self.db.commit()
        self.db.close()

    def _add(self, source_api: str, fetched_at: datetime) -> None:
        log = _log(source_api, fetched_at)
        self.created_ids.append(log.id)
        self.db.add(log)
        self.db.flush()

    def test_counts_only_todays_rows(self) -> None:
        now = datetime.now(timezone.utc)
        yesterday = now - timedelta(days=1)

        self._add("A1:ldongCode2", now)
        self._add("A1:ldongCode2", now)
        self._add("A1:ldongCode2", yesterday)  # 어제 — 카운트 제외돼야 함
        self.db.commit()

        tracker = DbQuotaTracker(self.db)
        assert tracker.used_today(ApiCode.A1_KOR) == 2

    def test_sums_across_operations_of_same_api(self) -> None:
        """한도는 API 1종당이지 오퍼레이션당이 아니다 (external-api-spec.md 3장)."""
        now = datetime.now(timezone.utc)

        self._add("A1:ldongCode2", now)
        self._add("A1:areaCode2", now)
        self.db.commit()

        tracker = DbQuotaTracker(self.db)
        assert tracker.used_today(ApiCode.A1_KOR) == 2

    def test_does_not_confuse_different_apis(self) -> None:
        now = datetime.now(timezone.utc)

        self._add("A1:ldongCode2", now)
        self._add("A14:areaTarSjrnDsList", now)
        self.db.commit()

        tracker = DbQuotaTracker(self.db)
        assert tracker.used_today(ApiCode.A1_KOR) == 1
        assert tracker.used_today(ApiCode.A14_INTENSITY) == 1

    def test_survives_new_instance_simulating_process_restart(self) -> None:
        """`InMemoryQuotaTracker`였다면 새 인스턴스에서 0으로 보였을 것 — 이게 이 클래스의 존재 이유."""
        now = datetime.now(timezone.utc)
        self._add("A2:metcoRegnVisitrDDList", now)
        self.db.commit()

        first = DbQuotaTracker(self.db)
        assert first.used_today(ApiCode.A2_VISITOR) == 1

        # "프로세스 재시작"을 흉내낸다 — 완전히 새 트래커 인스턴스.
        second = DbQuotaTracker(self.db)
        assert second.used_today(ApiCode.A2_VISITOR) == 1

    def test_record_is_a_noop_and_does_not_double_count(self) -> None:
        """`record()`는 `record_fetch()`가 이미 남긴 로그를 중복 집계하지 않아야 한다."""
        now = datetime.now(timezone.utc)
        self._add("A1:ldongCode2", now)
        self.db.commit()

        tracker = DbQuotaTracker(self.db)
        tracker.record(ApiCode.A1_KOR)
        tracker.record(ApiCode.A1_KOR)

        assert tracker.used_today(ApiCode.A1_KOR) == 1
