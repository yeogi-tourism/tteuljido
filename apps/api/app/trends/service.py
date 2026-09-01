"""지역 현황 대시보드 조회 (TTJ017).

`app/metrics/service.py::to_api_metric()`(TTJ014)를 그대로 재사용한다 — `MetricSnapshot`
결측 3분(`no_data`/`unavailable`/`fetch_failed`)과 최신성 계산이 이미 거기 있으므로
여기서 새로 판정하지 않는다. 이 모듈이 하는 일은 딱 하나, **"이 지역의 파생지표
4종 중 가장 최근에 계산된 행을 하나씩 골라 그 함수에 넘기는 것"**뿐이다.

## "가장 최근"의 기준 — `base_date` 내림차순

`visitor_change_rate`·`demand_score`·`diversity_gap`은 `base_date == target_date`(그
달 1일)라 어느 쪽으로 정렬해도 같다. 그러나 `concentration_risk`는 예측형이라
`target_date`가 예측창 마지막 날(미래)이고, 매일 재계산될 때마다 `base_date`(계산
시점)와 `target_date`(계산 시점+27~30일)가 함께 하루씩 밀린다(F-D4). "방금 계산된
값"을 고르려면 **계산이 언제 일어났는지**를 봐야 하므로 `base_date` 내림차순이 맞다
— `target_date` 내림차순으로 정렬해도 이 지표에선 결과가 같지만(둘 다 단조 증가),
의미상 맞는 컬럼을 명시적으로 쓴다.

**2026-08-27 (TTJ019 착수) — `_latest_snapshot()`·`_national_values()`를
`app/metrics/service.py::latest_snapshot()`·`national_values()`로 옮겼다.**
`app/opportunities/`(F-O1)가 이 지역과 똑같이 "지역의 지표별 최신값"·"지표별 전국
분포"를 필요로 해서다 — 여기 그대로 두고 opportunities가 이 비공개(`_` 접두) 함수를
가져다 쓰게 하는 대신, 두 도메인이 공통으로 의존하는 `app/metrics/service.py`로
옮겼다(둘 다 이미 `to_api_metric()`을 그렇게 재사용하고 있었다). 이 파일은 호환을
위해 같은 이름(`_latest_snapshot`, `_national_values`)으로 다시 import해 아래 호출부는
바꾸지 않았다.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.metrics import derive
from app.metrics.service import latest_snapshot as _latest_snapshot
from app.metrics.service import national_values as _national_values
from app.metrics.service import to_api_metric
from app.regions.models import Region
from app.shared.exceptions import NotFound, ValidationFailed

_METRIC_TYPES = (
    derive.MT_VISITOR_CHANGE_RATE,
    derive.MT_DEMAND_SCORE,
    derive.MT_DIVERSITY_GAP,
    derive.MT_CONCENTRATION_RISK,
)

# metric_type → 응답 키. `TrendsResponse`(TTJ017)와 동일 이름을 그대로 쓴다 — 비교 화면과
# 단일 화면이 같은 지표를 다른 이름으로 부르면 프론트가 매핑 표를 하나 더 들고 있어야 한다.
_METRIC_KEY_MAP = {
    derive.MT_VISITOR_CHANGE_RATE: "visitorTrend",
    derive.MT_DEMAND_SCORE: "demandScore",
    derive.MT_DIVERSITY_GAP: "diversityGap",
    derive.MT_CONCENTRATION_RISK: "concentrationRisk",
}

_MAX_COMPARE_REGIONS = 3


def _find_region(db: Session, ldong_code: str) -> Region:
    region = db.scalar(select(Region).where(Region.ldong_code == ldong_code))
    if region is None:
        raise NotFound(f"지역을 찾을 수 없습니다: {ldong_code}")
    return region


def get_trends(db: Session, ldong_code: str) -> dict:
    """`GET /api/trends?regionCode=` 응답 조립.

    지역코드가 `REGION`에 없으면 404 (`NotFound`) — TTJ017 완료 조건인 "지역을 바꾸면 전
    지표가 함께 갱신"은 애초에 유효한 지역에서만 의미가 있고, 잘못된 코드를 `no_data`
    지표 4개로 조용히 응답하면 프론트가 "이 지역은 데이터가 없다"와 "이 지역코드 자체가
    틀렸다"를 구분할 수 없다.
    """
    region = _find_region(db, ldong_code)

    snapshots = {
        metric_type: _latest_snapshot(db, region.id, metric_type)
        for metric_type in _METRIC_TYPES
    }

    return {
        "region": {"ldongCode": region.ldong_code, "name": region.sigungu_name},
        "visitorTrend": to_api_metric(snapshots[derive.MT_VISITOR_CHANGE_RATE]),
        "demandScore": to_api_metric(snapshots[derive.MT_DEMAND_SCORE]),
        "diversityGap": to_api_metric(snapshots[derive.MT_DIVERSITY_GAP]),
        "concentrationRisk": to_api_metric(snapshots[derive.MT_CONCENTRATION_RISK]),
    }


def compare_regions(db: Session, ldong_codes: list[str]) -> dict:
    """`GET /api/trends/compare?regionCodes=` 응답 조립 (TTJ018).

    구조: `get_trends()`를 지역별로 반복 호출(체크리스트가 예견한 그대로 재사용 가능했다)
    + 지표별 전국 분포로 `derive.percentile_rank()`를 얹어 `normalized`(0~100) 필드를
    더한다(2026-08-27, min-max → 백분위 순위로 확정 — 근거는 `app/metrics/derive.py`
    모듈 docstring "스펙과 실측이 어긋나 고친 곳 4"). 지역코드 하나라도 `REGION`에 없으면
    `get_trends()`가 그대로 404를 던진다 — TTJ017과 동일하게 "이 지역은 데이터가 없다"와
    "지역코드 자체가 틀렸다"를 구분한다.
    """
    if not ldong_codes:
        raise ValidationFailed("비교할 지역을 1개 이상 지정해 주세요.", field="regionCodes")
    if len(ldong_codes) > _MAX_COMPARE_REGIONS:
        raise ValidationFailed(
            f"비교 가능한 지역은 최대 {_MAX_COMPARE_REGIONS}개입니다.", field="regionCodes"
        )

    region_payloads = [get_trends(db, code) for code in ldong_codes]

    populations = {metric_type: _national_values(db, metric_type) for metric_type in _METRIC_TYPES}

    for payload in region_payloads:
        for metric_type, key in _METRIC_KEY_MAP.items():
            metric = payload[key]
            population = populations[metric_type]
            if metric["status"] == "ok" and metric["value"] is not None:
                # 표본 2곳 미만이면 percentile_rank가 None을 돌려준다 — 옛 minmax_norm의
                # `hi<=lo` 분기(50.0 고정)를 대체한 것으로, 여기서 따로 분기할 게 없다.
                metric["normalized"] = derive.percentile_rank(metric["value"], population)
            else:
                metric["normalized"] = None

    normalization_ranges = [
        {
            "metric": key,
            "nationalCount": len(populations[metric_type]),
            "min": min(populations[metric_type]) if populations[metric_type] else None,
            "max": max(populations[metric_type]) if populations[metric_type] else None,
        }
        for metric_type, key in _METRIC_KEY_MAP.items()
    ]

    return {
        "regions": region_payloads,
        "normalizationRanges": normalization_ranges,
        "normalizationNote": (
            "각 지표는 전국 지역의 최신 계산값 분포에서 해당 값의 순위를 백분위(0~100)로 "
            "환산한 normalized 필드와 함께 제공됩니다 — 0은 전국 최하위, 100은 전국 "
            "최상위입니다(동률은 평균 순위로 처리). 원본 값(value)의 단위가 서로 달라"
            "(증감률 %, 배수, −1~1 등) 그대로는 지표 간 비교가 어려워 도입했습니다. "
            "min-max 정규화 대신 백분위를 쓰는 이유는 극단 이상치 하나가 나머지 지역의 "
            "정규화 값을 한쪽 끝으로 몰아버리는 문제(2026-08-24 실측)를 피하기 위해서입니다. "
            "표본 지역 수가 2곳 미만인 지표(normalizationRanges.nationalCount 확인)는 "
            "순위 자체가 정의되지 않아 비교 불가(normalized: null)로 표시됩니다 — 더 이상 "
            "50.0으로 고정 표시되지 않습니다."
        ),
        "comparisonBasis": (
            "선택한 지역(최대 3개)의 방문자 증감률·수요 종합점수·다양성 보완도·30일 집중 "
            "위험도를 같은 정규화 기준(전국 백분위 순위)으로 비교합니다. 일부 지표가 "
            "no_data/unavailable인 지역은 그 지표만 비교에서 제외되고(normalized: null), "
            "나머지 지표는 그대로 비교됩니다."
        ),
    }
