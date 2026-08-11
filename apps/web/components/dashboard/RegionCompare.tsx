"use client";

import { useMemo, useState } from "react";
import { PlusIcon, XIcon } from "@phosphor-icons/react/dist/ssr";
import { getTrendsCompare } from "@/lib/api/trends";
import { useRegion } from "@/lib/regionContext";
import { useAsync } from "@/lib/useAsync";
import { AsOf } from "@/components/ui/EvidenceBadge";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";

const MAX_COMPARE = 3;

/**
 * S3. 지역 비교 — 최대 3개 지역 정규화 점수 (TTJ018).
 * S2 안의 모드가 아니라 옆에 붙는 섹션으로 뒀다. 지역을 바꾸면 기준 지역이 따라 바뀌고,
 * 비교 대상은 사용자가 직접 고른다.
 */
export function RegionCompare() {
  const { areaCode, sigunguCode, regions } = useRegion();
  const base = `${areaCode}/${sigunguCode}`;
  const [others, setOthers] = useState<string[]>([]);

  const codes = useMemo(
    () => [base, ...others].slice(0, MAX_COMPARE),
    [base, others],
  );

  const { status, data, error, slow, retry } = useAsync(() =>
    getTrendsCompare(codes),
  );

  const candidates = regions.filter(
    (r) => !codes.includes(`${r.areaCode}/${r.sigunguCode}`),
  );
  const full = codes.length >= MAX_COMPARE;

  return (
    <section className="flex h-fit flex-col gap-3 rounded-lg border border-line bg-surface p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-semibold text-fg">지역 강점 비교</h2>
        {status === "ready" && <AsOf date={data.asOf} />}
      </div>
      <p className="text-xs text-fg-subtle">
        인근 지역과 정규화 점수로 비교합니다. 최대 {MAX_COMPARE}곳.
      </p>

      <div className="flex flex-wrap items-center gap-1.5">
        {others.map((code) => {
          const r = regions.find(
            (x) => `${x.areaCode}/${x.sigunguCode}` === code,
          );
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
                className="cursor-pointer"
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
            {full ? `최대 ${MAX_COMPARE}곳` : "+ 비교 지역 추가"}
          </option>
          {candidates.map((r) => (
            <option
              key={`${r.areaCode}/${r.sigunguCode}`}
              value={`${r.areaCode}/${r.sigunguCode}`}
            >
              {r.areaName} {r.sigunguName}
            </option>
          ))}
        </select>
        {!full && candidates.length > 0 && (
          <PlusIcon size={14} className="text-fg-subtle" aria-hidden />
        )}
      </div>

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
        <ol className="flex flex-col gap-2.5">
          {data.regions.map((r, i) => {
            const isBase = `${r.areaCode}/${r.sigunguCode}` === base;
            return (
              <li key={`${r.areaCode}/${r.sigunguCode}`} className="flex flex-col gap-1">
                <div className="flex items-baseline gap-2">
                  <span
                    className="tabular flex size-5 shrink-0 items-center justify-center rounded-full bg-unverified-bg text-[11px] font-semibold text-fg-muted"
                    data-numeric
                  >
                    {i + 1}
                  </span>
                  <span
                    className={`text-sm ${isBase ? "font-semibold text-primary" : "text-fg"}`}
                  >
                    {r.name}
                    {isBase && (
                      <span className="ml-1 text-xs font-normal text-fg-subtle">
                        기준
                      </span>
                    )}
                  </span>
                  <span
                    className="tabular ml-auto text-sm font-semibold text-fg"
                    data-numeric
                  >
                    {r.normalizedScore}
                  </span>
                </div>
                <div
                  className="h-1.5 w-full overflow-hidden rounded-full bg-unverified-bg"
                  aria-hidden
                >
                  <div
                    className={`h-full rounded-full ${isBase ? "bg-primary" : "bg-chart-2"}`}
                    style={{ width: `${r.normalizedScore}%` }}
                  />
                </div>
                <p className="text-xs text-fg-subtle">
                  수요 {r.demandScore} · 다양성 {r.diversityScore} · 방문자{" "}
                  {r.visitorChangeRate > 0 ? "+" : ""}
                  {r.visitorChangeRate}%
                </p>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
