/**
 * GET /api/trends · GET /api/trends/compare — api-contract.md 1장 (TTJ017·TTJ018).
 * 백엔드 `app/trends/schema.py` 와 1:1. 필드를 임의로 추가하지 말 것.
 */

/** `app/metrics/service.py::to_api_metric()` 4종 */
export type MetricStatus = "ok" | "no_data" | "unavailable" | "fetch_failed";

/** ok 일 때만 채워진다 */
export type Freshness = "fresh" | "recent" | "stale";

/**
 * 지표 1건. **`status !== "ok"` 면 `value`·`ageDays`·`freshness`·`freshnessScore` 는
 * 항상 null 이다** — 결측을 0이나 평균으로 대체하지 않는다(F-D3-2 R4).
 * 그리므로 화면은 `value` 보다 `status` 를 먼저 본다.
 */
export interface TrendMetric {
  status: MetricStatus;
  /** 정상 / 정보없음 / 이용불가 / 수집실패 */
  statusLabel: string;
  value: number | null;
  /** 기준일 (YYYY-MM-DD). 모든 지표에 병기한다 (TTJ017) */
  asOf: string | null;
  ageDays: number | null;
  freshness: Freshness | null;
  freshnessScore: number | null;
  /** ok 면 산출 근거식, 아니면 결측 사유. 화면에 그대로 노출한다 (F-D4 완료조건) */
  note: string | null;
}

export interface TrendRegion {
  ldongCode: string;
  name: string;
}

export interface TrendsResponse {
  region: TrendRegion;
  /** 전년 동월 대비 방문자 증감률 (%) */
  visitorTrend: TrendMetric;
  /** 수요 종합점수 (0~100) */
  demandScore: TrendMetric;
  /** 다양성 보완도 (−1~1). 양수 = 전국 중앙값보다 다양성 부족 = 신규 테마 여지 */
  diversityGap: TrendMetric;
  /** 30일 집중 위험도 (배수). 1.3 이상이면 분산 필요 */
  concentrationRisk: TrendMetric;
}

/** 대시보드가 4개 지표를 같은 방식으로 다룰 수 있게 하는 키 */
export type TrendMetricKey =
  | "visitorTrend"
  | "demandScore"
  | "diversityGap"
  | "concentrationRisk";

/** TrendMetric + 전국 백분위 순위 (TTJ018) */
export interface CompareMetric extends TrendMetric {
  /**
   * 전국 분포 기준 백분위 순위 0~100 (2026-08-27 min-max 에서 전환).
   * `status !== "ok"` 이거나 전국 표본이 2곳 미만이면 null — "비교 기준 없음"을
   * 50점처럼 위장하지 않는다.
   */
  normalized: number | null;
}

export interface CompareRegion {
  region: TrendRegion;
  visitorTrend: CompareMetric;
  demandScore: CompareMetric;
  diversityGap: CompareMetric;
  concentrationRisk: CompareMetric;
}

/** 지표별 전국 분포 요약 — 도움말의 근거. `nationalCount < 2` 면 normalized 가 전부 null */
export interface NormalizationRange {
  metric: string;
  nationalCount: number;
  min: number | null;
  max: number | null;
}

export interface CompareResponse {
  regions: CompareRegion[];
  normalizationRanges: NormalizationRange[];
  /** 정규화 방식 설명 — 완료 기준 "정규화 방식을 도움말로 제공" */
  normalizationNote: string;
  comparisonBasis: string;
}
