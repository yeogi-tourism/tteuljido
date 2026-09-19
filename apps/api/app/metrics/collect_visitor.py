"""TTJ006 — 지역별 방문자 수 수집 (A2, `DataLabService`, `locgoRegnVisitrDDList`).

    docker compose run --rm api python -m app.metrics.collect_visitor --start 20260701 --end 20260710

여러 번 실행해도 안전 — 이미 `ok` 상태로 저장된 (지역, 날짜)는 다시 부르지 않는다
(`checklist-team1.md` P3 원칙). 날짜 하나(=API 1콜)를 완전히 채웠는지는 그 날짜의
`ok` 스냅샷 수가 `REGION` 전체 개수와 같은지로 판정한다 — A2가 지역 파라미터 없이
전국을 한 번에 주기 때문에(`external-api-spec.md` TTJ006 절), 판정 단위도 지역이
아니라 "그 날짜"다.

**설계 결정 — 코드 밖에도 근거를 남겨둔다:**

1. **`locgoRegnVisitrDDList`(기초)만 쓴다.** `metcoRegnVisitrDDList`(광역)는 쓰지 않는다 —
   광역 집계는 `REGION`이 시군구 단위 마스터라 매핑할 곳이 없다. 필요해지면 별도 처리.
2. **`touDivCd=2`(외지인)만 `METRIC_SNAPSHOT`에 저장한다.** F-O1이 외지인 수치를 쓰기
   때문(`external-api-spec.md` TTJ006 절). `METRIC_SNAPSHOT`엔 현지인/외국인을 구분해
   담을 컬럼이 없어서(`data-model.md` 스키마 확정값) 셋을 그대로 다 넣으면 유니크 키가
   충돌한다. **원본 3종(현지인/외지인/외국인) 전량은 버리지 않는다** — `API_FETCH_LOG.raw_response`
   에 그대로 보존되므로, 나중에 다른 지표가 현지인·외국인 수치를 필요로 하면 재수집 없이
   거기서 다시 뽑아 쓸 수 있다.
3. **`base_date = target_date`.** A2는 예측이 아니라 실측치라 "기준일"이라는 개념이 없다.
   `NULL`로 두면 PostgreSQL 유니크 제약이 `NULL`끼리 별개로 취급해 재수집 시 중복이
   생긴다 — `app/metrics/models.py` 주석 참고.
4. **데이터에 발행 지연이 있다.** 2026-08-18 실측: `20260715`까지는 있고 `20260720`부터
   없음 — 대략 한 달 안팎 지연으로 보인다. 이 스크립트는 "최근 N일"을 자동으로 추정하지
   않는다 — 잘못 추정하면 매번 빈 응답에 호출만 낭비한다. 날짜는 항상 명시로 받는다.
   실제 배치 주기·재시도 정책은 TTJ016(수집 스케줄링)에서 다룬다 — 이 스크립트는
   "한 번 부르면 정확히 되는" 최소 단위만 책임진다.
5. **지역 매칭에 `REGION_LEGACY_CODE` 폴백을 추가했다** (TTJ014, 2026-08-24). 2026년
   행정구역 개편 이전(예: 2025-07) 데이터는 옛 코드로 온다 — `REGION`엔 새 코드만 있어
   그대로면 조용히 버려진다(실측: 곡성 등 35개 지역의 `visitor_change_rate`가 전부
   `no_data`). 이 스크립트가 성공적으로 매칭시킨 옛 코드는 그 사실이 곧 "이 지역은
   전년 비교가 가능하다"는 정보라, `region_map`과 `legacy_map`을 합쳐서 찾는다.
   화성 분구·인천 재획정 8곳은 애초에 `REGION_LEGACY_CODE`에 없어 여전히
   `unmatched_codes`로 남는다 — 그게 맞다(구조적으로 매핑 불가, `legacy_codes.py`).
   이미 받아 둔 옛 데이터를 다시 호출 없이 재반영하려면 `backfill_legacy_visitor.py`.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.metrics.models import MetricSnapshot
from app.regions.models import Region, RegionLegacyCode
from app.shared.db import SessionLocal
from app.shared.fetch_log import DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

METRIC_TYPE = "visitor_count"
_TOU_DIV_OUTSIDER = "2"  # 외지인


def _daterange(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def load_region_map(db: Session) -> dict[str, object]:
    """`ldong_code` -> `Region.id`. 269건이라 한 번에 메모리에 올려도 부담 없다."""
    rows = db.scalars(select(Region)).all()
    return {r.ldong_code: r.id for r in rows}


def load_legacy_map(db: Session) -> dict[str, object]:
    """옛 법정동코드 -> `Region.id` (TTJ014, `REGION_LEGACY_CODE`).

    전남+광주 통합으로 시도 코드만 바뀐 27곳만 있다 — 화성 분구·인천 재획정 8곳은
    구조적으로 여기 없다(`app/regions/legacy_codes.py`).
    """
    rows = db.scalars(select(RegionLegacyCode)).all()
    return {r.legacy_ldong_code: r.region_id for r in rows}


def write_visitor_rows(
    db: Session,
    log_id: object,
    items: list[dict],
    region_map: dict[str, object],
    legacy_map: dict[str, object],
) -> tuple[int, set[str]]:
    """A2 원본 item 리스트를 `MetricSnapshot`으로 upsert한다.

    실시간 수집(`collect_one_day`)과 과거 로그 재처리(`backfill_legacy_visitor.py`)가
    이 함수 하나를 공유한다 — 파싱 규칙이 두 곳에서 갈라지면 조용히 어긋나기 쉽다.
    반환값은 (반영 건수, 끝까지 못 찾은 코드 집합).
    """
    matched = 0
    unmatched_codes: set[str] = set()
    for item in items:
        if item.get("touDivCd") != _TOU_DIV_OUTSIDER:
            continue
        ldong_code = str(item.get("signguCode", ""))
        region_id = region_map.get(ldong_code) or legacy_map.get(ldong_code)
        if region_id is None:
            unmatched_codes.add(ldong_code)
            continue

        ymd = item.get("baseYmd")
        try:
            target_date = datetime.strptime(str(ymd), "%Y%m%d").date()
        except (ValueError, TypeError):
            continue
        try:
            value = Decimal(str(item["touNum"]))
        except (InvalidOperation, KeyError):
            continue

        existing = db.scalar(
            select(MetricSnapshot).where(
                MetricSnapshot.region_id == region_id,
                MetricSnapshot.metric_type == METRIC_TYPE,
                MetricSnapshot.base_date == target_date,
                MetricSnapshot.target_date == target_date,
            )
        )
        if existing is not None:
            existing.value = value
            existing.status = "ok"
            existing.fetch_log_id = log_id
        else:
            db.add(
                MetricSnapshot(
                    region_id=region_id,
                    fetch_log_id=log_id,
                    metric_type=METRIC_TYPE,
                    base_date=target_date,
                    target_date=target_date,
                    value=value,
                    status="ok",
                )
            )
        matched += 1

    return matched, unmatched_codes


def _already_collected(db: Session, target: date, expected_count: int) -> bool:
    total = db.scalar(
        select(func.count()).select_from(MetricSnapshot).where(
            MetricSnapshot.metric_type == METRIC_TYPE,
            MetricSnapshot.target_date == target,
            MetricSnapshot.status == "ok",
        )
    )
    return (total or 0) >= expected_count


async def collect_one_day(
    client: TourApiClient,
    db: Session,
    target: date,
    region_map: dict[str, object],
    legacy_map: dict[str, object],
) -> str:
    """반환값은 사람이 읽는 한 줄 요약 — 자동화 판단에는 안 쓴다."""
    if _already_collected(db, target, len(region_map)):
        return f"{target} — 이미 수집됨(ok {len(region_map)}건), 건너뜀"

    ymd = target.strftime("%Y%m%d")
    result: TourApiResult = await client.call(
        ApiCode.A2_VISITOR, "locgoRegnVisitrDDList",
        {"startYmd": ymd, "endYmd": ymd}, num_of_rows=1000,
    )
    log = record_fetch(db, result)
    db.commit()

    if result.status == "no_data":
        return f"{target} — no_data (아직 미발행 가능성, 나중에 재시도)"
    if result.status == "fetch_failed":
        return f"{target} — fetch_failed: {result.error_message}"

    matched, unmatched_codes = write_visitor_rows(db, log.id, result.items, region_map, legacy_map)
    db.commit()

    summary = f"{target} — {matched}개 지역 반영"
    if unmatched_codes:
        summary += f" (⚠️ REGION 매칭 실패 {len(unmatched_codes)}건: {sorted(unmatched_codes)})"
    return summary


async def run(start: date, end: date) -> None:
    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        region_map = load_region_map(db)
        if not region_map:
            raise SystemExit("REGION 테이블이 비어있다 — 먼저 app.regions.seed 를 돌려라.")
        legacy_map = load_legacy_map(db)

        for target in _daterange(start, end):
            print(await collect_one_day(client, db, target, region_map, legacy_map))
    finally:
        await client.aclose()
        db.close()


def _parse_ymd(s: str) -> date:
    return datetime.strptime(s, "%Y%m%d").date()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, type=_parse_ymd, help="YYYYMMDD")
    parser.add_argument("--end", required=True, type=_parse_ymd, help="YYYYMMDD")
    args = parser.parse_args()
    if args.start > args.end:
        raise SystemExit("--start 가 --end 보다 늦다.")
    asyncio.run(run(args.start, args.end))
