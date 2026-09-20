import type { Evidence } from "@/types/evidence";
import type { TrendMetric, TrendMetricKey } from "@/types/trends";

/**
 * 지표 표시 규칙 한 곳 — 대시보드(S2)와 지역 비교(S3)가 같은 라벨·같은 판정을 쓴다.
 *
 * `GET /api/trends` 응답에는 Evidence 객체가 없다. 대신 지표마다 `asOf`(기준일)와
 * `note`(ok 면 산출 근거식, 아니면 결측 사유)가 온다 — 근거 뱃지에 필요한 값이
 * 그 둘이므로 여기서 Evidence 로 감싼다. 출처 API 명은 응답에 없고 지표별로 고정이라
 * (F-D4 계산식이 어느 원본에서 나오는지가 정해져 있다) 아래 표에 둔다.
 */

interface MetricMeta {
  label: string;
  /** 값 뒤에 붙는 단위 */
  suffix: string;
  /** 산출에 쓰인 공공API */
  sourceApi: string;
  /** 지표 자체 설명 — 숫자만 보면 실무자가 못 읽는다 */
  hint: string;
}

export const TREND_METRICS: Record<TrendMetricKey, MetricMeta> = {
  visitorTrend: {
    label: "방문자 변화",
    suffix: "%",
    sourceApi: "지역별 방문자 수",
    hint: "전년 동월 대비 증감률",
  },
  demandScore: {
    label: "수요강도",
    suffix: "/100",
    sourceApi: "관광 수요 지표",
    hint: "전국 순위 기준 종합점수",
  },
  diversityGap: {
    label: "다양성 보완도",
    suffix: "",
    sourceApi: "관광 다양성 지표",
    hint: "양수일수록 신규 테마 여지가 큼 (−1~1)",
  },
  concentrationRisk: {
    label: "집중 위험도",
    suffix: "배",
    sourceApi: "관광지 집중률 예측",
    hint: "1.3배 이상이면 방문 분산이 필요",
  },
};

export const TREND_METRIC_KEYS: TrendMetricKey[] = [
  "visitorTrend",
  "demandScore",
  "diversityGap",
  "concentrationRisk",
];

/** 지표 → 근거 뱃지/모달이 쓰는 Evidence. 없는 값을 지어내지 않는다 */
export function metricEvidence(
  key: TrendMetricKey,
  metric: TrendMetric,
  regionCode: string,
): Evidence {
  const meta = TREND_METRICS[key];
  return {
    evidenceId: `trends:${regionCode}:${key}`,
    sourceApi: meta.sourceApi,
    // asOf 는 날짜만 온다. 시각이 없으면 화면도 날짜만 보여준다
    fetchedAt: metric.asOf ?? "",
    reason: metric.note ?? undefined,
    note:
      metric.status === "ok"
        ? freshnessNote(metric)
        : (metric.note ?? metric.statusLabel),
  };
}

/** stale 한 지표를 최신처럼 보여주지 않는다 */
function freshnessNote(metric: TrendMetric): string | undefined {
  if (metric.freshness !== "stale") return undefined;
  return `기준일이 ${metric.ageDays ?? "?"}일 지난 값입니다 — 최신 여부 확인 필요`;
}

/** ok 가 아니면 숫자를 만들지 않는다 (F-D3-2 R4) */
export function formatMetricValue(
  key: TrendMetricKey,
  metric: TrendMetric,
): string | null {
  if (metric.status !== "ok" || metric.value === null) return null;
  const v = metric.value;
  switch (key) {
    case "visitorTrend":
      return `${v > 0 ? "+" : ""}${v.toFixed(1)}`;
    case "demandScore":
      return v.toFixed(1);
    case "diversityGap":
      return `${v > 0 ? "+" : ""}${v.toFixed(2)}`;
    case "concentrationRisk":
      return v.toFixed(2);
  }
}

export type Tone = "good" | "warn" | "bad" | "neutral";

/** 숫자 해석. 임계값 근거는 functional-spec.md F-D4 */
export function judgeMetric(
  key: TrendMetricKey,
  metric: TrendMetric,
): { label: string; tone: Tone } | undefined {
  if (metric.status !== "ok" || metric.value === null) return undefined;
  const v = metric.value;
  switch (key) {
    case "visitorTrend":
      if (v >= 5) return { label: "증가세", tone: "good" };
      if (v <= -5) return { label: "감소세", tone: "bad" };
      return { label: "보합", tone: "neutral" };
    case "demandScore":
      if (v >= 70) return { label: "전국 상위권", tone: "good" };
      if (v >= 40) return { label: "중위권", tone: "neutral" };
      return { label: "하위권", tone: "warn" };
    case "diversityGap":
      if (v >= 0.2) return { label: "신규 테마 여지", tone: "good" };
      if (v <= -0.2) return { label: "이미 다양함", tone: "neutral" };
      return { label: "전국 평균 수준", tone: "neutral" };
    case "concentrationRisk":
      // 1.3 = CONCENTRATION_RISK_THRESHOLD (F-O3)
      if (v >= 1.3) return { label: "분산 필요", tone: "warn" };
      return { label: "안정", tone: "good" };
  }
}

/** 결측 상태 뱃지 톤 — 색만으로 구분하지 않도록 라벨(statusLabel)과 함께 쓴다 */
export function statusTone(status: TrendMetric["status"]): Tone {
  if (status === "fetch_failed") return "bad";
  return "neutral";
}

/** 여러 지표의 기준일 중 가장 최근 것. 섹션 헤더 한 줄용 */
export function latestAsOf(metrics: TrendMetric[]): string | null {
  const dates = metrics
    .map((m) => m.asOf)
    .filter((d): d is string => Boolean(d))
    .sort();
  return dates.length ? dates[dates.length - 1] : null;
}
