"""요청·응답 스키마 (`docs/spec/api-contract.md` 1장, TTJ017)."""

from pydantic import BaseModel


class TrendMetricOut(BaseModel):
    """`app/metrics/service.py::to_api_metric()`의 반환 dict를 그대로 담는 shape.

    `status != "ok"`면 `value`·`ageDays`·`freshness`·`freshnessScore`는 항상 `None`이다
    (F-D3-2 R4 — 결측을 0이나 평균으로 대체하지 않는다). 프론트는 `value`를 그리기 전에
    반드시 `status`부터 본다.
    """

    status: str
    statusLabel: str
    value: float | None
    asOf: str | None
    ageDays: int | None
    freshness: str | None
    freshnessScore: float | None
    note: str | None


class TrendRegionOut(BaseModel):
    ldongCode: str
    name: str


class TrendsResponse(BaseModel):
    region: TrendRegionOut
    visitorTrend: TrendMetricOut
    demandScore: TrendMetricOut
    diversityGap: TrendMetricOut
    concentrationRisk: TrendMetricOut
