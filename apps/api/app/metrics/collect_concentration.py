"""TTJ008 — 관광지 집중률 30일 예측 수집 (A3, `TatsCnctrRateService`, `tatsCnctrRatedList`).

    docker compose run --rm api python -m app.metrics.collect_concentration

기본은 `COLLECT_TARGET_REGIONS`(데모 대상 시군구, `config.py`)만 수집한다 — **A3는
일일 한도 절반을 먹는 유일한 API**라 전국을 돌면 안 된다(`external-api-spec.md` 3장).
전국을 강제로 돌리고 싶으면 `--regions` 로 직접 ldong_code 목록을 넘긴다.

여러 번 실행해도 안전 — **같은 날 재실행하면 건너뛴다.** A3는 기간 파라미터가 없어
호출할 때마다 "오늘 기준 향후 30일"을 통째로 다시 주므로, 하루에 여러 번 불러도
값이 늘어나지 않는다(재현성 관점에서도 이득이 없다). 반대로 **날짜가 바뀌면 반드시
다시 불러야 한다** — 기간 소급이 안 되므로 하루라도 거르면 그날 기준 예측은 영영
사라진다(TTJ016 재시도 우선순위 근거, `checklist-team1.md` P3).

**설계 결정 — 코드 밖에도 근거를 남겨둔다:**

1. **`base_date = 호출한 날`, `target_date = 응답의 baseYmd`.** API는 예측 기준일을
   주지 않는다(`external-api-spec.md` A3 절) — **이 둘을 바꿔 넣으면 예측 데이터
   전체가 무의미해진다.** 재현 검증: 오늘 실행한 결과의 `base_date`가 전부 오늘 날짜와
   같은지 확인하는 것으로 충분하다.
2. **관광지별 원본 값을 지역 하나의 값으로 평균 낸다.** 응답은 관광지 × 30일이 낱개로
   오고(춘천시 60개 관광지 × 27일 = 1,620행), `METRIC_SNAPSHOT`은 지역 단위라 관광지
   차원이 없다. **평균을 택한 이유:** 최댓값(최악 관광지 기준)이나 가중합 같은 다른
   방식은 전부 "무엇이 위험한가"에 대한 판단이 들어가는데, 그건 `concentration_risk`
   (TTJ015, 아직 없음)의 몫이다. 평균은 그중 가장 판단이 덜 들어간 축약이라 원본
   집계값(`concentration_30d`)에 어울린다. **관광지별 원본은 버리지 않는다** —
   `API_FETCH_LOG.raw_response`에 전량 보존되므로, TTJ015가 다른 축약 방식을 쓰기로
   하면 재수집 없이 여기서 다시 계산할 수 있다.
3. **관광지 모니터링 자체가 없는 지역은 `no_data`로 남긴다.** 곡성군처럼 소규모 군은
   KT 이동통신 집계 대상 관광지가 아예 없을 수 있다(실측 2026-08-18: 응답 0건, 오류
   아님). 이런 지역에 억지로 0을 채워 넣지 않는다 — "관측 안 됨"과 "혼잡도 0"은
   다르다(TTJ014 R4).
4. **`no_data`도 `METRIC_SNAPSHOT` 행으로 남긴다** (TTJ014, 2026-08-24 수정). 원래는
   설계결정 3의 "억지로 0을 채우지 않는다"를 "아무 행도 안 쓴다"로 구현했는데, 그러면
   `derive_concentration_risk`(TTJ015)가 이 지역을 아예 모른다 — 곡성은
   `concentration_30d`도 `concentration_risk`도 행이 하나도 없어서, 화면이 "관측
   안 됨"과 "계산을 아직 안 함"을 구분할 근거 자체가 없었다(실측: 곡성 `concentration_risk`
   0행, 춘천만 1행). 이제 `result.status == "no_data"` 여도 `value=NULL`·`status=no_data`
   행을 하나 쓴다 — 값은 여전히 안 채운다(R4 그대로), 다만 "시도했고 없었다"는 사실은
   남긴다.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.metrics.models import MetricSnapshot
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.fetch_log import DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

METRIC_TYPE = "concentration_30d"


def _already_collected_today(db: Session, region_id, today: date) -> bool:
    return (
        db.scalar(
            select(MetricSnapshot.id).where(
                MetricSnapshot.region_id == region_id,
                MetricSnapshot.metric_type == METRIC_TYPE,
                MetricSnapshot.base_date == today,
            ).limit(1)
        )
        is not None
    )


async def collect_one_region(
    client: TourApiClient, db: Session, region: Region, today: date,
) -> str:
    if _already_collected_today(db, region.id, today):
        return f"{region.ldong_code} {region.sigungu_name} — 오늘({today}) 이미 수집됨, 건너뜀"

    result: TourApiResult = await client.call(
        ApiCode.A3_CONCENTRATION, "tatsCnctrRatedList",
        {"areaCd": region.ldong_code[:2], "signguCd": region.ldong_code},
            num_of_rows=10000,  # 대도시 관광지 × 30일도 한 번에 수용
    )
    log = record_fetch(db, result)
    db.commit()

    if result.status == "fetch_failed":
        return f"{region.ldong_code} {region.sigungu_name} — fetch_failed: {result.error_message}"
    if result.total_count and len(result.items) < result.total_count:
        return (
            f"{region.ldong_code} {region.sigungu_name} — ⚠️ 페이지네이션 누락 의심 "
            f"(받은 {len(result.items)} < 전체 {result.total_count}), num_of_rows 를 늘릴 것"
        )

    # 관광지별 원본을 날짜(target_date)로 묶어 지역 하나의 평균값으로 축약한다 (설계 결정 2)
    by_date: dict[str, list[Decimal]] = defaultdict(list)
    for item in result.items:
        ymd = item.get("baseYmd")
        try:
            rate = Decimal(str(item["cnctrRate"]))
        except (InvalidOperation, KeyError, TypeError):
            continue
        by_date[ymd].append(rate)

    if result.status == "no_data" or not by_date:
        # **두 경로 모두 "모니터링 대상 관광지 없음"으로 귀결된다** (TTJ014, 설계결정 4).
        # 포털이 이걸 신호하는 방식이 하나가 아니다 — 실측(2026-08-24, 곡성군)으로 드러난
        # 것: `resultCode`가 진짜 NO_DATA(03)로 오는 날도 있고, `resultCode`는 정상(00)인데
        # `items`가 빈 배열(`totalCount=0`)로 오는 날도 있다. 후자를 놓치면 `result.status
        # == "no_data"` 체크만으로는 다시 조용히 아무 행도 안 쓰는 예전 버그가 재발한다.
        reason = (
            "이 지역엔 KT 이동통신 집중률 집계 대상 관광지가 없음"
            f" (A3 응답 0건, {today:%Y-%m-%d} 기준 재확인)"
        )
        existing = db.scalar(
            select(MetricSnapshot).where(
                MetricSnapshot.region_id == region.id,
                MetricSnapshot.metric_type == METRIC_TYPE,
                MetricSnapshot.base_date == today,
                MetricSnapshot.target_date == today,
            )
        )
        if existing is not None:
            existing.value = None
            existing.status = "no_data"
            existing.formula = reason
            existing.fetch_log_id = log.id
        else:
            db.add(
                MetricSnapshot(
                    region_id=region.id, fetch_log_id=log.id,
                    metric_type=METRIC_TYPE,
                    base_date=today, target_date=today,
                    value=None, status="no_data", formula=reason,
                )
            )
        db.commit()
        return f"{region.ldong_code} {region.sigungu_name} — no_data 행 기록 (모니터링 관광지 없음)"

    written = 0
    for ymd, rates in by_date.items():
        try:
            target_date = datetime.strptime(ymd, "%Y%m%d").date()
        except (ValueError, TypeError):
            continue
        avg_rate = sum(rates) / len(rates)

        existing = db.scalar(
            select(MetricSnapshot).where(
                MetricSnapshot.region_id == region.id,
                MetricSnapshot.metric_type == METRIC_TYPE,
                MetricSnapshot.base_date == today,
                MetricSnapshot.target_date == target_date,
            )
        )
        if existing is not None:
            existing.value = avg_rate
            existing.status = "ok"
            existing.fetch_log_id = log.id
        else:
            db.add(
                MetricSnapshot(
                    region_id=region.id, fetch_log_id=log.id,
                    metric_type=METRIC_TYPE,
                    base_date=today, target_date=target_date,
                    value=avg_rate, status="ok",
                    formula=f"관광지 {len(rates)}곳 cnctrRate 평균",
                )
            )
        written += 1

    db.commit()
    return (
        f"{region.ldong_code} {region.sigungu_name} — {written}일치 반영 "
        f"(관광지 {len(set(i.get('tAtsNm') for i in result.items))}곳)"
    )


async def run(ldong_codes: list[str]) -> None:
    today = date.today()
    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        regions = db.scalars(select(Region).where(Region.ldong_code.in_(ldong_codes))).all()
        found = {r.ldong_code for r in regions}
        missing = set(ldong_codes) - found
        if missing:
            print(f"⚠️ REGION 에 없는 코드라 건너뜀: {sorted(missing)}")

        for region in regions:
            print(await collect_one_region(client, db, region, today))
    finally:
        await client.aclose()
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--regions", default=None,
        help="쉼표 구분 ldong_code 목록. 생략하면 COLLECT_TARGET_REGIONS(.env) 사용",
    )
    args = parser.parse_args()
    codes = (
        [c.strip() for c in args.regions.split(",") if c.strip()]
        if args.regions else settings.collect_target_region_list
    )
    if not codes:
        raise SystemExit("수집 대상 지역이 없다 — --regions 또는 COLLECT_TARGET_REGIONS 를 확인해라.")
    asyncio.run(run(codes))
