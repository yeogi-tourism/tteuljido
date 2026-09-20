"""`REGION_LEGACY_CODE` 시드 (TTJ014).

**공공API를 호출하지 않는다** — `app/regions/legacy_codes.py`의 하드코딩된 표를 그대로
DB에 넣을 뿐이다. 이 표 자체가 이미 실측(2025-07 `API_FETCH_LOG` 원본 대조)으로 만든
역사적 사실이라, 시드 시점에 다시 확인할 대상이 없다(`app/regions/seed.py`의
`--aliases-only`와 같은 성격).

    docker compose exec api python -m app.regions.seed_legacy_codes

여러 번 실행해도 안전 — 이미 있는 `legacy_ldong_code`는 매핑 대상만 최신화한다(upsert).
`app.regions.seed`(REGION 마스터)가 먼저 끝나 있어야 한다 — 대상 `region_id`를 조회로
찾기 때문이다.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.regions.legacy_codes import LEGACY_CODE_MAP
from app.regions.models import Region, RegionLegacyCode
from app.shared.db import SessionLocal

_NOTE = "2026 행정구역 개편 — 전남+광주 통합(전남광주통합특별시), 시군구 단위는 유지"


def run() -> None:
    db: Session = SessionLocal()
    try:
        added, updated, missing = 0, 0, 0
        for legacy_code, legacy_name, new_code in LEGACY_CODE_MAP:
            region = db.scalar(select(Region).where(Region.ldong_code == new_code))
            if region is None:
                print(f"[seed] ⚠️ REGION에 {new_code}({legacy_name}) 없음 — 건너뜀."
                      " app.regions.seed 를 먼저 돌렸는지 확인할 것")
                missing += 1
                continue

            existing = db.scalar(
                select(RegionLegacyCode).where(RegionLegacyCode.legacy_ldong_code == legacy_code)
            )
            if existing is not None:
                existing.region_id = region.id
                existing.legacy_name = legacy_name
                existing.note = _NOTE
                updated += 1
            else:
                db.add(RegionLegacyCode(
                    legacy_ldong_code=legacy_code, legacy_name=legacy_name,
                    region_id=region.id, note=_NOTE,
                ))
                added += 1

        db.commit()
        print(f"[seed] region_legacy_code — 추가 {added}건, 갱신 {updated}건, 대상 없음 {missing}건"
              f" (표 전체 {len(LEGACY_CODE_MAP)}건)")
    finally:
        db.close()


if __name__ == "__main__":
    run()
