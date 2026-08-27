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

    `normalized`는 전국 분포 기준 백분위 순위(0~100, 2026-08-27 min-max에서 전환 —
    `app/metrics/derive.py::percentile_rank`) — `status != "ok"`거나 전국 표본이 2곳
    미만이면 `null`(값이 없는데 숫자를 만들어 내지 않는다, F-D3-2 R4와 같은 원칙. 이전엔
    표본 1곳일 때 50.0을 고정 반환했으나 이는 잘못이었다 — 순위 자체가 정의되지 않는데
    "중간값"처럼 보이는 숫자를 만들어 냈다).
    """

    normalized: float | None


class CompareRegionOut(BaseModel):
    region: TrendRegionOut
    visitorTrend: CompareMetricOut
    demandScore: CompareMetricOut
    diversityGap: CompareMetricOut
    concentrationRisk: CompareMetricOut


class NormalizationRangeOut(BaseModel):
    """지표별 전국 분포 요약 — 도움말(`normalizationNote`)의 근거.

    `nationalCount`는 `normalized`(백분위 순위) 계산에 쓰인 모집단 크기다 — 2 미만이면
    `normalized`가 전부 `null`이다. `min`/`max`는 원본 값(`value`)의 전국 범위를 보여주는
    참고용 기술 통계일 뿐, 백분위 계산에는 쓰이지 않는다(백분위는 순위만 보고 범위는
    보지 않는다). `nationalCount`가 작을수록(특히 2 미만) `normalized`를 믿으면 안 된다 —
    비교 기준 자체가 빈약하다는 뜻이다.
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
