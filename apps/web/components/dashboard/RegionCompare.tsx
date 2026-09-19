"use client";

import { useMemo, useState } from "react";
import { InfoIcon, PlusIcon, XIcon } from "@phosphor-icons/react/dist/ssr";
import { getTrendsCompare } from "@/lib/api/trends";
import { useRegion } from "@/lib/regionContext";
import { useAsync } from "@/lib/useAsync";
import { AsOf } from "@/components/ui/EvidenceBadge";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import {
  formatMetricValue,
  latestAsOf,
  TREND_METRICS,
  TREND_METRIC_KEYS,
} from "@/lib/trendMetrics";
import type {
  CompareRegion,
  NormalizationRange,
  TrendMetricKey,
} from "@/types/trends";

const MAX_COMPARE = 3;

/**
 * S3. 지역 비교 — 최대 3개 지역(현재 보고 있는 지역 포함), 전국 백분위 순위(TTJ018).
 *
 * 서버는 지표마다 `normalized`(0~100)를 주는데, 전국 표본이 2곳 미만이면 null 이다.
 * 그 경우 막대를 그리지 않고 "비교 기준 부족"으로 표시한다 — 지금 `concentrationRisk`
 * 가 그 상태다(A3 를 대상 지역만 수집해 전국 표본이 1곳뿐).
 */
export function RegionCompare() {
  const { ldongCode: base, regions } = useRegion();
  const [others, setOthers] = useState<string[]>([]);

  const codes = useMemo(
    () => [base, ...others].slice(0, MAX_COMPARE),
    [base, others],
  );

  const candidates = regions.filter((r) => !codes.includes(r.ldongCode));
  const full = codes.length >= MAX_COMPARE;

  return (
    <section className="flex h-fit flex-col gap-3 rounded-lg border border-line bg-surface p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-semibold text-fg">지역 강점 비교</h2>
      </div>
      <p className="text-xs text-fg-subtle">
        전국 지역 분포에서의 순위(백분위)로 비교합니다. 현재 지역 포함 최대{" "}
        {MAX_COMPARE}곳.
      </p>

      <div className="flex flex-wrap items-center gap-1.5">
        {others.map((code) => {
          const r = regions.find((x) => x.ldongCode === code);
          return (
            <span
              key={code}
              className="inline-flex items-center gap-1 rounded-full bg-primary-subtle px-2.5 py-1 text-xs font-medium text-primary"
            >
              {r ? `${r.areaName} ${r.sigunguName}` : code}
              <button
                type="button"
                aria-label={`${r?.sigunguName ?? code} 비교에서 제외`}
                onClick={() =>
                  setOthers((prev) => prev.filter((c) => c !== code))
                }
                className="relative cursor-pointer after:absolute after:-inset-3 after:content-['']"
              >
                <XIcon size={12} weight="bold" aria-hidden />
              </button>
            </span>
          );
        })}

        <label className="sr-only" htmlFor="compare-add">
          비교 지역 추가
        </label>
        <select
          id="compare-add"
          value=""
          disabled={full || candidates.length === 0}
          onChange={(e) => {
            if (e.target.value) setOthers((prev) => [...prev, e.target.value]);
          }}
          className="h-9 cursor-pointer rounded-md border border-line-strong bg-surface px-2 text-[13px] text-fg disabled:cursor-not-allowed disabled:opacity-45"
        >
          <option value="">
            {full ? `현재 지역 포함 최대 ${MAX_COMPARE}곳` : "+ 비교 지역 추가"}
          </option>
          {candidates.map((r) => (
            <option key={r.ldongCode} value={r.ldongCode}>
              {r.areaName} {r.sigunguName}
            </option>
          ))}
        </select>
        {!full && candidates.length > 0 && (
          <PlusIcon size={14} className="text-fg-subtle" aria-hidden />
        )}
      </div>

      {/* codes 가 바뀔 때마다 통째로 다시 마운트한다 — useAsync 는 마운트 시점
          함수를 한 번만 캡처해서(lib/useAsync.ts), 그냥 두면 비교 지역을 추가해도
          최초 로드 시점의 결과만 계속 보여준다(실측된 버그, TrendCards가 이미
          쓰는 key 리마운트 패턴을 그대로 따른다). */}
      <CompareData key={codes.join(",")} codes={codes} base={base} />
    </section>
  );
}

