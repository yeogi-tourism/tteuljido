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
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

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


def compute_freshness(as_of: date, today: date | None = None) -> MetricFreshness:
    """`app.config.settings`의 임계값을 쓴다 — 숫자를 여기 박지 않는다(functional-spec 9장 원칙)."""
    today = today or date.today()
    age_days = (today - as_of).days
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
    freshness = compute_freshness(snapshot.base_date, today=today)
    base.update(
        ageDays=freshness.ageDays,
        freshness=freshness.freshness,
        freshnessScore=freshness.freshnessScore,
    )
    return base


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
