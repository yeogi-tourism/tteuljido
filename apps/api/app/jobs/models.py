"""수집 작업 실행 이력 (`JOB_RUN`, TTJ016).

`API_FETCH_LOG`가 **API 호출 1건**의 성공/실패를 기록하는 것과 달리, 이 테이블은
**배치 작업 1회 실행**(예: "오늘의 A2 수집", "이번 달의 A4·A5 수집")의 성공/실패를
기록한다. 둘은 서로 다른 층위라 하나로 합칠 수 없다:

- `API_FETCH_LOG`는 이미 있다(TTJ006) — HTTP 콜 하나하나의 재시도 횟수·오류 메시지.
  `TourApiClient._call_with_retry()`가 그 안에서 이미 재시도(2s→4s→8s)를 끝내고
  최종 결과 하나만 로그로 남긴다.
- 하지만 `TourApiClient.call()`은 재시도가 무의미한 두 경우를 **예외로 던진다**
  (`QuotaExceededError`·`AuthConfigError`, `shared/tour_api.py`). 지금까지의
  `collect_*.py` 6종은 이 예외를 하나도 잡지 않는다 — 즉 한도 초과가 나면 그 배치
  스크립트 프로세스 자체가 죽는다. 스크립트를 사람이 직접 돌리던 P3~P4에서는 콘솔에
  트레이스백이 그대로 보여 문제없었지만, **스케줄러(cron)가 무인으로 돌리면 그 실패가
  로그 파일에만 남고 DB에서 조회할 방법이 없다** — 완료 기준("실패 건을 로그에서 확인
  가능")을 못 채운다.

그래서 `app/jobs/collect.py`는 job(=하나의 `collect_*.run()`/`derive_metrics.run()`
호출) 단위로 이 테이블에 시작·종료·상태를 기록한다. "마지막 성공 시각"과 "실패 건
목록"은 이 테이블 하나로 조회된다:

    SELECT job_name, MAX(started_at) FROM job_run WHERE status = 'success' GROUP BY job_name;
    SELECT * FROM job_run WHERE status = 'failed' ORDER BY started_at DESC;
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class JobRun(Base):
    """배치 작업 1회 실행 = 행 1개.

    `job_name`은 `app/jobs/collect.py::JOBS`의 이름과 같다(예: `collect_concentration`).
    실행 중 상태는 남기지 않는다 — 시작할 때 `running`으로 한 행을 만들고, 끝날 때
    그 행을 `success`/`partial`/`failed`로 갱신한다(`API_FETCH_LOG`가 "재시도 중"이라는
    중간 상태를 안 남기는 것과 같은 이유 — 프로세스가 끝나기 전엔 중간 상태를 볼
    관측자가 없다. 다만 프로세스가 도중에 죽으면(OOM 등) `running`으로 영구히 남을 수
    있다는 게 이 방식의 한계이고, 그건 다음 실행이 같은 `job_name`으로 새 행을 또
    만드는 것으로 드러난다 — `running`이 이틀 이상 쌓이면 그 자체가 이상 신호다).
    """

    __tablename__ = "job_run"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    job_name: Mapped[str] = mapped_column(String(64), index=True)
    frequency: Mapped[str] = mapped_column(String(16))  # daily | weekly | monthly
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # running | success | partial | failed
    # partial: run() 자체는 끝까지 갔지만 내부에서 일부 대상이 실패했다는 신호를 summary 로 남긴
    #          경우(예: REGION 매칭 실패). collect_*.py 는 지금 그 신호를 구조화해 돌려주지 않으므로
    #          당장은 success/failed 두 값만 실제로 쓰인다 — partial 은 다음 단계를 위해 값만 예약.
    status: Mapped[str] = mapped_column(String(16), default="running")

    attempt: Mapped[int] = mapped_column(Integer, default=1)  # 이 job 이 몇 번째 시도인지 (job 레벨 재시도)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)  # run() 이 돌려준 사람이 읽는 요약
