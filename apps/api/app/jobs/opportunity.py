"""기회 카드·알림 재계산 배치 (F-O4, OPS-01). 수집 배치(`app.jobs.collect`) 다음 cron 줄이다.

    docker compose exec -T api python -m app.jobs.opportunity

`generate_cards()`를 `JOB_RUN`에 성공/실패로 남기며 실행한다. 실패해도 예외를 밖으로
던지지 않고 기록만 한다(cron 이 다음 날 다시 시도).
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.auth import models as _auth_models  # noqa: F401 — Proposal 관계 매퍼가 AppUser 를 찾을 수 있게 등록
from app.config import settings
from app.jobs.models import JobRun
from app.opportunities.service import generate_cards
from app.shared.db import SessionLocal

JOB_NAME = "opportunity_cards"


def run(today: date | None = None) -> str:
    """카드를 재계산하고 `JOB_RUN` 상태(success|failed)를 돌려준다."""
    db = SessionLocal()
    job = JobRun(job_name=JOB_NAME, frequency="daily", status="running")
    db.add(job)
    db.commit()
    try:
        summary = generate_cards(
            db, call_llm=settings.OPPORTUNITY_JOB_CALL_LLM, today=today
        )
        job.status = "success"
        job.summary = (
            f"지역 {summary.regions_evaluated}곳 평가, 게이트 통과 {summary.regions_gated_in}곳 — "
            f"카드 생성 {summary.cards_created} · 갱신 {summary.cards_updated} · "
            f"오래된 카드 삭제 {summary.cards_deleted_stale} (총 {summary.cards_total}장), "
            f"알림 {summary.notifications_created}건(중복 {summary.notifications_deduped})"
        )
    except Exception as exc:  # noqa: BLE001 — 배치 실패는 기록하고 종료
        db.rollback()
        job.status = "failed"
        job.error_message = str(exc)[:500]
        job.summary = None
    finally:
        job.finished_at = datetime.now(timezone.utc)
        db.add(job)
        db.commit()
        status, message = job.status, job.summary or job.error_message
        db.close()
    print(f"[{JOB_NAME}] {status} — {message}")
    return status


if __name__ == "__main__":
    raise SystemExit(0 if run() == "success" else 1)
