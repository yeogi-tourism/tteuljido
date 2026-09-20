"use client";

import { TrendDownIcon, TrendUpIcon } from "@phosphor-icons/react/dist/ssr";
import { CountUp } from "@/components/ui/CountUp";
import { AsOf, EvidenceBadge } from "@/components/ui/EvidenceBadge";
import {
  formatMetricValue,
  judgeMetric,
  metricEvidence,
  statusTone,
  TREND_METRICS,
} from "@/lib/trendMetrics";
import type { Evidence } from "@/types/evidence";
import type { TrendMetric, TrendMetricKey } from "@/types/trends";

/**
 * 지표 카드 — 각 지표에 근거 뱃지와 기준일을 붙인다 (screen-design.md S2).
 *
 * `status !== "ok"` 면 값을 그리지 않는다. 백엔드가 결측을 0이나 평균으로 채우지
 * 않으므로(F-D3-2 R4) 화면도 대체 숫자를 만들지 않고 사유(`note`)를 그대로 보여준다.
 */
export function TrendCard({
  metricKey,
  metric,
  index = 0,
  percentile = null,
  regionCode,
  onOpenEvidence,
}: {
  metricKey: TrendMetricKey;
  metric: TrendMetric;
  /** 등장 애니메이션 순번 */
  index?: number;
  /** 전국 분포 백분위 0~100. null 이면 막대를 그리지 않는다 */
  percentile?: number | null;
  regionCode: string;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const meta = TREND_METRICS[metricKey];
  const value = formatMetricValue(metricKey, metric);
  const judgement = judgeMetric(metricKey, metric);
  const evidence = metricEvidence(metricKey, metric, regionCode);
  const showDelta = metricKey === "visitorTrend" && metric.value !== null;
  const up = (metric.value ?? 0) >= 0;

  return (
    <div
      style={{ "--i": index } as React.CSSProperties}
      className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-medium text-fg-muted">{meta.label}</h3>
        <EvidenceBadge
          evidence={evidence}
          onOpen={(e) => onOpenEvidence(e, meta.label)}
        />
      </div>

      {value !== null ? (
        <p className="flex items-baseline gap-1">
          {showDelta && (
            <span className={up ? "text-success" : "text-danger"}>
              {up ? (
                <TrendUpIcon size={18} weight="bold" aria-hidden />
              ) : (
                <TrendDownIcon size={18} weight="bold" aria-hidden />
              )}
            </span>
          )}
          <span
            className="tabular text-3xl font-bold tracking-tight text-fg"
            data-numeric
          >
            <CountUp value={value} />
          </span>
          {meta.suffix && (
            <span className="text-xs text-fg-muted">{meta.suffix}</span>
          )}
        </p>
      ) : (
        // 결측 — 숫자 자리에 대체값을 넣지 않는다
        <p className="text-md font-semibold text-fg-subtle">
          {metric.status === "ok" ? "값 없음" : metric.statusLabel}
        </p>
      )}

      {value !== null && percentile !== null && (
        <div className="flex items-center gap-2">
          <span aria-hidden className="h-[5px] flex-1 overflow-hidden rounded-full bg-line">
            <span
              className="block h-full rounded-full bg-primary"
              style={{ width: `${Math.max(0, Math.min(100, percentile))}%` }}
            />
          </span>
          <span className="tabular text-xs font-medium text-fg-muted" data-numeric>
            전국 {Math.round(percentile)}%
          </span>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {judgement ? (
          <span
            className={`w-fit rounded-full px-2 py-0.5 text-xs font-medium ${TONE[judgement.tone]}`}
          >
            {judgement.label}
          </span>
        ) : (
          <span
            className={`w-fit rounded-full px-2 py-0.5 text-xs font-medium ${TONE[statusTone(metric.status)]}`}
          >
            값 없음
          </span>
        )}
        {metric.asOf && (
          <span className="ml-auto">
            <AsOf date={metric.asOf} />
          </span>
        )}
      </div>

      <p className="text-xs leading-relaxed text-fg-subtle">
        {value !== null ? meta.hint : (metric.note?.trim() || MISSING_HINT[metric.status])}
      </p>
    </div>
  );
}

const MISSING_HINT = {
  ok: "응답에 지표 값이 없어 표시할 수 없습니다. 0을 의미하지 않습니다.",
  no_data: "현재 조회된 데이터로 이 지표를 계산할 수 없습니다. 수요가 없다는 뜻은 아닙니다.",
  unavailable: "현재 이 지표를 이용할 수 없습니다. 구체적인 사유는 제공되지 않았습니다.",
  fetch_failed: "이 지표의 데이터 수집에 실패했습니다. 현재 값은 확인할 수 없습니다.",
} as const;

const TONE = {
  good: "bg-success-bg text-success",
  warn: "bg-warning-bg text-warning-text",
  bad: "bg-danger-bg text-danger",
  neutral: "bg-unverified-bg text-unverified",
} as const;
