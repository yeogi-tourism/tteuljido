"""지표 수집값 (`METRIC_SNAPSHOT`, TTJ006~008, TTJ015) — `data-model.md` 해당 장.

원본(`visitor_count`·`demand`·`demand_intensity`·`diversity`·`concentration_30d`)과
파생(`visitor_change_rate` 등, P4)을 같은 테이블에 `metric_type`으로 구분한다 — 문서가
이미 "원본·파생 조회 패턴이 같아 통합이 단순"이라고 정리해둔 결정(`data-model.md` 448행).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class MetricSnapshot(Base):
    """지표 수집값 1건. 유니크 키가 곧 "이미 수집됐는지" 판정 기준이다(TTJ006).

    `base_date`/`target_date` — A3(집중률 예측)처럼 "언제 기준으로" vs "언제를"이 다른
    지표를 위한 구분(TTJ008)이다. A2(방문자 수)처럼 예측이 아니라 그 날짜 자체를 그대로
    센 지표는 **`base_date = target_date`로 채운다** — `NULL`로 비워두지 않는다.
    이유: PostgreSQL 유니크 제약은 `NULL`끼리 서로 다른 값으로 취급해서, `base_date`가
    `NULL`이면 같은 (region, metric_type, target_date) 조합이 몇 번이고 다시 들어갈 수
    있다 — 유니크 제약이 있으나 마나가 된다. `base_date=target_date`로 채우면 이 구멍이
    막히고, "예측 아님"이라는 의미도 자연스럽게 담긴다(기준일=대상일이면 예측이 아니다).
    """

    __tablename__ = "metric_snapshot"
    __table_args__ = (
        UniqueConstraint(
            "region_id", "metric_type", "base_date", "target_date",
            name="uq_metric_snapshot_region_type_base_target",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("region.id", ondelete="CASCADE"), index=True)

    # **파생지표(TTJ015)는 NULL 이다.** 공공API를 부르지 않고 이미 적재된 원본 행을 읽어
    # 계산하므로 가리킬 수집 이력이 없다. 아무 로그나 붙이면 "이 값이 저 호출에서 나왔다"는
    # 거짓말이 남는다 — 파생의 출처는 `formula` 컬럼이 대신한다
    # (마이그레이션 `20260820_0600_metric_snapshot_fetch_log_nullable`).
    fetch_log_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("api_fetch_log.id", ondelete="RESTRICT"), nullable=True
    )

    # 원본: visitor_count(A2) | concentration_30d(A3) | "11" "12" "21" "22" "31" "32" "33"(A13~A15)
    # 파생(TTJ015): visitor_change_rate | demand_score | diversity_gap | concentration_risk
    #              | theme_fit:{테마명}  ← 테마 차원이 필요해 접미사를 붙인다 (`app/metrics/derive.py`)
    metric_type: Mapped[str] = mapped_column(String(32))

    base_date: Mapped[date] = mapped_column(Date)
    target_date: Mapped[date] = mapped_column(Date)
    value: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    formula: Mapped[str | None] = mapped_column(String(500), nullable=True)  # 파생지표 산출식 (TTJ015)

    # ok | no_data | unavailable | fetch_failed — 세 가지 결측을 구분한다(TTJ014, R4)
    status: Mapped[str] = mapped_column(String(16))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
