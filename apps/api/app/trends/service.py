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
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.metrics import derive
from app.metrics.models import MetricSnapshot
from app.metrics.service import to_api_metric
from app.regions.models import Region
from app.shared.exceptions import NotFound

_METRIC_TYPES = (
    derive.MT_VISITOR_CHANGE_RATE,
    derive.MT_DEMAND_SCORE,
    derive.MT_DIVERSITY_GAP,
    derive.MT_CONCENTRATION_RISK,
)


def _find_region(db: Session, ldong_code: str) -> Region:
    region = db.scalar(select(Region).where(Region.ldong_code == ldong_code))
    if region is None:
        raise NotFound(f"지역을 찾을 수 없습니다: {ldong_code}")
    return region


def _latest_snapshot(db: Session, region_id, metric_type: str) -> MetricSnapshot | None:
    return db.scalar(
        select(MetricSnapshot)
        .where(
            MetricSnapshot.region_id == region_id,
            MetricSnapshot.metric_type == metric_type,
        )
        .order_by(MetricSnapshot.base_date.desc(), MetricSnapshot.target_date.desc())
        .limit(1)
    )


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
