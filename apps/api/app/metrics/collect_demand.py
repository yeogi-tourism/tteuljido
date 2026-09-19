"""TTJ007 — 지역별 관광 수요 지표 수집 (A13 자원수요·A14 수요강도·A15 다양성).

    docker compose run --rm api python -m app.metrics.collect_demand --base-ym 202607

셋 다 요청·응답 구조가 같아 수집기 하나로 7개 오퍼레이션을 돌린다
(`checklist-team1.md` P3, `external-api-spec.md` "A13·A14·A15" 절). 여러 번 실행해도
안전 — 이미 `ok`로 저장된 (시도, 오퍼레이션, 월)은 다시 부르지 않는다.

**설계 결정 — 코드 밖에도 근거를 남겨둔다:**

1. **`{지표}IxCd` 파라미터엔 "전체" 코드(11/12/21/22/31/32/33) 하나를 보낸다.**
   매뉴얼은 이 파라미터를 옵션이라 적었지만 **생략하면 오류 없이 0건**이 온다(실측
   2026-08-17, `external-api-spec.md` 410행). 그리고 **실측 결과 이 코드는 하위
   지표(1101~1112 등)를 나열해 주지 않는다** — 지역 하나당 **이미 계산된 지표 값
   1건**을 돌려준다(예: `tarSvcDemIxCd=11` → `tarSvcDemIxNm="관광서비스수요"`,
   `tarSvcDemIxVal="77.65"` 이 지역당 정확히 1행). 그래서 "하위 지표를 다 받아 우리가
   가중합산" 시나리오는 애초에 필요 없다 — API가 이미 합성치를 준다.
2. **`metric_type`은 이 7개 코드값(`"11"`~`"33"`) 그대로 쓴다.** `data-model.md`가
   예시로 든 `demand`/`demand_intensity`/`diversity`는 A13(11+12)·A14(21+22)·
   A15(31+32+33) 각각 **두세 개의 서로 다른 값**을 하나로 묶은 이름이라, 그 이름
   그대로 `metric_type`에 쓰면 같은 지역·달에 값이 여러 개 들어와 유니크 키가
   충돌한다. 어느 걸 얼마나 반영해 하나로 합칠지는 F-D4 가중식(TTJ015, 아직 없음)의
   몫이라 **지금 미리 합치지 않는다** — 원본 7개 값을 그대로 보존하고, TTJ015가 이
   7개 행을 읽어 `demand_score`/`diversity_gap` 같은 파생 `metric_type` 행을
   **새로** 만드는 그림이다.
3. **`signguCd="0"`, `signguNm="_"` 행은 저장하지 않는다.** 시도 전체 집계행이다
   (A14·A15 에만 있음, A13엔 없음 — 실측 2026-08-17). `REGION`에 코드 `0`인 행이
   없어 매칭 자체가 안 되므로 자연히 걸러지지만, 매칭 실패로 오인하지 않도록
   명시적으로 먼저 걸러낸다.
4. **`baseYm`은 월 단위**라 `base_date = target_date = 그 달 1일`로 채운다 — TTJ006과
   같은 이유(`app/metrics/models.py` 주석): `base_date`를 비우면 재수집 시 유니크
   제약이 뚫린다. 예측이 아니므로 기준일=대상일이 그대로 "예측 아님"이라는 의미도 된다.
5. **데이터 발행 지연 ~1개월** (실측 2026-08-18: 호출 시점 `202608` 기준 최신 데이터가
   `202607`). TTJ006과 마찬가지로 `--base-ym`을 자동 추정하지 않고 명시로 받는다.
6. **일부 시도는 "이미 수집됨" 판정을 영영 못 받을 수 있다.** 실측(2026-08-18):
   경기(`areaCd=41`) — `REGION`엔 55개 시군구가 있는데 이 지표 데이터는 47개까지만
   온다(매 호출 재현됨, 매칭 실패 경고도 없음 — 그냥 그 8개 지역분 행 자체가 없다).
   `REGION`(A1 `ldongCode2`)과 이 지표들(별개 서비스)의 시군구 세분화 단위가 완전히
   같지 않다는 뜻으로 보인다. 판정 기준을 "`REGION` 전체 개수"로 엄격하게 잡았기
   때문에 이런 지역은 재실행 때마다 다시 불린다 — **데이터 손실은 없다**(매번 같은
   값으로 upsert), 다만 그 지역들만큼은 스킵 최적화가 안 먹는다. 근본 원인(이 API가
   왜 정확히 그 8개를 안 주는지)은 매뉴얼에 없고, 인천 사례(설계 결정 6-보충 아래)처럼
   서비스 자체의 데이터 정합성 문제로 보여 우리 쪽 매칭 로직으로 고칠 수 있는 게
   아니다. 완벽한 스킵 최적화보다 **틀린 값을 조용히 못 쓰게 막는 것**이 우선이라
   이대로 둔다.
7. **`areaTarSvcDemList`(A13 첫 오퍼레이션)는 다른 6개보다 데이터 정합성이 낮다**
   (실측 2026-08-18). 인천에서 신·구 행정구역이 섞여 온다 — 옛 중구·동구·서구와
   새 제물포구·서해구·검단구가 **동시에** 잡힌다(합쳐서 14행, `REGION`엔 신 체계
   11개뿐). 옛 코드 3개는 자연히 매칭 실패로 걸러지고 새 코드 11개만 반영된다 —
   맞는 값 11개를 놓치지 않으면서 틀린 값 3개를 안 쓰는, 의도된 동작이다. 전남·광주
   (`areaCd=12`)에서는 아예 0건이 오기도 한다(같은 달 다른 오퍼레이션은 27건 정상) —
   이 오퍼레이션 하나만 유독 그렇다. 원인은 매뉴얼에 없고 실측으로만 드러났다.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.metrics.models import MetricSnapshot
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.fetch_log import DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

_AGGREGATE_SIGNGU_CODE = "0"  # 시도 전체 집계행 (A14·A15) — REGION 에 없는 코드라 자연히도 걸러지지만 명시적으로 처리


@dataclass(frozen=True)
class DemandOp:
    api: ApiCode
    operation: str
    param_name: str     # 요청 파라미터명, 예: tarSvcDemIxCd
    category_code: str   # "전체" 코드, 곧 metric_type 값
    value_field: str     # 응답의 값 필드명, 예: tarSvcDemIxVal


# 실측(2026-08-17·18) 확정값. 매뉴얼 오기 2건(A13 파라미터명, A15 오퍼레이션명)을
# 반영한 최종 형태 — `external-api-spec.md` "A13·A14·A15" 절과 동일 순서.
DEMAND_OPERATIONS: tuple[DemandOp, ...] = (
    DemandOp(ApiCode.A13_RESOURCE, "areaTarSvcDemList", "tarSvcDemIxCd", "11", "tarSvcDemIxVal"),
    DemandOp(ApiCode.A13_RESOURCE, "areaCulResDemList", "culResDemIxCd", "12", "culResDemIxVal"),
    DemandOp(ApiCode.A14_INTENSITY, "areaTarSjrnDsList", "tarSjrnDsIxCd", "21", "tarSjrnDsIxVal"),
    DemandOp(ApiCode.A14_INTENSITY, "areaTarExpDsList", "tarExpDsIxCd", "22", "tarExpDsIxVal"),
    DemandOp(ApiCode.A15_DIVERSITY, "areaTouDivList", "touDivIxCd", "31", "touDivIxVal"),
    DemandOp(ApiCode.A15_DIVERSITY, "areaExpDivList", "expDivIxCd", "32", "expDivIxVal"),
    DemandOp(ApiCode.A15_DIVERSITY, "areaIntlDivList", "intlDivIxCd", "33", "intlDivIxVal"),
)


def _province_regions(db: Session) -> dict[str, dict[str, object]]:
    """`areaCd`(2자리) -> {ldong_code: region_id}. 시도 안 시군구만 모아 province별로 묶는다."""
    result: dict[str, dict[str, object]] = {}
    for r in db.scalars(select(Region)).all():
        result.setdefault(r.ldong_code[:2], {})[r.ldong_code] = r.id
    return result


def _already_collected(
    db: Session, op: DemandOp, month_start: date, region_ids: set,
) -> bool:
    total = db.scalar(
        select(func.count()).select_from(MetricSnapshot).where(
            MetricSnapshot.metric_type == op.category_code,
            MetricSnapshot.target_date == month_start,
            MetricSnapshot.status == "ok",
            MetricSnapshot.region_id.in_(region_ids),
        )
    )
    return (total or 0) >= len(region_ids)


async def _collect_one(
    client: TourApiClient, db: Session, op: DemandOp,
    area_cd: str, ldong_to_region: dict[str, object], month_start: date,
) -> str:
    if _already_collected(db, op, month_start, set(ldong_to_region.values())):
        return f"{op.operation} areaCd={area_cd} {month_start:%Y-%m} — 이미 수집됨, 건너뜀"

    base_ym = month_start.strftime("%Y%m")
    result: TourApiResult = await client.call(
        op.api, op.operation,
        {"baseYm": base_ym, "areaCd": area_cd, op.param_name: op.category_code},
        num_of_rows=100,
    )
    log = record_fetch(db, result)
    db.commit()

    if result.status == "no_data":
        return f"{op.operation} areaCd={area_cd} {month_start:%Y-%m} — no_data"
    if result.status == "fetch_failed":
        return f"{op.operation} areaCd={area_cd} {month_start:%Y-%m} — fetch_failed: {result.error_message}"

    matched, unmatched = 0, set()
    for item in result.items:
        signgu_code = str(item.get("signguCd", ""))
        if signgu_code == _AGGREGATE_SIGNGU_CODE:
            continue  # 시도 전체 집계행 — 설계 결정 3

        region_id = ldong_to_region.get(signgu_code)
        if region_id is None:
            unmatched.add(signgu_code)
            continue

        try:
            value = Decimal(str(item[op.value_field]))
        except (InvalidOperation, KeyError):
            continue

        existing = db.scalar(
            select(MetricSnapshot).where(
                MetricSnapshot.region_id == region_id,
                MetricSnapshot.metric_type == op.category_code,
                MetricSnapshot.base_date == month_start,
                MetricSnapshot.target_date == month_start,
            )
        )
        if existing is not None:
            existing.value = value
            existing.status = "ok"
            existing.fetch_log_id = log.id
        else:
            db.add(
                MetricSnapshot(
                    region_id=region_id, fetch_log_id=log.id,
                    metric_type=op.category_code,
                    base_date=month_start, target_date=month_start,
                    value=value, status="ok",
                )
            )
        matched += 1

    db.commit()
    summary = f"{op.operation} areaCd={area_cd} {month_start:%Y-%m} — {matched}개 지역 반영"
    if unmatched:
        summary += f" (⚠️ REGION 매칭 실패: {sorted(unmatched)})"
    return summary


async def run(base_ym: str) -> None:
    month_start = date(int(base_ym[:4]), int(base_ym[4:6]), 1)

    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        provinces = _province_regions(db)
        if not provinces:
            raise SystemExit("REGION 테이블이 비어있다 — 먼저 app.regions.seed 를 돌려라.")

        for op in DEMAND_OPERATIONS:
            for area_cd, ldong_to_region in sorted(provinces.items()):
                print(await _collect_one(client, db, op, area_cd, ldong_to_region, month_start))
    finally:
        await client.aclose()
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ym", required=True, help="YYYYMM")
    args = parser.parse_args()
    if len(args.base_ym) != 6 or not args.base_ym.isdigit():
        raise SystemExit("--base-ym 은 YYYYMM 형식이어야 한다 (예: 202607).")
    asyncio.run(run(args.base_ym))
