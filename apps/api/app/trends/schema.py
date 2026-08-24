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


class CompareMetricOut(TrendMetricOut):
    """`TrendMetricOut` + 비교용 정규화 값 (TTJ018).

    `normalized`는 전국 분포 기준 min-max 0~100 값 — `status != "ok"`거나 전국 표본이
    0곳이면 `null`(값이 없는데 숫자를 만들어 내지 않는다, F-D3-2 R4와 같은 원칙).
    """

    normalized: float | None


class CompareRegionOut(BaseModel):
    region: TrendRegionOut
    visitorTrend: CompareMetricOut
    demandScore: CompareMetricOut
    diversityGap: CompareMetricOut
    concentrationRisk: CompareMetricOut


class NormalizationRangeOut(BaseModel):
    """지표별로 `normalized` 계산에 실제 쓰인 전국 분포 — 도움말(`normalizationNote`)의 근거.

    `nationalCount`가 작을수록(특히 1) `normalized` 값을 그대로 믿으면 안 된다 — 비교
    기준 자체가 빈약하다는 뜻이다.
    """

    metric: str
    nationalCount: int
    min: float | None
    max: float | None


class CompareResponse(BaseModel):
    regions: list[CompareRegionOut]
    normalizationRanges: list[NormalizationRangeOut]
    normalizationNote: str
    comparisonBasis: str
