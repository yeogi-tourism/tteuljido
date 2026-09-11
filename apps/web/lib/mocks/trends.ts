import type {
  CompareMetric,
  CompareResponse,
  TrendMetric,
  TrendMetricKey,
  TrendsResponse,
} from "@/types/trends";

/**
 * 백엔드 미완성 구간용. shape 은 `app/trends/schema.py` 그대로 유지할 것.
 * 지역 코드는 실제 `REGION`(법정동 시군구 5자리) 값이다 — 광주·전남은 2026-07-01
 * 통합으로 `12`(전남광주통합특별시) 하나다.
 */
const AS_OF = "2026-07-01";

const REGION_NAME: Record<string, string> = {
  "51110": "춘천시",
  "51150": "강릉시",
  "51210": "속초시",
  "12720": "곡성군",
  "12130": "여수시",
  "47130": "경주시",
};

function ok(value: number, asOf: string, note: string): TrendMetric {
  return {
    status: "ok",
    statusLabel: "정상",
    value: Number(value.toFixed(4)),
    asOf,
    ageDays: 12,
    freshness: "recent",
    freshnessScore: 0.6,
    note,
  };
}

function noData(asOf: string, note: string): TrendMetric {
  return {
    status: "no_data",
    statusLabel: "정보없음",
    value: null,
    asOf,
    ageDays: null,
    freshness: null,
    freshnessScore: null,
    note,
  };
}

/**
 * 지역 코드로 값이 조금씩 달라지게 만든 결정적(deterministic) 목데이터.
 * 랜덤을 쓰면 리렌더마다 숫자가 바뀌어 화면 검토가 안 된다.
 */
export function mockTrends(ldongCode: string): TrendsResponse {
  const seed = Number(ldongCode) % 997;
  // 곡성은 A3 집중률 수집 대상이 아닌 지역의 결측 화면을 재현한다 (실제 백엔드도 동일)
  const hasConcentration = ldongCode === "51110";

  return {
    region: {
      ldongCode,
      name: REGION_NAME[ldongCode] ?? `${ldongCode} 지역`,
    },
    visitorTrend: ok(
      ((seed % 40) - 12) / 2,
      AS_OF,
      "(46,532.50 − 41,475.00) / 41,475.00 × 100  [2026-07 vs 2025-07]",
    ),
    demandScore: ok(
      10 + (seed % 85),
      AS_OF,
      "0.500×percentile(수요) + 0.300×percentile(수요강도) + 0.200×percentile(다양성) (0~100)",
    ),
    diversityGap: ok(
      ((seed % 100) - 50) / 100,
      AS_OF,
      "(percentile(전국 중앙값) − percentile(해당 지역)) / 100  [전국 256개 지역 순위 기준]",
    ),
    concentrationRisk: hasConcentration
      ? ok(
          1.2 + (seed % 60) / 100,
          "2026-09-13",
          "max(66.14) / 예측창 평균(42.24, 21일) = 1.566배  [2026-08-24 기준 예측창]",
        )
      : noData(
          "2026-08-24",
          "이 지역엔 KT 이동통신 집중률 집계 대상 관광지가 없음 (A3 응답 0건)",
        ),
  };
}

const METRIC_KEYS: TrendMetricKey[] = [
  "visitorTrend",
  "demandScore",
  "diversityGap",
  "concentrationRisk",
];

/** 비교용 목데이터. 같은 지역이면 항상 같은 값이 나오도록 seed 기반 */
export function mockCompare(regionCodes: string[]): CompareResponse {
  const codes = regionCodes.slice(0, 3);
  const trends = codes.map((c) => mockTrends(c));

  // 실제 백엔드처럼 "전국 표본이 2곳 미만인 지표는 normalized: null"
  const sampleCount: Record<TrendMetricKey, number> = {
    visitorTrend: 261,
    demandScore: 256,
    diversityGap: 256,
    concentrationRisk: 1,
  };

  const withNormalized = (
    key: TrendMetricKey,
    metric: TrendMetric,
  ): CompareMetric => ({
    ...metric,
    normalized:
      metric.status === "ok" && metric.value !== null && sampleCount[key] >= 2
        ? Math.min(100, Math.max(0, Math.round(Math.abs(metric.value * 7) % 100)))
        : null,
  });

  return {
    regions: trends.map((t) => ({
      region: t.region,
      visitorTrend: withNormalized("visitorTrend", t.visitorTrend),
      demandScore: withNormalized("demandScore", t.demandScore),
      diversityGap: withNormalized("diversityGap", t.diversityGap),
      concentrationRisk: withNormalized(
        "concentrationRisk",
        t.concentrationRisk,
      ),
    })),
    normalizationRanges: METRIC_KEYS.map((metric) => ({
      metric,
      nationalCount: sampleCount[metric],
      min: 0,
      max: 100,
    })),
    normalizationNote:
      "각 지표는 전국 지역의 최신 계산값 분포에서 해당 값의 순위를 백분위(0~100)로 환산합니다 — 0은 전국 최하위, 100은 전국 최상위입니다. 표본 지역 수가 2곳 미만인 지표는 순위 자체가 정의되지 않아 비교 불가(normalized: null)로 표시됩니다.",
    comparisonBasis:
      "선택한 지역(최대 3개)의 방문자 증감률·수요 종합점수·다양성 보완도·30일 집중 위험도를 같은 정규화 기준(전국 백분위 순위)으로 비교합니다.",
  };
}
