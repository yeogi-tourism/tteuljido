"""TTJ014 — 결측·최신성을 API 응답 모양으로 정규화한다.

`MetricSnapshot.status`(`ok`/`no_data`/`unavailable`/`fetch_failed`, R4)는 이미
TTJ006~008·TTJ015가 정확히 구분해서 채워 준다 — 이 모듈이 새로 판정하는 게 아니라,
**그 구분을 도메인 라우터(`trends/`, `opportunities/`, 아직 빈 파일)가 그대로 재사용할
수 있는 공용 변환 함수 하나로 모으는 것**이 목적이다. 라우터마다 이 매핑을 따로
구현하면 화면별로 "결측을 다르게 오독"하는 문법이 생긴다 — 그게 R2가 막으려는 것이다.

## 결측 3분이 화면에 나가는 모양

`no_data`/`unavailable`/`fetch_failed` 셋 다 `value`가 `None`이고, `status`로만
구분된다 — **호출부가 `value`에 0이나 평균 같은 대체값을 채우면 안 된다**(R4, "0으로
취급 금지"). LLM 프롬프트에 붙일 때도 이 함수가 만든 `note`를 그대로 근거 문장에
쓴다 — 원본 `formula`를 LLM이 직접 보고 재해석하게 두지 않는다(TTJ060 R6, 입력 격리).

## 최신성 점수 (신설, 이 모듈에서 처음 정의)

`requirements.md` TTJ014는 "데이터별 조회일과 최신성 점수를 산출한다"고만 적고 식을
정의하지 않았다 — `functional-spec.md`에도 없다. 여기서 처음 정한다:

    ageDays = (오늘 − target_date).days
    freshnessScore = clamp(1 − ageDays / STALE_DAYS, 0.0, 1.0)
    freshness = "fresh" (ageDays ≤ FRESH_DAYS) | "aging" (≤ STALE_DAYS) | "stale" (그 초과)

값이 없는 행(`status != ok`)은 애초에 "최신성"을 말할 대상이 아니라서 전부 `None`이다
— "이용불가인데 신선도만 fresh"처럼 모순된 조합이 나오지 않게 한다.

## 지역별 최신 스냅샷 · 전국 분포 조회 (2026-08-27, TTJ019 착수 시 이 모듈로 이동)

`latest_snapshot()`·`national_values()`는 원래 `app/trends/service.py`(TTJ017·18)에
`_latest_snapshot()`·`_national_values()`로 있었다. TTJ019(`app/opportunities/`)가
똑같은 조회(지역의 지표별 최신값, 지표별 전국 분포)를 그대로 필요로 해서 여기로
옮겼다 — "화면마다 다른 정규화를 쓰면 안 된다"는 원칙(`app/metrics/derive.py`)이
정규화 공식(`percentile_rank`)뿐 아니라 **그 공식에 넣는 입력을 만드는 조회 자체**에도
적용된다고 봤다. `trends/service.py`는 이제 이 함수들을 import 해서 쓴다.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.metrics.models import MetricSnapshot

STATUS_LABELS: dict[str, str] = {
    "ok": "정상",
    "no_data": "정보없음",
    "unavailable": "이용불가",
    "fetch_failed": "수집실패",
}

FRESHNESS_LABELS: dict[str, str] = {
    "fresh": "최신",
    "aging": "다소 지남",
    "stale": "오래됨",
}


@dataclass(frozen=True)
class MetricFreshness:
    ageDays: int
    freshness: str
    freshnessScore: float


#: 월 1회 갱신되는 지표. 기준일이 월 1일이고 공개가 월말 2~3주 뒤라 "며칠 지났나"가 아니라 "다음 달 치가
#: 나올 때가 지났나"로 신선도를 판단한다.
MONTHLY_METRIC_TYPES = frozenset({"visitor_change_rate", "demand_score", "diversity_gap"})


def monthly_next_due(as_of: date) -> date:
    """기준월 값이 최신으로 인정되는 마지막 날 = 다음 달 말일 + 공개 지연 여유일.

    예: 기준일 2026-07-01 → 2026-09-25, 2026-08-01 → 2026-10-25, 2026-09-01 → 2026-11-25.
    """
    year, month = (as_of.year + 1, 1) if as_of.month == 12 else (as_of.year, as_of.month + 1)
    # `month` = 다음 달. 다음 달 말일 = 그다음 달 1일 - 1일
    nxt_year, nxt_month = (year + 1, 1) if month == 12 else (year, month + 1)
    next_month_end = date(nxt_year, nxt_month, 1) - timedelta(days=1)
    return next_month_end + timedelta(days=settings.METRIC_MONTHLY_PUBLISH_GRACE_DAYS)


def compute_freshness(
    as_of: date, today: date | None = None, metric_type: str | None = None
) -> MetricFreshness:
    """`app.config.settings`의 임계값을 쓴다 — 숫자를 여기 박지 않는다(functional-spec 9장 원칙).

    월간 지표(`MONTHLY_METRIC_TYPES`)는 다음 달 치가 나올 때(`monthly_next_due`)까지 "fresh",
    그 뒤에도 최신값이면 "stale"이다(중간 단계 없음). 그 밖의 지표는 경과 일수로 14/45일 기준을 쓴다.
    """
    today = today or date.today()
    age_days = (today - as_of).days

    if metric_type in MONTHLY_METRIC_TYPES:
        due = monthly_next_due(as_of)
        span = max((due - as_of).days, 1)
        score = max(0.0, min(1.0, 1.0 - age_days / span))
        label = "fresh" if today <= due else "stale"
        return MetricFreshness(ageDays=age_days, freshness=label, freshnessScore=round(score, 3))

    fresh_days = settings.METRIC_FRESHNESS_FRESH_DAYS
    stale_days = settings.METRIC_FRESHNESS_STALE_DAYS
    score = 1.0 - (age_days / stale_days if stale_days > 0 else 1.0)
    score = max(0.0, min(1.0, score))

    if age_days <= fresh_days:
        label = "fresh"
    elif age_days <= stale_days:
        label = "aging"
    else:
        label = "stale"

    return MetricFreshness(ageDays=age_days, freshness=label, freshnessScore=round(score, 3))


def to_api_metric(snapshot: MetricSnapshot | None, *, today: date | None = None) -> dict:
    """`MetricSnapshot` 1건(또는 없음)을 API 응답 조각으로 정규화한다 (TTJ014).

    행이 아예 없는 경우(쿼리 결과 `None`)도 `no_data`로 취급한다 — TTJ015가 이미
    "계산 실패도 행으로 남긴다"는 원칙을 세웠지만(F-D4), 그 원칙이 못 미치는 자리
    (예: 원본 수집 자체가 그 지역을 아예 모르는 경우)가 남아 있을 수 있어 라우터가
    항상 안전하게 쓸 수 있게 방어한다.
    """
    if snapshot is None:
        return {
            "status": "no_data",
            "statusLabel": STATUS_LABELS["no_data"],
            "value": None,
            "asOf": None,
            "ageDays": None,
            "freshness": None,
            "freshnessScore": None,
            "note": "이 지표에 대한 수집·계산 이력이 없음",
        }

    base = {
        "status": snapshot.status,
        "statusLabel": STATUS_LABELS.get(snapshot.status, snapshot.status),
        "value": float(snapshot.value) if snapshot.value is not None else None,
        "asOf": snapshot.target_date.isoformat(),
        "note": snapshot.formula,  # ok 면 산출 근거(F-D4 완료조건), 아니면 결측 사유
    }

    if snapshot.status != "ok" or snapshot.value is None:
        base.update(ageDays=None, freshness=None, freshnessScore=None)
        return base

    # **신선도는 `base_date` 기준이다, `target_date` 아니다.** `concentration_risk`처럼
    # 예측형 지표는 `target_date`가 예측창의 마지막 날 — 미래 날짜다(실측: 춘천
    # `target_date=2026-09-13`, 호출 시점 `2026-08-24`보다 20일 뒤). `target_date`로
    # `ageDays`를 계산하면 음수가 나온다. `base_date`는 "언제 기준으로 계산됐는가"라
    # 예측형이든 아니든 항상 오늘이거나 과거다(`data-model.md` METRIC_SNAPSHOT 절).
    freshness = compute_freshness(snapshot.base_date, today=today, metric_type=snapshot.metric_type)
    base.update(
        ageDays=freshness.ageDays,
        freshness=freshness.freshness,
        freshnessScore=freshness.freshnessScore,
    )
    return base


def latest_snapshot(db: Session, region_id: uuid.UUID, metric_type: str) -> MetricSnapshot | None:
    """지역 1곳의 `metric_type` 최신 스냅샷 — `base_date` 내림차순 1건.

    "최신"의 기준은 `base_date`(계산이 언제 일어났는가)다, `target_date`가 아니다.
    `concentration_risk`처럼 예측형 지표는 `target_date`가 예측창 마지막 날(미래)이고
    매일 재계산될 때마다 `base_date`·`target_date`가 함께 밀린다(F-D4) — 실측(TTJ017):
    춘천에 `base_date=2026-08-18`과 `2026-08-24` 두 행이 같은 `target_date=2026-09-13`로
    남아 있었다. `target_date` 정렬만 쓰면 어느 행이 뽑힐지 순서가 보장되지 않는다.
    """
    return db.scalar(
        select(MetricSnapshot)
        .where(MetricSnapshot.region_id == region_id, MetricSnapshot.metric_type == metric_type)
        .order_by(MetricSnapshot.base_date.desc(), MetricSnapshot.target_date.desc())
        .limit(1)
    )


def national_values(db: Session, metric_type: str) -> list[float]:
    """`metric_type`의 **전국** 최신값(지역별 1개, `status == "ok"`) 리스트 — 백분위 모집단.

    `derive.percentile_rank()`에 그대로 넘기는 모집단이다. "최신"의 기준은
    `latest_snapshot()`과 동일하게 지역별 `base_date` 내림차순 1건 — 그 최신 행이
    `ok`가 아니면(결측) 그 지역은 전국 분포에서 빠진다(값이 없으니 순위 계산에 넣을
    수 없다).

    돌려주는 리스트엔 **호출한 지역 자신의 최신값도 포함된다** — 별도로 빼지 않는다.
    이 쿼리가 원래 전 지역을 대상으로 하므로 자연히 포함되고, `percentile_rank()`는
    "자기 자신을 포함한 모집단 안에서의 등수"를 전제로 한다.

    실측(2026-08-24, TTJ018): `demand_score`·`diversity_gap` 표본 256개(전국),
    `concentration_risk` 표본 **1개**(A3가 `COLLECT_TARGET_REGIONS` 대상만 수집해서다
    — TTJ008). 표본이 2개 미만이면 `percentile_rank()`가 `None`을 반환한다.
    """
    latest = (
        select(
            MetricSnapshot.region_id,
            MetricSnapshot.value,
            MetricSnapshot.status,
            func.row_number()
            .over(
                partition_by=MetricSnapshot.region_id,
                order_by=(MetricSnapshot.base_date.desc(), MetricSnapshot.target_date.desc()),
            )
            .label("rn"),
        )
        .where(MetricSnapshot.metric_type == metric_type)
        .subquery()
    )
    rows = db.execute(
        select(latest.c.value)
        .select_from(latest)
        .where(latest.c.rn == 1, latest.c.status == "ok")
    ).scalars().all()
    return [float(v) for v in rows if v is not None]


def is_place_collected(ldong_code: str) -> bool:
    """이 지역이 `PLACE`(A1·A4·A5) 수집 대상인지 (TTJ014 결정 — 테마 화면 노출 범위).

    `PLACE_THEME`(테마 API)는 전국이 들어오지만 `PLACE`는 데모 대상
    (`COLLECT_TARGET_REGIONS`) 두 곳뿐이다 — `theme_fit`이 `unavailable`인 347건이
    전부 이 밖의 지역이었다(실측, 2026-08-24). `PLACE` 수집을 전국으로 넓히는 대신
    (공모전 데모 범위·API 일일 한도를 감안하면 비현실적) **테마 화면 자체를 이 목록으로
    제한하는 쪽을 택했다** — `GET /api/regions` 같은 지역 선택 UI가 이 함수로 필터링해
    애초에 `unavailable`이 나올 지역을 고르지 못하게 한다.
    """
    return ldong_code in settings.collect_target_region_list