function CompareData({ codes, base }: { codes: string[]; base: string }) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getTrendsCompare(codes),
  );

  const asOf =
    status === "ready"
      ? latestAsOf(
          data.regions.flatMap((r) => TREND_METRIC_KEYS.map((k) => r[k])),
        )
      : null;

  return (
    <>
      {asOf && (
        <div className="flex justify-end">
          <AsOf date={asOf} />
        </div>
      )}

      {status === "loading" && (
        <LoadingRegion slow={slow} label="지역 비교 불러오는 중">
          <div className="flex flex-col gap-2">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        </LoadingRegion>
      )}

      {status === "error" && <ErrorState message={error} onRetry={retry} />}

      {status === "ready" && (
        <>
          <div className="flex flex-col gap-4">
            {TREND_METRIC_KEYS.map((key) => (
              <MetricRow
                key={key}
                metricKey={key}
                base={base}
                regions={data.regions}
                range={data.normalizationRanges.find((r) => r.metric === key)}
              />
            ))}
          </div>

          <details className="text-xs text-fg-subtle">
            <summary className="flex w-fit cursor-pointer items-center gap-1 font-medium text-fg-muted">
              <InfoIcon size={13} weight="fill" aria-hidden />
              비교 기준 도움말
            </summary>
            <p className="mt-2 leading-relaxed">{data.comparisonBasis}</p>
            <p className="mt-2 leading-relaxed">{data.normalizationNote}</p>
          </details>
        </>
      )}
    </>
  );
}

function MetricRow({
  metricKey,
  base,
  regions,
  range,
}: {
  metricKey: TrendMetricKey;
  base: string;
  regions: CompareRegion[];
  range?: NormalizationRange;
}) {
  const meta = TREND_METRICS[metricKey];
  // 표본이 2곳 미만이면 서버가 normalized 를 전부 null 로 준다 — 순위 자체가 없다
  const comparable = (range?.nationalCount ?? 0) >= 2;

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-baseline gap-x-2">
        <h3 className="text-xs font-semibold text-fg">{meta.label}</h3>
        {!comparable && (
          <span className="rounded-full bg-unverified-bg px-2 py-0.5 text-[11px] font-medium text-unverified">
            비교 기준 부족 — 전국 표본 {range?.nationalCount ?? 0}곳
          </span>
        )}
      </div>

      <ol className="flex flex-col gap-1.5">
        {regions.map((r) => {
          const metric = r[metricKey];
          const isBase = r.region.ldongCode === base;
          const raw = formatMetricValue(metricKey, metric);
          const pct = metric.normalized;

          return (
            <li key={r.region.ldongCode} className="flex flex-col gap-0.5">
              <div className="flex items-baseline gap-2">
                <span
                  className={`text-[13px] ${isBase ? "font-semibold text-primary" : "text-fg"}`}
                >
                  {r.region.name}
                  {isBase && (
                    <span className="ml-1 text-[11px] font-normal text-fg-subtle">
                      기준
                    </span>
                  )}
                </span>
                <span
                  className="tabular ml-auto text-[13px] text-fg-muted"
                  data-numeric
                >
                  {raw === null
                    ? metric.statusLabel
                    : `${raw}${meta.suffix}`}
                  {pct !== null && (
                    <span className="ml-1.5 font-semibold text-fg">
                      전국 {Math.round(pct)}%
                    </span>
                  )}
                </span>
              </div>

              {pct !== null ? (
                <div
                  className="h-1.5 w-full overflow-hidden rounded-full bg-unverified-bg"
                  aria-hidden
                >
                  <div
                    className={`h-full rounded-full ${isBase ? "bg-primary" : "bg-chart-2"}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              ) : (
                <p className="text-[11px] text-fg-subtle">
                  {comparable
                    ? "이 지역은 이 지표가 없어 비교에서 제외됩니다."
                    : "전국 비교 기준이 없어 순위를 낼 수 없습니다."}
                </p>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
