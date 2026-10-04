"""TTJ015 — 파생지표 계산 배치 (F-D4).

    docker compose run --rm api python -m app.metrics.derive_metrics --dry-run
    docker compose run --rm api python -m app.metrics.derive_metrics

이미 적재된 `METRIC_SNAPSHOT`(TTJ006~008) · `PLACE` · `PLACE_THEME` 만 읽는다 —
**공공API 를 한 번도 부르지 않는다.** 그래서 `collect_*.py` 와 달리 "이미 했으면 건너뛴다"
최적화가 필요 없고(호출 낭비가 없다), 입력 기준일도 자동으로 고른다. 여러 번 돌려도
같은 입력이면 같은 결과가 나온다(재현성 — TTJ019 가 요구).

계산식 본문과 스펙 정정 근거는 `app/metrics/derive.py` 상단에 있다.

**설계 결정 — 코드 밖에도 근거를 남겨둔다:**

1. **`fetch_log_id` 를 nullable 로 바꿨다.** 파생은 수집 이력이 없다. 자세한 건
   마이그레이션 `20260820_0600_metric_snapshot_fetch_log_nullable` 참고.
2. **실패를 조용히 넘기지 않는다.** 계산이 안 되는 지역도 `status`(`no_data` /
   `unavailable`)와 사유를 담은 `formula` 를 **행으로 남긴다.** 행이 아예 없으면 화면이
   "지표 없음"과 "아직 계산 안 함"을 구분할 수 없다 (TTJ014 R4 로 이어지는 입력).
   단, 애초에 입력이 한 톨도 없는 지역까지 269 × 5 행을 만들지는 않는다 — 아래 각
   `derive_*` 함수가 "대상 지역"을 어떻게 좁히는지 주석에 적어 뒀다.
3. **`base_date`/`target_date` 를 파생마다 다르게 쓴다.**
   - `visitor_change_rate` · `demand_score` · `diversity_gap` → 원본과 같은 달의 1일
     (`base_date = target_date`, 예측이 아님)
   - `concentration_risk` → `base_date` = A3 예측 기준일, `target_date` = 예측창 마지막 날.
     "언제 기준으로 언제까지를 본 위험도인지"가 그대로 키가 된다
   - `theme_fit` → 계산 시점(`--as-of`, 기본 오늘). 원본(`PLACE_THEME`)에 날짜 차원이 없다

4. **🚨 (TTJ016, 2026-08-24) `theme_fit`은 upsert 가 아니라 매일 새 행을 쌓고 있었다.**
   원인: 유니크 키 `(region_id, metric_type, base_date, target_date)` 에서 `metric_type`
   은 테마별로 이미 고정이지만 `base_date=target_date=as_of`(기본값 오늘)라 **매일 키 자체가
   바뀐다** — `Writer.put()`의 "기존 행 찾기"가 매번 실패해 계속 새 행을 `INSERT`한다.
   실측: 2026-08-20 353행 + 2026-08-24 353행 = 706행 중복 누적. `theme_fit`엔 애초에
   "그 날짜"라는 의미가 없다(원본 `PLACE_THEME`에 날짜 차원이 없음, 위 3번) — 그러니
   날짜를 유니크 키에 태우는 것 자체가 잘못된 설계였다.
   **고정 날짜 슬롯 대신 "매번 전량 삭제 후 재적재"로 고쳤다** (`derive_theme_fit` 내부
   `delete(...)`) — 이 배치는 어차피 매번 `PLACE_THEME` 전체를 다시 읽어 `theme_fit` 전량을
   재계산하므로(부분 갱신이 없다), 오래된 행을 지우고 새로 넣어도 정보 손실이 없다.
   `target_date=as_of`는 유지한다 — "마지막으로 언제 계산됐는지"를 화면에 보여줄 수 있어
   지우지 않았다. 이 삭제 한 줄이 처음 실행되는 순간 기존 706행도 함께 청소된다 — 별도
   정리 스크립트를 만들지 않았다.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.metrics import derive
from app.metrics.derive import Derived
from app.metrics.models import MetricSnapshot
from app.places.models import Place, PlaceTheme
from app.regions.legacy_codes import STRUCTURAL_REORG_UNMAPPABLE
from app.regions.models import Region
from app.shared.db import SessionLocal
# `METRIC_SNAPSHOT.fetch_log_id` 의 FK 대상 테이블. 이 배치는 로그를 쓰지 않지만 import 를
# 빼면 flush 시점에 `NoReferencedTableError` 가 난다 — 메타데이터에 테이블이 없으면
# SQLAlchemy 가 INSERT 순서를 정하지 못한다 (`--dry-run` 에서는 flush 가 없어 안 드러난다).
from app.shared.fetch_log import ApiFetchLog  # noqa: F401

_DEMAND_CODES = tuple(c for codes in derive.GROUP_CODES.values() for c in codes)


# ---------------------------------------------------------------- 저장

class Writer:
    """upsert + 실행 요약. `--dry-run` 이면 DB 를 건드리지 않고 세기만 한다."""

    def __init__(self, db: Session, dry_run: bool) -> None:
        self.db = db
        self.dry_run = dry_run
        self.counts: dict[tuple[str, str], int] = defaultdict(int)
        self.samples: list[str] = []

    def put(
        self,
        region: Region,
        metric_type: str,
        base_date: date,
        target_date: date,
        result: Derived,
    ) -> None:
        self.counts[(metric_type, result.status)] += 1
        if result.status != derive.STATUS_OK and len(self.samples) < 40:
            self.samples.append(
                f"  · {region.sigungu_name}({region.ldong_code}) {metric_type}"
                f" [{result.status}] {result.formula}"
            )
        if self.dry_run:
            return

        existing = self.db.scalar(
            select(MetricSnapshot).where(
                MetricSnapshot.region_id == region.id,
                MetricSnapshot.metric_type == metric_type,
                MetricSnapshot.base_date == base_date,
                MetricSnapshot.target_date == target_date,
            )
        )
        if existing is not None:
            existing.value = result.value
            existing.formula = result.formula
            existing.status = result.status
            existing.fetch_log_id = None
        else:
            self.db.add(
                MetricSnapshot(
                    region_id=region.id,
                    fetch_log_id=None,
                    metric_type=metric_type,
                    base_date=base_date,
                    target_date=target_date,
                    value=result.value,
                    formula=result.formula,
                    status=result.status,
                )
            )

    def report(self) -> str:
        lines = ["", "=== 결과 요약 (metric_type / status / 건수) ==="]
        for (metric_type, status), n in sorted(self.counts.items()):
            lines.append(f"  {metric_type:<24} {status:<12} {n}")
        if self.samples:
            lines.append("")
            lines.append(f"=== 계산 실패 사례 (최대 40건, 전체 "
                         f"{sum(n for (_, s), n in self.counts.items() if s != derive.STATUS_OK)}건) ===")
            lines.extend(self.samples)
        return "\n".join(lines)


# ---------------------------------------------------------------- 1. 증감률

def pick_visitor_base_month(
    days_by_month: dict[tuple[int, int], set[int]], min_shared_days: int
) -> tuple[int, int] | None:
    """증감률 기준월 = 최신 월부터 내려가며 전년 동월과 겹치는 날이 `min_shared_days` 이상인 첫 달.

    최신 월이 일부만 적재됐거나 전년 동월이 없으면 비교할 수 없어, 그 달을 기준으로 잡으면
    전 지역이 `no_data`가 된다. 판단 근거는 docs/change-log.md 이슈 #122 항목.
    """
    for year, month in sorted(days_by_month, reverse=True):
        shared = days_by_month[(year, month)] & days_by_month.get((year - 1, month), set())
        if len(shared) >= min_shared_days:
            return year, month
    return None


def derive_visitor_change_rate(db: Session, regions: dict, writer: Writer) -> str:
    """대상 지역 = **당월 `visitor_count` 가 하나라도 있는 지역.**

    전년 동월이 없는 지역은 그 사실 자체가 정보라 `no_data` 행으로 남긴다. 단, 그
    "없음"이 두 가지로 갈린다(TTJ014, R2 미확인 보존) — `REGION_LEGACY_CODE` 백필
    (`backfill_legacy_visitor.py`)로 언젠가 채워질 수 있는 "아직 안 모임"과, 화성
    분구·인천 재획정처럼 경계 자체가 바뀌어 **영원히 채워지지 않는** 것은 사유를
    다르게 남긴다 — 프론트·LLM이 "곧 채워짐"으로 오독하면 안 된다.
    """
    day_rows = db.execute(
        select(MetricSnapshot.target_date)
        .where(MetricSnapshot.metric_type == "visitor_count", MetricSnapshot.status == "ok")
        .distinct()
    ).all()
    if not day_rows:
        return "visitor_change_rate — `visitor_count` 원본이 없다. 건너뜀"

    days_by_month: dict[tuple[int, int], set[int]] = defaultdict(set)
    for (target_date,) in day_rows:
        days_by_month[(target_date.year, target_date.month)].add(target_date.day)

    base = pick_visitor_base_month(days_by_month, settings.VISITOR_CHANGE_MIN_SHARED_DAYS)
    if base is None:
        return (
            "visitor_change_rate — 전년 동월과 겹치는 날이 "
            f"{settings.VISITOR_CHANGE_MIN_SHARED_DAYS}일 이상인 달이 없다. 건너뜀"
        )

    curr_year, curr_month = base
    prev_year = curr_year - 1

    rows = db.execute(
        select(MetricSnapshot.region_id, MetricSnapshot.target_date, MetricSnapshot.value).where(
            MetricSnapshot.metric_type == "visitor_count",
            MetricSnapshot.status == "ok",
            func.extract("month", MetricSnapshot.target_date) == curr_month,
            func.extract("year", MetricSnapshot.target_date).in_([curr_year, prev_year]),
        )
    ).all()

    # region_id -> {year -> {day -> value}}
    by_region: dict[object, dict[int, dict[int, float]]] = defaultdict(lambda: defaultdict(dict))
    for region_id, target_date, value in rows:
        if value is None:
            continue
        by_region[region_id][target_date.year][target_date.day] = float(value)

    stamp = date(curr_year, curr_month, 1)
    curr_label = f"{curr_year}-{curr_month:02d}"
    prev_label = f"{prev_year}-{curr_month:02d}"

    for region_id, per_year in by_region.items():
        region = regions.get(region_id)
        if region is None:
            continue
        curr_days = per_year.get(curr_year, {})
        prev_days = per_year.get(prev_year, {})
        if not curr_days:
            continue  # 당월이 없으면 애초에 대상이 아니다

        shared = sorted(set(curr_days) & set(prev_days))
        if not shared:
            structural_reason = STRUCTURAL_REORG_UNMAPPABLE.get(region.ldong_code)
            if structural_reason is not None:
                reason = f"전년 비교 영구 불가 — {structural_reason}"
            else:
                reason = (
                    f"전년 동월({prev_label}) 방문자 수 없음 — 증감률 산출 불가"
                    f" (당월 {len(curr_days)}일 적재, 전년 {len(prev_days)}일 적재)"
                )
            result = Derived(None, reason, derive.STATUS_NO_DATA)
        else:
            result = derive.visitor_change_rate(
                current_total=sum(curr_days[d] for d in shared),
                previous_total=sum(prev_days[d] for d in shared),
                current_label=curr_label,
                previous_label=prev_label,
                shared_days=len(shared),
            )
        writer.put(region, derive.MT_VISITOR_CHANGE_RATE, stamp, stamp, result)

    # 기준월보다 새 달에 남은 no_data 행은 기준월의 정상값을 "최신"으로 가리므로 지운다.
    stale_count = 0
    if not writer.dry_run:
        stale_count = db.execute(
            delete(MetricSnapshot).where(
                MetricSnapshot.metric_type == derive.MT_VISITOR_CHANGE_RATE,
                MetricSnapshot.status == derive.STATUS_NO_DATA,
                MetricSnapshot.base_date > stamp,
            )
        ).rowcount

    return (
        f"visitor_change_rate — {curr_label} vs {prev_label},"
        f" 대상 {len(by_region)}개 지역, 기준월 이후 no_data 행 {stale_count}건 정리"
    )


# ---------------------------------------------------------------- 2·3. 수요종합 / 다양성보완도

def derive_demand_metrics(db: Session, regions: dict, writer: Writer) -> str:
    """대상 지역 = **그 달 A13~A15 값이 하나라도 있는 지역.**

    정규화 모수(백분위 계산용 전국 값 리스트, 중앙값)는 그 달 값이 있는 **전국 지역
    전체**에서 낸다(F-D4 각주 "전국 지역 분포 기준"). 조회 대상 지역군 기준으로 바꾸는
    안은 `functional-spec.md` 10장 미확정 1번이었으나, **2026-08-27 백분위 순위로 확정**
    — 여기서는 확정된 방식대로 전국 값 리스트(`pool`)를 그대로 `demand_score`·
    `diversity_gap`에 넘긴다(예전엔 `(min, max)`만 뽑아 버렸다).
    """
    base = db.scalar(
        select(func.max(MetricSnapshot.base_date)).where(
            MetricSnapshot.metric_type.in_(_DEMAND_CODES),
            MetricSnapshot.status == "ok",
        )
    )
    if base is None:
        return "demand_score/diversity_gap — A13~A15 원본이 없다. 건너뜀"

    rows = db.execute(
        select(MetricSnapshot.region_id, MetricSnapshot.metric_type, MetricSnapshot.value).where(
            MetricSnapshot.metric_type.in_(_DEMAND_CODES),
            MetricSnapshot.status == "ok",
            MetricSnapshot.base_date == base,
        )
    ).all()

    raw: dict[object, dict[str, float]] = defaultdict(dict)
    for region_id, metric_type, value in rows:
        if value is not None:
            raw[region_id][metric_type] = float(value)

    # 그룹값 = 그 그룹에 속한 코드값들의 단순 평균 (derive.GROUP_CODES 주석 참고)
    group_values: dict[object, dict[str, float]] = {}
    for region_id, codes in raw.items():
        per_group: dict[str, float] = {}
        for group, members in derive.GROUP_CODES.items():
            present = [codes[c] for c in members if c in codes]
            if present:
                per_group[group] = sum(present) / len(present)
        group_values[region_id] = per_group

    pools: dict[str, list[float]] = {
        group: [g[group] for g in group_values.values() if group in g]
        for group in derive.GROUP_CODES
    }
    diversity_pool = pools[derive.DIVERSITY_GROUP]

    for region_id, per_group in group_values.items():
        region = regions.get(region_id)
        if region is None:
            continue
        writer.put(region, derive.MT_DEMAND_SCORE, base, base,
                   derive.demand_score(per_group, pools))

        if derive.DIVERSITY_GROUP in per_group:
            gap = derive.diversity_gap(per_group[derive.DIVERSITY_GROUP], diversity_pool)
        else:
            gap = Derived(
                None,
                f"A15(다양성 {'·'.join(derive.GROUP_CODES[derive.DIVERSITY_GROUP])}) 값 없음",
                derive.STATUS_NO_DATA,
            )
        writer.put(region, derive.MT_DIVERSITY_GAP, base, base, gap)

    return (
        f"demand_score/diversity_gap — 기준월 {base:%Y-%m}, 대상 {len(group_values)}개 지역"
        f" (다양성 전국 표본 {len(diversity_pool)}곳, 백분위 순위 기준)"
    )


# ---------------------------------------------------------------- 4. 집중 위험도

def derive_concentration_risk(db: Session, regions: dict, writer: Writer) -> str:
    """대상 지역 = **최신 예측 기준일의 `concentration_30d` 행이 있는 지역.**

    A3 는 일일 한도 절반을 먹어 `COLLECT_TARGET_REGIONS` 만 수집한다(TTJ008) — 전국을
    돌 수 없으니 대상도 자연히 그 지역들뿐이다.
    """
    base = db.scalar(
        select(func.max(MetricSnapshot.base_date)).where(
            MetricSnapshot.metric_type == "concentration_30d"
        )
    )
    if base is None:
        return "concentration_risk — `concentration_30d` 원본이 없다. 건너뜀"

    rows = db.execute(
        select(
            MetricSnapshot.region_id, MetricSnapshot.target_date,
            MetricSnapshot.value, MetricSnapshot.status,
        ).where(
            MetricSnapshot.metric_type == "concentration_30d",
            MetricSnapshot.base_date == base,
        )
    ).all()

    window: dict[object, list[tuple[date, float]]] = defaultdict(list)
    seen_regions: set[object] = set()
    for region_id, target_date, value, status in rows:
        seen_regions.add(region_id)
        if status == "ok" and value is not None:
            window[region_id].append((target_date, float(value)))

    for region_id in seen_regions:
        region = regions.get(region_id)
        if region is None:
            continue
        points = sorted(window.get(region_id, []))
        if not points:
            result = Derived(
                None,
                f"{base:%Y-%m-%d} 기준 예측창에 집중률 관측값이 없다"
                f" (모니터링 대상 관광지가 없는 지역 — TTJ008)",
                derive.STATUS_NO_DATA,
            )
            target = base
        else:
            peak_day = max(points, key=lambda p: p[1])[0]
            result = derive.concentration_risk(
                [v for _, v in points],
                base_label=f"{base:%Y-%m-%d}",
                peak_label=f"{peak_day:%Y-%m-%d}",
            )
            target = points[-1][0]
        writer.put(region, derive.MT_CONCENTRATION_RISK, base, target, result)

    return f"concentration_risk — 예측 기준일 {base:%Y-%m-%d}, 대상 {len(seen_regions)}개 지역"


# ---------------------------------------------------------------- 5. 테마 적합도

def derive_theme_fit(db: Session, regions: dict, writer: Writer, as_of: date) -> str:
    """대상 = **`PLACE_THEME` 에 검증 행이 있는 (지역, 테마) 조합 전부.**

    `PLACE` 가 없는 지역도 행을 남긴다 — `unavailable` 사유가 "테마 장소는 있는데 지역
    장소 목록이 미수집"이라, 지우면 다음에 수집 범위를 넓힐 근거가 사라진다.

    **매 실행마다 기존 `theme_fit:%` 행을 전량 삭제하고 새로 쓴다** (TTJ016, 위 모듈
    docstring 4번). 이 함수는 항상 `PLACE_THEME` 전체를 다시 읽어 전량을 재계산하므로
    (부분 갱신이 없다) 삭제 후 재적재해도 정보 손실이 없고, `base_date=target_date=as_of`
    를 유니크 키로 계속 쓰면서도(= "언제 계산됐는지" 화면에 표시 가능) 매일 키가 바뀌어
    쌓이는 문제를 함께 없앤다. `--dry-run`이면 삭제하지 않는다.
    """
    if not writer.dry_run:
        db.execute(delete(MetricSnapshot).where(MetricSnapshot.metric_type.like(f"{derive.MT_THEME_FIT_PREFIX}%")))

    rows = db.execute(
        select(
            PlaceTheme.region_id,
            PlaceTheme.theme,
            func.count().label("total"),
            func.count(PlaceTheme.place_id).label("linked"),
        ).where(
            PlaceTheme.verified.is_(True),
            PlaceTheme.region_id.is_not(None),
        ).group_by(PlaceTheme.region_id, PlaceTheme.theme)
    ).all()

    place_counts = dict(
        db.execute(select(Place.region_id, func.count()).group_by(Place.region_id)).all()
    )

    for region_id, theme, total, linked in rows:
        region = regions.get(region_id)
        if region is None:
            continue
        writer.put(
            region,
            derive.theme_fit_metric_type(theme),
            as_of,
            as_of,
            derive.theme_fit(theme, total, linked, place_counts.get(region_id, 0)),
        )

    return (
        f"theme_fit — 기준일 {as_of:%Y-%m-%d},"
        f" (지역,테마) {len(rows)}조합 / PLACE 보유 지역 {len(place_counts)}곳"
    )


# ---------------------------------------------------------------- 실행

def run(dry_run: bool, as_of: date) -> None:
    db = SessionLocal()
    try:
        regions = {r.id: r for r in db.scalars(select(Region)).all()}
        if not regions:
            raise SystemExit("REGION 테이블이 비어있다 — 먼저 app.regions.seed 를 돌려라.")

        writer = Writer(db, dry_run)
        print(derive_visitor_change_rate(db, regions, writer))
        print(derive_demand_metrics(db, regions, writer))
        print(derive_concentration_risk(db, regions, writer))
        print(derive_theme_fit(db, regions, writer, as_of))

        if dry_run:
            db.rollback()
            print("\n(--dry-run — DB 에 쓰지 않았다)")
        else:
            db.commit()
        print(writer.report())
    finally:
        db.close()


def _parse_ymd(s: str) -> date:
    return datetime.strptime(s, "%Y%m%d").date()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="계산만 하고 저장하지 않는다")
    parser.add_argument(
        "--as-of", type=_parse_ymd, default=date.today(),
        help="theme_fit 의 기준일 (YYYYMMDD, 기본 오늘). 나머지 파생은 원본 기준일을 따른다",
    )
    args = parser.parse_args()
    run(args.dry_run, args.as_of)
