"""지역 마스터 테이블 (TTJ012) — `data-model.md` REGION/REGION_ALIAS 장.

`REGION.ldong_code`(법정동 시군구 5자리)가 정본이다. 시도 코드는 컬럼으로 두지 않는다 —
`ldong_code[:2]`가 곧 시도(`51`)이므로, 파생값을 컬럼으로 굳히면 둘이 어긋날 수 있는
경로가 생긴다 (`external-api-spec.md` 5장).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class Region(Base):
    """법정동 시군구 1건. `ldongCode2`(A1) 실시간 호출로 시드한다.

    동봉 xlsx 파싱은 쓰지 않는다 — 「맞춤형 데이터 다운로드」로 인정 안 되는 리스크 때문
    [2026-08-18 결정, `external-api-spec.md` 5장].
    """

    __tablename__ = "region"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    ldong_code: Mapped[str] = mapped_column(String(5), unique=True, index=True)
    area_name: Mapped[str] = mapped_column(String(50))     # 강원특별자치도 — 항상 신 명칭 (API 실측값)
    sigungu_name: Mapped[str] = mapped_column(String(50))  # 춘천시
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    aliases: Mapped[list["RegionAlias"]] = relationship(
        back_populates="region", cascade="all, delete-orphan"
    )


class RegionAlias(Base):
    """API마다 다른 지역 표기("강원도"/"강원특별자치도")를 REGION 하나로 흡수 (TTJ012).

    주 용도는 A7(고캠핑)·A8(두루누비)처럼 지역을 코드가 아니라 이름 문자열로만 주는
    API의 이름→REGION 매칭이다. 코드 체계 차이를 흡수하려던 원래 목적과 달리, 실제로는
    이 구·신 명칭 문제가 유일한 실사용처다 (`external-api-spec.md` 5장).
    """

    __tablename__ = "region_alias"
    __table_args__ = (
        UniqueConstraint("alias", "source_api", "region_id", name="uq_region_alias_alias_source_region"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("region.id", ondelete="CASCADE"), index=True)
    alias: Mapped[str] = mapped_column(String(50))      # 원본 표기, 예: "강원도"
    source_api: Mapped[str] = mapped_column(String(8))  # "A7" | "A8" — 어느 API에서 온 표기인지

    region: Mapped[Region] = relationship(back_populates="aliases")


class RegionLegacyCode(Base):
    """2026 행정구역 개편 이전 법정동코드 → 현재 `REGION` 대응표 (TTJ014).

    같은 시군구 단위를 유지한 채 상위 시도만 바뀐 **27곳만** 담는다(전남+광주 통합).
    화성시 분구(옛 1개→새 4개)·인천 구역 재획정(옛 3개→새 4개)은 경계 자체가 바뀌어
    1:1 매핑이 존재하지 않는다 — 여기 넣지 않는다. 상세 근거는 `app/regions/legacy_codes.py`.

    용도는 옛 코드로 온 과거 데이터(A2 2025-07 등)를 지금 `REGION`에 재귀속시키는 것
    하나뿐이다 — `RegionAlias`(이름 표기 차이 흡수)와는 목적이 다르다.
    """

    __tablename__ = "region_legacy_code"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    legacy_ldong_code: Mapped[str] = mapped_column(String(5), unique=True, index=True)
    legacy_name: Mapped[str] = mapped_column(String(50))
    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("region.id", ondelete="CASCADE"), index=True)
    note: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
